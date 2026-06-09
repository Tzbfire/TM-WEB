# tianming-novel-ai-writer Web 化重构迁移计划

> 生成日期：2026-06-09  
> 当前源码目录：`/home/liubai/test/TM-WEB/tianming-novel-ai-writer`  
> 目标：将现有 Windows 桌面端 AI 小说创作系统迁移为可上线、多用户、可后台持续运行任务的 Web 产品。  
> 用户确认选型：后端 `FastAPI + Celery`，前端 `Next.js`，部署优先 `Docker Compose`，多用户首版采用“账号隔离”。  
> 必选基础设施：`PostgreSQL`、`Redis`。  
> 重要要求：项目内置 skill、agent、提示词模板、工具调用、生成、校验、打包、索引等能力必须完整保留；本地构建测试必须尽量使用隔离环境，不污染系统环境。

---

## 0. 执行摘要

`tianming-novel-ai-writer` 当前是 `.NET 8 + WPF` Windows 桌面应用，核心项目文件为：

- `tianming-novel-ai-writer/Core/App/天命.csproj`
- `tianming-novel-ai-writer/Core/App/App.xaml.cs`
- `tianming-novel-ai-writer/Core/App/Bootstrap/DependencyInjection.cs`

当前系统通过单个 WPF `.csproj` 聚合 `Core/`、`Framework/`、`Services/`、`Modules/`，业务上已具备较完整的 AI 小说生产链路：

1. 小说设计：世界观、角色、势力、地点、剧情规则、创作素材、拆书分析、内容提炼。
2. 小说生成：大纲、分卷、章节规划、蓝图、正文生成。
3. Agent/工具调用：`WriterPlugin`、`DataLookupPlugin`、`DataEditPlugin`、`ContentEditPlugin`、`WorkspacePlugin`、`SystemPlugin`。
4. 提示词与 skill：内置模板、用户模板、题材 Spec、Prompt 版本测试、XML fallback 工具协议。
5. 长任务事件：`GenerationProgressHub`、`AIChunkBus`、`ExecutionEventHub`。
6. 上下文与一致性：`GuideContextService`、`ContentGuide`、`ContextIds`、`FactSnapshot`、`GenerationGate`、`AutoRewriteEngine`、`ContentGenerationCallback`。
7. 本地索引：关键词索引、章节向量索引、chunk embedding、ONNX 本地模型。

当前最大限制是：

- WPF 桌面 UI 不能面向多用户。
- 数据主要落在 `Storage/` 文件系统，无法多实例共享。
- 进程内缓存、文件锁、DPAPI 密钥保护都不适合 Web / Docker / Linux 服务端。
- 长任务虽然已有进度机制，但绑定桌面 UI，不能用户离开后可靠后台运行。
- 未发现正式测试项目、CI/CD、容器化、发布流水线、数据库迁移体系。

推荐重构为：

```text
Next.js Web 前端
    ↓ HTTP/SSE/WebSocket
FastAPI API Gateway / Backend
    ↓
PostgreSQL 主数据 + pgvector 可选
Redis Broker / Cache / Streams / Locks
    ↓
Celery Workers 执行生成、校验、打包、索引、Agent run
    ↓
LLM Provider / 本地 ONNX / 对象存储 / 文件存储
```

首版推荐上线架构：

- 前端：`Next.js + TypeScript + Tailwind CSS + shadcn/ui`
- 后端：`FastAPI + Pydantic v2 + SQLAlchemy 2 + Alembic`
- 任务：`Celery + Redis broker/result backend`
- 数据库：`PostgreSQL 16+`
- 向量：优先 `pgvector`；若首版压力较小，可 PostgreSQL JSON/数组过渡。
- 对象存储：开发期本地 volume；生产期建议 S3/MinIO/R2/OSS。
- 实时事件：首版 `SSE`，后续协作功能再引入 WebSocket。
- 部署：首版 `Docker Compose`，后续演进 Kubernetes。
- 多用户：首版用户账号隔离；后续扩展 workspace / team / project_members。

---

## 1. 当前项目完整分析

### 1.1 当前技术栈

关键文件：

- `tianming-novel-ai-writer/Core/App/天命.csproj`
- `tianming-novel-ai-writer/Core/App/Build/Dependencies.props`
- `tianming-novel-ai-writer/Core/App/Build/Framework.props`
- `tianming-novel-ai-writer/Core/App/Build/Services.props`
- `tianming-novel-ai-writer/Core/App/Build/Modules.props`

当前项目特征：

- 语言：C#
- 平台：`.NET 8`
- UI：WPF
- 目标框架：`net8.0-windows10.0.19041.0`
- 输出类型：`WinExe`
- 架构：MVVM + DI + 服务层 + 模块化目录
- AI 编排：Microsoft Semantic Kernel
- 本地模型：ONNX Runtime
- 当前版本：`2.8.8`

`.csproj` 关键配置：

```xml
<OutputType>WinExe</OutputType>
<TargetFramework>net8.0-windows10.0.19041.0</TargetFramework>
<UseWPF>true</UseWPF>
<AssemblyName>天命</AssemblyName>
<RootNamespace>TM</RootNamespace>
<Version>2.8.8</Version>
```

### 1.2 当前目录职责

```text
tianming-novel-ai-writer/
├── Core/                         # WPF 应用入口、主窗口、启动、DI、构建配置
├── Framework/                    # UI、MVVM、主题、通知、用户、系统设置、通用服务
├── Services/                     # AI、项目数据、版本追踪、生成、校验、索引
├── Modules/                      # AIAssistant、Design、Generate、Validate 功能模块
├── Storage/                      # 本地配置、项目、章节、日志、服务设置
├── Scripts/                      # Windows 构建/调试/清理/证书脚本
├── Docs/                         # 文档
├── 【角色定义+创作规范】组合提示词/  # 题材 Spec 与业务提示词
└── 1.4.6-天命/                   # 历史版本快照，迁移分析以顶层当前版本为主
```

### 1.3 当前核心模块

#### 1.3.1 AIAssistant

路径：

- `tianming-novel-ai-writer/Modules/AIAssistant`

能力：

- 模型管理
- Provider / Model 配置
- API Key 管理与轮换
- 用量统计
- 告警
- 提示词管理
- Prompt 版本测试

关键文件：

- `Modules/AIAssistant/ModelIntegration/ModelManagement/Services/ModelService.cs`
- `Modules/AIAssistant/ModelIntegration/ModelManagement/Services/EndpointTestService.cs`
- `Modules/AIAssistant/PromptTools/PromptManagement/Services/PromptService.cs`
- `Modules/AIAssistant/PromptTools/PromptManagement/Models/PromptTemplateData.cs`
- `Modules/AIAssistant/PromptTools/VersionTesting/Services/VersionTestingService.cs`

#### 1.3.2 Design

路径：

- `tianming-novel-ai-writer/Modules/Design`

能力：

- 世界观规则
- 角色规则
- 势力规则
- 地点规则
- 剧情规则
- 创作素材
- 智能拆书
- 内容提炼
- 一键生成
- 短篇蓝图

关键文件：

- `Modules/Design/Elements/CharacterRules/CharacterRulesViewModel.cs`
- `Modules/Design/Elements/FactionRules/FactionRulesViewModel.cs`
- `Modules/Design/Elements/LocationRules/LocationRulesViewModel.cs`
- `Modules/Design/Elements/PlotRules/PlotRulesViewModel/PlotRulesViewModel.AIGenerate.cs`
- `Modules/Design/GlobalSettings/WorldRules/WorldRulesViewModel.cs`
- `Modules/Design/Templates/CreativeMaterials/CreativeMaterialsViewModel/CreativeMaterialsViewModel.AIGenerate.cs`
- `Modules/Design/SmartParsing/BookAnalysis/BookAnalysisViewModel.cs`
- `Modules/Design/SmartParsing/ContentRefinery/Services/ContentRefineryService.cs`

