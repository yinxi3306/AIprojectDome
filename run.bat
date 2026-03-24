@echo off
setlocal EnableExtensions
cd /d "%~dp0"

REM One process: FastAPI serves /api/* and static frontend at /. Opens Swagger (OpenAPI UI) + home.
cd backend
start "Log Viewer API" cmd /k "python -m pip install -r requirements.txt -q && python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000"

timeout /t 2 /nobreak >nul
start "" "http://127.0.0.1:8000/docs"
start "" "http://127.0.0.1:8000/"

echo.
echo Server window: Log Viewer API  (Ctrl+C to stop)
echo   OpenAPI UI:  http://127.0.0.1:8000/docs
echo   Frontend:    http://127.0.0.1:8000/
echo.
