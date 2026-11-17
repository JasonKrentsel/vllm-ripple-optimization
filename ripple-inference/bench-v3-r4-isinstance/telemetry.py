"""Sample existing server metrics and whole-device memory; no configuration writes."""
import json
import importlib
import re
import subprocess
import threading
import time
from pathlib import Path

INTEREST = re.compile(r"(spec_decode|spec_accept|spec_verify_calls|spec_num_steps|spec_num_draft_tokens|num_requests_running|num_requests_waiting|num_preemptions|num_running_reqs|num_queue_reqs|num_grammar_queue_reqs|num_retracted_requests|input_tokens_total|output_tokens_total|cache_usage|cache_utilization|token_usage|gpu_memory)")

METRIC_NAMES = {
    "vllm": {"running": "num_requests_running", "waiting": "num_requests_waiting", "interruptions": "num_preemptions_total", "interruption_kind": "preemption"},
    "sglang": {"running": "num_running_reqs", "waiting": "num_queue_reqs", "interruptions": "num_retracted_requests_total", "interruption_kind": "retraction"},
}


def metric_name(key):
    return key.split("{", 1)[0].rsplit(":", 1)[-1]


def single_engine_total_series(key):
    priority = re.search(r'[{,]\s*priority="([^"]*)"', key)
    if priority and priority.group(1) != "":
        return False
    for rank in ("tp_rank", "pp_rank", "moe_ep_rank", "dp_rank"):
        match = re.search(r'[{,]\s*' + rank + r'="([^"]*)"', key)
        if match and match.group(1) != "0":
            return False
    return True


