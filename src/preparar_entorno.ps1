param([string]$PythonBase = '')
$ErrorActionPreference = 'Stop'
$raizProyecto = Split-Path -Parent $PSScriptRoot
$pythonEntorno = Join-Path $raizProyecto '.venv/Scripts/python.exe'
Set-Location -LiteralPath $raizProyecto

try {
    if (-not (Test-Path -LiteralPath $pythonEntorno)) {
        $argumentos = @()
        if (-not $PythonBase) {
            $lanzador = Get-Command py -ErrorAction SilentlyContinue
            if ($lanzador) {
                $PythonBase = $lanzador.Source
                $argumentos = @('-3')
            }
        }
        if (-not $PythonBase) {
            $uvLocal = Get-Command uv -ErrorAction SilentlyContinue
            if ($uvLocal) {
                $encontrado = & $uvLocal.Source python find 2>$null
                if ($LASTEXITCODE -eq 0 -and (Test-Path -LiteralPath $encontrado)) { $PythonBase = $encontrado }
            }
        }
        if (-not $PythonBase) {
            $comandoPython = Get-Command python -ErrorAction SilentlyContinue
            if ($comandoPython -and $comandoPython.Source -notlike '*WindowsApps*') { $PythonBase = $comandoPython.Source }
        }
        if (-not $PythonBase) {
            $pythonCodex = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
            if (Test-Path -LiteralPath $pythonCodex) { $PythonBase = $pythonCodex }
        }
        if (-not $PythonBase) {
            $carpetaPython = Join-Path $env:LOCALAPPDATA 'Programs\Python'
            $pythonLocal = Get-ChildItem -LiteralPath $carpetaPython -Filter python.exe -Recurse -ErrorAction SilentlyContinue |
                Where-Object { $_.FullName -notmatch '\\Scripts\\' } |
                Sort-Object FullName -Descending | Select-Object -First 1
            if ($pythonLocal) { $PythonBase = $pythonLocal.FullName }
        }
        if (-not $PythonBase) { throw 'No se encontro Python 3.12 o posterior. Instale Python desde python.org marcando Add Python to PATH y vuelva a ejecutar este archivo.' }
        & $PythonBase @argumentos -c 'import sys; sys.exit(0 if sys.version_info >= (3,12) else 1)'
        if ($LASTEXITCODE -ne 0) { throw 'La version de Python no es compatible.' }
        & $PythonBase @argumentos -m venv (Join-Path $raizProyecto '.venv')
        if ($LASTEXITCODE -ne 0) { throw 'No se pudo crear el entorno Python del proyecto.' }
    }
    & $pythonEntorno -m pip install -r (Join-Path $raizProyecto 'requirements.txt')
    if ($LASTEXITCODE -ne 0) { throw 'No se instalaron las dependencias. Revisa el mensaje anterior y la conexion. Si indica Long Path o ruta demasiado larga, descomprime el ZIP en una carpeta corta, como C:\ETL, y prepara alli el entorno.' }
    & $pythonEntorno -m ipykernel install --prefix (Join-Path $raizProyecto '.venv') --name dataretail360_proyecto --display-name 'Python - DataRetail360'
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo registrar el kernel local.' }
    & $pythonEntorno -c 'import pandas, matplotlib, sqlalchemy, jupyterlab, nbformat, nbclient, ipykernel, pyarrow'
    if ($LASTEXITCODE -ne 0) { throw 'Las dependencias no se pueden importar.' }
    Write-Host 'ENTORNO PREPARADO. Ya puedes ejecutar el archivo CMD correspondiente.' -ForegroundColor Green
    exit 0
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}
