@echo off
rem Doble clic: el panel arrancara solo al iniciar sesion en Windows. Para quitarlo: arranque-automatico.bat quitar
set "DESTINO=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\CCC panel.bat"
if "%~1"=="" goto poner
if /i "%~1"=="quitar" goto quitar
echo [STOP] No conozco "%~1". Sin nada detras se activa; con quitar se desactiva.
set FALLO=1
goto fin

:poner
if exist "%DESTINO%" del /f "%DESTINO%"
if exist "%DESTINO%" goto fallo
> "%DESTINO%" echo @start "CCC panel" /min "%~dp0panel.bat" segundoplano
if not exist "%DESTINO%" goto fallo
echo [OK] El panel arrancara al iniciar sesion. Archivo creado: %DESTINO%
goto fin

:quitar
if exist "%DESTINO%" del /f "%DESTINO%"
if exist "%DESTINO%" goto fallo
echo [OK] Arranque automatico quitado.
goto fin

:fallo
echo [STOP] No se pudo cambiar la carpeta Inicio de Windows: %DESTINO%
set FALLO=1

:fin
pause
if defined FALLO exit /b 1
exit /b 0
