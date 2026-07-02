@echo off
setlocal

cd /d "%~dp0..\server"

if not exist ".venv\Scripts\python.exe" (
  echo Run scripts\setup-server.bat first.
  exit /b 1
)

call .venv\Scripts\activate.bat
python run_server.py

endlocal
