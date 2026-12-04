# data — 题目数据与评测子集

> 导航: [根 CLAUDE.md](../../CLAUDE.md) › [livebench](../CLAUDE.md) › **data** · 相关: [scripts](../scripts/CLAUDE.md)(import_to_db 消费运行结果)

> 最后更新: 2026-09-30

## 目录结构

```
data/
├── live_bench/                  # 官方全量题目(HF livebench/* 的本地镜像)
│   ├── coding/{LCB_generation, coding_completion}
│   ├── data_analysis/{cta, tablejoin, tablereformat}
│   ├── instruction_following/{paraphrase, simplify, story_generation, summarize}
│   ├── language/{connections, plot_unscrambling, typos}
│   ├── math/{AMPS_Hard, math_comp, olympiad}
│   └── reasoning/{spatial, web_of_lies_v2, zebra_puzzle}
└── live_bench_eval_subset/      # 本地抽样子集(本 fork 评测用)
    └── <category>/<task>/
        ├── question.jsonl 等    # 抽样后的题目
        ├── model_answer/        # 运行时:模型答案 JSONL
        └── model_judgment/      # 运行时:判分结果 JSONL
```

## 文件契约

每个任务目录典型包含:
- `question.jsonl` — 题目主文件(字段:`question_id`、`task`、`turns`、`livebench_release_date`、ground truth 字段;由 `common.load_questions_jsonl` 加载)
- `test_cases_*.jsonl` — 可选,补充测试用例(`common.load_test_cases_jsonl` 按 index 顺序加载 merge 进题目)
- ground truth 附件(CSV/JSON/图片等,按任务而异)

答案与判分运行时产物按 `<task>/model_answer/<model>.jsonl`、`<task>/model_judgment/<judge>_<model>.jsonl` 组织。

## 数据来源与口径

- 全量题目:`livebench/download_questions.py` 从 HF `livebench/<category>` 下载
- 本地子集:`scripts/sample_subset.py` 产出;`scripts/run_eval.sh` 固定用 **`RELEASE=2024-11-25`** 过滤——2025-04-02 已下架的 coding 题仍需保留评测
- 判分结果入库 → `results/livebench.db`(事实源),见 `scripts/import_to_db.py`
