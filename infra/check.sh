#!/usr/bin/env bash
set -euo pipefail
uv sync --locked
source .venv/bin/activate
ruff check .
ruff format --check .
mypy intelligence tests
python -m pytest -q
git ls-files -z | xargs -0 -r detect-secrets-hook
pip-audit --local
