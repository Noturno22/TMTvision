@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"

set "URL=http://127.0.0.1:8000"
set "PORT=8000"
set /a TRIES=0

echo [dashboard] Iniciando servidor...
start "Quan5 Dashboard" powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start_dashboard.ps1"

:wait
set /a TRIES+=1
powershell -NoProfile -Command "try { $c = New-Object Net.Sockets.TcpClient; $c.Connect('127.0.0.1', %PORT%); $c.Close(); exit 0 } catch { exit 1 }" >nul 2>&1
if not errorlevel 1 goto ready
if !TRIES! GEQ 180 (
  echo [dashboard] ERRO: servidor nao respondeu em 3 min. Veja a janela "Quan5 Dashboard".
  pause
  exit /b 1
)
timeout /t 1 /nobreak >nul
goto wait

:ready
start "" "%URL%"
echo [dashboard] Painel: %URL%
echo [dashboard] Feche a janela "Quan5 Dashboard" para parar o servidor.
endlocal
