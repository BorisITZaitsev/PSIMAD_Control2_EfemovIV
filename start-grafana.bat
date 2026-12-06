@echo off
set "GRAFANA_DIR=C:\Users\borya\Programming\grafana-13.3.2"

cd /d "%GRAFANA_DIR%"
"%GRAFANA_DIR%\bin\grafana.exe" server --homepath "%GRAFANA_DIR%"
pause
