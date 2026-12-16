FROM node:22-bookworm-slim AS frontend
WORKDIR /web
ENV GRIDFLEX_STATIC_EXPORT=1 NEXT_PUBLIC_GRIDFLEX_API="" NEXT_PUBLIC_GRIDFLEX_LIGHT_PREVIEW=1 NEXT_TELEMETRY_DISABLED=1
COPY apps/web/package.json apps/web/package-lock.json ./
COPY apps/web/scripts ./scripts
RUN npm ci --no-fund
COPY apps/web/ ./
RUN npm run build
# Provide the same on-device solver for private accounts as the static edition.
# The browser downloads this bundle only when a user runs a private simulation.
COPY gridflex/ /gridflex/
RUN node scripts/prepare-browser.mjs

FROM python:3.12.11-slim
WORKDIR /opt/gridflex
ENV PYTHONUNBUFFERED=1 GRIDFLEX_PROFILE=render-preview GRIDFLEX_HEAVY=0 \
    GRIDFLEX_STATIC_DIR=/opt/gridflex/site GRIDFLEX_DB=/tmp/gridflex/preview.db
COPY apps/api/requirements-lite.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --require-hashes -r /tmp/requirements.txt \
    && useradd --create-home gridflex
COPY apps/api apps/api
COPY gridflex gridflex
COPY workers workers
COPY models/registry.json models/registry.json
COPY apps/web/public/benchmarks.json apps/web/public/benchmarks.json
COPY benchmarks/subnet-refresh/bittensor-local-round.json benchmarks/subnet-refresh/bittensor-local-round.json
COPY benchmarks/testnet/ benchmarks/testnet/
COPY --from=frontend /web/out ./site
USER gridflex
EXPOSE 10000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s \
  CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.getenv('PORT','10000')+'/health/ready',timeout=3)"
CMD ["sh", "-c", "exec uvicorn apps.api.main:app --host 0.0.0.0 --port \"${PORT:-10000}\" --workers 1"]
