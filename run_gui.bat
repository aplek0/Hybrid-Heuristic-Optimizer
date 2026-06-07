@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if %ERRORLEVEL%==0 (
    py gui.py
) else (
    python gui.py
)

if errorlevel 1 (
    echo.
    echo The app exited with an error. Check logs\app.log for details.
    pause
)
