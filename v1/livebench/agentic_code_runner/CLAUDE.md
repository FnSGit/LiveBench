# agentic_code_runner — Agentic coding 评测

> 导航: [根 CLAUDE.md](../../CLAUDE.md) › [livebench](../CLAUDE.md) › **agentic_code_runner** · 相关: [process_results/coding](../process_results/CLAUDE.md)

> 最后更新: 2026-09-30

## 职责

Agentic coding 类别(`AGENTIC_CODING_CATEGORIES = {"agentic_coding", "agentic_coding_v2"}`)的完整评测管线:给 agent 真实开源仓库的 issue,让它产出 patch,再在 Docker 里跑该仓库测试(FAIL_TO_PASS / PASS_TO_PASS)判分。**需要 Docker + litellm**(`common.check_agentic_coding_requirements` 前置检查)。

## 两大子系统

### 1. minisweagent/ — 迷你 SWE agent

| 文件 | 内容 |
|---|---|
| `run_inference.py` | 顶层入口,`gen_api_answer.py` 对 agentic 类别直接调用 `run_agentic_coding_inference()` |
| `agents/{default,interactive,replay}.py` | agent 循环实现(default 为主) |
| `models/litellm_model.py` | 经 litellm 调 LLM |
| `environments/{docker,local,extra/swerex_docker}.py` | 执行环境(默认 docker) |
| `run/{run_batch,run_single}.py` + `run/utils/save.py` | 批量/单例运行与轨迹保存 |
| `config/` | agent 配置 |

### 2. eval/harness/ — SWE-bench 风格判分 harness

| 文件 | 内容 |
|---|---|
| `run_evaluation.py` | 判分入口,`process_results/coding/utils.py` 子进程调用 |
| `build_dataset.py` / `dataset.py` / `instance.py` | 构造评测实例 |
| `image.py` | Docker 镜像构建 |
| `pull_request.py` | 从上游 PR 提取 issue/patch 信息 |
| `report.py` / `test_result.py` / `gen_report.py` | 测试结果解析与最终报告(final_report.json) |
| `constant.py` | 全局常量 |
| `repos/<lang>/<org>/<repo>.py` | **100+ 上游仓库定义**(c: redis/jq/zstd…;cpp: bitcoin/fmt…;golang: gin/etcd…;java: dubbo/keycloak…;javascript: express/vue…;python: django/fastapi…;rust: tokio/ripgrep…;typescript: zod/ant-design…) |
| `utils/` | `docker_util` / `git_util` / `fs_utils` / `logger` / `args_util` |

## 运行时产物(由 coding/utils.py 编排时落盘)

```
agentic_code_runner/data/
├── patches/<model>_<eval_id>_patch.jsonl   # agent 产出的 patch
├── dataset/<eval_id>.jsonl                 # 评测实例
├── workdir/<model>_<eval_id>/              # 工作副本
├── report/<model>_<eval_id>/final_report.json
├── logs/<model>_<eval_id>/
├── repos/                                  # 上游仓库 checkout
└── eval_cache/<model>.jsonl                # 判分缓存(按 patch 哈希去重)
```

## 排障入口

- 判分失败重试逻辑:`process_results/coding/utils.py` 的 `_check_logs_for_retry_patterns` / `_classify_eval_status`
- 轨迹检查:`scripts/inspect_agentic_traj.py`、`scripts/replay_agent_trajectory.py`
- 救援中断提交:`scripts/rescue_agentic_submission.py`
