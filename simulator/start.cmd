@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  if exist "%LOCALAPPDATA%\Programs\Python\Python314\python.exe" (
    "%LOCALAPPDATA%\Programs\Python\Python314\python.exe" -m venv .venv
  ) else (
    python -m venv .venv
  )
  if errorlevel 1 exit /b 1
)
.venv\Scripts\python.exe -c "import openpyxl,pydicom,reportlab,numpy,PIL,pypdf,pypdfium2" 2>nul
if errorlevel 1 (
  .venv\Scripts\python.exe -m pip install -r requirements.lock.txt
  if errorlevel 1 exit /b 1
)
.venv\Scripts\python.exe console.py --open
