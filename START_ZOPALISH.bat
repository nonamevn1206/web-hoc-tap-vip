@echo off
setlocal enabledelayedexpansion
title Zopalish ULTRA - Isolated Local Staging
cd /d "%~dp0"

if exist ".env" (
    echo Production configuration (.env) detected. Startup cancelled for safety.
    pause
    exit /b 1
)

set "PORT_TO_USE=%ZOPALISH_PORT%"
if "%PORT_TO_USE%"=="" (
    netstat -ano | findstr ":8088 " | findstr "LISTENING" >nul 2>&1
    if errorlevel 1 (
        set "PORT_TO_USE=8088"
    ) else (
        set "PORT_TO_USE=8089"
        echo Port 8088 is already in use; launching isolated Zopalish ULTRA on port 8089.
    )
)

echo Starting Zopalish ULTRA local staging...
echo Website: http://127.0.0.1:%PORT_TO_USE%

"E:\OmniEnglish_AI\.venv\Scripts\python.exe" -B -c "import os,subprocess,sys; env=dict(os.environ,ZOPALISH_V09_STAGE='1',ZOPALISH_STAGE_EPHEMERAL='1',MONETIZATION_ENABLED='false',OMNI_SKIP_PREWARM='1',TURSO_DATABASE_URL='',TURSO_AUTH_TOKEN='',DATABASE_URL='',GDRIVE_SERVICE_ACCOUNT_JSON='',GROQ_API_KEY=''); sys.exit(subprocess.call([sys.executable,'-B','-m','uvicorn','backend.server:app','--host','127.0.0.1','--port','%PORT_TO_USE%'],env=env))"

pause
