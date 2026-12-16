param([int]$Port = 8000)
$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
try {
    $exe = if (Test-Path .venv\Scripts\python.exe) { ".venv\Scripts\python.exe" } else { "python" }
    & $exe -m api serve --port $Port
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
