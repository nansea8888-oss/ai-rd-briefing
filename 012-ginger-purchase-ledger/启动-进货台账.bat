@echo off
rem Ginger purchase ledger - launcher (ASCII only on purpose: cmd uses OEM codepage)
setlocal
cd /d "%~dp0"
title Ginger Purchase Ledger 012
set PYTHONIOENCODING=utf-8
chcp 65001 >nul

set "PY="
where python >nul 2>nul && set "PY=python"
if not defined PY (
  where py >nul 2>nul && set "PY=py -3"
)
if not defined PY (
  echo [ERROR] Python not found in PATH. Install Python 3.9+ first.
  echo         https://www.python.org/downloads/
  pause
  exit /b 9
)

%PY% -m ginger_ledger.main
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
  echo.
  echo [ERROR] startup failed, exit code %RC%
  echo         code 2 = database folder does not exist
  echo         code 3 = database not writable
  echo         code 4 = database init failed
  echo         code 5 = window failed to start
  pause
  exit /b %RC%
)
exit /b 0
