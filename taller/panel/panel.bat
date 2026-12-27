@echo off
rem Doble clic: prepara la app React, arranca el panel y abre el navegador. Cerrar esta ventana apaga el panel.
rem Con "segundoplano" (arranque automatico) no abre el navegador.
cd /d "%~dp0..\.."
set PY=python
where uv >nul 2>&1 && set PY=uv run python
if exist .venv\Scripts\python.exe set PY=.venv\Scripts\python.exe
%PY% -c "import http.client; connection = http.client.HTTPConnection('127.0.0.1', 8765, timeout=2); connection.request('GET', '/'); connection.getresponse(); connection.close()" >nul 2>&1
if not errorlevel 1 (
    if not "%~1"=="segundoplano" start "" http://127.0.0.1:8765
    exit /b
)
rem Si la compilacion falla (dependencias nuevas o sin instalar), instala y reintenta. Si aun asi falla, el panel arranca igual.
pushd taller\panel\frontend
call npm run build
if errorlevel 1 (
    call npm ci
    call npm run build
)
if errorlevel 1 echo [OJO] No se pudo compilar la app React. El panel usa la ultima version compilada o avisa en la pagina.
popd
for /f %%t in ('gh auth token') do set GITHUB_TOKEN=%%t
if not "%~1"=="segundoplano" start "" cmd /c "timeout /t 2 >nul & start http://127.0.0.1:8765"
%PY% taller\panel\panel.py
if errorlevel 1 if "%~1"=="segundoplano" start "CCC panel" cmd /c "echo [STOP] El panel no ha podido arrancar solo. Abre taller\panel\panel.bat para ver el motivo.& pause"
pause
