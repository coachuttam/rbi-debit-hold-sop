#!/usr/bin/env bash
# Put ~/aml-pipeline on the .venv's import path with a .pth file (ADR-001).
# aml-pipeline has no pyproject, so it cannot be pip-installed; its code imports
# `src.*`, so the repo root is what goes on the path. Nothing is copied or edited there.
# Only src/mule_sop/_compat/pipeline.py may import `src.*`.
# aml-gnn-transfer is NOT linked: it is used from Colab only (notebooks/).
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PIPELINE_DIR="${AML_PIPELINE_DIR:-$HOME/aml-pipeline}"
PYTHON="$REPO_ROOT/.venv/bin/python"

[ -x "$PYTHON" ] || { echo "No .venv; create it first (see README/AGENTS.md)" >&2; exit 1; }
[ -d "$PIPELINE_DIR/src" ] || { echo "Not found: $PIPELINE_DIR/src" >&2; exit 1; }

SITE="$("$PYTHON" -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')"
echo "$PIPELINE_DIR" > "$SITE/aml_pipeline_link.pth"
echo "Linked $PIPELINE_DIR -> $SITE/aml_pipeline_link.pth"
