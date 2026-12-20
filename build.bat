@echo off
python -m pip install -r requirements.txt pyinstaller
python -m PyInstaller --noconfirm --onefile --windowed --name Fluid --icon assets\icon.ico --add-data "assets;assets" --paths app app\main.py
echo.
echo Done: dist\Fluid.exe
pause
