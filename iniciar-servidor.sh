#!/bin/sh
set -eu
cd "$(dirname "$0")"
export NUCLEO_MODELO_CATALOGO=${NUCLEO_MODELO_CATALOGO-qwen2.5:1.5b}
if [ "$#" -gt 0 ]; then
 case "$1" in
  inventario|ensayo|proyectos) scope=$1; shift; set -- --compartir "$scope" "$@" ;;
 esac
fi
exec python3 -X utf8 nucleo.py --port 18922 --inventario --inicio inventario "$@"
