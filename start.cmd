@echo off
setlocal
cd /d "%~dp0platform"
set "PYTHONUTF8=1"
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv
  if errorlevel 1 goto failed
)
set "PY=.venv\Scripts\python.exe"
if not exist ".venv\ecfl-ready" (
  "%PY%" -m pip install -r requirements.txt
  if errorlevel 1 goto failed
  echo OK>.venv\ecfl-ready
)
if not exist "node_modules\.bin\vite.cmd" (
  call npm.cmd ci --no-audit --no-fund
  if errorlevel 1 goto failed
)
"%PY%" launch.py %*
if errorlevel 1 goto failed
exit /b 0
:failed
echo ECFL startup failed. See README.md for setup.
pause
exit /b 1
