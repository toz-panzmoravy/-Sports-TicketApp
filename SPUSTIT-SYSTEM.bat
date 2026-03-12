@echo off
chcp 65001 >nul 2>&1
set "ROOT=%~dp0"
cd /d "%ROOT%"
title TiketApp – spuštění systému

echo ==========================================
echo   TiketApp – spuštění
echo ==========================================
echo.

if not exist "%ROOT%backend\venv\Scripts\python.exe" (
    echo Poprve: spustte nejdriv install-backend.bat
    echo Potom znovu SPUSTIT-SYSTEM.bat
    echo.
    pause
    exit /b 1
)

for /f "tokens=5" %%a in ('netstat -ano 2^>nul ^| findstr ":15555 " ^| findstr "LISTENING"') do (
    taskkill /PID %%a /F >nul 2>&1
    echo   Ukoncen predchozi backend.
)
timeout /t 2 /nobreak >nul

echo [1/2] Backend na http://127.0.0.1:15555 ...
start "TiketApp Backend" cmd /k "cd /d "%ROOT%" && run-backend.bat"
timeout /t 3 /nobreak >nul

if exist "%ROOT%overlay\package.json" (
    echo [2/2] Overlay...
    start "TiketApp Overlay" cmd /k "cd /d "%ROOT%" && run-overlay.bat"
) else (
    echo [2/2] Slozka overlay chybi. Spustte overlay ručně.
)

echo.
echo   Backend: http://127.0.0.1:15555
echo   Overlay: otevře se v novém okně
echo   Rozšíření: Chrome - Načíst rozbalené - slozka "extension"
echo.
pause
