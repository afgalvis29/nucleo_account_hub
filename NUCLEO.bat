@echo off
chcp 65001 >nul
title NUCLEO - la Empresa
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set VENV=%USERPROFILE%\automatizaciones_venv\nucleo
if not exist "%VENV%\Scripts\python.exe" (
  echo Primero corre instalar.bat
  pause
  exit /b
)
"%VENV%\Scripts\python.exe" nucleo.py
