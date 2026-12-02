@echo off
chcp 65001 >nul
cd /d "%~dp0"
set VENV=%USERPROFILE%\automatizaciones_venv\actualizaciones_siscom
python -m venv "%VENV%"
"%VENV%\Scripts\python.exe" -m pip install --upgrade pip
"%VENV%\Scripts\python.exe" -m pip install -r requirements.txt
echo.
echo Listo. Ahora usa menu.bat
pause
