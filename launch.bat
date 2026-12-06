@echo off
rem Launch Imageflow with the project virtual environment.
rem Double-click this file, or create a shortcut to it.
setlocal
cd /d "%~dp0"

if exist "venv\Scripts\pythonw.exe" (
    start "" "venv\Scripts\pythonw.exe" "image_converter.py"
    exit /b 0
)

if exist "ImageFlow\Scripts\pythonw.exe" (
    start "" "ImageFlow\Scripts\pythonw.exe" "image_converter.py"
    exit /b 0
)

echo Virtual environment not found.
echo Create it first by following README.md (setup_venv.bat).
pause
exit /b 1
