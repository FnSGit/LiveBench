# model — 模型 API 调用层

> 导航: [根 CLAUDE.md](../../CLAUDE.md) › [livebench](../CLAUDE.md) › **model**

> 最后更新: 2026-09-30

## 职责

把"模型配置(YAML)"翻译成"具体厂商 API 调用"。所有推理流量(`gen_api_answer.py`、minisweagent 的 litellm 路径)都经此层。

## 关键文件

| 文件 | 内容 |
|---|---|
| `completions.py` | 各厂商 `chat_completion_*` 函数;统一签名 `(model, messages, temperature, max_tokens, model_api_kwargs, api_dict, stream) -> (text, tokens, metadata)` |
| `api_model_config.py` | `ModelConfig` / `APIKwargs` 数据类、`get_model_config(model_name)`(加载并缓存 model_configs/*.yml) |
| `__init__.py` | 导出 `ModelConfig`、`get_model_config`、`get_api_function` |
| `model_configs/*.yml` | **23 个厂商配置文件**(anthropic / google / deepseek / zai / meta / cohere / amazon / abacusai / arcee …),每文件含多个模型条目 |

## completions.py — 厂商路由

- `chat_completion_openai`(含 openai 兼容端点)、`chat_completion_openai_responses`、`chat_completion_aws`、`chat_completion_google_generativeai`、`chat_completion_together`、`chat_completion_anthropic`、`chat_completion_mistral`
- 全局:`API_ERROR_OUTPUT = "$ERROR$"` — 任何推理失败的统一标记,判分层与 resume 逻辑(`common.filter_questions`)据此识别
- tenacity 重试:`retry_fail`(失败返回 API_ERROR_OUTPUT 而非抛异常)/ `retry_log`;Gemini 有自定义等待 `gemini_custom_wait`
- API key 优先从 `api_dict` 取,否则按模型配置的 `api_keys` 段查环境变量(如 `ZAI_API_KEY`);Anthropic 走 `anthropic_api_key()`
- `use_litellm=True` 时走 litellm 统一网关(agentic 管线默认如此)

## model_configs/*.yml — 配置格式

```yaml
display_name: glm-4.5                     # 展示名(答案文件名/榜单用)
api_name:                                 # provider → 厂商侧模型名 映射
  deepinfra: zai-org/GLM-4.5
  https://open.bigmodel.cn/api/paas/v4: glm-4.5
default_provider: https://open.bigmodel.cn/api/paas/v4
api_keys:                                 # provider → 环境变量名(不写明文 key)
  https://open.bigmodel.cn/api/paas/v4: ZAI_API_KEY
api_kwargs:
  default:
    temperature: 0.6
    top_p: 0.95
    max_tokens: 81920
    stream: true
```

要点:
- **明文 key 禁止入 YAML**,一律环境变量名引用
- `gen_api_answer.py` 的 `--model-provider-override` 可在运行时切换 provider(取 `api_name` 中对应条目)
- 运行时 parallel-override 缩容逻辑在 `gen_api_answer.py`(#555)

## 本地改动痕迹

`completions.py` 在本地 commit `2475a64` 有改动;`model_configs/zai.yml` 删了 1 行(同步上游)。
