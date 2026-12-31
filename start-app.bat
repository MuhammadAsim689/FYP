@echo off
REM Starts the whole app (backend on port 5000 + frontend on port 5173) in one window, then opens the browser.
REM Close the window to stop both. `npm run dev` does the same from a terminal.
cd /d "%~dp0"

if not exist "backend\.venv\Scripts\python.exe" (
    echo The application is not installed yet. Run setup.bat once, then start again.
    pause
    exit /b 1
)

start "AI-Based Student Performance Predictor (backend + frontend)" cmd /k "cd /d %~dp0 && npm run dev"

echo The app is starting. The browser opens in a few seconds; the login page waits for the server by itself.
timeout /t 8 >nul
start "" http://localhost:5173
