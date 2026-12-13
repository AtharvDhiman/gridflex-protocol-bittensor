$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$env:NEXT_TELEMETRY_DISABLED = '1'
uv sync --locked
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Push-Location 'apps/web'
try {
    npm ci --no-fund
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally { Pop-Location }
Write-Host 'Start API with uv run --locked uvicorn apps.api.main:app --port 8000'
Write-Host 'Start web in apps/web with npm run dev'
