@echo off
setlocal
cd /d "%~dp0"
if not defined NUCLEO_MODELO_CATALOGO set "NUCLEO_MODELO_CATALOGO=qwen2.5:1.5b"
if exist "runtime-win64\python.exe" (
  "runtime-win64\python.exe" -X utf8 "nucleo.py" --port 18922 --inventario --reusar --abrir %*
  goto done
)
where py >nul 2>nul
if errorlevel 1 goto python
py -3 -X utf8 "nucleo.py" --port 18922 --inventario --reusar --abrir %*
goto done
:python
python -X utf8 "nucleo.py" --port 18922 --inventario --reusar --abrir %*
:done
if errorlevel 1 pause
