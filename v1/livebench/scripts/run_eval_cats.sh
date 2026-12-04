#!/usr/bin/env bash
# 按类别子集补跑（run_eval.sh 的定向版）：只跑指定类别，含答案 + 判分两阶段。
# 用法: bash scripts/run_eval_cats.sh <model> <max_tokens> <cat1> [cat2 ...]
# cat 形如 reasoning/zebra_puzzle（相对 data/live_bench_eval_subset）
set -u
MODEL="${1:?usage: run_eval_cats.sh <model> <max_tokens> <cat>...}"
MAXTOK="${2:?}"
shift 2
CATS=("$@")
[ "${#CATS[@]}" -gt 0 ] || { echo "no cats"; exit 1; }
cd "$(dirname "$0")/.."
source ../.venv/bin/activate 2>/dev/null || source .venv/bin/activate
export NO_PROXY="127.0.0.1,localhost" no_proxy="127.0.0.1,localhost"
RELEASE="2024-11-25"

for c in "${CATS[@]}"; do
  cat="live_bench_eval_subset/$c"
  echo "=== $(date '+%H:%M:%S') answer $cat ==="
  python -u gen_api_answer.py \
    --model "$MODEL" \
    --model-provider-override local \
    --api-base http://127.0.0.1:24080/v1 \
    --bench-name "$cat" \
    --question-source jsonl \
    --livebench-release-option "$RELEASE" \
    --max-tokens "$MAXTOK" \
    --parallel 4 \
    --resume --retry-failures 2>&1 | tail -3
  echo "=== $(date '+%H:%M:%S') judge $cat ==="
  python -u gen_ground_truth_judgment.py \
    --bench-name "$cat" \
    --question-source jsonl \
    --livebench-release-option "$RELEASE" \
    --model "$MODEL" 2>&1 | tail -2
done
echo "=== ALL DONE $(date '+%H:%M:%S') ==="
