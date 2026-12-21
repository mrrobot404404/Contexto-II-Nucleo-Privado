@echo off
setlocal
cd /d "%~dp0"
if exist "runtime-win64\python.exe" (
  "runtime-win64\python.exe" -X utf8 "nucleo.py" --abrir
  goto done
)
where py >nul 2>nul
if errorlevel 1 goto python
py -3 -X utf8 "nucleo.py" --abrir
goto done
:python
python -X utf8 "nucleo.py" --abrir
:done
if errorlevel 1 pause
