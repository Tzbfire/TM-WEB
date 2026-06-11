# 备份与恢复手册

## 备份范围

- PostgreSQL：用户、项目、设计实体、任务、Agent 审计、章节版本 metadata。
- 对象存储：章节正文、上下文包、生成结果等大对象。
- Prompt / Skill seed：由仓库版本恢复，不需要单独备份。

## PostgreSQL 备份

```bash
scripts/ops/backup-postgres.sh .env.prod
```

脚本会读取 `DATABASE_URL` 和 `TM_BACKUP_DIR`，输出 `postgres-YYYYMMDD-HHMMSS.dump`。

## PostgreSQL 恢复

恢复前先停止 API 和 worker，避免写入竞争：

```bash
docker compose -f infra/docker-compose.yml -f infra/docker-compose.prod.yml stop api worker
scripts/ops/restore-postgres.sh /var/backups/tm-web/postgres-YYYYMMDD-HHMMSS.dump .env.prod
```

恢复使用 `pg_restore --clean --if-exists`，会覆盖目标数据库对象。执行前必须确认目标环境和备份文件。

## 对象存储备份

本地需要安装 `aws` CLI，脚本兼容 S3-compatible endpoint：

```bash
scripts/ops/backup-storage.sh .env.prod
```

脚本会将 `s3://$S3_BUCKET` 同步到 `TM_BACKUP_DIR/storage-YYYYMMDD-HHMMSS`。

## 对象存储恢复

```bash
scripts/ops/restore-storage.sh /var/backups/tm-web/storage-YYYYMMDD-HHMMSS .env.prod
```

恢复会将目录内容同步回 `s3://$S3_BUCKET`。

## 演练要求

- 每次正式上线前至少完成一次 PostgreSQL 和对象存储恢复演练。
- 恢复演练优先在 staging 环境执行。
- 演练后检查 `/api/health/ready`、任务中心、章节详情和 Agent 审计记录。

## 保留策略

默认 `TM_BACKUP_RETENTION_DAYS=14`。如需自动清理，可由外部 cron 调用备份脚本后清理超过保留期的备份文件。删除备份前必须确认已有异地副本。
