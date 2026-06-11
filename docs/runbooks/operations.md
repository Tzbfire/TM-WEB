# 运维排障手册

## 健康检查入口

- `/api/health`：API 进程基础健康。
- `/api/health/db`：数据库连接。
- `/api/health/redis`：Redis 连接。
- `/api/health/storage`：对象存储 bucket。
- `/api/health/config`：生产配置安全检查，不返回敏感值。
- `/api/health/ready`：聚合就绪检查。

## 长任务追踪

1. 通过 `/api/tasks/{job_id}` 查看任务状态、phase、percent 和错误摘要。
2. 通过 `/api/tasks/{job_id}/events` 订阅 SSE，确认任务是否持续产出事件。
3. 通过 Celery worker 日志定位执行失败、取消或重试。
4. 对生成任务，检查 generation events、usage records 和章节版本 metadata。
5. 对 Agent run，检查 `/api/agent/runs/{run_id}` 的 messages、events、tool_calls、tool_results。

## 常见问题

### 任务卡在 queued

- 检查 Redis 和 Celery worker 是否存活。
- 检查 worker 是否使用同一 `CELERY_BROKER_URL`。
- 检查队列日志中是否有 import error 或配置错误。

### SSE 无事件

- 检查 Nginx 是否对 `/api/` 关闭 `proxy_buffering`。
- 检查 Redis Stream key prefix 是否一致。
- 检查浏览器请求是否带正确用户上下文。

### 对象存储失败

- 检查 `S3_ENDPOINT_URL`、bucket、access key、secret key。
- 执行 `/api/health/storage`。
- 检查 MinIO volume 是否持久化且容量充足。

## 日志脱敏原则

- 可记录：job id、run id、project id、状态、phase、错误摘要。
- 不可记录：API key、refresh token、Prompt 大正文、章节正文、用户隐私数据、完整 tool arguments 中的敏感字段。
