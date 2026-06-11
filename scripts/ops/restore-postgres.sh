#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
BACKUP_FILE="${1:-}"
ENV_FILE="${2:-${ROOT_DIR}/.env.prod}"

if [[ -z "${BACKUP_FILE}" ]]; then
  echo "Usage: $0 <backup.dump> [env-file]" >&2
  exit 2
fi
if [[ ! -f "${BACKUP_FILE}" ]]; then
  echo "Backup file does not exist: ${BACKUP_FILE}" >&2
  exit 2
fi
if [[ -f "${ENV_FILE}" ]]; then
  set -a
  # shellcheck disable=SC1090
  source "${ENV_FILE}"
  set +a
fi

: "${DATABASE_URL:?DATABASE_URL is required}"

pg_restore --clean --if-exists --no-owner --no-acl --dbname "${DATABASE_URL}" "${BACKUP_FILE}"
printf 'PostgreSQL restored from %s\n' "${BACKUP_FILE}"
