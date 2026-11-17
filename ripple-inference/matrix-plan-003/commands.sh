#!/usr/bin/env bash
# Prepared for primary-agent execution only. No server lifecycle/cache actions.
# Run one GPU stage at a time; establish and record cache state before each.
set -euo pipefail
ROOT=${ROOT:-/workspace/ripple-opt}
PLAN=${PLAN:-$ROOT/matrix-plan-003}
PREP=${PREP:-$ROOT/prepared/matrix-plan-003}
PYTHON=${PYTHON:-$ROOT/venvs/vllm-cu132-2deea9af9/bin/python}
TOKENIZER=${TOKENIZER:-/workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4}
ENGINE=${ENGINE:-vllm}
BASE_URL=${BASE_URL:-http://127.0.0.1:8000}
MODEL=${MODEL:-ripple}
STAGE=${1:?Supply prepare, a matrix stage, or an agentic stage}

common=(--engine "$ENGINE" --base-url "$BASE_URL" --model "$MODEL"
        --api-key-env VLLM_API_KEY --tokenizer "$TOKENIZER"
        --reasoning-tasks "$PLAN/reasoning-schedule-only.json"
        --reasoning-oracle "$ROOT/reasoning-cases-v2/oracle.py"
        --code-tasks "$ROOT/bench-expanded/tasks.json"
        --repeats 1 --window-tokens 512 --min-reasoning-tokens 1024
        --memory-limit-bytes 70000000000)

if [[ "$STAGE" == prepare ]]; then
    "$PYTHON" -B "$ROOT/speed-bench/run_speed.py" "${common[@]}" \
      --categories general --contexts short --concurrencies 1,2 --max-output-tokens 8192 \
      --max-cases 2 --prepare-only --output "$PREP/general"
    "$PYTHON" -B "$ROOT/speed-bench/run_speed.py" "${common[@]}" \
      --categories coding --contexts short --concurrencies 1,2 \
      --max-cases 2 --prepare-only --output "$PREP/coding"
    "$PYTHON" -B "$ROOT/speed-bench/run_speed.py" "${common[@]}" \
      --categories reasoning --contexts short --concurrencies 1,2 \
      --max-cases 2 --prepare-only --output "$PREP/reasoning-short"
    "$PYTHON" -B "$ROOT/speed-bench/run_speed.py" "${common[@]}" \
      --categories reasoning --contexts 32k,128k --concurrencies 2 \
      --max-cases 2 --prepare-only --output "$PREP/reasoning-long"
    "$PYTHON" -B "$PLAN/audit_prepared.py" --root "$ROOT" --tokenizer "$TOKENIZER" \
      --output "$PREP/prepared-audit.json" \
      "$PREP/general/prepared-cases.json" "$PREP/coding/prepared-cases.json" \
      "$PREP/reasoning-short/prepared-cases.json" "$PREP/reasoning-long/prepared-cases.json"
    exit 0
fi

: "${RUN_DIR:?Set the active immutable run directory, e.g. /workspace/ripple-opt/runs/candidate-ID}"
: "${CACHE_LABEL:?Set a truthful cache policy label after the primary agent establishes cache state}"
SERVER_INPUTS=${SERVER_INPUTS:-$RUN_DIR/inputs-manifest.json}

run_speed_stage() {
    local category=$1 context=$2 concurrency=$3 seconds=$4 prepared=$5
    "$PYTHON" -B "$ROOT/speed-bench/run_speed.py" "${common[@]}" \
      --prepared "$PREP/$prepared/prepared-cases.json" \
      --categories "$category" --contexts "$context" --concurrencies "$concurrency" \
      --max-cases 1 --timeout "$seconds" --cache-label "$CACHE_LABEL" \
      --server-manifest "$SERVER_INPUTS" --output "$RUN_DIR/matrix003-$STAGE"
}

run_agentic_stage() {
    local split=$1 concurrency=$2
    "$PYTHON" -B "$ROOT/bench-v3-r2/ripple_bench.py" bench \
      --engine "$ENGINE" --base-url "$BASE_URL" --model "$MODEL" \
      --api-key-env VLLM_API_KEY --tokenizer "$TOKENIZER" \
      --tasks-file "$PLAN/agentic-tasks-headroom.json" --split "$split" \
      --concurrency "$concurrency" --repeats 1 --max-turns 8 --max-tokens 8192 \
      --temperature 0 --timeout 600 --memory-limit-bytes 70000000000 \
      --label "matrix003-$STAGE-$CACHE_LABEL" --output "$RUN_DIR/matrix003-$STAGE"
}

case "$STAGE" in
  general-short-c1) run_speed_stage general short 1 600 general ;;
  coding-short-c1) run_speed_stage coding short 1 420 coding ;;
  general-short-c2) run_speed_stage general short 2 900 general ;;
  coding-short-c2) run_speed_stage coding short 2 600 coding ;;
  reasoning-short-c1) run_speed_stage reasoning short 1 420 reasoning-short ;;
  reasoning-short-c2) run_speed_stage reasoning short 2 600 reasoning-short ;;
  reasoning-32k-c2) run_speed_stage reasoning 32k 2 900 reasoning-long ;;
  reasoning-128k-c2) run_speed_stage reasoning 128k 2 1200 reasoning-long ;;
  agentic-tuning-c1) run_agentic_stage tuning 1 ;;
  agentic-heldout-c2) run_agentic_stage heldout 2 ;;
  *) printf 'Unknown stage: %s\n' "$STAGE" >&2; exit 2 ;;
esac
