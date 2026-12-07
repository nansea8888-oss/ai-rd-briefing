@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

set "PYW="
set "PY="
where pythonw >nul 2>nul && set "PYW=pythonw"
where python >nul 2>nul && set "PY=python"

if defined PYW (
    start "" %PYW% "unit_convert.py"
    exit /b 0
)

if defined PY (
    %PY% "unit_convert.py"
    set "RC=%errorlevel%"
    if not "%RC%"=="0" pause
    exit /b %RC%
)

echo.
echo  [ERROR] Python not found on this computer.
echo.
echo  This program needs Python 3.9 or newer.
echo    1^) Download from  https://www.python.org/downloads/
echo    2^) During setup check  "Add python.exe to PATH"
echo    3^) Then double-click this file again.
echo.
pause
exit /b 1
