#!/usr/bin/env bash
# Point .venv's LightGBM at the libomp that scikit-learn bundles (ADR-015).
# The LightGBM macOS wheel only looks for libomp in Homebrew/MacPorts paths. This adds
# an rpath to the venv's lib_lightgbm.dylib (venv-only, no system install) and re-signs it.
# Idempotent; rerun after reinstalling lightgbm.
set -euo pipefail
cd "$(dirname "$0")/.."
SITE=$(.venv/bin/python -c "import sysconfig; print(sysconfig.get_paths()['purelib'])")
LIB="$SITE/lightgbm/lib/lib_lightgbm.dylib"
RPATH="@loader_path/../../sklearn/.dylibs"
test -f "$SITE/sklearn/.dylibs/libomp.dylib" || { echo "scikit-learn's libomp not found" >&2; exit 1; }
if ! otool -l "$LIB" | grep -q "path $RPATH "; then
  install_name_tool -add_rpath "$RPATH" "$LIB"
  codesign -f -s - "$LIB"
fi
.venv/bin/python -c "import lightgbm; print('lightgbm', lightgbm.__version__, 'loads')"
