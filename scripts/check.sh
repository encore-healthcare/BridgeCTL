#!/bin/bash
# Modified by Encore Healthcare, 2026
# Local checks: byte-compile, ruff (syntax/undefined-name rules only), pytest.
# Uses .venv/bin/python if present, else python3. Needs ruff and pytest installed in that interpreter.
set -o errexit; set -o nounset; set -o pipefail
cd "$(dirname "$0")/.."
PY=python3
[ -x .venv/bin/python ] && PY=.venv/bin/python

"$PY" -m compileall -q Home.py start.py src tests
# general_helper.py:200 is an upstream F821 in unreachable code
"$PY" -m ruff check --select E9,F63,F7,F82 --per-file-ignores "src/lib/general_helper.py:F821" Home.py start.py src tests
"$PY" -m pytest -q tests
