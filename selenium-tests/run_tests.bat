@echo off
REM Runs the 15 Selenium UI tests. Start the application first (start-app.bat or "npm run dev").
cd /d "%~dp0"
python -m pip install -r requirements.txt
python -m pytest -v
pause
