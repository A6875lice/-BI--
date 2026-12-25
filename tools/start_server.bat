@echo off
rem Start the Django dev server of analytics-dpo.
rem Double-click it, or run from any folder: tools\start_server.bat [port]
rem Default port is 8000. The repository path contains non-ASCII letters, so it is
rem resolved from this script's own location and the file body stays ASCII-only.
setlocal enableextensions
title analytics-dpo dev server

set "ROOT=%~dp0.."
set "PORT=%~1"
if "%PORT%"=="" set "PORT=8000"

set "PY=%ROOT%\.venv\Scripts\python.exe"
if not exist "%PY%" (
    echo [ERROR] Python environment not found:
    echo         %PY%
    echo Create it once from the repository root:
    echo         python -m venv .venv
    echo         .venv\Scripts\python.exe -m pip install -r requirements.txt
    timeout /t 25 /nobreak >nul
    exit /b 1
)

cd /d "%ROOT%\src"
if errorlevel 1 (
    echo [ERROR] source folder not found: %ROOT%\src
    timeout /t 15 /nobreak >nul
    exit /b 1
)

if not exist "%ROOT%\.env" (
    echo [WARN] .env is missing - Django settings will fall back to defaults.
    timeout /t 6 /nobreak >nul
)

rem One server per port: do not start a second one over a running instance.
netstat -ano | findstr /r /c:"127\.0\.0\.1:%PORT% .*LISTENING" >nul
if not errorlevel 1 (
    echo [INFO] A server is already listening on http://127.0.0.1:%PORT%/
    echo        Open it in the browser, or stop that window with Ctrl+C first.
    echo        To run a second copy on another port: start_server.bat 8001
    timeout /t 20 /nobreak >nul
    exit /b 0
)

echo ============================================================
echo   AIS "Analitika DPO" - dev server
echo   address : http://127.0.0.1:%PORT%/
echo   login   : http://127.0.0.1:%PORT%/accounts/login/
echo   stop    : press Ctrl+C in this window
echo   reload  : templates and CSS changes apply automatically
echo ============================================================
start /min "" cmd /c "timeout /t 4 /nobreak >nul & start http://127.0.0.1:%PORT%/"

"%PY%" -u manage.py runserver 127.0.0.1:%PORT%

echo.
echo Server exited, code %errorlevel%.
timeout /t 20 /nobreak >nul
exit /b %errorlevel%
