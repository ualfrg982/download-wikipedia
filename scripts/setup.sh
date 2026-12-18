#!/usr/bin/env bash
# Crea .venv e instala el proyecto con dependencias de desarrollo.
set -euo pipefail
cd "$(dirname "$0")/.."

PY="${PYTHON:-python3}"
if ! "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)'; then
  echo "Se necesita Python >= 3.11 (libzim lo exige). Versión actual: $("$PY" --version)" >&2
  echo "Indica otro intérprete con:  PYTHON=python3.12 ./scripts/setup.sh" >&2
  exit 1
fi

"$PY" -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e ".[dev]"
echo
echo "Listo. Activa el entorno con:  source .venv/bin/activate"
