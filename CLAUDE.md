# LiveBench — 项目 AI 上下文

> 最后更新: 2026-12-04 · 生成方式: `/init-project` 全仓扫描
>
> [项目根目录] › livebench 包 › [model](v1/livebench/model/CLAUDE.md) / [process_results](v1/livebench/process_results/CLAUDE.md) / [code_runner](v1/livebench/code_runner/CLAUDE.md) / [lcb_runner](v1/livebench/lcb_runner/CLAUDE.md) / [if_runner](v1/livebench/if_runner/CLAUDE.md) / [agentic_code_runner](v1/livebench/agentic_code_runner/CLAUDE.md) / [data](v1/livebench/data/CLAUDE.md) / [scripts](v1/livebench/scripts/CLAUDE.md)

## 项目愿景

LiveBench 是"活"的大语言模型基准测试(ICLR 2025 Spotlight):**每月更新题目防污染、每题有客观可验证的 ground truth(自动判分,不依赖 LLM judge)**,覆盖 6 大类、18+ 任务。上游为 [LiveBench/LiveBench](https://github.com/LiveBench/LiveBench)。

**本仓库是 `livebench/LiveBench` 的真 fork**（GitHub fork 关系已建立）。上游把旧 harness 冻结在
`v1/`（当前 `livebench/` 为 v2 重写版）；本地评测流水线与补丁都在 `v1/livebench/`。

分支模型（**不要在 main 上提交**）：
- `main` 与上游 `upstream/main` 逐提交一致：`git fetch upstream && git switch main && git merge --ff-only upstream/main && git push origin main`
- 本地改动全在 `dev`，推 `origin dev`；合并上游用 `git switch dev && git merge main`

本地叠加内容：
- `v1/livebench/results/livebench.db`（SQLite 评分事实源，不入 git）+ `v1/livebench/scripts/import_to_db.py`
- `v1/livebench/scripts/run_eval.sh` / `run_all.sh` / `summarize.py` / `progress.py` / `sample_subset.py` 本地评测闭环
- `v1/livebench/results/archive/openrouter_benchmark_20260930.json` — 旧能力分存档
- 模型能力评测 SOP 只在 sextant 侧：`~/projects/ai-agent/sextant/.agents/skills/sextant-livebench-eval/SKILL.md`（110 题口径、低并发/熔断处置、IF 判分前置、归因核验、结果存档）；本仓库只保留 harness、题目数据与跑分原始产物


## 架构总览

```mermaid
flowchart TB
    subgraph Data["① 题目数据"]
        HF[("HuggingFace<br/>v1/livebench/*")]
        LOCAL["v1/livebench/data/<br/>题目 JSONL + test_cases"]
    end
    subgraph Inference["② 推理 gen_api_answer.py"]
        CFG["model/model_configs/*.yml<br/>(23 个厂商配置)"]
        API["model/completions.py<br/>chat_completion_* 按厂商路由"]
    end
    subgraph Scoring["③ 判分 gen_ground_truth_judgment.py"]
        PR["process_results/&lt;category&gt;/&lt;task&gt;/utils.py<br/>(每任务一个 *_process_results)"]
        LC["code_runner + lcb_runner<br/>(coding 代码执行沙箱)"]
        IFR["if_runner<br/>(IFBench / IFEval)"]
        AG["agentic_code_runner<br/>(Docker + minisweagent)"]
    end
    subgraph Reporting["④ 结果汇总"]
        SHOW["show_livebench_result.py"]
        DB[("results/livebench.db<br/>scripts/import_to_db.py 入库")]
        SUM["scripts/summarize.py<br/>分数矩阵 / CSV / summary.md"]
    end
    ORCH["run_livebench.py<br/>一站式编排 (libtmux)"]

    Data --> Inference --> Scoring --> Reporting
    ORCH -.串联 ②③④.-> Inference
```

模块结构:

```mermaid
flowchart LR
    root["v1/livebench/"] --> core["核心编排<br/>common.py · gen_*.py"]
    root --> model["model/ API 调用层"]
    root --> pr["process_results/ 判分器"]
    root --> cr["code_runner/ 代码执行沙箱"]
    root --> lcb["lcb_runner/ LiveCodeBench 判题"]
    root --> ifr["if_runner/ 指令遵循"]
    root --> ag["agentic_code_runner/ Agentic 评测"]
    root --> data["data/ 题目 + 评测子集"]
    root --> scripts["scripts/ 运维脚本"]
    root --> res["results/ livebench.db"]
```

## 评测流水线(数据流)

1. **下载题目** `download_questions.py` — HF `v1/livebench/<category>` → 本地 `data/live_bench/`;或直接用本地子集 `data/live_bench_eval_subset/`
2. **推理** `gen_api_answer.py` — 逐题调 `model/completions.py` 对应厂商 API,答案按 `<answer_dir>/<category>/<task>/<model>.jsonl` 追加;`AGENTIC_CODING_CATEGORIES` 的题目改走 `agentic_code_runner/minisweagent/run_inference.py`
3. **判分** `gen_ground_truth_judgment.py` — 从文件头显式 import 各任务的 `*_process_results(question, llm_answer) -> score`,逐题判分写入 `model_judgment/`
4. **汇总** `show_livebench_result.py` 展示;本地流水线用 `scripts/import_to_db.py` + `summarize.py` 入库出报表
5. **一站式** `run_livebench.py` 用 libtmux 把 ②③④ 串起来(支持 resume / retry_failures / skip_inference / skip_grading)

6 大类别(`common.LIVE_BENCH_CATEGORIES`):`coding` `data_analysis` `instruction_following` `math` `reasoning` `language`;任务到判分器的映射见 [process_results/CLAUDE.md](v1/livebench/process_results/CLAUDE.md)。

## 模块索引

| 模块 | 职责 | 文档 |
|---|---|---|
| `v1/livebench/`(包根) | 编排入口、数据加载、全局常量、增量判分池 | [CLAUDE.md](v1/livebench/CLAUDE.md) |
| `v1/livebench/model/` | 模型 API 调用层 + 厂商配置 YAML | [CLAUDE.md](v1/livebench/model/CLAUDE.md) |
| `v1/livebench/process_results/` | 各类别/任务判分器(核心业务逻辑) | [CLAUDE.md](v1/livebench/process_results/CLAUDE.md) |
| `v1/livebench/code_runner/` | coding 隔离执行沙箱(OpenAI reliability_guard) | [CLAUDE.md](v1/livebench/code_runner/CLAUDE.md) |
| `v1/livebench/lcb_runner/` | LiveCodeBench 判题库(vendored) | [CLAUDE.md](v1/livebench/lcb_runner/CLAUDE.md) |
| `v1/livebench/if_runner/` | 指令遵循评测(IFBench + IFEval,vendored) | [CLAUDE.md](v1/livebench/if_runner/CLAUDE.md) |
| `v1/livebench/agentic_code_runner/` | Agentic coding 评测(minisweagent + SWE-bench 式 harness) | [CLAUDE.md](v1/livebench/agentic_code_runner/CLAUDE.md) |
| `v1/livebench/data/` | 题目数据集 + 本地评测子集 | [CLAUDE.md](v1/livebench/data/CLAUDE.md) |
| `v1/livebench/scripts/` | 运维/质检脚本 + 本地评测流水线 | [CLAUDE.md](v1/livebench/scripts/CLAUDE.md) |
| `docs/` | 上游治理文档(CONTRIBUTING / DATASHEET / MAINTENANCE_PLAN 等) | — |

## 快速开始

```bash
# venv 安装(Python ≥3.10)
source .venv/bin/activate && pip install -e .
# coding 判分额外依赖
pip install -r v1/livebench/code_runner/requirements_eval.txt

# 单模型全流程(推理+判分+展示)
python v1/livebench/run_livebench.py --model <model> --mode single

# 本地子集评测闭环(本 fork 惯用)
cd livebench
./scripts/run_eval.sh <model> [max_tokens]   # 逐类别推理
python scripts/import_to_db.py              # 入库 livebench.db
python scripts/summarize.py                 # 出分数矩阵
```

API key 走 `.env`(dotenv 自动加载,`override=True`);env 变量名在 `model/model_configs/*.yml` 的 `api_keys` 段映射(如 `ZAI_API_KEY`)。

## 全局规范与已知坑

1. **判分沙箱依赖完整性(最重要)**:coding 判分在**当前解释器**内执行模型代码(reliability_guard 预 import matplotlib,模型答案常 import scipy/sortedcontainers)。venv 缺这些包会"假零分"——实测 minimal venv 下 coding 39.6 分,真值 68.2(见 pyproject.toml 注释)。
2. **question_id 仅在 task 内唯一**:如 `data_analysis/consecutive_events` 与 `math/integrals_with_game` 共用 id 1..47。跨 task 池化运行时靠 `_answer_key` 命名空间区分(`common.make_match_single`)。
3. **答案文件 torn-line 容错**:`reorg_answer_file` 会丢弃不可解码的残行(被 kill 的写入),resume 时对应题目自动重跑,不会崩。
4. **release 口径**:本地子集评测固定 `RELEASE=2024-11-25`——2025-04-02 已下架的 coding 题需保留(见 `scripts/run_eval.sh`)。
5. **agentic 类别前置条件**:需要 Docker 可用 + litellm 已安装,入口统一检查 `common.check_agentic_coding_requirements()`。
6. **本地代理环境**:访问本机服务(如本地 LLM 网关)务必设 `NO_PROXY=127.0.0.1,localhost`(run_eval.sh 已内置)。
7. **Levenshtein 兼容**:新版 `Levenshtein`(rapidfuzz 系)不再接受 list 输入,判分器一律用 `process_results/util.py` 的纯 Python 实现。
8. **API 错误标记**:推理失败写入 `$ERROR$`(`model.completions.API_ERROR_OUTPUT`);`filter_questions(retry_failures=True)` 据此筛选重跑,`run_eval.sh` 每类跑完会清掉 `$ERROR$` 行。
9. **测试现状**:无 pytest 全局套件;仅 `if_runner/instruction_following_eval/instructions*_test.py` 单元测试,及 `scripts/smoke_test.py`、`scripts/validate_eval.py` 联调脚本。
