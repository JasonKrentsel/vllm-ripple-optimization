"""Sample existing server metrics and whole-device memory; no configuration writes."""
import json
import re
import subprocess
import threading
import time
from pathlib import Path

INTEREST = re.compile(r"(spec_decode|num_requests_running|num_requests_waiting|num_preemptions|cache_usage|cache_utilization|gpu_memory)")


def prometheus_values(text):
    values = {}
    for line in text.splitlines():
        if not line or line.startswith("#") or not INTEREST.search(line.split("{", 1)[0]):
            continue
        try:
            key, value = line.rsplit(None, 1)
            values[key] = float(value)
        except (ValueError, TypeError):
            continue
    return values


class Telemetry:
    def __init__(self, client, output, interval=0.25, gpu_index=0):
        self.client, self.output, self.interval, self.gpu_index = client, Path(output), interval, gpu_index
        self.stop = threading.Event()
        self.samples = []
        self.thread = None

    def sample(self):
        sample = {"wall_unix": time.time()}
        try:
            sample["server"] = prometheus_values(self.client.get("/metrics"))
        except Exception as error:
            sample["server_error"] = str(error)
        try:
            process = subprocess.run(["nvidia-smi", "--id=" + str(self.gpu_index),
                                      "--query-gpu=memory.used,memory.total,utilization.gpu,power.draw",
                                      "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=4)
            if process.returncode:
                raise RuntimeError(process.stderr[:1000])
            values = [v.strip() for v in process.stdout.strip().split(",")]
            sample["gpu_memory_used_bytes"] = int(float(values[0]) * 1024**2)
            sample["gpu_memory_total_bytes"] = int(float(values[1]) * 1024**2)
            sample["gpu_utilization_percent"] = values[2]
            sample["gpu_power_watts"] = values[3]
        except Exception as error:
            sample["gpu_error"] = str(error)
        self.samples.append(sample)
        return sample

    def run(self):
        self.output.parent.mkdir(parents=True, exist_ok=True)
        with self.output.open("w", encoding="utf-8") as log:
            while not self.stop.is_set():
                sample = self.sample()
                log.write(json.dumps(sample) + "\n")
                log.flush()
                self.stop.wait(self.interval)

    def __enter__(self):
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *args):
        self.stop.set()
        self.thread.join(timeout=25)

    def summary(self):
        peak = max((s["gpu_memory_used_bytes"] for s in self.samples if "gpu_memory_used_bytes" in s), default=None)
        running = max((value for s in self.samples for key, value in s.get("server", {}).items()
                       if key.split("{", 1)[0].endswith("num_requests_running")), default=None)
        with_server = [s for s in self.samples if s.get("server")]
        deltas = {}
        if len(with_server) >= 2:
            first, last = with_server[0]["server"], with_server[-1]["server"]
            for key, value in last.items():
                if key in first and "_total" in key.split("{", 1)[0]:
                    delta = value - first[key]
                    deltas[key] = delta if delta >= 0 else "counter_reset"
        return {"sample_count": len(self.samples), "sampled_peak_gpu_memory_bytes": peak,
                "maximum_sampled_running_requests": running, "counter_deltas": deltas,
                "memory_note": "nvidia-smi whole-device samples, not an allocation hard cap; short transient peaks can be missed.",
                "counter_note": "Server-wide deltas are interpretable only on an otherwise idle endpoint. Final async updates may require a later scrape.",
                "server_samples": len(with_server),
                "gpu_samples": sum("gpu_memory_used_bytes" in s for s in self.samples)}
