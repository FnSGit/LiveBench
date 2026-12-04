#!/usr/bin/env bash
# LiveBench 子集逐模型评测脚本
# 用法: ./scripts/run_eval.sh <model_name> [max_tokens]
# 逐类别前台跑,每类完成后清除 $ERROR$ 空答案,支持 --resume 断点续跑
set -u
MODEL="${1:?usage: run_eval.sh <model> [max_tokens]}"
MAXTOK="${2:-4096}"
cd "$(dirname "$0")/.."
source ../.venv/bin/activate
export NO_PROXY="127.0.0.1,localhost" no_proxy="127.0.0.1,localhost"

# 2024-11-25: 保持 removal 过滤与 HF 公开题目一致(coding 等已在 2025-04-02 下架,需保留)
RELEASE="2024-11-25"

CATS=(
  live_bench_eval_subset/reasoning/spatial
  live_bench_eval_subset/reasoning/zebra_puzzle
  live_bench_eval_subset/math/olympiad
  live_bench_eval_subset/math/math_comp
  live_bench_eval_subset/data_analysis/tablejoin
  live_bench_eval_subset/data_analysis/tablereformat
  live_bench_eval_subset/language/typos
  live_bench_eval_subset/instruction_following/summarize
  live_bench_eval_subset/instruction_following/simplify
  live_bench_eval_subset/coding/LCB_generation
)

for cat in "${CATS[@]}"; do
  echo "=== $cat ==="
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
done

echo "=== judging ==="
for cat in "${CATS[@]}"; do
  python -u gen_ground_truth_judgment.py \
    --bench-name "$cat" \
    --question-source jsonl \
    --livebench-release-option "$RELEASE" \
    --model "$MODEL" 2>&1 | tail -2
done
echo "=== done: $MODEL ==="
