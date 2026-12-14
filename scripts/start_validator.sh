#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")/.."
exec uv run --locked --no-default-groups --group optimizer --group subnet python -m neurons.validator "$@"
