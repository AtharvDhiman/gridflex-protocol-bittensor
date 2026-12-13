#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")/.."
export NEXT_TELEMETRY_DISABLED=1
uv sync --locked
cd apps/web
npm ci --no-fund
