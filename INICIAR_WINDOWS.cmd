@echo off
setlocal
cd /d "%~dp0"
if not exist backend\.venv\Scripts\python.exe goto missing
if not exist node_modules goto missing
if not exist .env goto missing
start "AquaChile Backend - conservar abierto" cmd /k "backend\.venv\Scripts\python.exe -m uvicorn api.app:app --app-dir backend --port 8001"
start "AquaChile Frontend - conservar abierto" cmd /k "npm run dev -- --port 5173 --strictPort"
echo Abre http://localhost:5173 cuando las dos ventanas indiquen que iniciaron.
echo Conserva ambas ventanas abiertas durante la presentacion.
pause
exit /b
:missing
echo Ejecuta primero PREPARAR_WINDOWS.cmd.
pause
