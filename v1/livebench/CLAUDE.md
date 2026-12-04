# livebench 包根 — 核心编排层

> 导航: [根 CLAUDE.md](../CLAUDE.md) › **livebench** › [model](model/CLAUDE.md) / [process_results](process_results/CLAUDE.md) / [code_runner](code_runner/CLAUDE.md) / [lcb_runner](lcb_runner/CLAUDE.md) / [if_runner](if_runner/CLAUDE.md) / [agentic_code_runner](agentic_code_runner/CLAUDE.md) / [data](data/CLAUDE.md) / [scripts](scripts/CLAUDE.md)

> 最后更新: 2026-09-30

## 职责

评测全流程的编排入口与公共设施:全局常量、题目/答案/判分结果的加载与过滤、推理脚本、判分脚本、结果展示。

## 入口脚本

| 脚本 | 作用 | 关键点 |
|---|---|---|
| `run_livebench.py` | 一站式编排(推理+判分+展示) | 用 `libtmux` 起 tmux 会话;`LiveBenchParams` 承载全部参数;`DEFAULT_BENCHMARKS` = 6 类;支持 `--resume` / `--retry-failures` / `--skip-inference` / `--skip-grading` / `--mode single\|parallel` |
| `gen_api_answer.py` | 推理生成模型答案 | `get_answer()`(单题推理,线程池并发)、`setup_model()`(解析 model_config + provider override)、`run_questions()`;agentic 类别路由到 `agentic_code_runner/minisweagent/run_inference.py`;支持 `--parallel-requests` 动态缩容(#555 修复) |
| `gen_ground_truth_judgment.py` | 逐题判分 | 文件头**显式 import** 各任务 `*_process_results`;`play_a_match_gt()`(单题判分)、`gen_judgments()`(批量);`--mode single\|pairwise-baseline\|pairwise-all` |
| `show_livebench_result.py` | 汇总展示分数 | — |
| `download_questions.py` | HF 数据集下载到本地 | — |
| `download_leaderboard.py` | 拉取官方榜单 | — |
| `question_weights.py` | 题目权重 | `regular_task_weight` |
| `incremental_judge.py` | 增量判分基础设施 | `GradingPool`(判分线程池)、`resolve_grading_workers()`(并发数解析) |

## common.py — 公共设施(被所有层依赖)

**常量**:
- `LIVE_BENCH_CATEGORIES`:6 类(coding / data_analysis / instruction_following / math / reasoning / language)
- `AGENTIC_CODING_CATEGORIES = {"agentic_coding", "agentic_coding_v2"}` — gen_api_answer / gen_ground_truth_judgment 以此路由到 agentic 管线
- `LIVE_BENCH_RELEASES`:合法发布日期集合(load_questions 按此过滤)
- `LIVE_BENCH_ROOT_PATH`:`Path(__file__).parent`,各类运行时产物路径的锚点

**加载器**:
- `get_categories_tasks(bench_name)` — `live_bench` / `live_bench/<category>` / `live_bench/<category>/<task>` 三级寻址,返回 {category: HF dataset} + {category: [tasks]}
- `load_questions`(HF)/ `load_questions_jsonl`(本地文件)— 按 release / task / question_ids 过滤,断言 question_id 无重复
- `load_test_cases_jsonl` — 加载题目同目录的 `test_cases_*.jsonl` 并 merge 进 question dict
- `load_model_answers(answer_dir)` — `*.jsonl` → `{model_name: {question_id: answer}}`;model_name 经 `get_model_config().display_name` 归一化小写
- `load_answers_judgments()` — HF leaderboard split

**核心工具**:
- `MatchSingle` dataclass + `make_match_single()` — (question × model × answer) 组对;**用 `_answer_key` 命名空间解决跨 task question_id 撞车**
- `filter_questions(questions, answer_file, resume, retry_failures)` — 断点续跑 / 重跑 `$ERROR$` 失败题
- `reorg_answer_file` — 按 question_id 排序去重重写;**容忍 torn line**(被 kill 的半截 JSON 行直接丢弃,resume 自动重跑)
- `check_agentic_coding_requirements()` — 检查 litellm + docker 可用
- `check_data` / `get_model_list` — 一致性断言

## 数据流契约

- 题目 JSONL 字段:`question_id`、`category`、`task`、`turns`(消息列表)、`livebench_release_date`、`livebench_removal_date`、各任务自有 ground truth 字段
- 答案 JSONL:每行 `{question_id, choices: [{turns: [text]}], ...}`;推理失败时 turns 填 `$ERROR$`
- 判分 JSONL:`{question_id, model, judge, score, judgment}`

## 依赖关系

- 上游依赖:`livebench.model`(模型配置/API)、`livebench.process_results`(判分器)、`livebench.incremental_judge`
- 被 `scripts/` 与三个 runner 依赖的方向是单向的:core → runner → process_results,禁止反向 import core 入口脚本
