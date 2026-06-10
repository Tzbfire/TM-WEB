#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
VENV_DIR="${ROOT_DIR}/.venv"

if [[ ! -x "${VENV_DIR}/bin/python" ]]; then
  "${ROOT_DIR}/scripts/dev/bootstrap-python.sh"
fi

set -a
# shellcheck disable=SC1091
source "${ROOT_DIR}/.env.test.example"
set +a

cd "${ROOT_DIR}"
"${VENV_DIR}/bin/ruff" check services packages
"${VENV_DIR}/bin/mypy" services packages
"${VENV_DIR}/bin/pytest"
