@echo off
chcp 65001 >nul
cd /d "%~dp0"
python -m pip install pywinauto pystray pillow
if errorlevel 1 (
    pause
    exit /b
)
start "" pythonw preset_access.pyw
