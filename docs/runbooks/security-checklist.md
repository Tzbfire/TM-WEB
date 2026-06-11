# 安全检查清单

## 配置与密钥

- [ ] `.env.prod` 不提交到仓库。
- [ ] `.env.prod.example` 只包含占位符，不包含真实密钥。
- [ ] `scripts/ops/check-production-config.sh .env.prod` 通过。
- [ ] `DATABASE_URL`、S3 凭据、MinIO root 凭据均已替换为强随机值。
- [ ] `TM_ALLOWED_HOSTS` 和 `TM_API_CORS_ORIGINS` 只包含真实生产域名。

## 用户隔离

- [ ] 所有业务 API 通过 `X-TM-User-Id` 开发期账号隔离或后续认证上下文限定用户。
- [ ] 项目查询默认校验项目成员关系。
- [ ] 自动化测试覆盖跨用户不可读写项目和 Agent run。

## AI Provider 与 API key

- [ ] API key 只以 fingerprint、masked key、secret ref 形式保存。
- [ ] 前端响应不包含 `api_key` 原文。
- [ ] 日志、事件、Prompt payload 不写入 API key。
- [ ] Provider health check 和 usage 记录不泄露密钥。

## Agent / Tool 安全

- [ ] 写工具必须先生成 preview，等待 confirm 后才执行。
- [ ] reject 不执行写入。
- [ ] Tool call 和 Tool result 持久化审计。
- [ ] 模型输出 XML fallback / CHANGES 只转换为受控 tool call，不允许任意 SQL 或文件系统访问。

## 数据与日志

- [ ] 章节正文、大 Prompt、大上下文包通过对象存储或受控 metadata 引用，不直接进入常规 API 列表响应。
- [ ] Celery 和 API 日志只记录 job id、run id、状态和错误摘要。
- [ ] 旧项目 `Storage/` 只读导入，禁止写回真实旧目录。

## 发布前验证

- [ ] 后端测试通过。
- [ ] 前端构建通过。
- [ ] Alembic 空库升级通过。
- [ ] Docker Compose 生产配置可解析。
- [ ] 备份恢复演练完成。
