# Phase 7：Agent 工具运行时计划

## 目标

迁移并增强旧系统 Agent、Tool、Skill、PromptToolFallback 和 XML fallback 能力，建立服务端可恢复、可审计、受权限约束的 Agent 运行时。

## 旧系统参考

- `Modules/AIAssistant/Agent/*`
- `WriterPlugin`
- `DataLookupPlugin`
- `DataEditPlugin`
- `ContentEditPlugin`
- `WorkspacePlugin`
- `SystemPlugin`
- `PromptToolFallback`
- XML fallback 工具协议
- CHANGES 协议

## 核心原则

- Agent run 是服务端运行单元，不是纯前端会话。
- 所有 tool 都是受控后端能力，模型不能直接访问数据库或任意文件系统。
- 写操作必须 preview / confirm 两阶段。
- 每个 tool call 必须带 `user_id`、`project_id` 或等价作用域。
- 所有 tool call、tool result、agent message、agent event 必须可审计。
- 长时间 Agent run 必须支持取消、恢复和错误记录。

## 数据模型范围

- `agent_runs`
- `agent_messages`
- `agent_events`
- `tool_calls`
- `tool_results`
- `skills`
- `usage_records`

## Tool 分类

### 只读工具

- 项目资料查询。
- 设计实体查询。
- 章节内容读取。
- Prompt / Skill 查询。
- 上下文包查询。
- 校验结果查询。

### 写入工具

- 创建或更新设计实体。
- 更新章节正文。
- 生成或修改 Prompt。
- 触发生成 / 改写 / 索引任务。
- 批量应用 CHANGES。

写入工具必须先返回 preview，等待用户确认后才能 apply。

### 系统工具

- 任务状态查询。
- 取消任务。
- 重试任务。
- 获取 provider health。

系统工具也必须受权限和作用域约束。

## Agent 运行时流程

1. 用户创建 Agent run。
2. FastAPI 保存 run、初始 message 和权限上下文。
3. Worker 或后台 runtime 执行模型调用。
4. 模型提出 tool call。
5. Tool registry 检查权限、参数、作用域。
6. 只读工具直接执行，写工具返回 preview。
7. 用户确认后写工具 apply。
8. 所有事件通过 Redis Stream / SSE 推送给前端。
9. Run 进入完成、失败或取消终态。

## API 范围

```text
POST /api/agent/runs
GET /api/agent/runs
GET /api/agent/runs/{run_id}
GET /api/agent/runs/{run_id}/events
POST /api/agent/runs/{run_id}/cancel
POST /api/agent/runs/{run_id}/messages
POST /api/agent/runs/{run_id}/tool-calls/{tool_call_id}/confirm
POST /api/agent/runs/{run_id}/tool-calls/{tool_call_id}/reject
```

## 前端范围

已有入口：

- `/agent`

后续任务：

- Agent run 列表和详情。
- 实时消息流与事件流。
- Tool call preview 卡片。
- Confirm / reject 操作。
- Tool result 展示。
- Agent run 取消与重试。

## 实施步骤

1. 设计 tool registry 和权限模型。
2. 实现 agent run 数据模型与 API。
3. 实现只读 tool。
4. 实现写 tool 的 preview / confirm 框架。
5. 接入 XML fallback 解析与 CHANGES 协议。
6. 将 Agent 事件接入 Redis Stream 和 SSE。
7. 前端 Agent 控制台接入真实运行时。

## 并行代理拆分

- `agent-runtime-agent`：Agent run、message、event 状态机。
- `tool-registry-agent`：工具注册、参数校验、权限约束。
- `preview-confirm-agent`：写工具 preview / confirm / apply。
- `xml-fallback-agent`：XML fallback 与 CHANGES 协议迁移。
- `agent-ui-agent`：Agent 控制台真实接入。

## 验收清单

- [ ] 可创建 Agent run 并接收实时事件。
- [ ] 只读 tool 能查询项目内数据。
- [ ] 写 tool 未确认前不会修改数据库或对象存储。
- [ ] Confirm 后写 tool 才 apply。
- [ ] Tool call 和 result 可审计。
- [ ] 用户不能通过 Agent 操作其他用户项目。
