#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")/.."
export NEXT_TELEMETRY_DISABLED=1
case "${1:-}" in
  "") ;;
  --with-browser) ;;
  *) echo "Usage: sh scripts/setup.sh [--with-browser]" >&2; exit 2 ;;
esac
uv sync --locked
cd apps/web
npm ci --no-fund
if [ "${1:-}" = "--with-browser" ]; then
  npm exec -- playwright install chromium
fi
