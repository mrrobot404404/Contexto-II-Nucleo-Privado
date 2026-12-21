#!/bin/sh
# Uso desde la terminal de la PC o de Bala. Solo el enlace de inventarios usa la red privada.
set -eu
cd "$(dirname "$0")"
scope=${1:-inventario}
case "$scope" in
  inventario|ensayo|proyectos) ;;
  *) printf '%s\n' 'Elige inventario, ensayo o proyectos.' >&2; exit 2 ;;
esac
exec python3 -X utf8 inventario_pc.py --sin-abrir --compartir "$scope"
