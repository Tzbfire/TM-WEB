# Web 化迁移总计划目录清单

> 来源：`tianming-novel-ai-writer-web-migration-plan.md`。本目录将原完整迁移手册拆成阶段化执行计划，便于多 agent 并行开发、验收和追踪。

## 总体目标

将旧 `.NET 8 + WPF` 桌面端 AI 小说创作系统迁移为可上线、多用户、后台长任务可持续运行的 Web 产品。

已确认技术选型：

- 前端：`Next.js + TypeScript`
- 后端：`FastAPI + Celery`
- 数据库：`PostgreSQL`
- 缓存 / 队列 / 事件：`Redis`
- 部署：优先 `Docker Compose`
- 多用户：首版账号隔离
- 包管理：前端使用 `pnpm`
- 隔离要求：Python 使用 `.venv` / 容器 venv，Node 使用 pnpm，基础设施使用 Docker Compose，测试数据不得污染系统环境或旧项目真实 `Storage/`

## 阶段计划目录

| 阶段 | 文档 | 目标 | 状态 |
| --- | --- | --- | --- |
| Phase 0 | [00-迁移基线与基础设施计划](./00-迁移基线与基础设施计划.md) | 建立仓库结构、隔离环境、Docker Compose、基础 CI 和开发规范 | 已完成 |
| Phase 1 | [01-领域模型与数据库迁移计划](./01-领域模型与数据库迁移计划.md) | 建立 PostgreSQL schema、Alembic、旧 Storage 导入基础 | 已完成 |
| Phase 2 | [02-任务系统与事件流计划](./02-任务系统与事件流计划.md) | 打通 Celery、Redis Streams、SSE、任务中心 | 已完成 |
| Phase 3 | [03-Prompt-Skill-Provider迁移计划](./03-Prompt-Skill-Provider迁移计划.md) | 迁移 Prompt/Skill，建立多 Provider LLM runtime | 已完成 |
| Phase 4 | [04-Design与Generate业务迁移计划](./04-Design与Generate业务迁移计划.md) | 迁移设计实体、大纲、分卷、章节规划、蓝图和批量生成 | 已完成 |
| Phase 5 | [05-上下文打包校验索引计划](./05-上下文打包校验索引计划.md) | 迁移 ContentGuide、FactSnapshot、GenerationGate、索引 | 已完成 |
| Phase 6 | [06-正文生成与AutoRewrite计划](./06-正文生成与AutoRewrite计划.md) | 迁移 WriterPlugin.GenerateChapter、AutoRewrite、章节保存 | 已完成 |
| Phase 7 | [07-Agent工具运行时计划](./07-Agent工具运行时计划.md) | 迁移 Agent run、Tool registry、XML fallback、preview/confirm | 已完成 |
| Phase 8 | [08-上线安全运维计划](./08-上线安全运维计划.md) | 安全加固、性能、部署、备份、CI/CD、灰度发布 | 已完成 |

## 推荐执行顺序

1. Phase 0 先补齐后端 / worker / infra 骨架。
2. Phase 1 建立数据库和导入基础，否则后续功能无主数据源。
3. Phase 2 打通后台长任务和事件流，这是 Web 化核心能力。
4. Phase 3 迁移 Prompt / Skill / Provider，使 AI 调用具备真实业务上下文。
5. Phase 4 到 Phase 6 逐步迁移小说生产链路。
6. Phase 7 恢复并增强 Agent / Tool 能力。
7. Phase 8 做上线级质量、安全和运维闭环。

## 并行开发规则

- 并行分析任务可使用只读子代理。
- 并行实现任务必须使用独立 worktree / 分支，主代理负责汇总、审查和合并。
- 不同代理不得并行修改同一文件。
- 修改公共 schema / API contract 前必须先同步设计。
- 每个阶段关闭前必须完成对应验收清单。

## 当前进度

已经完成并验证：

