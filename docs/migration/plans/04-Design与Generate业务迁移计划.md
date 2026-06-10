# Phase 4：Design 与 Generate 业务迁移计划

## 目标

迁移旧系统小说设计与生成工作台，覆盖世界观、角色、势力、地点、剧情、素材、大纲、分卷、章节规划、蓝图和批量生成入口。

## 旧系统参考

- `Services/Modules/ProjectData/Models/Common/BusinessDataBase.cs`
- `Services/Modules/ProjectData/Implementations/Guides/GuideContextService.cs`
- `Services/Modules/ProjectData/Implementations/Generation/GeneratedContentService.cs`
- `Modules/AIAssistant/PromptTools/*`
- `Modules/AIAssistant/WriterPlugin/*`

## Design 范围

实体：

- 世界规则：`world_rules`
- 角色：`characters`
- 势力：`factions`
- 地点：`locations`
- 剧情规则：`plot_rules`
- 创作素材：`creative_materials`
- 模块分类：`module_categories`

能力：

- CRUD。
- 分类与标签。
- 列表筛选。
- AI 辅助生成。
- 批量导入。
- payload_json 兼容旧复杂字段。

## Generate 范围

实体：

- `outlines`
- `volume_designs`
- `chapter_plans`
- `blueprints`
- `generated_chapters`
- `chapter_versions`

能力：

- 生成大纲。
- 生成分卷设计。
- 生成章节规划。
- 生成短篇 / 长篇蓝图。
- 批量生成章节任务。
- 生成结果写入对象存储与数据库 metadata。

## API 范围

建议按项目作用域组织：

```text
/api/projects/{project_id}/design/world-rules
/api/projects/{project_id}/design/characters
/api/projects/{project_id}/design/factions
/api/projects/{project_id}/design/locations
/api/projects/{project_id}/design/plot-rules
/api/projects/{project_id}/materials
/api/projects/{project_id}/generate/outlines
/api/projects/{project_id}/generate/volumes
/api/projects/{project_id}/generate/chapter-plans
/api/projects/{project_id}/generate/blueprints
/api/projects/{project_id}/chapters
```

所有接口必须校验 `user_id` 与 `project_id` 作用域。

## 前端范围

已有入口：

- `/projects`
- `/projects/[projectId]`
- `/projects/[projectId]/design`
- `/projects/[projectId]/generate`
- `/projects/[projectId]/chapters`
- `/projects/[projectId]/chapters/[chapterId]`

后续任务：

- 设计实体列表与编辑表单。
- 生成工作流向导。
- 大纲 / 分卷 / 章节规划视图。
- 批量生成任务入口。
- 章节元数据与版本列表。

## 实施步骤

1. 建立 Design API 与 schema。
2. 建立 Generate API 与 schema。
3. 接入 Prompt / Provider runtime 发起生成任务。
4. 将生成请求派发到 Celery。
5. 生成结果写入 PostgreSQL 与对象存储。
6. 前端页面接入真实接口。
7. 增加旧 Storage 导入后的实体核对视图。

## 并行代理拆分

- `design-api-agent`：设计实体 CRUD 与查询。
- `generate-api-agent`：大纲、分卷、章节规划、蓝图 API。
- `generate-worker-agent`：Celery 生成任务和结果保存。
- `project-ui-agent`：项目工作台页面接入。
- `chapter-ui-agent`：章节列表、详情、版本视图。

## 验收清单

- [x] 可创建项目并维护设计实体。
- [x] 可基于 Prompt 发起大纲 / 蓝图生成任务。
- [x] 生成任务进入 Celery 而非 FastAPI 同步执行。
- [x] 生成结果可在前端查看。
- [x] 章节正文不直接塞入普通行字段，使用对象存储 key 管理。
- [x] 用户不能访问其他用户项目的设计和生成数据。
- [x] 后端测试、前端构建与 Alembic 空库升级验证通过。
