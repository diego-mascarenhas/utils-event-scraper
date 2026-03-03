@echo off
REM Crea una tarea en el Programador de tareas de Windows para ejecutar
REM el newsletter cada JUEVES a las 17:00 (scraper + envio).
REM Ejecutar este script UNA VEZ como administrador si hace falta, o desde tu usuario.

set "SCRIPT_DIR=%~dp0"
set "BAT=%SCRIPT_DIR%ejecutar_semanal.bat"

if not exist "%BAT%" (
    echo Error: no se encuentra ejecutar_semanal.bat en scripts\
    pause
    exit /b 1
)

REM El argumento "1" evita que el batch haga PAUSE cuando lo ejecuta el Programador.
schtasks /create /tn "Eventos Asturias - Newsletter semanal" /tr "\"%BAT%\" 1" /sc weekly /d THU /st 17:00 /f

if errorlevel 1 (
    echo.
    echo No se pudo crear la tarea. Prueba: ejecutar este .bat como Administrador
    echo clic derecho en programar_tarea_semanal.bat - Ejecutar como administrador
    pause
    exit /b 1
)

echo.
echo Tarea creada: cada JUEVES a las 17:00 se ejecutara scraper + envio.
echo Para verla: Programador de tareas de Windows - Buscar "Eventos Asturias".
echo Para quitarla: schtasks /delete /tn "Eventos Asturias - Newsletter semanal" /f
echo.
pause
