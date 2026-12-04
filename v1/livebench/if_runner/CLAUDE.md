# if_runner — 指令遵循评测(vendored)

> 导航: [根 CLAUDE.md](../../CLAUDE.md) › [livebench](../CLAUDE.md) › **if_runner** · 相关: [process_results/instruction_following](../process_results/CLAUDE.md)

> 最后更新: 2026-09-30

## 职责

指令遵循(IEL/IFBench)两个评测套件的本地实现,被 `process_results/instruction_following/utils.py` 转调。

## 关键文件

| 目录/文件 | 来源 | 内容 |
|---|---|---|
| `ifbench/` | IFBench(AI2) | `instructions_registry.py`(指令注册表)、`instructions.py` / `instructions_util.py`(各指令检查器)、`evaluation_lib.py`(评测主逻辑) |
| `instruction_following_eval/` | IFEval(Google) | `evaluation_main.py`、`instructions_registry.py`、`json_formatter.py`(约束输出格式化) |

## 测试

本目录是仓库内**唯一有单元测试**的地方:
- `instruction_following_eval/instructions_test.py`
- `instruction_following_eval/instructions_util_test.py`

## 数据流

`gen_ground_truth_judgment` → `process_results/instruction_following/utils.py`(`ifbench_process_results` / `instruction_following_process_results`)→ `if_runner` 逐条指令校验 → 分数。
