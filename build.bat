@echo off
cd /d "%~dp0"
python -m pip install pywinauto pystray pillow pyinstaller
python -m PyInstaller --noconfirm --onedir --noconsole --name PresetAccess --icon icon.ico preset_access.pyw
echo.
echo Done: dist\PresetAccess\PresetAccess.exe
pause
