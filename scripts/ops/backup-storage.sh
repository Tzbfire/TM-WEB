#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ENV_FILE="${1:-${ROOT_DIR}/.env.prod}"

if ! command -v aws >/dev/null 2>&1; then
  echo "aws CLI is required for object storage backup" >&2
  exit 2
fi
if [[ -f "${ENV_FILE}" ]]; then
  set -a
  # shellcheck disable=SC1090
  source "${ENV_FILE}"
  set +a
fi

: "${S3_BUCKET:?S3_BUCKET is required}"
: "${S3_ENDPOINT_URL:?S3_ENDPOINT_URL is required}"
: "${S3_ACCESS_KEY_ID:?S3_ACCESS_KEY_ID is required}"
: "${S3_SECRET_ACCESS_KEY:?S3_SECRET_ACCESS_KEY is required}"

export AWS_ACCESS_KEY_ID="${S3_ACCESS_KEY_ID}"
export AWS_SECRET_ACCESS_KEY="${S3_SECRET_ACCESS_KEY}"
export AWS_DEFAULT_REGION="${S3_REGION:-us-east-1}"

BACKUP_DIR="${TM_BACKUP_DIR:-${ROOT_DIR}/backups}"
STAMP="$(date +%Y%m%d-%H%M%S)"
OUTPUT_DIR="${BACKUP_DIR}/storage-${STAMP}"
mkdir -p "${OUTPUT_DIR}"

aws --endpoint-url "${S3_ENDPOINT_URL}" s3 sync "s3://${S3_BUCKET}" "${OUTPUT_DIR}"
printf 'Object storage backup written to %s\n' "${OUTPUT_DIR}"
