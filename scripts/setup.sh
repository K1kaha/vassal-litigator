#!/usr/bin/env bash

set -euo pipefail

PLUGIN_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WITH_DEV=0
if [[ "${1:-}" == "--with-dev" ]]; then
    WITH_DEV=1
elif [[ $# -gt 0 ]]; then
    echo "Usage: bash scripts/setup.sh [--with-dev]" >&2
    exit 2
fi

find_python() {
    local candidate
    for candidate in python3.12 python3.11 python3.10 python3; do
        if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c 'import sys; raise SystemExit(sys.version_info < (3, 10))'; then
            command -v "$candidate"
            return 0
        fi
    done
    return 1
}

PYTHON="$(find_python)" || {
    echo "Python 3.10+ is required. No packages were changed." >&2
    exit 1
}

REQUIREMENTS="$PLUGIN_ROOT/requirements.txt"
if [[ "$WITH_DEV" == 1 ]]; then
    REQUIREMENTS="$PLUGIN_ROOT/requirements-dev.txt"
fi

if command -v uv >/dev/null 2>&1; then
    if [[ ! -x "$PLUGIN_ROOT/.venv/bin/python" ]]; then
        uv venv --python "$PYTHON" "$PLUGIN_ROOT/.venv"
    fi
    uv pip install --python "$PLUGIN_ROOT/.venv/bin/python" -r "$REQUIREMENTS"
else
    "$PYTHON" -m venv "$PLUGIN_ROOT/.venv"
    "$PLUGIN_ROOT/.venv/bin/python" -m pip install -r "$REQUIREMENTS"
fi

"$PLUGIN_ROOT/.venv/bin/python" "$PLUGIN_ROOT/scripts/check_dependencies.py" --strict
printf '\nLocal environment: %s\n' "$PLUGIN_ROOT/.venv"
printf 'No global Python packages or system packages were installed.\n'
