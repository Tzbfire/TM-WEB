# Phase 3：Prompt / Skill / Provider 迁移计划

## 目标

迁移旧系统内置 Prompt、Skill、Provider 与模型配置能力，建立可版本化、可测试、可审计、多 Provider 的 LLM runtime。

## 旧系统参考

- `Modules/AIAssistant/PromptTools/PromptManagement/Services/PromptService.cs`
- `Modules/AIAssistant/PromptTools/*`
- `Modules/AIAssistant/Agent/*`
- `Services/AIGenerationConfig.cs`
- Semantic Kernel 相关 plugin 与 prompt function

## 必须保留的 Prompt / Skill

- 小说创作者
- 小说设计师
- 素材设计师
- 拆书分析师
- 短篇蓝图设计师
- AIGC 文笔润色
- 对话打磨
- 场景渲染
- 情感深化
- 节奏调整
- 文字精炼
- 题材 Spec
- CHANGES 协议
- JSON 输出合约
- XML fallback 工具协议

## 数据模型范围

- `ai_providers`
- `ai_models`
- `ai_api_keys`
- `ai_key_health`
- `usage_records`
- `prompt_categories`
- `prompt_templates`
- `prompt_versions`
- `prompt_test_runs`
- `prompt_test_results`
- `skills`

API key 必须加密存储，不允许写入日志、事件 payload 或前端响应。

## Provider runtime

首版建议支持：

- Claude / Anthropic
- OpenAI-compatible endpoint
- 自定义 base URL provider

设计要求：

- Provider 是可替换抽象，不写死单一模型供应商。
- 默认模型可配置为最新 Claude 模型，例如 `claude-opus-4-8`。
- 支持 streaming。
- 支持 usage 统计。
- 支持 health check。
- 支持 per-user 或 per-project key 作用域。

## Prompt 版本策略

- 内置 prompt 以 seed 文件进入仓库。
- 数据库保存当前版本与历史版本。
- 每次编辑 prompt 生成 `prompt_versions`。
- 测试运行写入 `prompt_test_runs` 和 `prompt_test_results`。
- 用户项目可以覆盖部分 prompt，但必须保留回滚能力。

## 前端范围

已有入口：

- `/prompts`
- `/prompts/[templateId]`
- `/prompt-tests`
- `/ai/providers`
- `/ai/models`
- `/ai/usage`

后续任务：

- Prompt 列表、详情、版本对比。
- Prompt 编辑与保存。
- Prompt 测试运行与结果展示。
- Provider / Model 管理。
- API key 录入时只显示 masked 状态。
- Usage dashboard。

## 实施步骤

1. 从旧项目提取内置 prompt 与 skill 元数据。
2. 设计 seed 格式和同步命令。
3. 建立 Provider runtime 抽象。
4. 实现 Claude 与 OpenAI-compatible adapter。
5. 实现 Prompt CRUD、版本、测试运行。
6. 前端接入 Prompt 与 Provider 管理页面。
7. 增加 usage 记录和 health check。

## 并行代理拆分

- `prompt-extract-agent`：旧 prompt / skill 提取和 seed 文件。
- `provider-runtime-agent`：LLM provider 抽象与 adapter。
- `prompt-api-agent`：Prompt CRUD、版本、测试运行 API。
- `provider-ui-agent`：Provider、Model、API key 管理 UI。
- `prompt-test-agent`：Prompt 测试运行与结果展示。

## 验收清单

- [x] 旧内置 Prompt / Skill 可同步进数据库。
- [x] Prompt 编辑会产生版本记录。
- [x] 可运行一次 Prompt test 并保存结果。
- [x] Provider key 不出现在日志和前端明文响应中。
- [x] Claude provider 可 streaming 返回内容。
- [x] Usage records 能记录 token、模型、耗时、用户和项目。
