@echo off
chcp 65001 >nul
cd /d "%~dp0"
set VENV=%USERPROFILE%\automatizaciones_venv\cuentas_nuevas_regional_a
if not exist "%VENV%\Scripts\activate.bat" (
  echo No encuentro el entorno de Python. Corre primero instalar.bat
  pause
  exit /b
)
call "%VENV%\Scripts\activate.bat"
set PYTHONIOENCODING=utf-8
python paso2_proveedor.py %*
echo.
pause
