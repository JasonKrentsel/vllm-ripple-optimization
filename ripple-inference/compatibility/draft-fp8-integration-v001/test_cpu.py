"""CPU-only packaging and fail-closed guard tests; no numerical claims."""

import ast
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import sys
import tarfile
import tempfile
from types import ModuleType, SimpleNamespace as NS
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "plugin"))
from ripple_fp8_kv import integration, pins  # noqa: E402


def config():
    return NS(
        speculative_config=NS(method="dflash", num_speculative_tokens=7,
                              prefill_context_kv_only=False,
                              draft_model_config=NS(enable_sleep_mode=False)),
        lora_config=None, weight_transfer_config=None, kv_transfer_config=None,
        parallel_config=NS(tensor_parallel_size=1, pipeline_parallel_size=1,
                           data_parallel_size=1),
        offload_config=NS(uva=NS(cpu_offload_gb=0),
                          prefetch=NS(offload_group_size=0)),
        model_config=NS(enable_sleep_mode=False),
        scheduler_config=NS(max_num_seqs=2, max_num_batched_tokens=1024),
    )


class CpuTests(unittest.TestCase):
    def test_python312_syntax(self):
        for path in [ROOT / "launch.py", *(ROOT / "plugin").rglob("*.py")]:
            ast.parse(path.read_text("utf-8"), str(path), feature_version=(3, 12))

    def test_entry_point(self):
        discovered = importlib.metadata.entry_points(group="vllm.general_plugins")
        entries = [e for e in discovered
                   if e.name == "ripple_fp8_kv_v001"]
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].value, "ripple_fp8_kv:register")
        self.assertTrue(callable(entries[0].load()))
        self.assertNotIn("torch", sys.modules)

    def test_source_pin_bytes_and_missing(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root = Path(directory)
            source = root / "sample.py"
            source.write_bytes(b"x = 1\n")
            manifest = {"upstream_commit": "test", "files": {
                "sample.py": hashlib.sha256(source.read_bytes()).hexdigest()}}
            self.assertEqual(len(pins.verify_sources(root, manifest)["files"]), 1)
            source.write_bytes(b"x = 1\r\n")
            with self.assertRaisesRegex(RuntimeError, "hash mismatch"):
                pins.verify_sources(root, manifest)
            source.unlink()
            with self.assertRaisesRegex(RuntimeError, "Missing"):
                pins.verify_sources(root, manifest)

    def test_config_guard_and_rejections(self):
        fake = ModuleType("vllm")
        fake.envs = NS(VLLM_BATCH_INVARIANT=False, VLLM_RELOAD_MODE="layerwise")
        mutations = (
            ("speculative_config", "method", "eagle"),
            ("speculative_config", "num_speculative_tokens", 15),
            ("speculative_config", "prefill_context_kv_only", True),
            ("parallel_config", "tensor_parallel_size", 2),
            ("parallel_config", "pipeline_parallel_size", 2),
            ("parallel_config", "data_parallel_size", 2),
            ("model_config", "enable_sleep_mode", True),
            ("scheduler_config", "max_num_seqs", 3),
            ("scheduler_config", "max_num_batched_tokens", 4096),
        )
        with patch.dict(sys.modules, {"vllm": fake}):
            self.assertEqual(integration._guard_config(config()), 1024)
            for group, field, value in mutations:
                with self.subTest(field=field):
                    c = config()
                    setattr(getattr(c, group), field, value)
                    with self.assertRaises(RuntimeError):
                        integration._guard_config(c)
            fields = ("lora_config", "weight_transfer_config", "kv_transfer_config")
            for field in fields:
                c = config()
                setattr(c, field, object())
                with self.assertRaises(RuntimeError):
                    integration._guard_config(c)
            for group, field in (("uva", "cpu_offload_gb"),
                                 ("prefetch", "offload_group_size")):
                c = config()
                setattr(getattr(c.offload_config, group), field, 1)
                with self.assertRaises(RuntimeError):
                    integration._guard_config(c)
            fake.envs.VLLM_RELOAD_MODE = "direct"
            with self.assertRaises(RuntimeError):
                integration._guard_config(config())

    def test_source_manifest_is_complete(self):
        path = ROOT / "plugin/ripple_fp8_kv/source-pins.json"
        manifest = json.loads(path.read_text())
        self.assertEqual(len(manifest["files"]), 14)
        self.assertEqual(manifest["upstream_commit"],
                         "2deea9af98f5d26334fa98cde44df2db4a09ba72")

    def test_postload_order_and_reload_rejection(self):
        events = []

        class FakeDraft:
            def __init__(self, *, vllm_config, prefix=""):
                self.model = NS(_context_kv_proj=None)
                events.append("init")

            def load_weights(self, weights):
                events.append("load")
                return weights

            def process_weights_after_loading(self):
                events.append("original_postload")

        fake_model_module = ModuleType("vllm.model_executor.models.ricursive_dflash2")
        fake_model_module.RicursiveDFlash2ForCausalLM = FakeDraft
        fake_projection_module = ModuleType("ripple_fp8_kv.projection")
        buffer = NS(numel=lambda: 52469760, element_size=lambda: 1)
        derived = NS(buffers=lambda: [buffer])

        def build(model):
            self.assertIsNone(model._context_kv_proj)
            events.append("build")
            return derived

        fake_projection_module.build_projection = build
        fake_validation_module = ModuleType("ripple_fp8_kv.validation")

        def validate(model, projection, rows):
            self.assertIsNone(model._context_kv_proj)
            self.assertIs(projection, derived)
            events.append("validate")
            return {"passed": True}

        fake_validation_module.validate_projection = validate
        modules = {
            fake_model_module.__name__: fake_model_module,
            fake_projection_module.__name__: fake_projection_module,
            fake_validation_module.__name__: fake_validation_module,
        }
        with tempfile.TemporaryDirectory(dir=ROOT) as directory, \
                patch.dict(sys.modules, modules), \
                patch.dict(os.environ, {"RIPPLE_FP8_KV_OPT_IN": "v001",
                                        "RIPPLE_FP8_KV_REPORT_DIR": directory}), \
                patch.object(integration, "verify_sources", return_value={}), \
                patch.object(integration, "_guard_config", return_value=1024), \
                patch.object(integration._LOG, "warning"), \
                patch.object(integration, "_REGISTERED", False):
            integration.register_impl()
            instance = FakeDraft(vllm_config=config())
            instance.load_weights([])
            instance.process_weights_after_loading()
            self.assertEqual(events, ["init", "load", "original_postload",
                                      "build", "validate"])
            self.assertIs(instance.model._context_kv_proj, derived)
            report = json.loads(next(Path(directory).glob("*.json")).read_text())
            self.assertTrue(report["passed"])
            with self.assertRaisesRegex(RuntimeError, "reload forbidden"):
                instance.load_weights([])
            with self.assertRaisesRegex(RuntimeError, "repeated post-load"):
                instance.process_weights_after_loading()
            original_hook = FakeDraft.process_weights_after_loading
            integration.register_impl()
            self.assertIs(FakeDraft.process_weights_after_loading, original_hook)
            next(Path(directory).glob("*.json")).unlink()
            second = FakeDraft(vllm_config=config())
            with patch.object(fake_validation_module, "validate_projection",
                              side_effect=RuntimeError("synthetic gate failure")):
                with self.assertRaisesRegex(RuntimeError, "synthetic gate failure"):
                    second.process_weights_after_loading()
            self.assertIsNone(second.model._context_kv_proj)
            self.assertFalse(second._ripple_fp8_kv_installed)
            report = json.loads(next(Path(directory).glob("*.json")).read_text())
            self.assertFalse(report["passed"])

    def test_runtime_manifest(self):
        manifest = json.loads((ROOT / "runtime-manifest.json").read_text())
        for relative, info in manifest["runtime_files"].items():
            data = (ROOT / relative).read_bytes()
            self.assertEqual(len(data), info["size"])
            self.assertEqual(hashlib.sha256(data).hexdigest(), info["sha256"])

    def test_deployment_archive_bytes(self):
        manifest = json.loads((ROOT / "runtime-manifest.json").read_text())
        path = ROOT / "deployment.tar"
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
                         manifest["deployment_tar_sha256"])
        with tarfile.open(path) as archive:
            self.assertEqual(len(archive.getmembers()), len(manifest["runtime_files"]))
            for member in archive.getmembers():
                self.assertTrue(member.isfile())
                relative = member.name.removeprefix("draft-fp8-kv-v001/")
                expected = manifest["runtime_files"][relative]
                data = archive.extractfile(member).read()
                self.assertEqual(hashlib.sha256(data).hexdigest(), expected["sha256"])
                self.assertEqual(len(data), expected["size"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
