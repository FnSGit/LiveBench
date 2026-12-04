#!/usr/bin/env bash
# 批量评测：逐个调用 run_eval.sh（含续跑 + 失败重试 + 判分）。
# 每项格式 model:max_tokens —— thinking 模型 32768，非 thinking 4096。
# 用法: bash scripts/run_all.sh ["model:budget" ...]
set -u
cd "$(dirname "$0")/.."

if [ "$#" -gt 0 ]; then
  ITEMS=("$@")
else
  ITEMS=(
    "GLM-5.3-Flash:32768"
    "step-3.7-flash:32768"
    "grok-4.6:32768"
    "gemini-3.8-flash:4096"
    "deepseek-v4.1-flash:32768"
    "step-5-preview:32768"
    "qwen3.8-max:32768"
    "qwen3.8-flash:32768"
    "sensenova-6.8-flash-lite:32768"
    "agnes-3.0-flash:4096"
    "MiniMax-M3:32768"
    "MiniMax-M3.1-Flash-Preview:65536"
    "mimo-v2.6-flash:65536"
  )
fi

for item in "${ITEMS[@]}"; do
  m="${item%%:*}"
  b="${item##*:}"
  echo "########## $(date '+%Y-%m-%d %H:%M:%S') START $m (max_tokens=$b) ##########"
  bash scripts/run_eval.sh "$m" "$b" 2>&1 | tee -a /tmp/lb-eval-live.log
  echo "########## $(date '+%Y-%m-%d %H:%M:%S') DONE $m ##########"
done
echo "########## ALL DONE $(date '+%Y-%m-%d %H:%M:%S') ##########"
