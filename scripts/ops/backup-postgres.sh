#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ENV_FILE="${1:-${ROOT_DIR}/.env.prod}"

if [[ -f "${ENV_FILE}" ]]; then
  set -a
  # shellcheck disable=SC1090
  source "${ENV_FILE}"
  set +a
fi

: "${DATABASE_URL:?DATABASE_URL is required}"
BACKUP_DIR="${TM_BACKUP_DIR:-${ROOT_DIR}/backups}"
mkdir -p "${BACKUP_DIR}"

STAMP="$(date +%Y%m%d-%H%M%S)"
OUTPUT="${BACKUP_DIR}/postgres-${STAMP}.dump"

pg_dump --format=custom --no-owner --no-acl --file "${OUTPUT}" "${DATABASE_URL}"
printf 'PostgreSQL backup written to %s\n' "${OUTPUT}"
