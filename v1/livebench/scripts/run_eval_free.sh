#!/usr/bin/env bash
# 限流模型的 LiveBench 全量评测：低并发 + 失败补跑 + 逐类判分。
# 适用：免费池 / 免费额度模型（429、熔断高发）。普通模型用 run_eval.sh（parallel 4）。
# 用法: ./scripts/run_eval_free.sh <model> [max_tokens] [parallel] [api_base]
# 口径与 run_eval.sh 一致：110 题子集 + release 2024-11-25 + 逐模型点名。
set -u
MODEL="${1:?usage: run_eval_free.sh <model> [max_tokens] [parallel] [api_base]}"
MAXTOK="${2:-8192}"
PAR="${3:-2}"
BASE="${4:-http://127.0.0.1:24080/v1}"
ROUNDS="${ROUNDS:-3}"

cd "$(dirname "$0")/.."
source ../.venv/bin/activate
export NO_PROXY="127.0.0.1,localhost" no_proxy="127.0.0.1,localhost"

# 2024-11-25: 与 sample_subset.py / HF 公开题口径一致（coding 等已在 2025-04-02 下架，需保留）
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

# 配额不够跑完一天时按类别拆天：ONLY="reasoning math" ./scripts/run_eval_free.sh ...
# 值为类别前缀（reasoning/math/data_analysis/language/instruction_following/coding），空格分隔
if [ -n "${ONLY:-}" ]; then
  filtered=()
  for cat in "${CATS[@]}"; do
    for want in $ONLY; do
      case "$cat" in "live_bench_eval_subset/$want/"*) filtered+=("$cat"); break ;; esac
    done
  done
  CATS=("${filtered[@]}")
  echo "ONLY=$ONLY -> ${#CATS[@]} categories: ${CATS[*]}"
fi

# IF 判分器把日志目录硬编码成 data/live_bench/...（不是 subset），缺目录会 FileNotFoundError
mkdir -p data/live_bench/instruction_following/{summarize,simplify}/model_judgment

for cat in "${CATS[@]}"; do
  for round in $(seq 1 "$ROUNDS"); do
    echo "=== $cat round $round ($MODEL, parallel=$PAR)"
    python -u gen_api_answer.py \
      --model "$MODEL" \
      --model-provider-override local \
      --api-base "$BASE" \
      --bench-name "$cat" \
      --question-source jsonl \
      --livebench-release-option "$RELEASE" \
      --max-tokens "$MAXTOK" \
      --parallel "$PAR" \
      --resume --retry-failures 2>&1 | grep -E "RateLimitError|circuit-open|incremental judge: done|Wall time" | tail -4
    n_err=$(grep -c '\$ERROR\$' "data/$cat/model_answer/$MODEL.jsonl" 2>/dev/null || true)
    echo "remaining errors in $cat: ${n_err:-0}"
    [ "${n_err:-0}" -eq 0 ] && break
    echo "backoff 20s (429 / circuit-open 时人工确认后再续跑)"
    sleep 20
  done
done

for cat in "${CATS[@]}"; do
  echo "=== judging $cat"
  python -u gen_ground_truth_judgment.py \
    --bench-name "$cat" \
    --question-source jsonl \
    --livebench-release-option "$RELEASE" \
    --model "$MODEL" 2>&1 | grep -E "score|Wall time" | tail -2
done

echo "=== done: $MODEL（下一步: python scripts/import_to_db.py && python scripts/summarize.py）"
