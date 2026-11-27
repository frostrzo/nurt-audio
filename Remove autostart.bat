@echo off
reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v NurtAudio /f >nul 2>nul
echo Nurt Audio will no longer start with Windows. Quit it from the tray icon, then you can
echo delete this folder. Remove VB-CABLE with its own installer (Remove Driver).
echo.
echo Nurt Audio nie bedzie juz startowac z Windows. Zamknij go z menu ikony w zasobniku,
echo a potem mozesz usunac ten folder. VB-CABLE odinstalujesz jego instalatorem (Remove Driver).
pause
