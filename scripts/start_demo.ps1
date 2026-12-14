$ErrorActionPreference = 'Stop'
Push-Location (Split-Path $PSScriptRoot -Parent)
try {
    uv run --locked python -m scripts.start_demo @args
    exit $LASTEXITCODE
} finally { Pop-Location }
