#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ENV_FILE="${1:-${ROOT_DIR}/.env.prod}"
PYTHON_BIN="${ROOT_DIR}/.venv/bin/python"

if [[ ! -x "${PYTHON_BIN}" ]]; then
  PYTHON_BIN="python"
fi

set -a
if [[ -f "${ENV_FILE}" ]]; then
  # shellcheck disable=SC1090
  source "${ENV_FILE}"
fi
set +a

TM_REQUIRE_PRODUCTION_SECRETS=true "${PYTHON_BIN}" - <<'PY'
import json
import sys
from tm_shared.config import Settings
from tm_shared.security import config_security_payload

payload = config_security_payload(Settings())
print(json.dumps(payload, ensure_ascii=False, indent=2))
if payload["risk_count"]:
    sys.exit(1)
PY
