@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Starting Nurt Audio with a visible log (quit the tray version first).
echo Uruchamiam Nurt Audio z widocznym logiem (najpierw zamknij wersje z zasobnika).
".venv\Scripts\python.exe" NurtAudio.pyw
pause
