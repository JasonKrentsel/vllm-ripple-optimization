"""Primary-agent-only profile control. Run after observing the first reasoning delta.

No generation requests, process lifecycle, or GPU calls occur in this client.
The contacted local SGLang server performs the profiling.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["start", "stop"])
    p.add_argument("--base-url", default="http://127.0.0.1:31000")
    p.add_argument("--request-json", type=Path, default=Path(__file__).with_name("profile-request.json"))
    p.add_argument("--output-dir", help="Existing primary-owned run directory plus /profile")
    args = p.parse_args()
    url = urlsplit(args.base_url)
    if url.scheme != "http" or url.hostname not in {"127.0.0.1", "localhost", "::1"} or url.username or url.password or url.query or url.fragment:
        raise ValueError("Only an unauthenticated loopback URL is accepted; provide the key through the environment")
    key = os.environ.get("SGLANG_API_KEY") or os.environ.get("VLLM_API_KEY")
    if not key or not key.isascii() or "\r" in key or "\n" in key:
        raise ValueError("A private ASCII API key is required in SGLANG_API_KEY or VLLM_API_KEY")
    payload = None
    if args.action == "start":
        if not args.output_dir or not args.output_dir.startswith("/workspace/ripple-opt/results/") or ".." in Path(args.output_dir).parts:
            raise ValueError("Set --output-dir to a primary-owned /workspace/ripple-opt/results/<run>/profile path")
        payload = json.loads(args.request_json.read_text(encoding="utf-8"))
        payload["output_dir"] = args.output_dir
    req = Request(
        args.base_url.rstrip("/") + "/" + args.action + "_profile",
        data=json.dumps(payload).encode() if payload is not None else b"",
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(req, timeout=120) as response:
        # Do not print response bodies, headers, or secrets. A200 is not proof of a valid trace.
        response.read()
        print(json.dumps({"action": args.action, "http_status": response.status,
                          "trace_exists_and_has_gpu_kernels": "must verify separately",
                          "profiled_tps_suitable_for_ranking": False}))


if __name__ == "__main__":
    main()
