# scripts — 运维脚本 + 本地评测流水线

> 导航: [根 CLAUDE.md](../../CLAUDE.md) › [livebench](../CLAUDE.md) › **scripts** · 产出物: [`results/`](../data/CLAUDE.md)

> 最后更新: 2026-09-30

## 职责

两类:① 上游自带的题目质检/权重/运维工具(~30 个);② **本 fork 的本地评测流水线**(commit `2475a64`)。

## 本地评测流水线(惯用闭环)

```bash
cd livebench
./scripts/run_eval.sh <model> [max_tokens]   # ① 逐类别推理
python scripts/import_to_db.py               # ② 入库
python scripts/summarize.py                  # ③ 出报表
```

| 脚本 | 作用 | 关键点 |
|---|---|---|
| `run_eval.sh` | 单模型逐类别评测 | 用 `live_bench_eval_subset` 子集;`RELEASE=2024-11-25`(保留下架的 coding 题);每类跑完**清除 `$ERROR$` 空答案**;支持 resume;内置 `NO_PROXY=127.0.0.1,localhost` |
| `run_all.sh` | 全模型批量跑 | 循环调 run_eval.sh |
| `run_eval_free.sh` | 限流模型评测(免费池/429) | `run_eval.sh` 的低并发版:parallel 默认 2、`--retry-failures` 补跑 `ROUNDS` 轮、自动建 IF 判分目录、逐类判分;用法 `<model> [max_tokens] [parallel] [api_base]` |
| `throttle_proxy.py` | 客户端限速直连上游 | 串行化 + 最小间隔 + 429 退避,绕开 sextant 熔断;`THROTTLE_PORT/INTERVAL/CONCURRENCY` 可调,给 `run_eval_free.sh` 当 `api_base` 用 |
| `sample_subset.py` | 构建评测子集 | 产出 `data/live_bench_eval_subset/` |
| `import_to_db.py` | 结果入库 | → `results/livebench.db`;表:`questions`(自包含题目快照)/ `runs` / `judgments`(逐题判分,主键去重+valid 标记)/ `answer_costs`(逐题 token/耗时+答案原文);视图:`v_task_scores`、`v_total_scores`(失败计 0,与帕累托灌库口径一致);**幂等 upsert** |
| `summarize.py` | 汇总报表 | 终端分数矩阵 + `results/livebench_scores.csv`(长表)+ `results/livebench_summary.md` |
| `progress.py` | 运行进度查看 | — |

结果文件:
- `results/livebench.db` — **本地评分事实源**(SQLite,随仓库管理)
- `results/archive/openrouter_benchmark_20260930.json` — llm-proxy 旧能力分存档
- `results/livebench_summary.md` — 报告用摘要

## 上游运维/质检脚本(精选)

| 脚本 | 作用 |
|---|---|
| `build_question_weights.py` | 构建题目权重(配 `question_weights.py`) |
| `check_grading_flakiness.py` / `check_question_variance.py` / `check_question_difficulties.py` | 判分稳定性/题目难度质检 |
| `validate_eval.py` / `error_check.py` | 评测产物校验 |
| `smoke_test.py` | 管线冒烟 |
| `rerun_failed_questions.py` / `rerun_many.py` / `fail_missing_questions.py` | 失败重跑 |
| `edit_questions.py` / `apply_edits_to_code_completion.py` / `question_to_csv.py` / `answer_csv_to_jsonl.py` | 题目编辑与格式转换 |
| `rename_model.py` / `compare_score_tables.py` | 模型改名 / 分数表对比 |
| `inspect_agentic_traj.py` / `replay_agent_trajectory.py` / `rescue_agentic_submission.py` | agentic 轨迹排查与救援 |
| `import_to_db.py` 之外的统计:`calc_attribute_stats.py` / `calc_token_offset.py` / `spend_report.py` / `find_hardest_question.py` / `find_differential_question.py` | 各类统计 |
| `test_prompts.py` / `syntax_error_finder.py` | prompt 测试 / 语法错误定位 |

## 约定

- 脚本从 `livebench/` 目录运行(相对路径锚定);run_eval.sh 自带 venv 激活(`../.venv`)
- 数据流:题目(subset) → `gen_api_answer` / `gen_ground_truth_judgment`(core 入口) → `import_to_db.py` → livebench.db → `summarize.py`
