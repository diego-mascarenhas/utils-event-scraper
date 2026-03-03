@echo off
REM Ejecucion semanal: scraper + correo con eventos proximos 15 dias.
REM Programar en Programador de tareas: semanalmente (ej. jueves 17:00).
REM Ejecutar desde la raiz del proyecto o desde esta carpeta (scripts).

set "BASE=%~dp0.."
cd /d "%BASE%"
set "SCRAPER=%BASE%\scraper"

if not exist "%SCRAPER%\main.py" (
    echo Error: no se encuentra scraper. Ejecuta desde la raiz del proyecto.
    pause
    exit /b 1
)

if exist "%SCRAPER%\venv\Scripts\python.exe" (
    set "PY=%SCRAPER%\venv\Scripts\python.exe"
) else (
    set "PY=python"
)

echo [1/2] Ejecutando scraper...
"%PY%" "%SCRAPER%\main.py"
if errorlevel 1 (
    echo Error en scraper. Abortando.
    exit /b 1
)

echo [2/2] Enviando correo (proximos 15 dias)...
where php >nul 2>&1
if errorlevel 1 (
    "%PY%" "%SCRAPER%\send_newsletter.py"
) else (
    php "%BASE%\php\send_newsletter.php"
)

echo Listo.
if "%1"=="" pause
