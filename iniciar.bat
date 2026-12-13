@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
title Rutinas

rem ── 1. Buscar Python 3.10 o superior ───────────────────────────
set "PY="
where py >nul 2>nul && py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul && set "PY=py -3"
if not defined PY (
  where python >nul 2>nul && python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul && set "PY=python"
)
if defined PY goto have_python

echo.
echo  Rutinas necesita Python (gratis) y no esta instalado en este equipo.
echo.
where winget >nul 2>nul || goto manual_python
choice /C SN /M " Quieres que lo instale ahora automaticamente"
if errorlevel 2 goto manual_python
winget install -e --id Python.Python.3.12 --scope user --accept-source-agreements --accept-package-agreements
echo.
echo  Python instalado. Cierra esta ventana y vuelve a abrir "iniciar.bat".
pause
exit /b 0

:manual_python
echo  1. Se abrira la pagina de descarga de Python.
echo  2. Al instalar, marca la casilla "Add python.exe to PATH".
echo  3. Despues vuelve a abrir "iniciar.bat".
start "" https://www.python.org/downloads/
pause
exit /b 1

:have_python
rem ── 2. Preparar el entorno (solo la primera vez o si cambia algo) ─
if not exist ".venv\Scripts\python.exe" (
  echo  Preparando Rutinas por primera vez. Tarda un par de minutos...
  %PY% -m venv .venv || goto failed
)
fc /b requirements.txt ".venv\installed-requirements.txt" >nul 2>nul
if errorlevel 1 (
  echo  Instalando componentes...
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt || goto failed
  copy /y requirements.txt ".venv\installed-requirements.txt" >nul
)

rem ── 3. Arrancar ───────────────────────────────────────────────────
".venv\Scripts\python.exe" run.py
if errorlevel 1 goto failed
exit /b 0

:failed
echo.
echo  Algo fallo al iniciar Rutinas. Revisa tu conexion a internet y vuelve a intentarlo.
echo  Si el problema sigue, borra la carpeta ".venv" y abre de nuevo "iniciar.bat".
pause
exit /b 1
