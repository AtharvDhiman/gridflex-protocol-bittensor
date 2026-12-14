[CmdletBinding()]
param([switch]$WithBrowser)

$ErrorActionPreference = 'Stop'
$env:NEXT_TELEMETRY_DISABLED = '1'
Push-Location (Split-Path $PSScriptRoot -Parent)
try {
    uv sync --locked
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    Push-Location 'apps/web'
    try {
        npm ci --no-fund
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        if ($WithBrowser) {
            npm exec -- playwright install chromium
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        }
    } finally { Pop-Location }
} finally { Pop-Location }
Write-Host 'Start the demo with scripts/start_demo.ps1'
