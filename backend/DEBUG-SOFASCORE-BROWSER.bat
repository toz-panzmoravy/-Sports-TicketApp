@echo off
REM Spusti SofaScore scraper s viditelnym prohlizecem - uvidite, co Playwright dela.
REM Pouziti:
REM   DEBUG-SOFASCORE-BROWSER.bat
REM   DEBUG-SOFASCORE-BROWSER.bat --home "Slavia Praha" --away "Sparta Praha"
REM   DEBUG-SOFASCORE-BROWSER.bat --home "Real Madrid" --away "Barcelona" --pause
cd /d "%~dp0"
if not exist "venv\Scripts\python.exe" (
  echo Chybi venv. Spustte nejdrive install-backend.bat
  pause
  exit /b 1
)
venv\Scripts\python.exe scripts\debug_sofascore_browser.py %*
pause
