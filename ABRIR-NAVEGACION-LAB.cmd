@echo off
setlocal
cd /d "%~dp0"
if not exist "runtime-win64\python.exe" (
  echo Falta el runtime incluido. Extrae todo el paquete.
  pause
  exit /b 2
)
"runtime-win64\python.exe" -X utf8 inventario_pc.py --local --port 18928 --data datos-lab --modelo-catalogo qwen2.5:1.5b
if errorlevel 1 pause