@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 goto python
py -3 scripts\preparar_windows.py
goto done
:python
where python >nul 2>nul
if errorlevel 1 (
 echo Instala Python 3.10 o superior desde python.org y activa Add Python to PATH.
 goto done
)
python scripts\preparar_windows.py
:done
pause
