#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "${ROOT_DIR}"

docker compose -f infra/docker-compose.yml -f infra/docker-compose.dev.yml logs -f "$@"
