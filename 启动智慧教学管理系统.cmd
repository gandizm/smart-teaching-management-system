@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
title Smart Teaching Management System

set "PY_EXE="
if exist "D:\anaconda\python.exe" set "PY_EXE=D:\anaconda\python.exe"
if not "%PY_EXE%"=="" goto :run_app

for %%P in ("%LOCALAPPDATA%\Programs\Python\Python313\python.exe" "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" "C:\ProgramData\anaconda3\python.exe") do (
    if exist "%%~P" if "%PY_EXE%"=="" set "PY_EXE=%%~P"
)
if not "%PY_EXE%"=="" goto :run_app

echo [ERROR] Python executable not found.
exit /b 1

:run_app
echo Starting Smart Teaching Management System...
echo Python: %PY_EXE%
"%PY_EXE%" app.py %*
if errorlevel 1 (
    echo.
    echo [INFO] Server exited with an error.
    pause
)
