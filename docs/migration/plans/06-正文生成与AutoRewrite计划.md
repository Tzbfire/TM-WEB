# Phase 6：正文生成与 AutoRewrite 计划

## 目标

迁移旧系统正文生成、流式输出、自动改写、章节保存和版本管理能力，形成可取消、可重试、可审计的章节生产链路。

## 旧系统参考

- `WriterPlugin.GenerateChapter`
- `AutoRewriteEngine`
- `ContentGenerationCallback`
- `GenerationProgressHub`
- `AIChunkBus`
- `GeneratedContentService`
- `ContentEditPlugin`

## 生成链路

推荐流程：

1. 用户在章节规划中选择待生成章节。
2. FastAPI 创建 `generation_jobs`。
3. Celery worker 加载项目、章节规划、上下文包、Prompt 与 Provider 配置。
4. Worker 通过 LLM runtime streaming 生成正文。
5. chunk 通过 Redis Stream 推送给前端。
6. 生成完成后进入校验与 AutoRewrite。
7. 正文写入对象存储，数据库保存 metadata、hash、版本和状态。
8. 生成事件、usage、错误和工具调用写入审计记录。

## 数据范围

- `generated_chapters`
- `chapter_versions`
- `generation_jobs`
- `generation_events`
- `usage_records`
- `validation_results`
- 对象存储正文文件

章节正文策略：

- 不把大段正文直接塞入普通数据库字段。
- 使用 object key + content hash + metadata。
- 每次生成或改写产生版本。
- 支持回滚到历史版本。

## AutoRewrite 范围

迁移能力：

- 文笔润色。
- 对话打磨。
- 场景渲染。
- 情感深化。
- 节奏调整。
- 文字精炼。
- 基于校验结果自动修复。

设计要求：

- AutoRewrite 是 Celery 子任务或生成任务阶段，不在 FastAPI 同步执行。
- 每次改写必须记录输入版本、输出版本、Prompt、模型、usage 和 diff metadata。
- 支持手动触发与生成后自动触发。

## API 范围

```text
POST /api/projects/{project_id}/chapters/{chapter_id}/generate
POST /api/projects/{project_id}/chapters/{chapter_id}/rewrite
GET /api/projects/{project_id}/chapters/{chapter_id}
GET /api/projects/{project_id}/chapters/{chapter_id}/versions
POST /api/projects/{project_id}/chapters/{chapter_id}/versions/{version_id}/restore
```

写操作必须检查用户和项目作用域。

## 前端范围

已有入口：

- `/projects/[projectId]/chapters`
- `/projects/[projectId]/chapters/[chapterId]`
- `/tasks`

后续任务：

- 章节编辑器接入真实正文读取。
- 生成按钮创建任务。
- 实时显示 streaming chunk。
- AutoRewrite 操作面板。
- 版本列表、版本对比、恢复版本。
- 校验结果联动展示。

## 实施步骤

1. 建立章节正文对象存储抽象。
2. 实现章节生成 Celery 任务。
3. 接入 streaming chunk 事件。
4. 实现 AutoRewrite 任务。
5. 保存章节版本和 usage 记录。
6. 前端章节编辑器接入真实 API。
7. 增加版本恢复与差异查看。

## 并行代理拆分

- `chapter-storage-agent`：正文对象存储、hash、版本 metadata。
- `chapter-generate-agent`：正文生成 Celery 链路。
- `autorewrite-agent`：AutoRewrite 任务与 Prompt 接入。
- `chapter-editor-agent`：章节编辑器、版本、diff UI。
- `chapter-validation-agent`：生成后校验与修复联动。

## 验收清单

- [x] 可从章节规划发起正文生成任务。
- [x] 正文生成过程可通过 SSE 实时查看 chunk。
- [x] 生成完成后正文写入对象存储 metadata。
- [x] 每次生成和改写产生章节版本。
- [x] AutoRewrite 可手动触发并记录 usage。
- [x] 用户不能访问其他用户项目的章节正文。