#### 1.3.3 Generate

路径：

- `tianming-novel-ai-writer/Modules/Generate`

能力：

- 战略大纲
- 分卷设计
- 章节规划
- 章节蓝图
- 正文生成
- 章节预览
- 内容版本对比

关键文件：

- `Modules/Generate/GlobalSettings/Outline/OutlineViewModel.cs`
- `Modules/Generate/Elements/VolumeDesign/VolumeDesignViewModel/VolumeDesignViewModel.AIGenerate.cs`
- `Modules/Generate/Elements/Chapter/ChapterViewModel/ChapterViewModel.AIGenerate.cs`
- `Modules/Generate/Elements/Blueprint/BlueprintViewModel/BlueprintViewModel.AIGenerate.cs`
- `Modules/Generate/Elements/Blueprint/BlueprintViewModel/BlueprintViewModel.BatchExecution.cs`
- `Modules/Generate/Content/ContentViewModel.cs`
- `Modules/Generate/Content/Services/ContentConfigService.cs`

#### 1.3.4 Validate

路径：

- `tianming-novel-ai-writer/Modules/Validate`

能力：

- 校验概览
- 校验结果
- 章节修复
- 一致性说明
- 生成门禁结果展示

关键服务位于：

- `Services/Modules/ProjectData/Implementations/Validation/UnifiedValidationService.cs`

#### 1.3.5 Services/Framework/AI

路径：

- `tianming-novel-ai-writer/Services/Framework/AI`

能力：

- AI 服务抽象
- Semantic Kernel 聊天服务
- Agent / Plan / Edit 模式
- Prompt 构建
- 插件系统
- 本地 Embedding
- 本地 MLM
- 语义守卫
- 查询路由
- API 限流
- 用量统计
- 模型能力检测

关键文件：

- `Services/Framework/AI/Core/AIService.cs`
- `Services/Framework/AI/Core/AIService/AIService.Generation.cs`
- `Services/Framework/AI/SemanticKernel/SKChatService.cs`
- `Services/Framework/AI/SemanticKernel/SKChatService/SKChatService.StreamCompletion.cs`
- `Services/Framework/AI/SemanticKernel/Agents/NovelAgent.cs`
- `Services/Framework/AI/SemanticKernel/PlanModeFilter.cs`
- `Services/Framework/AI/SemanticKernel/GenerationProgressHub.cs`
- `Services/Framework/AI/SemanticKernel/ExecutionEvent.cs`
- `Services/Framework/AI/SemanticKernel/Chunk/AIChunkBus.cs`

#### 1.3.6 ProjectData

路径：

- `tianming-novel-ai-writer/Services/Modules/ProjectData`

能力：

- 项目数据模型
- ContentGuide
- ContextIds
- FactSnapshot
- 打包
- 变更检测
- 一致性校验
- 正文落盘
- 章节摘要
- 关键词索引
- 向量索引
- 版本历史
- WAL / rollback / 自动补录

关键文件：

- `Services/Modules/ProjectData/Interfaces/IGuideContextService.cs`
- `Services/Modules/ProjectData/Implementations/Guides/GuideContextService.cs`
- `Services/Modules/ProjectData/Implementations/Guides/GuideIndexBuilder.cs`
- `Services/Modules/ProjectData/Implementations/Context/ContextService.cs`
- `Services/Modules/ProjectData/Implementations/Context/FocusContextService.cs`
- `Services/Modules/ProjectData/Implementations/Indexing/IndexService.cs`
- `Services/Modules/ProjectData/Implementations/Indexing/ChunkEmbeddingIndex.cs`
- `Services/Modules/ProjectData/Implementations/Indexing/ChapterEmbeddingIndex.cs`
- `Services/Modules/ProjectData/Implementations/Packaging/PackageHistoryService.cs`
- `Services/Modules/ProjectData/Implementations/Generation/GeneratedContentService.cs`
- `Services/Modules/ProjectData/Implementations/Validation/UnifiedValidationService.cs`

---

## 2. 当前数据与持久化分析

### 2.1 当前持久化方式

当前没有发现 PostgreSQL、SQLite、Redis、ORM、数据库迁移脚本。主要存储方式是：

- 本地 JSON 文件
- Markdown 章节文件
- TXT 爬取内容
- 历史版本目录
- 进程内缓存
- 文件索引缓存

核心路径生成文件：

- `Framework/Common/Helpers/Storage/StoragePathHelper.cs`

典型数据位置：

```text
Storage/
├── Config/projects.json
├── Projects/{project}/Config/
├── Projects/{project}/Generated/chapters/*.md
├── Projects/{project}/Generated/chapters/_meta_index_v2.json
├── Projects/{project}/Sessions/_index.json
├── Projects/{project}/Sessions/{sessionId}.messages.json
├── Projects/{project}/History/v{version}/
├── Services/AI/Configurations/user_configurations.json
├── Services/AI/Library/built_in_categories.json
├── Modules/AIAssistant/PromptTools/PromptManagement/templates/
└── Logs/*.log
```

### 2.2 当前数据模型基础

通用业务对象基类：

- `Services/Modules/ProjectData/Models/Common/BusinessDataBase.cs`

字段：

- `Id`
- `Name`
- `Category`
- `CategoryId`
- `IsEnabled`
- `CreatedAt`
- `UpdatedAt`

迁移建议：

- 首版可采用“强类型核心表 + jsonb payload 兼容字段”。
- 对核心查询字段建独立列。
- 对高度变化字段保留 `payload jsonb`。
- `CategoryId` 应成为外键主引用，`Category` 仅保留显示或兼容。

### 2.3 PostgreSQL 主存储范围

应进入 PostgreSQL 的数据：

1. 用户与认证
2. 项目与成员关系
3. 模块分类与模块数据
4. 世界观、角色、势力、地点、剧情、素材
5. 大纲、分卷、章节规划、蓝图
6. 章节元数据
7. 章节正文对象存储索引
8. Prompt 分类、模板、版本测试
9. AI Provider、Model、API Key 元数据
10. 会话、消息、Agent run、工具调用日志
11. 生成任务、批次、输出、事件
12. ContentGuide、ContextIds、FactSnapshot
13. 版本历史、打包记录、校验结果
14. 用量统计、限流配置、请求生命周期记录
15. 索引项与 embedding

### 2.4 Redis 范围

Redis 不作为主数据存储，主要用于：

1. Celery broker/result backend
2. 任务进度流：`job:{job_id}:events`
3. LLM token/chunk 流：`run:{run_id}:chunks`
4. 取消信号：`job:{job_id}:cancelled`
5. 分布式锁：项目级、章节级、打包级、模型 key 级
6. 工具调用等待确认状态
7. 预览结果短期存储
8. 生成上下文缓存
9. Prompt render cache
10. API 限流计数
11. key 冷却与健康状态
12. 前端通知 Pub/Sub

### 2.5 对象存储 / 文件存储范围

应进入对象存储或文件存储的数据：

1. 章节正文 `.md`
2. 爬取章节 `.txt`
3. 导出报告
4. 校验报告
5. 历史快照
6. 打包产物
7. 大型索引快照
8. 附件、图片、音频、PDF、Office 文档

