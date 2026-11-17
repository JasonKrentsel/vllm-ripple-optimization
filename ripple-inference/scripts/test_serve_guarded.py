"""Exercise the guard entrypoint with isolated files and simulated host services."""
import builtins
from contextlib import ExitStack, redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import runpy
import signal
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parent
LIMIT = 70_000_000_000
OMITTED = object()


class GuardTests(unittest.TestCase):
    def exercise(self, runtime=OMITTED, *, step=1, memory_after=None,
                 child_exit_after=None, health=True, startup_timeout=1200):
        with tempfile.TemporaryDirectory(dir=HERE) as temporary:
            directory = Path(temporary)
            root = directory / "root"
            config = {"run_id": "cpu-guard", "command": ["/owned/python", "worker.py"],
                      "memory_limit_bytes": LIMIT, "base_url": "http://127.0.0.1:1",
                      "startup_timeout_seconds": startup_timeout}
            if runtime is not OMITTED:
                config["max_runtime_seconds"] = runtime
            config_path = directory / "config.json"
            config_path.write_text(json.dumps(config))
            clock = SimpleNamespace(now=0, sleeps=0)
            child = SimpleNamespace(pid=987654, returncode=None)

            def poll():
                if child_exit_after is not None and clock.sleeps >= child_exit_after:
                    child.returncode = 0
                return child.returncode

            def wait(timeout=None):
                if child.returncode is None:
                    raise AssertionError("Guard waited without stopping owned child")
                return child.returncode

            child.poll, child.wait = poll, wait
            popen = Mock(return_value=child)
            kills = []

            def killpg(pid, signum):
                self.assertEqual(pid, child.pid)
                kills.append((pid, signum))
                child.returncode = -signum

            def sleep(_):
                clock.now += step
                clock.sleeps += 1
                if clock.sleeps > 20:
                    raise AssertionError("Unbounded guard test")

            memory_reads = []

            def memory(_):
                used = 0 if not memory_reads else 60_000_000_000
                if memory_reads and memory_after is not None and clock.now >= memory_after:
                    used = LIMIT + 1
                memory_reads.append(used)
                return SimpleNamespace(used=used, total=96_000_000_000,
                                       free=96_000_000_000-used)

            nvml = SimpleNamespace(
                nvmlInit=Mock(), nvmlShutdown=Mock(),
                nvmlDeviceGetHandleByIndex=Mock(return_value=0),
                nvmlDeviceGetMemoryInfo=memory,
                nvmlDeviceGetUtilizationRates=lambda _: SimpleNamespace(gpu=0),
                NVMLError=RuntimeError, NVML_TEMPERATURE_GPU=0,
                NVML_CLOCK_SM=0, NVML_CLOCK_MEM=1)
            original_import = builtins.__import__

            def import_for_guard(name, *args, **kwargs):
                if name == "pathlib":
                    return SimpleNamespace(Path=lambda value: root if str(value) ==
                                           "/workspace/ripple-opt" else Path(value))
                return original_import(name, *args, **kwargs)

            def urlopen(*args, **kwargs):
                if not health:
                    raise OSError("simulated health failure")
                return io.StringIO('{"data": [{"id": "test"}]}')

            with ExitStack() as stack:
                stack.enter_context(patch.dict(sys.modules, {"pynvml": nvml}))
                stack.enter_context(patch.object(sys, "argv", ["serve_guarded.py", str(config_path)]))
                stack.enter_context(patch("subprocess.Popen", popen))
                stack.enter_context(patch("os.killpg", killpg, create=True))
                stack.enter_context(patch("signal.signal"))
                stack.enter_context(patch("time.monotonic", lambda: clock.now))
                stack.enter_context(patch("time.sleep", sleep))
                stack.enter_context(patch("urllib.request.urlopen", urlopen))
                stack.enter_context(redirect_stdout(io.StringIO()))
                stack.enter_context(redirect_stderr(io.StringIO()))
                error = None
                try:
                    runpy.run_path(str(HERE / "serve_guarded.py"), run_name="__main__",
                                   init_globals={"__builtins__": {
                                       **vars(builtins), "__import__": import_for_guard}})
                except SystemExit as exc:
                    error = exc.code
            state_path = root / "runs/cpu-guard/state.json"
            state = json.loads(state_path.read_text()) if state_path.exists() else None
            return {"state": state, "kills": kills, "popen": popen,
                    "nvml": nvml, "error": error,
                    "run_created": (root / "runs/cpu-guard").exists()}

    def test_persistent_still_stops_owned_child_on_memory_after_three_hours(self):
        result = self.exercise(None, step=6000, memory_after=18000)
        self.assertEqual(result["state"]["phase"], "memory_limit_exceeded")
        self.assertIsNone(result["state"]["max_runtime_seconds"])
        self.assertEqual(result["state"]["violation"]["t_monotonic"], 18000)
        self.assertEqual(result["kills"], [(987654, signal.SIGTERM)])
        self.assertTrue(result["popen"].call_args.kwargs["start_new_session"])
        result["nvml"].nvmlShutdown.assert_called_once()

    def test_omitted_runtime_preserves_10800_second_expiry(self):
        result = self.exercise(step=6000)
        self.assertEqual(result["state"]["phase"], "runtime_limit_reached")
        self.assertEqual(result["state"]["max_runtime_seconds"], 10800)
        self.assertEqual(result["kills"], [(987654, signal.SIGTERM)])

    def test_positive_fractional_runtime_expires(self):
        result = self.exercise(2.5)
        self.assertEqual(result["state"]["phase"], "runtime_limit_reached")
        self.assertEqual(result["kills"], [(987654, signal.SIGTERM)])

    def test_persistent_still_enforces_startup_timeout(self):
        result = self.exercise(None, health=False, startup_timeout=2)
        self.assertEqual(result["state"]["phase"], "startup_timeout")
        self.assertEqual(result["kills"], [(987654, signal.SIGTERM)])

    def test_persistent_records_normal_child_exit_without_signal(self):
        result = self.exercise(None, child_exit_after=3)
        self.assertEqual(result["state"]["phase"], "server_exited")
        self.assertEqual(result["state"]["exit_code"], 0)
        self.assertEqual(result["kills"], [])

    def test_invalid_runtime_rejected_before_launch_or_run_creation(self):
        for value in (0, -1, True, False, "10800", [], {}, float("nan"),
                      float("inf"), float("-inf")):
            with self.subTest(value=value):
                result = self.exercise(value)
                self.assertEqual(result["error"], 2)
                result["popen"].assert_not_called()
                result["nvml"].nvmlInit.assert_not_called()
                self.assertFalse(result["run_created"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
