param([string]$Modelo='qwen2.5-coder:1.5b', [switch]$SoloIniciar)
$ErrorActionPreference='Stop'
try {
    $comando=Get-Command ollama -ErrorAction SilentlyContinue
    $ejecutable=if ($comando) { $comando.Source } else { Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe' }
    if (-not (Test-Path -LiteralPath $ejecutable)) {
        if ($SoloIniciar) { Write-Host 'IA local no instalada. Puede preparar Ollama con PREPARAR_IA_LOCAL.cmd.'; exit 0 }
        Write-Host 'Instalando Ollama. Requiere Internet y espacio para el programa y modelo.'
        & winget install --id Ollama.Ollama --exact --silent --accept-source-agreements --accept-package-agreements --disable-interactivity
        if ($LASTEXITCODE -ne 0) { throw 'No se pudo instalar Ollama. Puede instalarlo desde https://ollama.com/download/windows.' }
    }
    if (-not (Test-Path -LiteralPath $ejecutable)) { throw 'No se encontro ollama.exe despues de instalar.' }
    try { Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' -TimeoutSec 3 | Out-Null }
    catch {
        $env:OLLAMA_HOST='127.0.0.1:11434'
        Start-Process -FilePath $ejecutable -ArgumentList 'serve' -WindowStyle Hidden
        $iniciado=$false
        for ($intento=0; $intento -lt 15; $intento++) {
            Start-Sleep -Seconds 1
            try { Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' -TimeoutSec 2 | Out-Null; $iniciado=$true; break } catch {}
        }
        if (-not $iniciado) { throw 'Ollama no inicio en el puerto local 11434.' }
    }
    if ($SoloIniciar) { exit 0 }
    Write-Host "Descargando modelo local $Modelo. Se reutiliza si ya esta descargado."
    & $ejecutable pull $Modelo
    if ($LASTEXITCODE -ne 0) { throw 'No se completo la descarga del modelo.' }
    Write-Host 'IA local preparada. Abra Streamlit y seleccione IA local gratuita (Ollama).'
} catch { Write-Host $_.Exception.Message -ForegroundColor Red; exit 1 }
