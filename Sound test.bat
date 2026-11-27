@echo off
chcp 65001 >nul
title Nurt Audio - sound test
cd /d "%~dp0"
".venv\Scripts\python.exe" -m nurt_audio.diag
pause
