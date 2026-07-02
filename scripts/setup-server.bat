@echo off
setlocal

echo ========================================
echo  CCTV VMS Demo - Server Setup
echo ========================================

cd /d "%~dp0..\server"

where python >nul 2>&1
if errorlevel 1 (
  echo ERROR: Python not found. Install Python 3.10+ and add to PATH.
  exit /b 1
)

if not exist ".venv" (
  echo Creating virtual environment...
  python -m venv .venv
)

call .venv\Scripts\activate.bat
echo Installing dependencies...
pip install -r requirements.txt

echo.
echo Setup complete. Start the server with:
echo   cd server
echo   .venv\Scripts\activate
echo   python run_server.py
echo.

endlocal
