@echo off
REM Crear BD y tablas MySQL.
REM 1) Servicio MySQL en marcha: Win+R -> services.msc -> mysql -> Iniciar
REM 2) Ejecutar este .bat (desde scripts\ o desde raiz del proyecto).

set "BASE=%~dp0.."
set "SCHEMA=%BASE%\db\schema.sql"

set MYSQL=
if exist "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" set MYSQL=C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe
if exist "C:\Program Files\MySQL\MySQL Server 9.0\bin\mysql.exe" set MYSQL=C:\Program Files\MySQL\MySQL Server 9.0\bin\mysql.exe
where mysql >nul 2>&1
if "%MYSQL%"=="" set MYSQL=mysql

echo Importando schema en eventos_asturias...
"%MYSQL%" -u root < "%SCHEMA%"
if errorlevel 1 (
    echo.
    echo Fallo. Comprueba: servicio MySQL en marcha (services.msc).
    echo Con contraseña: "%MYSQL%" -u root -p ^< "%SCHEMA%"
    pause
    exit /b 1
)
echo OK. Base de datos creada.
pause