首版可用 Docker volume + 本地文件存储抽象，生产建议切到 MinIO/S3/R2/OSS。

---

## 3. 目标总体架构

### 3.1 服务拓扑

```text
┌─────────────────────────────────────────────────────────────┐
│                         Browser                              │
│     Next.js App / Dashboard / Editor / Agent Console          │
└───────────────────────────────┬─────────────────────────────┘
                                │ HTTPS / SSE / WebSocket
┌───────────────────────────────▼─────────────────────────────┐
│                         FastAPI                              │
│ Auth / Project API / Prompt API / Generation API / Agent API  │
└───────┬───────────────────────┬───────────────────────┬─────┘
        │                       │                       │
        │ SQL                   │ Redis                 │ Object Storage
┌───────▼────────┐     ┌────────▼────────┐     ┌────────▼────────┐
│ PostgreSQL     │     │ Redis            │     │ MinIO/S3/Volume  │
│ 主数据/索引     │     │ Broker/Cache/Event│    │ 正文/导出/快照    │
└───────▲────────┘     └────────▲────────┘     └────────▲────────┘
        │                       │                       │
┌───────┴───────────────────────┴───────────────────────┴─────┐
│                         Celery Workers                         │
│ generation / validation / indexing / agent / prompt-test        │
└───────────────────────────────┬─────────────────────────────┘
                                │
          ┌─────────────────────┼─────────────────────┐
          │                     │                     │
   LLM Providers          Local ONNX Models      External Integrations
 Anthropic/OpenAI/etc.    Embedding/MLM          Search/MCP/Web/Crawler
```

### 3.2 目录建议

重构后的仓库建议结构：

```text
TM-WEB/
├── apps/
│   ├── web/                         # Next.js
│   └── worker-dashboard/             # 可选：任务监控独立前端
├── services/
│   ├── api/                         # FastAPI
│   ├── worker/                      # Celery worker 入口
│   └── migrations/                  # Alembic
├── packages/
│   ├── tm-domain/                   # 领域模型、schema、业务服务
│   ├── tm-ai/                       # LLM provider、agent runtime、tool registry
│   ├── tm-prompts/                  # 内置 prompt/skill 资源
│   ├── tm-storage/                  # 对象存储、缓存、数据库抽象
│   └── tm-shared/                   # 通用类型、错误、事件
├── infra/
│   ├── docker-compose.yml
│   ├── docker-compose.override.yml
│   ├── nginx/
│   ├── postgres/
│   └── minio/
├── scripts/
│   ├── dev/
│   ├── test/
│   ├── migrate/
│   └── import-legacy/
├── docs/
│   ├── migration/
│   ├── architecture/
│   └── runbooks/
├── legacy/
│   └── tianming-novel-ai-writer/     # 可选：迁移期保留旧代码或作为 git submodule
└── README.md
```

如果希望保留当前 `tianming-novel-ai-writer/` 作为只读参考，建议：

- 不直接在旧 WPF 目录里改 Web 代码。
- 新建 `apps/`、`services/`、`packages/`。
- 旧项目作为 `legacy/` 或继续放在根目录但 `.gitignore` 排除；如果要迁移代码则逐步复制和翻译。

---

## 4. 后端架构设计：FastAPI + Celery

### 4.1 FastAPI 负责什么

FastAPI 只负责短请求、权限、任务触发、状态查询、事件流转发，不应执行长时间 LLM 生成。

推荐 routers：

```text
/api/auth
/api/users
/api/projects
/api/project-members
/api/ai/providers
/api/ai/models
/api/ai/keys
/api/prompts
/api/design
/api/generate
/api/chapters
/api/context
/api/package
/api/validation
/api/index
/api/agent
/api/tasks
/api/usage
/api/admin
```

### 4.2 Celery 负责什么

所有超过数秒、需要持续后台执行、需要取消/重试/进度的任务都必须是 Celery task。

核心 task：

```text
generate_single_entity
generate_batch_entities
generate_outline
generate_volume_design
generate_chapter_plan
generate_blueprint
generate_chapter_content
auto_rewrite_chapter
validate_and_persist_content
package_project_context
validate_project_consistency
rebuild_project_indexes
build_embeddings
content_refinery_extract
book_analysis_crawl
book_analysis_analyze
run_agent_session
run_prompt_test
probe_model_capabilities
sync_builtin_prompts
sync_builtin_models
import_legacy_storage
```

### 4.3 任务事件模型

所有任务统一写事件：

```json
{
  "id": "evt_...",
  "job_id": "job_...",
  "type": "progress|chunk|thinking|tool_call|tool_result|warning|error|done",
  "phase": "preparing|thinking|drafting|rewriting|validating|persisting|done|failed|cancelled",
  "percent": 42,
  "message": "正在构建章节上下文...",
  "payload": {},
  "created_at": "2026-06-09T00:00:00Z"
}
```

Redis Streams：

```text
job:{job_id}:events
run:{run_id}:chunks
agent:{run_id}:events
```

PostgreSQL 落库：

- `job_events`
- `agent_events`
- `stream_chunks`

SSE API：

```text
GET /api/tasks/{job_id}/events
GET /api/agent/runs/{run_id}/events
```

### 4.4 取消与重试

取消机制：

- FastAPI `POST /api/tasks/{job_id}/cancel`
- Redis 写 `job:{job_id}:cancelled = 1`
- Celery task 在阶段边界检查取消标记
- LLM streaming 调用需要支持取消 token / timeout
- 取消后写 `cancelled` 事件并更新 PostgreSQL job 状态

重试机制：

- 自动重试：网络错误、429、5xx、临时 provider 错误
- 人工重试：失败任务由前端触发
- 续跑：批量任务保存 checkpoint，避免从头跑

---

## 5. 前端架构设计：Next.js

### 5.1 技术栈

推荐：

- Next.js App Router
- TypeScript
- Tailwind CSS
- shadcn/ui
- Zustand 或 Jotai 管理局部状态
- TanStack Query 管理 API 数据
- Monaco Editor 或 CodeMirror 管理 Markdown / Prompt 编辑
- React Flow 展示 pipeline DAG
- EventSource 接收 SSE

### 5.2 页面规划

```text
/login
/dashboard
/projects
/projects/[projectId]
/projects/[projectId]/design
/projects/[projectId]/generate
/projects/[projectId]/chapters
/projects/[projectId]/chapters/[chapterId]
/projects/[projectId]/context
/projects/[projectId]/validation
/projects/[projectId]/package
/ai/providers
/ai/models
/ai/usage
/prompts
/prompts/[templateId]
/prompt-tests
/tasks
/tasks/[jobId]
/agent
/agent/runs/[runId]
/admin/users
/admin/system
```

### 5.3 关键前端组件

1. 任务中心
   - job 列表
   - phase 状态
   - 实时日志
   - 取消、重试、继续

2. Agent 控制台
   - 对话流
   - thinking 折叠区
   - tool call 时间线
   - preview/confirm 弹窗
   - run 状态与事件

3. 章节编辑器
   - Markdown 编辑
   - diff 预览
   - CHANGES 展示
   - 保存前校验
   - 版本历史

4. 小说设计工作台
   - 分类树
   - 实体表格
   - 表单编辑
   - AI 生成按钮
   - 批量生成向导

5. 提示词管理
   - 分类树
   - 内置模板标识
   - 用户覆盖模板
   - 变量预览
   - 版本测试

6. 打包与校验
   - 模块变更提醒
   - ContextIds 预览
   - FactSnapshot 摘要
   - 校验报告

