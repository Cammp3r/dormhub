@echo off
cd /d "%~dp0"
if not exist .venv (
  python -m venv .venv
  if errorlevel 1 exit /b 1
)
if not exist .venv\Scripts\python.exe (
  echo Python virtual environment could not be created.
  pause
  exit /b 1
)
.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-api.txt
if errorlevel 1 (
  echo Could not install DormHub dependencies.
  pause
  exit /b 1
)
start "DormHub API" /D "%~dp0" "%~dp0.venv\Scripts\python.exe" -m uvicorn backend.api:app --host 127.0.0.1 --port 8000
powershell -NoProfile -Command "$deadline = (Get-Date).AddSeconds(60); do { try { $response = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8000/health/ready' -TimeoutSec 2; if ($response.StatusCode -eq 200) { exit 0 } } catch { Start-Sleep -Seconds 1 } } while ((Get-Date) -lt $deadline); exit 1"
if errorlevel 1 (
  echo DormHub API did not become ready. Check the API window and database settings.
  pause
  exit /b 1
)
.venv\Scripts\python main.py
pause