- `apps/web` Next.js 前端骨架。
- `pnpm` workspace 与锁文件。
- 前端页面入口、任务中心、Agent 控制台、API 类型、SSE hook。
- `pnpm --filter @tm-web/web build` 验证通过。
- FastAPI / Celery / Docker Compose 后端基础设施骨架。
- PostgreSQL / Redis / MinIO 本地编排。
- `.venv` 隔离脚本、API 测试脚本和前端构建脚本。
- Phase 1 SQLAlchemy 2 领域模型、Alembic 初始迁移与数据库 session dependency。
- 用户 / 项目基础 CRUD、`X-TM-User-Id` 开发期账号隔离、核心设计实体 CRUD。
- Prompt 内置模板幂等同步、AI Provider metadata 占位 API 与旧 `Storage/` dry-run 只读扫描。
- Phase 2 任务模型、Alembic 迁移、任务服务层与 Redis key prefix helper。
- Celery demo worker 可写入任务进度、生成事件、发布 Redis Stream，并支持取消与失败模拟。
- FastAPI `/api/tasks`、`/api/tasks/{job_id}/events` SSE、取消、重试与账号隔离。
- 前端 `/tasks` 已接入真实任务 API、SSE 事件、创建 demo 任务、取消与重试操作。
- Phase 3 内置 Prompt / Skill seed 扩展为核心 15 个 Prompt 与 3 个 Skill，并支持幂等同步。
- Phase 3 Provider runtime 已建立 `fake`、Claude、OpenAI-compatible adapter 抽象，支持 fake streaming、health check、API key 脱敏元数据与 usage records。
- Phase 3 Prompt 列表、详情、版本保存、测试运行、测试历史、Provider、Model、Usage 前端页面已接入真实 API。
- Phase 4 Design / Generate 数据模型与 Alembic 迁移已补齐 `outlines`、`volume_designs`、`chapter_plans`、`blueprints`、`generated_chapters`、`chapter_versions`。
- Phase 4 设计工作台 API 支持项目作用域 CRUD、搜索、分类与标签筛选；前端 `/projects/[projectId]/design` 已接入真实 API。
- Phase 4 Generate API 可创建大纲、分卷、章节规划、蓝图、章节生成后台任务，并派发到 Celery `run_generation_job`。
- Phase 4 worker 以确定性 `storage_key` / `content_hash` 写入生成结果 metadata 和章节版本 metadata，章节 API 不返回普通 `content` / `body` 字段。
- Phase 4 前端 `/projects/[projectId]/generate`、`/chapters`、`/chapters/[chapterId]` 已展示生成结果、章节 metadata 与版本历史。
- Phase 5 数据模型与 Alembic 迁移已补齐 `content_guides`、`context_packages`、`fact_snapshots`、`package_histories`、`validation_results`、`change_detection_records`、`index_items`、`chapter_chunks`、`embeddings`。
- Phase 5 上下文打包服务可生成可复用 `context_id`，事实快照支持版本递增，GenerationGate 可写入校验结果并阻止失败生成任务入队。
- Phase 5 索引重建已接入 Celery `run_index_rebuild_job`，worker 可生成 `index_items` 与 `chapter_chunks` metadata。
- Phase 5 前端 `/projects/[projectId]/context`、`/validation`、`/package` 已接入上下文包、事实快照、校验结果和索引重建入口。
- Phase 6 章节正文生成 API 已支持创建 `generate_chapter_body` 后台任务，FastAPI 只派发 Celery，不同步写入正文。
- Phase 6 worker 已支持章节正文确定性生成、Redis Stream chunk 事件、生成后 validation、usage 记录和章节版本 metadata 写入。
- Phase 6 AutoRewrite 已支持手动触发 `rewrite_chapter` 任务，记录源版本、rewrite type、diff metadata、usage，并追加章节版本。
- Phase 6 章节版本恢复已支持按历史版本更新当前 `storage_key` / `content_hash` / `payload_json` 指针，并保持账号隔离。
- Phase 6 前端 `/projects/[projectId]/chapters` 和 `/chapters/[chapterId]` 已接入生成正文、AutoRewrite、版本恢复和任务中心 SSE chunk 入口。
- Phase 7 Agent runtime 已补齐 `agent_runs`、`agent_messages`、`agent_events`、`tool_calls`、`tool_results` 持久化模型和 Alembic 迁移。
- Phase 7 Tool registry 首版支持 `project.summary`、`design.list`、`chapter.list`、`validation.list` 只读工具，以及 `design.create`、`design.update` preview/confirm 写工具。
- Phase 7 XML fallback 与 CHANGES payload 已转换为受控 tool call preview，非法 payload 只记录 warning，不直接写库。
- Phase 7 FastAPI 已接入 `/api/agent/runs`、SSE events、messages、cancel、confirm/reject，并由 worker 执行首轮只读分析。
- Phase 7 前端 `/agent` 已接入真实 Agent run API、SSE 事件、消息发送和 Tool call 确认 / 拒绝操作。
- Phase 8 已新增 `.env.prod.example`、生产配置安全检查和 `scripts/ops/check-production-config.sh`，可识别开发默认密钥、占位符和本地域名风险且不泄露敏感值。
- Phase 8 FastAPI 已新增 `/api/health/config` 与 `/api/health/ready`，聚合数据库、Redis、对象存储和配置安全检查。
- Phase 8 已补齐生产 Docker Compose、Nginx 反向代理、API / worker / web 生产镜像构建和健康检查配置。
- Phase 8 已新增 PostgreSQL 与对象存储备份恢复脚本，并补齐部署、备份恢复、回滚、安全清单、运维排障和事故响应 runbook。
- Phase 8 已新增 GitHub Actions CI，覆盖后端测试、前端构建、Alembic 空库升级、生产 Compose 配置解析和生产示例配置风险检测。
- `scripts/test/run-api-tests.sh`、`scripts/test/run-web-tests.sh` 与 Alembic 空库升级验证通过。
