# code_runner — coding 隔离执行沙箱

> 导航: [根 CLAUDE.md](../../CLAUDE.md) › [livebench](../CLAUDE.md) › **code_runner** · 相关: [lcb_runner](../lcb_runner/CLAUDE.md) / [process_results/coding](../process_results/CLAUDE.md)

> 最后更新: 2026-09-30

## 职责

在**受限子进程**中执行模型生成的代码并捕获测试结果——防止模型代码搞挂主进程/主解释器。

## 关键文件

| 文件 | 内容 |
|---|---|
| `eval/utils.py` | OpenAI 出品(MIT License)的安全执行器:`reliability_guard` 风格——禁系统调用/资源限额/超时熔断;`TIMEOUT_LIMIT = 240.0` 秒;`swallow_subprocess_output` 上下文管理器 |
| `requirements_eval.txt` | coding 评测的额外依赖(README 要求单独 `pip install -r`) |

## 使用方

`process_results/coding/utils.py`(LCB_generation / code_generation 判分)与 `lcb_runner/evaluation/testing_util.py` 调用本模块执行单测。

## ⚠️ 判分沙箱依赖完整性(本项目头号坑)

coding 判分用**当前解释器**跑模型代码:reliability_guard 预 import matplotlib,模型答案普遍 import scipy / sortedcontainers。**venv 必须装齐这三个包**,否则缺依赖的 import 失败被计 0 分——假零分实测:coding 39.6 vs 真值 68.2(见根 pyproject.toml 依赖注释,2026-08-22 测量)。
