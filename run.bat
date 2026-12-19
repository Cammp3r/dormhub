@echo off
rem Локальний запуск «Гуртом»: API (порт 8000) + веб-клієнт (порт 5173).
rem Потрібні Python 3.12+, Node.js 20+ і PostgreSQL 15+ з налаштуваннями в .env.
chcp 65001 >nul
cd /d "%~dp0"

if not exist .env (
  copy .env.example .env >nul
  echo Створено .env з прикладу. Вкажіть у ньому пароль до PostgreSQL і запустіть ще раз.
  pause
  exit /b 1
)

if not exist .venv\Scripts\python.exe (
  python -m venv .venv
  if errorlevel 1 (
    echo Не вдалося створити віртуальне середовище Python.
    pause
    exit /b 1
  )
)
.venv\Scripts\python.exe -m pip install -q -r requirements.txt
if errorlevel 1 (
  echo Не вдалося встановити залежності Python.
  pause
  exit /b 1
)

if not exist web\node_modules (
  pushd web
  call npm install
  popd
)

start "Гуртом API" /D "%~dp0" "%~dp0.venv\Scripts\python.exe" -m uvicorn backend.api:app --host 127.0.0.1 --port 8000
powershell -NoProfile -Command "$deadline = (Get-Date).AddSeconds(60); do { try { $r = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8000/api/health/ready' -TimeoutSec 2; if ($r.StatusCode -eq 200) { exit 0 } } catch { Start-Sleep -Seconds 1 } } while ((Get-Date) -lt $deadline); exit 1"
if errorlevel 1 (
  echo API не запустився. Перевірте вікно «Гуртом API» та налаштування бази в .env.
  pause
  exit /b 1
)

start "Гуртом Web" /D "%~dp0web" cmd /c "npm run dev"
timeout /t 3 >nul
start http://localhost:5173
