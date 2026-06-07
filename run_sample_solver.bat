@echo off
setlocal
cd /d "%~dp0"

if not exist experiments mkdir experiments

where py >nul 2>nul
if %ERRORLEVEL%==0 (
    py main.py samples\sample_instance.json -o experiments\sample_cli_solution.json --format json -t 5 --seed 7
) else (
    python main.py samples\sample_instance.json -o experiments\sample_cli_solution.json --format json -t 5 --seed 7
)

echo.
echo Output: experiments\sample_cli_solution.json
pause
