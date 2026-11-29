@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Falta el entorno virtual. Ejecute PREPARAR_ENTORNO.cmd primero.
  pause
  exit /b 1
)
if not exist "datos\powerbi\FactSales.csv" (
  echo Faltan las fuentes exportadas de Power BI en datos\powerbi.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m streamlit run dashboard\app.py
endlocal
