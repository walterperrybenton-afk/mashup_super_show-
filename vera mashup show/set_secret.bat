@echo off
setlocal
cd /d "C:\vera mashup show"
if "%~1"=="" (
  echo Usage: set_secret.bat SECRET_NAME
  exit /b 2
)
C:\Python315\python.exe secret_lockbox.py set "%~1"
