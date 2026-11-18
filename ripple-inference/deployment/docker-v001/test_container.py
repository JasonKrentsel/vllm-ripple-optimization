"""CPU checks for the model bootstrap and the exact vLLM argument handoff."""

import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import entrypoint


class DirectEntrypointTests(unittest.TestCase):
    def setUp(self):
        self.repo = "redhat/target"
        self.draft = "ricursive/draft"
        self.models_detail = [
            {"repo": repo, "files": [{"path": "model.safetensors", "size": 3}]}
            for repo in (self.repo, self.draft)
        ]
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.models = Path(self.temp.name) / "models"
        self.manifest = self.models.with_name("lock.json")
        self.manifest.write_text(json.dumps(self.models_detail), encoding="utf-8")
        self.argv = [
            "serve",
            str(self.models / self.repo),
            "--speculative-config",
            json.dumps({"model": str(self.models / self.draft)}),
        ]
        lock = SimpleNamespace(LOCK_EX=1, flock=lambda _file, _mode: None)
        self.enterContext(patch.dict(sys.modules, {"fcntl": lock}))
        self.enterContext(patch.multiple(entrypoint, MODELS=self.models, MANIFEST=self.manifest))

    def cache_model(self, repo):
        path = self.models / repo / "model.safetensors"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"!!!")

    def test_cached_files_do_not_invoke_downloader(self):
        self.cache_model(self.repo)
        self.cache_model(self.draft)
        with patch.object(entrypoint.subprocess, "run") as download:
            entrypoint.restore_missing_models(self.argv)
        download.assert_not_called()

    def test_partial_cache_downloads_only_missing_selected_checkpoint(self):
        self.cache_model(self.repo)

        def check_manifest(argv, *, check):
            path = Path(argv[argv.index("--manifest") + 1])
            self.assertTrue(check)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), self.models_detail[1:])

        with patch.object(entrypoint.subprocess, "run", side_effect=check_manifest) as download:
            entrypoint.restore_missing_models(self.argv)
        download.assert_called_once()

    def test_custom_vllm_args_are_forwarded_without_rewriting(self):
        script = str(Path(entrypoint.__file__))
        argv = ["serve", "another/model", "--max-model-len=2304", "--api-key=custom"]
        with patch.object(sys, "argv", [script, *argv]), patch.object(entrypoint.os, "execv") as execv, \
                patch.object(Path, "read_text", return_value=json.dumps(self.models_detail)), \
                patch.object(entrypoint.subprocess, "run") as download:
            runpy.run_path(script, run_name="__main__")
        execv.assert_called_once_with(entrypoint.VLLM, [entrypoint.VLLM, *argv])
        download.assert_not_called()
