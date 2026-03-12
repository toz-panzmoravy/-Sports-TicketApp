@echo off
chcp 65001 >nul 2>&1
title TiketApp – instalace backendu (Python, závislosti, Playwright)
set "ROOT=%~dp0"
cd /d "%ROOT%"

if not exist "backend" (
    echo CHYBA: Slozka backend neexistuje. Spoustejte batch ze slozky TiketApp.
    pause
    exit /b 1
)

echo ==========================================
echo   TiketApp – instalace backendu
echo ==========================================
echo.

set "PY=python"
where python >nul 2>&1
if %ERRORLEVEL% neq 0 (
    set "PY=py -3"
    where py >nul 2>&1
    if %ERRORLEVEL% neq 0 (
        echo Python nenalezen. Nainstalujte Python 3.10+ z https://www.python.org/downloads/
        echo nebo: winget install Python.Python.3.11
        pause
        exit /b 1
    )
)
echo [1/4] Python: OK
"%PY%" --version
echo.

cd backend
if not exist "venv" (
    echo [2/4] Vytvarim virtuální prostředí (venv)...
    "%PY%" -m venv venv
    if %ERRORLEVEL% neq 0 (
        echo Nepodarilo se vytvorit venv.
        pause
        exit /b 1
    )
) else (
    echo [2/4] venv jiz existuje.
)
echo.

echo [3/4] Instaluji pip balicky (requirements.txt)...
venv\Scripts\python.exe -m pip install --upgrade pip -q
venv\Scripts\pip.exe install -r requirements.txt
if %ERRORLEVEL% neq 0 (
    echo Instalace pip balicku selhala.
    pause
    exit /b 1
)
echo.

echo [4/4] Instaluji Playwright (Chromium pro live skore)...
venv\Scripts\python.exe -m playwright install chromium
if %ERRORLEVEL% neq 0 (
    echo Varovani: playwright install selhal. Zkuste: venv\Scripts\python.exe -m playwright install chromium
)
echo.

cd "%ROOT%"
echo ==========================================
echo   Instalace dokoncena.
echo ==========================================
echo   Spusteni: SPUSTIT-SYSTEM.bat
echo.
pause
