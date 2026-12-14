$ErrorActionPreference = 'Stop'
Push-Location (Split-Path $PSScriptRoot -Parent)
try {
    uv run --locked --no-default-groups --group optimizer --group subnet python -m neurons.miner @args
    exit $LASTEXITCODE
} finally { Pop-Location }
