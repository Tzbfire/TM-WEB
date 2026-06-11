# 回滚手册

## 回滚触发条件

- `/api/health/ready` 持续失败且无法在维护窗口内修复。
- 新版本导致任务无法创建、无法完成或事件流不可用。
- 章节正文、对象存储或 Agent 写工具审计出现异常。
- 发现生产配置误用开发密钥或敏感信息泄露风险。

## 上线前准备

1. 执行 PostgreSQL 备份。
2. 执行对象存储备份。
3. 记录当前镜像 tag、Git commit 和 `.env.prod` 配置版本。
4. 确认回滚目标版本的数据库迁移兼容性。

## 应用回滚

```bash
docker compose -f infra/docker-compose.yml -f infra/docker-compose.prod.yml stop api worker web
# 将镜像 tag 或代码版本切回上一稳定版本后：
docker compose -f infra/docker-compose.yml -f infra/docker-compose.prod.yml --env-file .env.prod up -d --build
```

回滚后立即检查：

```bash
curl -fsS http://localhost/api/health/ready
```

## 数据回滚

如果迁移或写入已污染数据，按顺序恢复：

1. 停止 `api` 和 `worker`。
2. 使用 `scripts/ops/restore-postgres.sh` 恢复上线前数据库备份。
3. 使用 `scripts/ops/restore-storage.sh` 恢复对象存储备份。
4. 启动服务并执行冒烟验证。

## 回滚后复盘

- 记录触发原因、影响项目、影响用户和时间线。
- 导出相关 `generation_events`、`agent_events`、Celery 日志和 API 日志。
- 确认日志中没有 API key、Prompt 大正文或章节正文。
- 修复后先在 staging 重新演练，再安排下一次上线。