---

## 6. 多用户与权限模型

用户确认首版采用“账号隔离”。

### 6.1 首版账号隔离

核心原则：

- 每个用户只能访问自己的项目、任务、章节、Prompt、API key。
- 管理员可以查看用户列表、禁用账号、查看系统指标。
- 默认不开放团队协作。

核心表：

```text
users
user_profiles
sessions / refresh_tokens
projects
project_members
roles
api_keys
user_settings
```

首版 `project_members` 可只放 owner：

```text
project_id
user_id
role = owner
```

后续扩展团队协作时无需推翻。

### 6.2 权限范围

建议权限：

```text
project:read
project:write
project:delete
chapter:read
chapter:write
generation:start
generation:cancel
agent:run
agent:confirm_tool
prompt:read
prompt:write
ai_key:manage
admin:user_manage
admin:system_manage
```

### 6.3 API Key 安全

当前旧项目使用 Windows DPAPI：

- `Framework/Common/Helpers/LocalKeyProtector.cs`

Web 化后不能继续使用 DPAPI。建议：

1. PostgreSQL 只存 key metadata、状态、加密密文或 secret reference。
2. 生产使用 KMS/Vault/云密钥服务。
3. 开发期可用 envelope encryption，主密钥来自环境变量或 Docker secret。
4. 禁止加密失败回退明文。
5. Redis 只保存 key 冷却、限流与临时健康状态。

---

## 7. Agent / Tool / Skill 完整保留方案

### 7.1 当前必须保留的 Agent 模式

当前代码相关：

- `Services/Framework/AI/SemanticKernel/Agents/NovelAgent.cs`
- `Services/Framework/AI/SemanticKernel/PlanModeFilter.cs`
- `Services/Framework/AI/SemanticKernel/Conversation/Config/ModeProfileRegistry.cs`
- `Services/Framework/AI/SemanticKernel/SKChatService.cs`

需要保留：

1. Chat 模式
2. Plan 模式
3. Agent 模式
4. Edit 模式
5. Tool 调用模式
6. XML fallback 工具协议
7. thinking 与 answer chunk 分离
8. 工具调用 trace
9. 用户确认/拒绝工具调用

Web 化映射：

- `agent_runs`：一次 agent 执行
- `agent_messages`：消息历史
- `agent_events`：事件流
- `tool_calls`：工具调用
- `tool_results`：工具结果
- Redis 负责短期运行态
- Celery 执行 agent loop
- Next.js 展示 Agent 控制台

### 7.2 当前必须保留的工具

#### WriterPlugin

关键文件：

- `Services/Framework/AI/SemanticKernel/Plugins/WriterPlugin.cs`
- `Services/Framework/AI/SemanticKernel/Plugins/WriterPlugin/WriterPlugin.Generation.cs`
- `Services/Framework/AI/SemanticKernel/Plugins/WriterPlugin/WriterPlugin.ShortStory.cs`
- `Services/Framework/AI/SemanticKernel/Plugins/WriterPlugin/WriterPlugin.LongDistanceRecall.cs`

Web 化：

- `GenerateChapter` 是 Celery pipeline。
- Agent tool 只负责触发和查询状态。
- 正文生成必须继续执行：Context 构建、FactSnapshot、变更检测、AutoRewrite、GenerationGate、严格保存。

#### DataLookupPlugin

关键文件：

- `Services/Framework/AI/SemanticKernel/Plugins/DataLookupPlugin.cs`

Web 化：

- Agent 查询项目上下文、角色、地点、章节、素材、未生成章节。
- 后端实现权限过滤，按 user/project scope 查询。

#### DataEditPlugin

关键文件：

- `Services/Framework/AI/SemanticKernel/Plugins/DataEditPlugin/DataEditPlugin.cs`

Web 化：

- 所有写操作 preview/confirm 两阶段。
- preview 存 Redis + PostgreSQL pending change。
- 用户确认后执行事务写入。

#### ContentEditPlugin

关键文件：

- `Services/Framework/AI/SemanticKernel/Plugins/ContentEditPlugin.cs`

Web 化：

- 章节读取、编辑预览、保存前校验、确认落盘。
- 与章节版本表、对象存储版本联动。

#### WorkspacePlugin

关键文件：

- `Services/Framework/AI/SemanticKernel/Plugins/WorkspacePlugin/WorkspacePlugin.cs`

Web 化：

- 对多用户系统必须限制路径。
- 禁止任意系统文件访问。
- 工作区范围必须是用户项目对象存储或安全 sandbox。
- 删除、覆盖、批量替换必须确认。

#### SystemPlugin

关键文件：

- `Services/Framework/AI/SemanticKernel/Plugins/SystemPlugin.cs`

Web 化：

- 当前时间、项目信息、通知。
- 通知改为站内通知 + SSE。

#### PromptToolFallback

关键文件：

- `Services/Framework/AI/SemanticKernel/PromptToolFallback/PromptToolProtocol.cs`
- `Services/Framework/AI/SemanticKernel/PromptToolFallback/PromptToolParser.cs`
- `Services/Framework/AI/SemanticKernel/PromptToolFallback/PromptToolInvoker.cs`
- `Services/Framework/AI/SemanticKernel/PromptToolFallback/PromptToolFallbackOrchestrator.cs`
- `Services/Framework/AI/SemanticKernel/PromptToolFallback/PromptToolPromptBuilder.cs`

Web 化：

- 必须保留。
- 对不支持原生 tool calling 的模型继续使用 XML 工具协议。
- 协议解析、工具路由、结果回填写成 Python 后端模块。

### 7.3 Skill / Prompt 模板保留

当前内置模板路径：

- `Modules/AIAssistant/PromptTools/PromptManagement/Resources/built_in_templates/小说创作者.json`
- `Modules/AIAssistant/PromptTools/PromptManagement/Resources/built_in_templates/小说设计师.json`
- `Modules/AIAssistant/PromptTools/PromptManagement/Resources/built_in_templates/素材设计师.json`
- `Modules/AIAssistant/PromptTools/PromptManagement/Resources/built_in_templates/拆书分析师.json`
- `Modules/AIAssistant/PromptTools/PromptManagement/Resources/built_in_templates/短篇蓝图设计师.json`
- `Modules/AIAssistant/PromptTools/PromptManagement/Resources/built_in_templates/AIGC-文笔润色.json`

必须保留：

1. 小说创作者
2. 小说设计师
3. 素材设计师
4. 拆书分析师
5. 短篇蓝图设计师
6. AIGC 文笔润色
7. AIGC 对话打磨
8. AIGC 场景渲染
9. AIGC 情感深化
10. AIGC 节奏调整
11. AIGC 文字精炼
12. 题材 Spec
13. DeveloperPromptProvider
14. BusinessPromptProvider
15. SpecPromptProvider
16. BehaviorPromptProvider
17. DialogPromptProvider
18. CHANGES 协议
19. JSON 输出合约
20. XML fallback 工具协议

Web 化实现：

- 内置模板作为版本化资源存入代码仓库 `packages/tm-prompts/resources`。
- 启动或迁移时同步到 PostgreSQL。
- 用户可复制、覆盖、禁用，但不能删除内置基线。
- Prompt 渲染结果可 Redis 缓存。
- Prompt 版本测试成为 Celery task。

### 7.4 Claude / Anthropic API 参考架构

如果 Web 版直接集成 Claude API，建议：

