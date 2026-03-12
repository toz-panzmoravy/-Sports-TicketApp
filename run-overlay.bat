@echo off
set "ROOT=%~dp0"
cd /d "%ROOT%overlay"

set "PORT=5173"
for /f "tokens=5" %%a in ('netstat -ano 2^>nul ^| findstr ":%PORT% " ^| findstr "LISTENING"') do (
    taskkill /PID %%a /F >nul 2>&1
    if not "%%a"=="" echo   Ukoncen proces na portu %PORT%, PID: %%a
)
timeout /t 2 /nobreak >nul

echo Spoustim overlay...
call npm run tauri:dev
pause
