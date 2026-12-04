# process_results — 判分器层

> 导航: [根 CLAUDE.md](../../CLAUDE.md) › [livebench](../CLAUDE.md) › **process_results**

> 最后更新: 2026-09-30

## 职责

每类别/每任务的**客观判分逻辑**:(question, model_answer) → score。是整个 benchmark 的核心业务层,被 `gen_ground_truth_judgment.py` 顶层显式 import 调用。

## 接口约定

每个 `<category>/<task>/utils.py` 导出一个判分函数:

```python
def <task>_process_results(question: dict, llm_answer: str, debug=False) -> int
```

- `question`:题目 dict(含 ground truth 字段);`llm_answer`:模型输出文本
- 返回分数(通常 0/1,部分任务 0..1 连续值)
- **新增判分函数必须在 `gen_ground_truth_judgment.py` 文件头显式 import 并接入分发逻辑**(无注册机制)

## 任务 → 判分器映射

| 类别 | 任务 | 判分函数 |
|---|---|---|
| coding | LCB_generation | `coding/utils.py: LCB_generation_process_results`(经 lcb_runner 执行判题) |
| coding | coding_completion | `coding/utils.py: code_generation_process_results` |
| coding | agentic_coding(_v2) | `coding/utils.py: agentic_coding_process_results`(子进程驱动 agentic harness,见下) |
| data_analysis | cta / tablejoin / tablereformat / consecutive_events | 各自 `utils.py: *_process_results` |
| instruction_following | 4 任务 | `instruction_following/utils.py: instruction_following_process_results`、`ifbench_process_results`(转调 if_runner) |
| math | math_comp / aime | `math/math_competitions/utils.py: mathcontest_process_results, aime_process_results` |
| math | olympiad | `math/olympiad/utils.py: proof_rearrangement_process_results` |
| math | AMPS_Hard / integrals_with_game | 各自 `utils.py` |
| reasoning | spatial / zebra_puzzle / web_of_lies_v2 / web_of_lies_v3 / sudoku / house_traversal / logic_with_navigation / theory_of_mind | 各自 `utils.py`;zebra_puzzle/connections 用 `get_*_evaluator()` 工厂 |
| language(writing) | connections / plot_unscrambling / typos | 各自 `utils.py` |

> 注意:`process_results/` 里的任务比 `data/live_bench/` 当前目录多(house_traversal、logic_with_navigation、theory_of_mind、web_of_lies_v3、consecutive_events、integrals_with_game 等)——历史任务的判分器保留在库中,数据已下架。

## util.py — 公共工具

- `last_boxed_only_string` / `remove_boxed` — 数学答案 `\boxed{}` 提取
- `levenshtein_distance` — **纯 Python 实现**,不依赖 `Levenshtein` 包(新版 rapidfuzz 系不接受 list 输入;olympiad scorer 要比对整数 token 序列)

## coding/utils.py — 特殊之处(最复杂)

- `LCB_generation_process_results` / `code_generation_process_results`:从答案抽取代码 → 调 `lcb_runner` 沙箱执行测试
- `agentic_coding_process_results`:**子进程**调用 `agentic_code_runner/eval/harness/run_evaluation.py --config <config>.json`,读取 `final_report.json` 的 FAIL_TO_PASS/PASS_TO_PASS 状态判分
  - 运行时产物路径(锚在 `LIVE_BENCH_ROOT_PATH`):`agentic_code_runner/data/{patches,dataset,workdir,report,logs,repos,eval_cache}/<model>_<eval_id>`
  - 失败重试:`_check_logs_for_retry_patterns` / `_classify_eval_status` / `_run_evaluation_subprocess`,重试上限与并行度有常量控制
  - eval cache:`_load/_append_agentic_eval_cache` 按 patch 哈希缓存判分结果(`data/eval_cache/<model>.jsonl`),可用环境开关关闭
