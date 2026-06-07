@echo off
setlocal
cd /d "%~dp0\.."

where py >nul 2>nul
if %ERRORLEVEL%==0 (
    set PYTHON_CMD=py
) else (
    set PYTHON_CMD=python
)

%PYTHON_CMD% -m pip install --upgrade pip
%PYTHON_CMD% -m pip install -r requirements-build.txt
%PYTHON_CMD% -m PyInstaller --noconfirm --clean --windowed ^
  --name GrandShipyardPuzzleOptimizer ^
  --add-data "samples;samples" ^
  --add-data "docs;docs" ^
  gui.py

echo.
echo Build finished. Run dist\GrandShipyardPuzzleOptimizer\GrandShipyardPuzzleOptimizer.exe
pause