1. Python 后端使用官方 `anthropic` SDK。
2. 默认模型可配置为 `claude-opus-4-8`。
3. 复杂生成默认使用 adaptive thinking：`thinking={"type": "adaptive"}`。
4. 长输出和正文生成使用 streaming，避免 HTTP 超时。
5. 结构化输出使用 `output_config.format` 或 SDK parse，不使用旧 `output_format`。
6. 工具调用可使用 Claude API tool use，后端负责执行工具与回填结果。
7. 多步骤 agent run 在 Celery 内实现手动 loop 或 SDK tool runner。
8. 长会话启用 compaction 或自行摘要，避免上下文无限增长。
9. 大型稳定 prompt 使用 prompt caching；动态上下文放在后续 message 中，不要污染 stable system prefix。
10. 如果未来使用 Anthropic Managed Agents，应遵循“Agent 一次创建、Session 每次运行”的模式，不要每次请求创建 agent。

> 注意：现有系统还支持多 Provider，不应强行只支持 Anthropic。Claude API 方案应作为一个 Provider 实现，并保留 OpenAI-compatible、Google、Anthropic、自定义 endpoint 等能力。

---

## 8. 生成链路迁移设计

### 8.1 当前正文生成链路

以 `WriterPlugin.GenerateChapter` 为参考，当前正式正文生成包含：

1. 解析章节 ID。
2. 检查是否重复生成。
3. 检查章节连续性。
4. 加载项目题材 Spec。
5. 构建 ContentContext。
6. 检查 FactSnapshot。
7. 检查已启用模块是否有未打包变更。
8. 校验 ContextIds。
9. 并行长距离向量召回。
10. 调用 AutoRewriteEngine。
11. 清理 prompt echo。
12. GenerationGate 校验 CHANGES 与一致性。
13. ContentGenerationCallback 严格保存。
14. 更新 tracking guides、summary、keyword index、vector index。
15. 更新当前章节、自动切卷、刷新 UI。

Web 化必须完整保留这些步骤，只是 UI 刷新改成事件。

### 8.2 Web 正文生成 Celery pipeline

推荐 task：`generate_chapter_content(job_id, project_id, chapter_id, options)`

阶段：

```text
1. acquire chapter generation lock
2. validate user/project permission
3. check duplicate chapter
4. validate sequential continuity
5. load creative spec
6. build content context
7. validate context ids
8. validate module package state
9. build long-distance recall
10. call LLM draft
11. auto rewrite / polish loop
12. run generation gate
13. persist chapter content
14. update tracking / guide / summary
15. update keyword and vector indexes
16. release lock
17. emit done event
```

对应事件 phase：

```text
preparing
thinking
drafting
rewriting
validating
polishing
persisting
done
failed
cancelled
```

### 8.3 批量生成 pipeline

当前 `AIGenerationConfig` 与 `DataManagementViewModelBase.BatchGeneration` 是核心参考。

Web 化后把每个模块的生成配置抽象为：

```python
class GenerationModuleConfig:
    module_key: str
    input_variables: list[VariableSpec]
    output_schema: dict
    context_provider: str
    batch_field_mapping: dict
    system_assigned_fields: list[str]
    dedupe_fields: list[str]
    default_prompt_template_id: str
```

批量任务必须保留：

- 批次数
- batch size
- 自适应输出上限
- 失败计数
- 连续失败熔断
- 取消
- strict slot completion
- 跨批次去重
- 已有名称过滤
- 系统分配章节号 / 卷号 / blueprint ChapterId

---

## 9. 数据库设计草案

### 9.1 用户与项目

```sql
users(id, email, password_hash, display_name, status, created_at, updated_at)
projects(id, owner_id, name, description, status, created_at, updated_at)
project_members(project_id, user_id, role, created_at)
user_settings(id, user_id, key, value_json, created_at, updated_at)
project_settings(id, project_id, key, value_json, created_at, updated_at)
```

### 9.2 AI 配置

```sql
ai_providers(id, owner_id, name, provider_type, endpoint, is_builtin, status, config_json)
ai_models(id, provider_id, model_id, display_name, capabilities_json, limits_json, status)
ai_api_keys(id, provider_id, owner_id, key_ref, key_hash, status, metadata_json, created_at, updated_at)
ai_key_health(id, api_key_id, success_count, failure_count, disabled_until, last_error)
usage_records(id, user_id, project_id, provider_id, model_id, input_tokens, output_tokens, cost, request_id, created_at)
```

### 9.3 Prompt / Skill

```sql
prompt_categories(id, owner_id, parent_id, name, is_builtin, sort_order)
prompt_templates(id, owner_id, category_id, name, system_prompt, user_template, variables_json, tags_json, description, is_builtin, is_default, is_enabled)
prompt_versions(id, template_id, version, snapshot_json, created_by, created_at)
prompt_test_runs(id, owner_id, template_id, status, input_json, expected_output, created_at)
prompt_test_results(id, run_id, model_id, actual_output, rating, notes, usage_json, created_at)
skills(id, owner_id, name, type, content_json, is_builtin, version, status)
```

### 9.4 小说设计与生成

可先强类型拆核心表：

```sql
world_rules(id, project_id, name, payload_json, category_id, is_enabled, created_at, updated_at)
characters(id, project_id, name, character_type, identity, payload_json, category_id, is_enabled, created_at, updated_at)
factions(id, project_id, name, payload_json, category_id, is_enabled, created_at, updated_at)
locations(id, project_id, name, payload_json, category_id, is_enabled, created_at, updated_at)
plot_rules(id, project_id, name, payload_json, category_id, is_enabled, created_at, updated_at)
creative_materials(id, project_id, name, payload_json, category_id, is_enabled, created_at, updated_at)
outlines(id, project_id, name, payload_json, created_at, updated_at)
volume_designs(id, project_id, volume_number, title, payload_json, created_at, updated_at)
chapter_plans(id, project_id, chapter_id, chapter_number, volume_number, title, payload_json, created_at, updated_at)
blueprints(id, project_id, chapter_id, payload_json, created_at, updated_at)
generated_chapters(id, project_id, chapter_id, volume_number, chapter_number, title, word_count, content_object_key, content_hash, status, created_at, updated_at)
chapter_versions(id, chapter_id, version, content_object_key, content_hash, metadata_json, created_at)
```

### 9.5 上下文、打包、校验

```sql
module_versions(id, project_id, module_key, version, updated_at)
content_guides(id, project_id, version, guide_json, created_at)
context_ids(id, project_id, chapter_id, context_json, created_at)
fact_snapshots(id, project_id, chapter_id, snapshot_json, created_at)
package_histories(id, project_id, version, manifest_json, snapshot_object_key, created_at)
validation_results(id, project_id, scope, status, result_json, created_at)
change_detection_records(id, project_id, module_key, changed, detail_json, created_at)
```

### 9.6 任务、Agent、工具调用

```sql
generation_jobs(id, user_id, project_id, type, status, phase, percent, input_json, result_json, error, created_at, updated_at)
generation_batches(id, job_id, batch_index, status, input_json, output_json, error, created_at, updated_at)
generation_events(id, job_id, type, phase, percent, message, payload_json, created_at)
agent_runs(id, user_id, project_id, mode, status, title, config_json, created_at, updated_at)
agent_messages(id, run_id, role, content_json, created_at)
agent_events(id, run_id, type, payload_json, created_at)
tool_calls(id, run_id, tool_name, input_json, status, permission_policy, preview_json, created_at, updated_at)
tool_results(id, tool_call_id, result_json, is_error, created_at)
```

### 9.7 索引与向量

