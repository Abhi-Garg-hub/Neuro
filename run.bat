@echo off
title NeuroBrain Stack
setlocal enabledelayedexpansion

:: Create logs directory
if not exist "%~dp0logs" mkdir "%~dp0logs"

:: Timestamp for log file names
set "TS=%DATE:~10,4%%DATE:~4,2%%DATE:~7,2%_%TIME:~0,2%%TIME:~3,2%%TIME:~6,2%"
set "TS=%TS: =0%"

set "BACKEND_LOG=%~dp0logs\backend_%TS%.log"
set "FRONTEND_LOG=%~dp0logs\frontend_%TS%.log"

echo =====================================================================
echo                   NeuroBrain Stack Startup
echo =====================================================================
echo.
echo [1/3] Starting Backend (FastAPI) -- preloading models...
start "NeuroBrain-Backend" /D "%~dp0" cmd /k "venv\Scripts\python backend\run.py"
if errorlevel 1 (
    echo [ERROR] Backend failed to start.
)

echo [2/3] Starting Frontend (Next.js)...
start "NeuroBrain-Frontend" /D "%~dp0frontend" cmd /k "npm run dev"
if errorlevel 1 (
    echo [ERROR] Frontend failed to start.
)

:: Wait then open browser
timeout /t 4 /nobreak > nul
echo [3/3] Opening http://localhost:3000 ...
start http://localhost:3000

echo =====================================================================
echo  Backend  - http://localhost:8000   (Running in separate window)
echo  Frontend - http://localhost:3000   (Running in separate window)
echo  Check the spawned console windows to view live stdout/stderr logs.
echo =====================================================================
echo.
pause > nul
