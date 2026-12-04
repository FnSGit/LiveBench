"""从已下载的 LiveBench 题目中按 task 抽样生成评测子集。

产出: data/live_bench_eval_subset/<category>/<task>/question.jsonl
复现方式: 固定 SEED,按 question_id 排序后 stride 均匀采样。

只抽 removal_date 允许保留的题(release <= 2024-11-25 且未被官方下架),
与跑分时 --livebench-release-option 2024-11-25 的过滤逻辑对齐。
"""
import json
import os

SEED = 42
SRC = "data/live_bench"
DST = "data/live_bench_eval_subset"

# 与 gen_api_answer.py --livebench-release-option 对齐
RELEASE_OPTION = "2024-11-25"
RELEASE_SET = {"2024-06-24", "2024-07-26", "2024-08-31", "2024-11-25"}

# task -> 抽样题数(总量 110,预算硬顶 5M token,见 docs/plans/2026-09-29-livebench-local-eval-plan.md)
PLAN = {
    "math/olympiad": 10,
    "math/math_comp": 10,
    "coding/LCB_generation": 20,
    "reasoning/zebra_puzzle": 10,
    "reasoning/spatial": 10,
    "data_analysis/tablejoin": 10,
    "data_analysis/tablereformat": 10,
    "language/typos": 10,
    "instruction_following/summarize": 10,
    "instruction_following/simplify": 10,
}


def stride_sample(rows, n):
    rows = sorted(rows, key=lambda q: q["question_id"])
    if len(rows) <= n:
        return rows
    step = len(rows) / n
    return [rows[min(int(i * step), len(rows) - 1)] for i in range(n)]


def alive(q):
    """与 load_questions_jsonl 的 release/removal 过滤一致。"""
    if q.get("livebench_release_date") not in RELEASE_SET:
        return False
    rm = q.get("livebench_removal_date", "")
    return rm == "" or rm > RELEASE_OPTION


def main():
    total = 0
    for rel, n in PLAN.items():
        src_file = os.path.join(SRC, rel, "question.jsonl")
        rows = [json.loads(l) for l in open(src_file) if l.strip()]
        pool = [q for q in rows if alive(q)]
        sampled = stride_sample(pool, n)
        assert len(sampled) == n, f"{rel}: want {n}, got {len(sampled)} (pool={len(pool)})"
        # 稳定性校验:同 seed 重跑结果一致(排序已保证)
        dst_dir = os.path.join(DST, rel)
        os.makedirs(dst_dir, exist_ok=True)
        with open(os.path.join(dst_dir, "question.jsonl"), "w") as f:
            for q in sampled:
                f.write(json.dumps(q, ensure_ascii=False) + "\n")
        total += n
        print(f"{rel:<45}pool {len(pool):>3} -> {n}")
    print(f"TOTAL: {total}")


if __name__ == "__main__":
    main()
