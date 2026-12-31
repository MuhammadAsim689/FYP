@echo off
REM One-time setup: Python environment, database with demo data, front-end packages.
cd /d "%~dp0"
set "PY="
py -3.12 -c "" >nul 2>nul && set "PY=py -3.12"
if not defined PY python -c "import sys; sys.exit(sys.version_info[:2] != (3, 12))" >nul 2>nul && set "PY=python"
if not defined PY (echo Python 3.12 is required: https://www.python.org/downloads/ & pause & exit /b 1)
where npm >nul 2>nul || (echo Node.js is required: https://nodejs.org/ & pause & exit /b 1)

cd backend
if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv || goto :fail
.venv\Scripts\python -m pip install -r requirements.txt || goto :fail
.venv\Scripts\python -m alembic upgrade head || goto :fail
.venv\Scripts\python seed.py || goto :fail
.venv\Scripts\python seed_extra.py || goto :fail
.venv\Scripts\python scripts\add_sample_internships.py || goto :fail
cd ..
call npm ci --no-audit --no-fund --prefer-offline --fetch-retries=5 || goto :fail

echo.
echo Setup finished. Run start-app.bat to start the application.
pause
exit /b 0

:fail
echo.
echo Setup failed. Read the message above.
pause
exit /b 1
