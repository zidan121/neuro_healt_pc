@echo off
setlocal
cd /d "%~dp0"
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo Dependency installation failed.
  pause
  exit /b 1
)
python -m PyInstaller --onefile --console --name NEURO-PC-CHECK-Agent src\main.py
if errorlevel 1 (
  echo Build failed.
  pause
  exit /b 1
)
echo.
echo Build complete: agent\dist\NEURO-PC-CHECK-Agent.exe
pause
