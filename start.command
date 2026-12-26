#!/bin/bash
# Doble clic en macOS para arrancar Entre Viches.
cd "$(dirname "$0")" || exit 1

fail() { echo; echo "ERROR: $1"; read -r -p "Pulsa Enter para cerrar..."; exit 1; }

ready() { [ -x .venv/bin/python ] && cmp -s requirements.txt .venv/installed.txt \
    && .venv/bin/python -c "import fastapi, uvicorn, websockets" 2>/dev/null; }

if ! ready; then
    PYTHON=""
    for candidate in python3.13 python3.12 python3.11 python3 \
        /opt/homebrew/bin/python3 /usr/local/bin/python3; do
        if "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
            PYTHON="$candidate"
            break
        fi
    done
    [ -n "$PYTHON" ] || fail "Se necesita Python 3.11 o superior (https://www.python.org/downloads/)."
    echo "Primera instalación (necesita Internet una sola vez)..."
    "$PYTHON" -m venv --clear .venv || fail "No se pudo crear el entorno."
    .venv/bin/python -m pip install -r requirements.txt || fail "No se pudieron instalar las dependencias."
    cp requirements.txt .venv/installed.txt
fi

# caffeinate evita que el Mac entre en reposo mientras el servidor está abierto.
if command -v caffeinate >/dev/null; then
    caffeinate -is .venv/bin/python -m app "$@"
else
    .venv/bin/python -m app "$@"
fi
status=$?
[ $status -eq 0 ] || [ $status -eq 130 ] || fail "El servidor se detuvo (código $status)."