```sql
index_items(id, project_id, item_type, item_id, title, content, metadata_json, created_at, updated_at)
chapter_chunks(id, project_id, chapter_id, chunk_index, content, metadata_json, created_at)
embeddings(id, project_id, target_type, target_id, embedding vector, model, created_at)
```

若启用 `pgvector`：

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

---

## 10. 本地构建测试与隔离环境要求

这是上线迁移计划中的硬性要求。

### 10.1 当前旧 WPF 项目的污染点

当前旧项目构建/运行的污染风险：

1. `dotnet restore/build` 默认写入用户全局 NuGet 缓存。
2. 构建写入源码树 `Core/App/bin` 和 `Core/App/obj`。
3. 运行 WPF 应用会使用仓库内 `Storage/`，可能写入真实配置、项目数据、日志。
4. `Scripts/清理.bat` 会删除源码树构建产物。
5. `Scripts/证书/update-ssl-pin.ps1` 会联网、创建临时项目并修改源码。
6. Linux 不适合运行 WPF GUI。

### 10.2 旧项目只读/构建验证建议

如需验证旧项目构建，应在 Windows 10/11 + .NET 8 SDK 隔离环境中运行：

```powershell
$env:NUGET_PACKAGES = "D:\sandbox\tm-nuget-packages"

dotnet restore "D:\sandbox\tianming-novel-ai-writer\Core\App\天命.csproj" `
  --packages "D:\sandbox\tm-nuget-packages"

dotnet build "D:\sandbox\tianming-novel-ai-writer\Core\App\天命.csproj" `
  --no-restore `
  -p:BaseIntermediateOutputPath="D:\sandbox\tm-build\obj\" `
  -p:OutputPath="D:\sandbox\tm-build\bin\"
```

不要在主源码树直接运行 GUI。若必须运行：

- 使用 Windows Sandbox / VM。
- 使用临时克隆或隔离 worktree。
- 不填真实 API Key。
- 不复用真实用户配置。
- 不运行证书脚本。

### 10.3 Web 新项目隔离开发建议

推荐 Docker Compose 开发：

```text
postgres    独立 volume
redis       独立 volume
minio       独立 volume
api         容器内 venv
worker      容器内 venv
web         容器内 node_modules 或 pnpm store volume
```

Python：

- 使用 `.venv` 或容器内 venv。
- 不使用系统 Python site-packages。
- `PIP_CACHE_DIR=.cache/pip` 或容器 volume。

Node：

- 使用 pnpm。
- `node_modules` 不提交。
- pnpm store 放项目内 `.pnpm-store` 或容器 volume。

数据库：

- 本地测试只连 Docker Compose PostgreSQL。
- 测试数据库使用独立 DB：`tm_web_test`。
- 每次测试可用事务回滚或临时 schema。

对象存储：

- 开发期 MinIO。
- 测试期使用临时 bucket 或本地 temp dir。

### 10.4 建议新增文件

```text
infra/docker-compose.yml
infra/docker-compose.dev.yml
services/api/Dockerfile
services/worker/Dockerfile
apps/web/Dockerfile
.env.example
.env.test.example
scripts/dev/up.sh
scripts/dev/down.sh
scripts/test/run-api-tests.sh
scripts/test/run-web-tests.sh
scripts/test/reset-test-db.sh
```

### 10.5 测试策略

后端：

- unit tests：领域逻辑、Prompt render、工具输入校验。
- integration tests：PostgreSQL、Redis、Celery task。
- contract tests：API schema。
- migration tests：Alembic up/down。
- legacy import tests：从 `Storage/` 样本导入。

前端：

- component tests：核心 UI。
- e2e tests：登录、创建项目、生成任务、SSE 进度、章节编辑。

AI：

- provider mock。
- cassette / fixture。
- Prompt 结构测试。
- 工具调用 loop 测试。
- CHANGES 协议解析测试。

---

## 11. Docker Compose 上线草案

### 11.1 服务组成

```yaml
services:
  postgres:
    image: pgvector/pgvector:pg16

  redis:
    image: redis:7

  minio:
    image: minio/minio

  api:
    build: ./services/api
    depends_on:
      - postgres
      - redis
      - minio

  worker-generation:
    build: ./services/worker
    command: celery -A tm_worker.app worker -Q generation -n generation@%h

  worker-agent:
    build: ./services/worker
    command: celery -A tm_worker.app worker -Q agent -n agent@%h

  worker-index:
    build: ./services/worker
    command: celery -A tm_worker.app worker -Q index -n index@%h

  web:
    build: ./apps/web
    depends_on:
      - api

  nginx:
    image: nginx:alpine
    depends_on:
      - web
      - api
