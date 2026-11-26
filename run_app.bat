@echo off
title Menstrual & Athletic Health Tracker - Server
echo ======================================================================
echo    Menstrual & Athletic Health Tracker (FYP) Server
echo ======================================================================
echo.

cd /d "%~dp0backend"

echo Checking and freeing ports 8000 and 8001...
powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort 8000, 8001 -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }"

echo Starting server and launching browser...
echo.

:: Run the smart runner (starts server, opens browser automatically, listens to ESP32 hardware)
".venv\Scripts\python.exe" run.py

echo.
echo Server has stopped.
pause
