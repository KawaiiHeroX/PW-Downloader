@echo off
setlocal
cd /d "%~dp0\.."

echo ============================================================
echo   Building pw-downloader.exe with PyInstaller
echo ============================================================

if not exist ".venv\Scripts\activate.bat" (
    echo [Setup] Creating virtual environment ^(.venv^)...
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create .venv. Make sure Python 3.10+ is on PATH.
        exit /b 1
    )
)

call ".venv\Scripts\activate.bat"

python -m pip install --upgrade pip >nul
python -m pip install -r requirements.txt pyinstaller

pyinstaller --noconfirm --clean --onefile --console ^
    --name pw-downloader ^
    --icon "assets\app.ico" ^
    --exclude-module tkinter ^
    --exclude-module PIL ^
    --exclude-module unittest ^
    --exclude-module pydoc ^
    --exclude-module doctest ^
    run.py

if errorlevel 1 (
    echo.
    echo [ERROR] PyInstaller build failed.
    exit /b 1
)

echo.
echo [OK] Build complete: dist\pw-downloader.exe
echo      Drop it anywhere and run it (helper binaries auto-download on first launch).
endlocal