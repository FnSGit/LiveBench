#!/usr/bin/env python3
"""汇总 LiveBench 子集评测结果。

产出:
  - 终端:per-model × per-task 分数矩阵 + 总分排名
  - results/livebench_scores.csv : 长表(model,task,n,avg)
  - results/livebench_summary.md : 报告用 markdown

用法: python scripts/summarize.py [--outdir results]
"""
import argparse
import csv
import glob
import json
import os
from collections import defaultdict

SUB = "data/live_bench_eval_subset"

# task 全名 → 短名
TASK_ORDER = [
    "reasoning/spatial", "reasoning/zebra_puzzle",
    "math/olympiad", "math/math_comp",
    "coding/LCB_generation",
    "data_analysis/tablejoin", "data_analysis/tablereformat",
    "language/typos",
    "instruction_following/summarize", "instruction_following/simplify",
]


def collect():
    """返回 {model: {task: [scores]}}

    判分文件可能同时含增量判分与批量判分的行（reorg 去重在判分结束时才跑），
    此处按 (model, question_id) 去重（保留最后一条，与官方 reorg_output_file 口径一致）。
    """
    seen = {}
    for f in glob.glob(f"{SUB}/*/*/model_judgment/ground_truth_judgment.jsonl"):
        task = f[len(SUB) + 1:].split("/model_judgment")[0]
        for line in open(f):
            if not line.strip():
                continue
            d = json.loads(line)
            model = d.get("model")
            if model is None:
                continue
            seen[(task, model, d["question_id"])] = d["score"]
    data = defaultdict(lambda: defaultdict(list))
    for (task, model, _qid), score in seen.items():
        data[model][task].append(score)
    return data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", default="results")
    args = ap.parse_args()
    os.makedirs(args.outdir, exist_ok=True)

    data = collect()
    if not data:
        print("无判分数据")
        return

    tasks = [t for t in TASK_ORDER if any(t in v for v in data.values())]
    # 按总分排名
    ranking = sorted(
        ((m, sum(sum(v.values(), [])), sum(len(x) for x in v.values())) for m, v in data.items()),
        key=lambda kv: -(kv[1] / kv[2] if kv[2] else 0),
    )

    # CSV 长表
    csv_path = os.path.join(args.outdir, "livebench_scores.csv")
    with open(csv_path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["model", "task", "n", "avg_score"])
        for m, _, _ in ranking:
            for t in tasks:
                ss = data[m].get(t, [])
                if ss:
                    w.writerow([m, t, len(ss), round(sum(ss) / len(ss), 4)])

    # 终端矩阵
    short = {t: t.split("/")[-1] for t in tasks}
    hdr = f"{'model':<34}" + "".join(f"{short[t][:11]:>12}" for t in tasks) + f"{'TOTAL':>9}"
    lines = [hdr, "-" * len(hdr)]
    for m, tot, cnt in ranking:
        row = f"{m:<34}"
        for t in tasks:
            ss = data[m].get(t, [])
            row += f"{(sum(ss)/len(ss)):>12.3f}" if ss else f"{'-':>12}"
        row += f"{tot/cnt:>9.3f}"
        lines.append(row)
    report = "\n".join(lines)
    print(report)

    # markdown
    md_path = os.path.join(args.outdir, "livebench_summary.md")
    with open(md_path, "w") as fh:
        fh.write("# LiveBench 本地子集评测结果\n\n")
        fh.write(f"题量: {sum(len(x) for v in data.values() for x in v.values())} 判分条目"
                 f"(每模型约 {max(sum(len(x) for x in v.values()) for v in data.values())} 题)\n\n")
        fh.write("| 模型 | " + " | ".join(short[t] for t in tasks) + " | 总分 |\n")
        fh.write("|" + "---|" * (len(tasks) + 2) + "\n")
        for m, tot, cnt in ranking:
            cells = []
            for t in tasks:
                ss = data[m].get(t, [])
                cells.append(f"{sum(ss)/len(ss):.3f}" if ss else "-")
            fh.write(f"| {m} | " + " | ".join(cells) + f" | **{tot/cnt:.3f}** |\n")
    print(f"\n写入: {csv_path}\n      {md_path}")


if __name__ == "__main__":
    main()
