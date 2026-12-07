@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONPATH=%~dp0
python -m ginger_erp
if errorlevel 1 (
  echo.
  echo Program exited with code %errorlevel%.
  pause
)
