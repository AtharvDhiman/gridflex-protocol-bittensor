#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")/.."
exec uv run --locked python -m scripts.start_demo "$@"
