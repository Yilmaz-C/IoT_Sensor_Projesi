@echo off
title IoT Sensor Uygulamasi
cd /d "%~dp0uygulama"
echo Uygulama baslatiliyor... Kapatmak icin bu pencereyi kapatin veya Ctrl+C basin.
start "" cmd /c "timeout /t 3 /nobreak >nul & start http://127.0.0.1:5000"
py app.py
pause
