@echo off
set "PROM_DIR=C:\Users\borya\Programming\prometheus-3.16.0.windows-amd64"

cd /d "%~dp0"
"%PROM_DIR%\prometheus.exe" --config.file="%~dp0prometheus.yml" --storage.tsdb.path="%~dp0..\prom-data"
pause
