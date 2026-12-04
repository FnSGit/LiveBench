# lcb_runner — LiveCodeBench 判题库(vendored)

> 导航: [根 CLAUDE.md](../../CLAUDE.md) › [livebench](../CLAUDE.md) › **lcb_runner** · 相关: [code_runner](../code_runner/CLAUDE.md)

> 最后更新: 2026-09-30

## 职责

自 [LiveCodeBench](https://github.com/LiveCodeBench/LiveCodeBench) 移植的代码生成评测库:测试执行、指标计算、答案抽取。为 `process_results/coding` 提供底层判题能力。

## 关键文件

| 文件 | 内容 |
|---|---|
| `lm_styles.py` | 模型风格/家族定义(LiveCodeBench 原生模型清单) |
| `evaluation/testing_util.py` | 单测执行与状态判定(配合 code_runner 沙箱;识别 runtime error / failed / passed / timeout) |
| `evaluation/compute_code_generation_metrics.py` | pass@k 等指标计算 |
| `evaluation/pass_k_utils.py` | pass@k 无偏估计工具 |
| `utils/extraction_utils.py` | 从模型输出抽取代码块/markdown 剥离 |

## 数据流

`gen_ground_truth_judgment` → `process_results/coding/utils.py: LCB_generation_process_results` → `lcb_runner` 抽取代码 → `code_runner` 沙箱执行测试 → 返回分数。

## 维护约定

vendored 代码,**尽量不魔改**;上游对齐时优先整体替换并重放本地补丁(当前目录内无本地 commit 记录)。
