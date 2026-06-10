#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "${ROOT_DIR}"

docker compose -f infra/docker-compose.yml exec -T postgres \
  psql -U "${POSTGRES_USER:-tm_web}" -d postgres \
  -c "DROP DATABASE IF EXISTS tm_web_test;" \
  -c "CREATE DATABASE tm_web_test;"

printf '测试数据库已重置：tm_web_test\n'
