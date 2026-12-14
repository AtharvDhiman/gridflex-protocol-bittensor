FROM python:3.12.11-slim
COPY --from=ghcr.io/astral-sh/uv:0.8.17 /uv /usr/local/bin/uv
WORKDIR /code
# An empty Compose volume inherits ownership of this directory.
ENV UV_LINK_MODE=copy PYTHONUNBUFFERED=1 GRIDFLEX_PROFILE=local GRIDFLEX_HEAVY=1 GRIDFLEX_DB=/data/gridflex.db
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-default-groups --group optimizer --group training \
    && useradd --create-home gridflex \
    && install -d -o gridflex -g gridflex /data /network
COPY apps/api apps/api
COPY gridflex gridflex
COPY workers workers
COPY scripts scripts
COPY models models
COPY apps/web/public/benchmarks.json apps/web/public/benchmarks.json
USER gridflex
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s \
  CMD .venv/bin/python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/ready',timeout=3)"
CMD [".venv/bin/uvicorn","apps.api.main:app","--host","0.0.0.0","--port","8000","--workers","1"]
