#!/usr/bin/env python3
"""一次print出评测进度总览（供轮询用，输出精简）。

用法: python scripts/progress.py
"""
import glob
import json
import os
import subprocess
from collections import defaultdict

BASE = "data/live_bench_eval_subset"
MODELS = [
    "glm-5.3", "glm-5.3-flash", "step-3.7-flash", "grok-4.6", "gemini-3.8-flash",
    "deepseek-v4.1-flash", "step-5-preview", "qwen3.8-max", "qwen3.8-flash",
    "sensenova-6.8-flash-lite", "agnes-3.0-flash", "minimax-m3",
    "minimax-m3.1-flash-preview", "mimo-v2.6-flash",
]


def main():
    # 批量阶段
    try:
        stage = subprocess.run(
            ["bash", "-c", "grep -E 'START|=== |DONE' /tmp/lb-batch.log | tail -2"],
            capture_output=True, text=True, timeout=20).stdout.strip().replace("\n", " | ")
    except Exception:
        stage = "?"
    running = subprocess.run(["bash", "-c", "pgrep -c -f gen_api_answer || echo 0"],
                             capture_output=True, text=True, timeout=20).stdout.strip()
    print(f"[批量] 运行中={running} | {stage[:120]}")

    # 答案有效性
    valid = defaultdict(dict)
    for f in glob.glob(f"{BASE}/*/*/model_answer/*.jsonl"):
        m = os.path.basename(f)[:-6]
        for l in open(f):
            d = json.loads(l)
            valid[m][d["question_id"]] = d["choices"][0]["turns"][0] not in ("$ERROR$", "")
    # 判分（(model,qid) 去重，取最后）
    jud = {}
    for f in glob.glob(f"{BASE}/*/*/model_judgment/ground_truth_judgment.jsonl"):
        for l in open(f):
            if l.strip():
                d = json.loads(l)
                jud[(d.get("model"), d["question_id"])] = d["score"]

    print(f"{'model':<28}{'有效/总':>9}{'坏':>5}{'有效均分':>10}{'全含0':>9}")
    rows = []
    for m in MODELS:
        qs = valid.get(m)
        if not qs:
            print(f"{m:<28}{'-':>9}")
            continue
        nv, nt = sum(qs.values()), len(qs)
        sv = [jud[(m, q)] for q, v in qs.items() if v and (m, q) in jud]
        sa = [jud[(m, q)] for q in qs if (m, q) in jud]
        av = sum(sv) / len(sv) if sv else 0
        aa = sum(sa) / len(sa) if sa else 0
        rows.append((av, m, nv, nt, aa))
        print(f"{m:<28}{nv:>5}/{nt:<3}{nt-nv:>5}{av:>10.3f}{aa:>9.3f}")
    if rows:
        print("--- 按有效均分排名 ---")
        for av, m, nv, nt, aa in sorted(rows, reverse=True):
            print(f"  {m:<28}{av:.3f}  (有效 {nv}/{nt}, 全含0 {aa:.3f})")


if __name__ == "__main__":
    main()