def normalized_server_metrics(values, engine="vllm"):
    names = METRIC_NAMES[engine]
    def maximum(name):
        return max((value for key, value in values.items() if metric_name(key) == name and single_engine_total_series(key)), default=None)
    return {"engine": engine, "running_requests": maximum(names["running"]),
            "waiting_requests": maximum(names["waiting"]),
            "interruption_kind": names["interruption_kind"],
            "interruption_counters": {key: value for key, value in values.items() if metric_name(key) == names["interruptions"] and single_engine_total_series(key)},
            "aggregation": "Rank 0, absent/empty priority total only, maximum matching gauge series; single-GPU single-engine scope. SGLang gauges update at scheduler logging cadence, not each scrape."}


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
        self.engine = getattr(client, "engine", "vllm")
        if self.engine not in METRIC_NAMES:
            raise ValueError("Unsupported engine for telemetry: " + self.engine)
        self.stop = threading.Event()
        self.samples = []
        self.thread = None
        self.nvml = None
        self.nvml_initialized = False
        self.nvml_handle = None

    def sample_gpu(self, sample):
        sample["gpu_sample_wall_unix"] = time.time()
        try:
            if self.nvml is None:
                self.nvml = importlib.import_module("pynvml")
            if not self.nvml_initialized:
                self.nvml.nvmlInit()
                self.nvml_initialized = True
            if self.nvml_handle is None:
                self.nvml_handle = self.nvml.nvmlDeviceGetHandleByIndex(self.gpu_index)
            memory = self.nvml.nvmlDeviceGetMemoryInfo(self.nvml_handle)
            occupied = int(memory.total) - int(memory.free)
            if not 0 <= occupied <= int(memory.total):
                raise ValueError("Inconsistent NVML total/free memory values")
            sample.update(gpu_memory_source="nvml_total_minus_free", gpu_memory_used_bytes=occupied,
                          gpu_memory_total_bytes=int(memory.total), gpu_memory_free_bytes=int(memory.free),
                          gpu_memory_nvml_reported_used_bytes=int(memory.used),
                          gpu_memory_ceiling_evidence=True)
            try:
                sample["gpu_utilization_percent"] = self.nvml.nvmlDeviceGetUtilizationRates(self.nvml_handle).gpu
            except Exception as error:
                sample["gpu_utilization_error"] = str(error)
            try:
                sample["gpu_power_watts"] = self.nvml.nvmlDeviceGetPowerUsage(self.nvml_handle) / 1000
            except Exception as error:
                sample["gpu_power_error"] = str(error)
            return
        except Exception as error:
            sample["nvml_error"] = str(error)
        # Diagnostic fallback only: nvidia-smi used can exclude driver-reserved
        # memory counted by NVML total-free. It cannot certify this goal's cap.
        try:
            process = subprocess.run(["nvidia-smi", "--id=" + str(self.gpu_index),
                                      "--query-gpu=memory.used,memory.total,utilization.gpu,power.draw",
                                      "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=4)
            if process.returncode:
                raise RuntimeError(process.stderr[:1000])
            values = [v.strip() for v in process.stdout.strip().split(",")]
            sample.update(gpu_memory_source="nvidia_smi_used_fallback",
                          gpu_memory_used_bytes=int(float(values[0]) * 1024**2),
                          gpu_memory_total_bytes=int(float(values[1]) * 1024**2),
                          gpu_utilization_percent=values[2], gpu_power_watts=values[3],
                          gpu_memory_ceiling_evidence=False)
        except Exception as error:
            sample["gpu_error"] = str(error)

    def sample(self):
        sample = {"wall_unix": time.time()}
        try:
            sample["server"] = prometheus_values(self.client.get("/metrics"))
            sample["normalized_server"] = normalized_server_metrics(sample["server"], self.engine)
        except Exception as error:
            sample["server_error"] = str(error)
        self.sample_gpu(sample)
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
        if self.nvml_initialized and not self.thread.is_alive():
            try:
                self.nvml.nvmlShutdown()
            except Exception:
                pass
            self.nvml_initialized, self.nvml_handle = False, None

    def summary(self):
        primary = [s for s in self.samples if s.get("gpu_memory_source") == "nvml_total_minus_free"]
        fallback = [s for s in self.samples if s.get("gpu_memory_source") == "nvidia_smi_used_fallback"]
        peak = max((s["gpu_memory_used_bytes"] for s in primary), default=None)
        normalized = [normalized_server_metrics(s.get("server", {}), self.engine) for s in self.samples]
        running = max((s["running_requests"] for s in normalized if s["running_requests"] is not None), default=None)
        waiting = max((s["waiting_requests"] for s in normalized if s["waiting_requests"] is not None), default=None)
        with_server = [s for s in self.samples if s.get("server")]
        deltas = {}
        if len(with_server) >= 2:
            first, last = with_server[0]["server"], with_server[-1]["server"]
            for key, value in last.items():
                if key in first and "_total" in key.split("{", 1)[0]:
                    observations = [s["server"][key] for s in with_server if key in s["server"]]
                    reset = any(after < before for before, after in zip(observations, observations[1:]))
                    deltas[key] = "counter_reset" if reset else value - first[key]
        interruption_name = METRIC_NAMES[self.engine]["interruptions"]
        interruptions = {key: value for key, value in deltas.items() if metric_name(key) == interruption_name and single_engine_total_series(key)}
        uninterrupted = all(type(v) in (int, float) and v == 0 for v in interruptions.values()) if interruptions else None
        return {"engine": self.engine, "sample_count": len(self.samples), "sampled_peak_gpu_memory_bytes": peak,
                "primary_memory_source": "nvml_total_minus_free", "primary_memory_samples": len(primary),
                "primary_memory_evidence_complete": bool(self.samples) and len(primary) == len(self.samples),
                "fallback_memory_samples": len(fallback),
                "sampled_peak_fallback_gpu_memory_bytes": max((s["gpu_memory_used_bytes"] for s in fallback), default=None),
                "maximum_sampled_running_requests": running, "counter_deltas": deltas,
                "maximum_sampled_waiting_requests": waiting,
                "interruption_kind": METRIC_NAMES[self.engine]["interruption_kind"],
                "interruption_counter_deltas": interruptions,
                "no_observed_preemptions_or_retractions": uninterrupted,
                "memory_note": "Primary is NVML whole-device total minus free; NVML reported used is retained separately. nvidia-smi fallback cannot certify the same ceiling. Samples are not an allocation hard cap; keep the supervisor guard active.",
                "counter_note": "Raw engine metric names are retained. Preemption and retraction are related capacity-disruption signals, not identical scheduler events. Server-wide deltas require an otherwise idle endpoint. Missing counters are not zero.",
                "server_samples": len(with_server),
                "gpu_samples": sum("gpu_memory_used_bytes" in s for s in self.samples)}
