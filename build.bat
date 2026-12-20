@echo off
REM Gera dist\FluidOverlay.exe (nao precisa de Python na maquina de quem for usar)
python -m pip install -r requirements.txt pyinstaller
python -m PyInstaller --onefile --name FluidOverlay overlay\overlay.py
echo.
echo Pronto: dist\FluidOverlay.exe
pause
