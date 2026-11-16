"""Run a local test command with the private serving key in its environment."""
import os
from pathlib import Path
import subprocess
import sys

env={**os.environ,'VLLM_API_KEY':Path('/workspace/ripple-opt/secrets/api.key').read_text().strip(),
     'HF_HUB_OFFLINE':'1','TOKENIZERS_PARALLELISM':'false'}
raise SystemExit(subprocess.call(sys.argv[1:],env=env))
