@echo off
rem Ginger Price Calculator launcher (no console window stays open).
rem Doubles as the fallback when .py has no file association on this PC.
setlocal
set "APP=%~dp0ginger_calc.py"

where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw "%APP%"
    goto :eof
)

where python >nul 2>nul
if %errorlevel%==0 (
    start "" python "%APP%"
    goto :eof
)

echo Python 3 not found. Install Python 3 from python.org (keep "Add to PATH" checked).
pause
