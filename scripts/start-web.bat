@echo off
setlocal
cd /d "%~dp0..\server"
if not exist ".venv\Scripts\python.exe" (
  echo Run scripts\setup-server.bat first.
  exit /b 1
)
call .venv\Scripts\activate.bat
echo.
echo  Zone Intrusion Web App
echo  Open in browser: http://127.0.0.1:8765/
echo.
python run_server.py
endlocal
