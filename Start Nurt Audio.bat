@echo off
chcp 65001 >nul
title Nurt Audio
cd /d "%~dp0"

if exist ".venv\Scripts\pythonw.exe" goto run

echo.
echo  First start - installing the required libraries (about 1 minute)...
echo  Pierwsze uruchomienie - instaluje potrzebne biblioteki (ok. 1 min)...
echo.
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (where python >nul 2>nul && set "PY=python")
if not defined PY goto nopython
%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" || goto nopython
%PY% -m venv .venv || goto fail
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail

:run
start "" ".venv\Scripts\pythonw.exe" NurtAudio.pyw
echo.
echo  Nurt Audio is running - look for the icon in the system tray next to the clock.
echo  Nurt Audio dziala - ikona jest w zasobniku obok zegara.
timeout /t 3 >nul
exit /b 0

:nopython
echo.
echo  Python 3.11 or newer is required. Get it from https://www.python.org/downloads/
echo  (tick "Add python.exe to PATH") and run this file again.
echo.
echo  Potrzebny jest Python 3.11 lub nowszy - https://www.python.org/downloads/
echo  (zaznacz "Add python.exe to PATH") i uruchom ten plik ponownie.
start https://www.python.org/downloads/
pause
exit /b 1

:fail
echo.
echo  Installation failed - check your internet connection and try again.
echo  Instalacja nie powiodla sie - sprawdz polaczenie z internetem i sprobuj ponownie.
rmdir /s /q .venv 2>nul
pause
exit /b 1
