#!/usr/bin/env bash
# Recreate the project virtual environment and reinstall dependencies.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$ROOT/.venv"

choose_python() {
    local candidate_path
    local candidates=(
        /usr/bin/python3.14
        /usr/bin/python3.13
        /usr/bin/python3.12
        /usr/bin/python3.11
        python3.14
        python3.13
        python3.12
        python3.11
        python3
    )

    for candidate_path in "${candidates[@]}"; do
        if [[ "$candidate_path" == /* ]]; then
            if [[ -x "$candidate_path" ]]; then
                printf '%s\n' "$candidate_path"
                return 0
            fi
            continue
        fi

        if command -v "$candidate_path" >/dev/null 2>&1; then
            candidate_path="$(command -v "$candidate_path")"
            case "$candidate_path" in
                "$VENV_DIR"/*)
                    continue
                    ;;
            esac
            printf '%s\n' "$candidate_path"
            return 0
        fi
    done
    return 1
}

PYTHON_BIN="$(choose_python)"

if [[ -z "$PYTHON_BIN" ]]; then
    echo "No suitable Python interpreter found." >&2
    exit 1
fi

echo "Using Python: $PYTHON_BIN"

if [[ -d "$VENV_DIR" ]]; then
    echo "Removing existing virtual environment: $VENV_DIR"
    rm -rf "$VENV_DIR"
fi

"$PYTHON_BIN" -m venv "$VENV_DIR"
source "$VENV_DIR/bin/activate"

python -m pip install --upgrade pip setuptools wheel
python -m pip install -r "$ROOT/requirements.txt"

echo "Verifying startup help..."
python "$ROOT/main.py" --help >/dev/null

echo "Environment reset complete. Activate it with: source $VENV_DIR/bin/activate"