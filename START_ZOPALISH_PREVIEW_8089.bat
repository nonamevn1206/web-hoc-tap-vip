@echo off
title Zopalish Isolated Preview (http://127.0.0.1:8089)
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start_preview_8089.ps1"
pause
