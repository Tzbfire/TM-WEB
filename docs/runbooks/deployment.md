# 上线部署手册

## 目标

本文档用于将 TM-WEB 以 Docker Compose 方式部署到单机或小型服务器环境。部署前必须完成配置检查、备份策略确认和健康检查验证。

## 前置条件

- 已安装 Docker 与 Docker Compose v2。
- 已准备域名、反向代理入口和 HTTPS 终止方案。
- 已确认 PostgreSQL、Redis、MinIO volume 持久化路径满足磁盘容量要求。
- 旧项目 `Storage/` 仅用于只读导入，不在生产环境写回。

## 配置步骤

1. 复制生产配置模板：

   ```bash
   cp .env.prod.example .env.prod
   ```

2. 修改 `.env.prod`：
   - 替换 `POSTGRES_PASSWORD`、`DATABASE_URL` 中的密码。
   - 替换 `S3_ACCESS_KEY_ID`、`S3_SECRET_ACCESS_KEY`、MinIO root 凭据。
   - 将 `TM_PUBLIC_BASE_URL`、`NEXT_PUBLIC_API_BASE_URL`、`TM_ALLOWED_HOSTS`、`TM_API_CORS_ORIGINS` 改为真实域名。
   - 保持 `TM_REQUIRE_PRODUCTION_SECRETS=true`。

3. 执行上线前配置检查：

   ```bash
   scripts/ops/check-production-config.sh .env.prod
   ```

   检查输出不得包含高风险项；输出不会展示原始密钥。

## 启动服务

```bash
docker compose -f infra/docker-compose.yml -f infra/docker-compose.prod.yml --env-file .env.prod up -d --build
```

生产覆盖文件会使用构建镜像、移除开发端口暴露和源码挂载，并通过 Nginx 将 `/api/` 转发到 API、其他请求转发到 Web。

## 健康检查

```bash
curl -fsS http://localhost/api/health
curl -fsS http://localhost/api/health/ready
curl -fsS http://localhost/api/health/config
```

`/api/health/ready` 必须包含 `database`、`redis`、`storage`、`config` 四项检查。若 `config` 失败，先修复 `.env.prod`，不要继续导入真实数据。

## 冒烟验证

1. 创建测试用户和测试项目。
2. 打开任务中心，创建 demo 任务并观察 SSE 进度。
3. 在测试项目中触发章节生成，确认任务完成后只返回 metadata，不在 API 响应中泄露正文。
4. 打开 Agent 控制台，创建 Agent run，验证写工具必须 preview/confirm 后才落库。

## 日志查看

```bash
docker compose -f infra/docker-compose.yml -f infra/docker-compose.prod.yml logs -f api worker web proxy
```

日志中不得记录 API key、Prompt 大正文、章节正文或用户隐私数据。
