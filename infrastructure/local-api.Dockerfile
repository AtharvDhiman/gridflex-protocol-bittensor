FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim
WORKDIR /code
ENV UV_LINK_MODE=copy GRIDFLEX_PROFILE=local GRIDFLEX_HEAVY=1 GRIDFLEX_DB=/data/gridflex.db
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-default-groups --group optimizer --group training
COPY apps/api apps/api
COPY gridflex gridflex
COPY workers workers
COPY scripts scripts
COPY models models
COPY apps/web/public/benchmarks.json apps/web/public/benchmarks.json
CMD [".venv/bin/uvicorn","apps.api.main:app","--host","0.0.0.0","--port","8000","--workers","1"]