```

### 11.2 队列划分

```text
generation   正文、批量生成、AutoRewrite
agent        agent run 与工具调用
index        embedding、关键词、pgvector
validation   打包、校验、变更检测
prompt       prompt 测试、多模型对比
import       legacy 数据导入
```

### 11.3 环境变量

```env
DATABASE_URL=postgresql+asyncpg://tm:tm@postgres:5432/tm_web
CELERY_BROKER_URL=redis://redis:6379/0
CELERY_RESULT_BACKEND=redis://redis:6379/1
REDIS_URL=redis://redis:6379/2
OBJECT_STORAGE_ENDPOINT=http://minio:9000
OBJECT_STORAGE_BUCKET=tm-web
SECRET_KEY=change-me
ENCRYPTION_MASTER_KEY=change-me
ANTHROPIC_API_KEY=
```

生产必须：

- 不把真实密钥写入 `.env` 提交。
- 使用 Docker secrets / 云平台 secrets。
- HTTPS。
- 数据库备份。
- Redis 持久化策略。
- MinIO/S3 生命周期策略。

---

## 12. Agent 并行重构迁移计划

这里的“agent 并行”指把重构迁移拆成多个可并行执行的工作流/子代理任务，每个代理负责一个边界清晰的子系统，最后由架构代理集成。

### 12.1 总体并行策略

```text
Phase 0: 冻结需求与建立迁移基线
Phase 1: 并行深挖旧系统并建立领域模型
Phase 2: 并行搭建 Web 基础设施
Phase 3: 并行迁移核心业务能力
Phase 4: 集成 Agent / Tool / Skill / Prompt
Phase 5: 上线验证、性能、安全、可运维
Phase 6: 灰度迁移用户数据与正式发布
```

每个阶段都应由“实现代理 + 审查代理 + 测试代理”组成，避免单代理盲区。

### 12.2 Phase 0：迁移基线

目标：建立可重复、隔离、可测试的迁移环境。

并行代理：

1. `repo-setup-agent`
   - 创建 Web 项目结构。
   - 添加 Docker Compose。
   - 配置 Python/Node 隔离环境。
   - 添加 `.env.example`。

2. `legacy-inventory-agent`
   - 继续补全旧项目功能清单。
   - 忽略 `1.4.6-天命` 历史目录，除非做对比。
   - 输出模块到 Web 能力映射。

3. `database-design-agent`
   - 建立初版 ERD。
   - 编写 Alembic migration。
   - 设计 `jsonb` 与强类型表边界。

4. `testing-infra-agent`
   - 配置 pytest、Playwright、测试数据库。
   - 建立不污染系统环境的测试脚本。

验收：

- `docker compose up` 可启动 postgres/redis/minio/api/web。
- API health check 通过。
- Alembic migration 可运行。
- 前端首页可访问。
- 测试环境不写系统目录。

### 12.3 Phase 1：领域模型迁移

并行代理：

1. `project-model-agent`
   - 迁移用户、项目、项目成员、项目设置。
   - 对应旧 `ProjectManager`、`CurrentChapterPersistenceService`。

2. `design-model-agent`
   - 迁移世界观、角色、势力、地点、剧情、素材。
   - 对应 `BusinessDataBase` 和各 Design model。

3. `generate-model-agent`
   - 迁移大纲、分卷、章节规划、蓝图、章节元数据。

4. `prompt-model-agent`
   - 迁移 Prompt 分类、内置模板、用户模板、版本测试。

5. `ai-config-agent`
   - 迁移 Provider、Model、API Key metadata、限流配置。

6. `legacy-import-agent`
   - 编写从旧 `Storage/` JSON/MD 导入 PostgreSQL/对象存储的工具。

验收：

- 核心表 migration 完成。
- CRUD API 基本可用。
- 旧 `Storage/Projects/默认项目` 样本可导入。
- Prompt 内置模板可同步。

### 12.4 Phase 2：任务系统与事件系统

并行代理：

1. `celery-core-agent`
   - Celery app、队列、worker、retry、cancel 基础。

2. `event-stream-agent`
   - Redis Streams + PostgreSQL event 落库。
   - FastAPI SSE。

3. `task-ui-agent`
   - Next.js 任务中心。
   - 实时进度、取消、重试。

4. `observability-agent`
   - 日志、trace id、request id、usage metrics。

验收：

- 创建测试任务后，前端可看到实时进度。
- 取消任务可生效。
- 失败任务可重试。
- 事件同时写 Redis 与 PostgreSQL。

### 12.5 Phase 3：Prompt / Skill / LLM Provider

并行代理：

1. `provider-runtime-agent`
   - Anthropic/OpenAI-compatible/Google/custom endpoint provider 抽象。
   - streaming 与 non-streaming。

2. `prompt-render-agent`
   - 迁移 `PromptLibrary`、PromptProvider、题材 Spec。
   - 实现模板渲染与变量预览。

3. `prompt-test-agent`
   - Prompt 版本测试 Celery task。
   - 多模型对比、评分、记录输出。

4. `rate-limit-agent`
   - Redis RPM/TPM/concurrency 限流。
   - API key 轮换与冷却。

5. `secret-agent`
   - 密钥加密和 secret reference。
   - 禁止明文回退。

验收：

- 可配置 Provider 和模型。
- 可测试 endpoint。
- Prompt 模板可编辑、渲染、测试。
- streaming 输出可在前端显示。
- 限流在多 worker 下共享。

### 12.6 Phase 4：Design / Generate 业务迁移

并行代理：

1. `design-crud-agent`
   - 设计实体 CRUD 与分类树。

2. `single-generation-agent`
   - 单条实体 AI 生成。
   - 保留 `AIGenerationConfig` 抽象。

3. `batch-generation-agent`
   - 批量生成、去重、熔断、checkpoint、取消。

4. `outline-volume-agent`
   - 大纲与分卷设计生成。

5. `chapter-plan-agent`
   - 章节规划与章节 ID 系统分配。

6. `blueprint-agent`
   - 蓝图生成、批量蓝图、ChapterId 绑定。

验收：

- 设计工作台可创建、编辑、批量生成实体。
- 大纲、分卷、章节规划、蓝图可生成。
- 批量任务支持进度、取消、失败续跑。
- 模型输出不能覆盖系统分配字段。

### 12.7 Phase 5：ProjectData / Context / Validation / Index

并行代理：

1. `context-agent`
   - 迁移 `GuideContextService`、`ContentGuide`、`ContextIds`。

2. `fact-snapshot-agent`
   - 迁移 FactSnapshot、追踪账本、实体状态。

3. `package-agent`
   - 打包服务、历史版本、manifest。

4. `validation-agent`
   - 统一校验、GenerationGate、CHANGES 协议。

5. `index-agent`
   - 关键词索引、chapter chunk、embedding、pgvector。

6. `chapter-storage-agent`
   - 章节正文对象存储、版本历史、hash、回滚。

验收：

- 可为章节构建 ContentContext。
- 可生成/校验 FactSnapshot。
- 打包前能检测模块变更。
- CHANGES 协议能解析、校验、失败返回原因。
- 向量召回可用。

### 12.8 Phase 6：正文生成与 AutoRewrite

并行代理：

1. `writer-pipeline-agent`
   - 迁移 `WriterPlugin.GenerateChapter` 为 Celery pipeline。

2. `auto-rewrite-agent`
   - 迁移 `AutoRewriteEngine`。
   - 失败重试、人工介入提示。

3. `content-callback-agent`
   - 迁移 `ContentGenerationCallback`。
   - 保存、WAL、tracking、summary、index。

4. `chapter-editor-agent`
   - 章节编辑器、diff、保存前校验。

5. `generation-ui-agent`
   - 正文生成任务页、实时输出、phase、最终结果。

验收：

- Web 触发章节生成后，用户可离开页面，任务后台继续。
- 回来后可查看任务状态、事件、章节正文。
- 失败可看到明确原因。
- 取消可在安全点停止。
- 保存后索引和摘要更新。

### 12.9 Phase 7：Agent Tool Runtime

并行代理：

1. `tool-registry-agent`
   - 工具注册表：name、description、input_schema、permission_policy。

2. `agent-loop-agent`
   - Agent run loop。
   - 原生 tool calling + XML fallback。

3. `tool-preview-confirm-agent`
   - preview/confirm/rollback 两阶段协议。

4. `agent-ui-agent`
   - Agent 控制台、工具调用 trace、确认弹窗。

5. `managed-agent-reference-agent`
   - 评估是否接入 Anthropic Managed Agents 或仅参考其事件模型。

验收：

- Agent 可调用查询类工具。
- Agent 可发起生成任务。
- 写操作需要确认。
- 工具调用完整记录。
- XML fallback 可通过测试。

### 12.10 Phase 8：上线、安全、运维

并行代理：

1. `security-agent`
   - 权限检查、路径安全、密钥安全、prompt injection 风险控制。

2. `performance-agent`
   - 任务吞吐、Redis stream 清理、PostgreSQL 索引、pgvector 性能。

3. `deployment-agent`
   - Docker Compose 生产配置、Nginx、HTTPS、备份。

4. `ci-agent`
   - GitHub Actions / CI。
   - 单元测试、集成测试、前端 e2e、镜像构建。

5. `runbook-agent`
   - 运维文档、故障恢复、数据备份、升级流程。

验收：

- 最小生产环境可部署。
- 有备份恢复流程。
- 有日志和指标。
- 有安全检查。
- 有 CI。

---

## 13. 迁移优先级路线图

### MVP 1：可登录 + 项目 + Prompt + 任务系统

目标：建立 Web 产品骨架。

交付：

- 登录注册
- 项目 CRUD
- Prompt 管理
- Provider 管理
- Celery 任务中心
- SSE 进度
- Docker Compose

### MVP 2：设计实体 + 单条/批量生成

目标：迁移设计和基础生成。

交付：

- 角色/地点/势力/剧情/世界观 CRUD
- AI 单条生成
- 批量生成
- Prompt 版本测试

### MVP 3：大纲/分卷/章节/蓝图

目标：迁移生成规划链路。

交付：

- 大纲
- 分卷设计
- 章节规划
- 蓝图
- 一键生成基础流程

### MVP 4：上下文/打包/校验/索引

目标：保留项目质量核心。

交付：

- ContentGuide
- ContextIds
- FactSnapshot
- ChangeDetection
- 打包
- 校验
- 关键词索引
- embedding 索引

### MVP 5：正文生成 + 后台长任务

目标：实现 Web 化核心优势。

交付：

- 章节正文生成
- AutoRewrite
- GenerationGate
- ContentGenerationCallback
- 章节编辑器
- 后台持续运行
- 任务恢复/查看

### MVP 6：Agent 控制台 + 工具调用完整保留

目标：恢复桌面版 agent 能力并 Web 化增强。

交付：

- Agent run
- Tool registry
- 原生 tool calling
- XML fallback
- preview/confirm/rollback
- 工具调用 trace

### Production 1：可上线

目标：开放给多用户使用。

交付：

- 安全加固
- 限流
- 用量统计
- 备份恢复
- 管理后台
- CI/CD
- 监控日志
- 灰度发布

---

## 14. 关键风险与应对

### 14.1 业务复杂度风险

风险：旧项目功能大，直接重写容易遗漏。

应对：

- 每个模块先做 legacy inventory。
- 建立“旧功能 → 新 API → 新 UI → 测试”的追踪矩阵。
- 不允许未建测试就关闭迁移项。

### 14.2 数据一致性风险

风险：旧文件系统与新数据库语义不一致。

应对：

- 先做 legacy import dry-run。
- 保留 `payload_json` 兼容字段。
- 迁移后做一致性校验报告。

### 14.3 长任务可靠性风险

风险：LLM 任务长、贵、容易中断。

应对：

- Celery checkpoint。
- Redis cancel flag。
- 任务事件持久化。
- 幂等保存。
- 章节级锁。
- 失败可重试/续跑。

### 14.4 多用户安全风险

风险：Agent 工具可能越权读写。

应对：

- 所有工具执行都带 user_id/project_id scope。
- Workspace 工具禁止系统任意路径。
- 写操作 preview/confirm。
- 工具调用审计落库。

### 14.5 密钥安全风险

风险：旧 DPAPI 不适合服务端。

应对：

- KMS/Vault/envelope encryption。
- 不存明文。
- 不把 key 放 prompt、日志、事件 payload。
- API Key 只在 worker 调用 provider 时解密。

### 14.6 Prompt / Skill 遗漏风险

风险：内置模板是核心能力，漏迁会损伤产品。

应对：

- 全量导入 `built_in_templates` 和题材 Spec。
- Prompt 模板做快照版本。
- Prompt render 做测试。

### 14.7 成本失控风险

风险：多用户后台任务可能消耗大量 token。

应对：

- 用户额度。
- 项目额度。
- 单任务 token 上限。
- Provider key 限流。
- 用量统计。
- 后台任务队列优先级。

---

## 15. 建议的验收清单

### 功能完整性

- [ ] 用户可登录。
- [ ] 用户只能看到自己的项目。
- [ ] 可创建小说项目。
- [ ] 可管理 AI Provider/Model/API Key。
- [ ] 可管理内置和用户 Prompt。
- [ ] 可做 Prompt 版本测试。
- [ ] 可创建/编辑设计实体。
- [ ] 可单条生成实体。
- [ ] 可批量生成实体。
- [ ] 可生成大纲。
- [ ] 可生成分卷设计。
- [ ] 可生成章节规划。
- [ ] 可生成蓝图。
- [ ] 可打包 ContentGuide。
- [ ] 可校验 ContextIds。
- [ ] 可生成 FactSnapshot。
- [ ] 可执行一致性校验。
- [ ] 可生成正文。
- [ ] 可自动重写。
- [ ] 可保存章节。
- [ ] 可编辑章节。
- [ ] 可构建索引。
- [ ] 可执行 Agent run。
- [ ] Agent 可调用工具。
- [ ] 写操作可 preview/confirm/rollback。
- [ ] XML fallback 可用。

### 长任务

- [ ] 所有长任务都有 job_id。
- [ ] 前端可实时查看进度。
- [ ] 用户离开页面后任务继续。
- [ ] 用户回来后可继续查看结果。
- [ ] 可取消任务。
- [ ] 可重试失败任务。
- [ ] 可查看失败原因。

### 上线

- [ ] Docker Compose 可启动。
- [ ] 数据库 migration 可运行。
- [ ] 有 `.env.example`。
- [ ] 有备份脚本。
- [ ] 有日志。
- [ ] 有监控。
- [ ] 有 CI。
- [ ] 有安全检查。

### 隔离构建测试

- [ ] 不使用系统 Python 包。
- [ ] 不使用系统 Node 依赖。
- [ ] 测试数据库独立。
- [ ] 测试对象存储独立。
- [ ] 旧 WPF 构建使用隔离 NuGet cache。
- [ ] 不在主源码树直接运行旧 WPF GUI。

---

## 16. 最终建议

1. 不建议在旧 WPF 项目内“补 WebView”或做半桌面半 Web 改造。应新建 Web 后端/前端，用旧项目做领域逻辑参考和迁移来源。
2. 不建议先做漂亮前端。应优先打通数据库、任务系统、Prompt、Provider、事件流。
3. 不建议把长任务放 FastAPI 同步请求内。必须全部进入 Celery。
4. 不建议把章节正文、历史快照等大文本全部塞 Redis。Redis 只做缓存和事件。
5. 不建议丢弃 `ContextGuide`、`FactSnapshot`、`GenerationGate`、`CHANGES` 协议。这些是项目质量核心。
6. 不建议丢弃 `PromptToolFallback`。多 Provider Web 化后仍需要兼容不支持原生 tool calling 的模型。
7. 不建议让 Agent 直接写数据库。Agent 应调用受控工具，工具在后端服务层执行权限检查、预览、确认和事务。
8. 首版应以账号隔离上线，表结构预留团队协作。
9. 开发和测试必须通过 Docker / venv / pnpm / 临时数据库 / 隔离对象存储进行，避免污染系统环境。具体要求：
   - Python 依赖安装到项目 `venv`、容器镜像或 CI 隔离环境内，不使用全局 `pip` 安装业务依赖。
   - Node 依赖使用项目内 `pnpm` 管理，安装到项目目录，不使用全局 `npm` / `yarn` 安装业务依赖。
   - PostgreSQL、Redis、MinIO 等基础设施优先通过 `docker compose` 启动，测试使用独立数据库、独立 Redis database 或独立 key prefix、独立对象存储 bucket。
   - 测试数据、迁移样本、生成产物和临时文件不得写入系统目录、用户真实配置目录、旧项目真实 `Storage/` 目录或生产服务。
   - 临时文件写入项目 `.tmp/`、容器 volume、测试专用目录，或系统临时目录中的项目专属子目录，并保证可清理、可复现。
   - 除非用户明确确认，不执行会修改系统配置、全局包、证书、真实数据库、真实对象存储或真实用户数据的命令。
10. 推荐按 MVP 逐步交付，不要一次性重写全部功能后再验证。

---

## 17. 下一步可执行事项

建议下一步按顺序做：

1. 新建 Web 项目骨架：FastAPI、Next.js、Celery、Docker Compose。
2. 建立 PostgreSQL schema 和 Alembic。
3. 实现用户/项目/Prompt/Provider 基础 API。
4. 实现 Redis Streams 任务事件系统。
5. 编写旧 `Storage/` 导入工具。
6. 迁移 PromptService 与内置模板。
7. 迁移 AIGenerationConfig 抽象。
8. 迁移单条生成与批量生成。
9. 迁移 ContentGuide / FactSnapshot / GenerationGate。
10. 最后迁移正文生成与 Agent 工具调用。
