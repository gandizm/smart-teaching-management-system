@echo off
setlocal
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
title Smart Teaching Management System

set "PY_EXE="
set "PY_ARGS="
set "INSTALL_PY="
set "INSTALL_ARGS="
if exist ".venv\Scripts\python.exe" call :check_python ".venv\Scripts\python.exe"
if defined VIRTUAL_ENV if exist "%VIRTUAL_ENV%\Scripts\python.exe" call :check_python "%VIRTUAL_ENV%\Scripts\python.exe"
call :check_python python
call :check_python py -3
for %%P in ("D:\anaconda\python.exe" "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" "C:\ProgramData\anaconda3\python.exe") do (
    if exist "%%~P" call :check_python "%%~P"
)
if defined PY_EXE goto :run_app
if defined INSTALL_PY (
    echo [SETUP] Install Flask once, then run this launcher again:
    echo   "%INSTALL_PY%" %INSTALL_ARGS% -m pip install Flask
) else (
    echo [ERROR] Install Python 3, then follow README.md.
)
pause
exit /b 1

:check_python
if defined PY_EXE exit /b 0
"%~1" %2 -V >nul 2>&1 || exit /b 0
if not defined INSTALL_PY (
    set "INSTALL_PY=%~1"
    set "INSTALL_ARGS=%2"
)
"%~1" %2 -c "import flask" >nul 2>&1 || exit /b 0
set "PY_EXE=%~1"
set "PY_ARGS=%2"
exit /b 0

:run_app
echo Starting Smart Teaching Management System...
echo Python: %PY_EXE%
"%PY_EXE%" %PY_ARGS% app.py %*
if errorlevel 1 (
    echo.
    echo [INFO] Server exited with an error.
    pause
    exit /b 1
)
