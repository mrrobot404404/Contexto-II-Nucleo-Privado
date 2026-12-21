#!/bin/sh
set -eu
cd "$(dirname "$0")"
export NUCLEO_MODELO_CATALOGO=${NUCLEO_MODELO_CATALOGO-qwen2.5:1.5b}
exec python3 -X utf8 nucleo.py --port 18922 --inventario --reusar --abrir "$@"
