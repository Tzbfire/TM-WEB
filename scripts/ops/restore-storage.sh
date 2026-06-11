#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SOURCE_DIR="${1:-}"
ENV_FILE="${2:-${ROOT_DIR}/.env.prod}"

if ! command -v aws >/dev/null 2>&1; then
  echo "aws CLI is required for object storage restore" >&2
  exit 2
fi
if [[ -z "${SOURCE_DIR}" ]]; then
  echo "Usage: $0 <storage-backup-dir> [env-file]" >&2
  exit 2
fi
if [[ ! -d "${SOURCE_DIR}" ]]; then
  echo "Storage backup directory does not exist: ${SOURCE_DIR}" >&2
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

aws --endpoint-url "${S3_ENDPOINT_URL}" s3 sync "${SOURCE_DIR}" "s3://${S3_BUCKET}"
printf 'Object storage restored from %s\n' "${SOURCE_DIR}"
