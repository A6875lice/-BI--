@echo off
rem Hourly auto commit + push for the analytics-dpo repository.
rem Registered as a Windows scheduled task; safe to run manually too.
rem Keeps every file already ignored by .gitignore out of the commit and
rem refuses to run while .env is somehow staged.
setlocal enableextensions

if not exist "%LOCALAPPDATA%\analytics-dpo" mkdir "%LOCALAPPDATA%\analytics-dpo" 1>nul 2>nul
set "LOG=%LOCALAPPDATA%\analytics-dpo\auto_push.log"
if not exist "%LOG%" echo logging to %LOG%> "%LOG%"

rem Timestamp via PowerShell - deterministic, independent of the locale.
set "TS=unknown-time"
for /f "delims=" %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd_HH:mm"') do set "TS=%%i"

rem Resolve the repository root from this script's own location (%~dp0 = tools\),
rem so the batch file body stays free of non-ASCII literals.
cd /d "%~dp0.." 1>nul 2>nul || (echo %TS% abort: repo folder not found>> "%LOG%" & goto :end)
git rev-parse --is-inside-work-tree 1>nul 2>nul || (echo %TS% abort: not a git repository>> "%LOG%" & goto :end)

call :log "tick"

git remote get-url origin 1>nul 2>nul || (echo %TS% skip: remote origin not configured>> "%LOG%" & goto :end)

git add -A || (echo %TS% abort: git add failed>> "%LOG%" & goto :end)

git diff --cached --name-only 2>nul | findstr /r /c:"^\.env$" >nul && (
    echo %TS% abort: .env is staged, nothing committed>> "%LOG%"
    git reset 1>nul 2>nul
    goto :end
)

rem Nothing staged - leave the history alone.
git diff --cached --quiet && goto :end

set "N=0"
for /f "delims=" %%c in ('git diff --cached --name-only ^| find /c /v ""') do set "N=%%c"

git commit -q -m "auto: %TS% (%N% files)" || (echo %TS% abort: git commit failed>> "%LOG%" & goto :end)

git push origin HEAD 1>> "%LOG%" 2>&1
if errorlevel 1 (
    echo %TS% push failed, commit kept locally>> "%LOG%"
) else (
    echo %TS% pushed %N% files>> "%LOG%"
)

:end
endlocal
exit /b 0

:log
echo %TS% %~1>> "%LOG%"
goto :eof
