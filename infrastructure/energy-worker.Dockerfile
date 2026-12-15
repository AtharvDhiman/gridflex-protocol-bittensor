FROM python:3.12.11-slim
COPY --from=ghcr.io/astral-sh/uv:0.8.17 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-default-groups --group subnet --group optimizer --no-cache \
    && useradd --create-home gridflex \
    && install -d -m 0700 -o gridflex -g gridflex /data
COPY gridflex/__init__.py gridflex/carbon.py gridflex/chain.py gridflex/energy.py gridflex/forecasting.py \
    gridflex/incentives.py gridflex/ledger.py gridflex/optimization.py gridflex/protocol.py \
    gridflex/round_delegation.py gridflex/scenarios.py gridflex/transport.py ./gridflex/
COPY neurons/validator.py ./neurons/
COPY scripts/hosted_721.py scripts/energy_worker.py scripts/live_status.py scripts/public_energy.py ./scripts/
ARG GRIDFLEX_REVISION
ENV GRIDFLEX_REVISION=${GRIDFLEX_REVISION} \
    PATH="/app/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    HOME=/home/gridflex OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 RAYON_NUM_THREADS=1
# The entrypoint initializes the new private volume and drops privileges.
CMD ["python", "-m", "scripts.energy_worker"]
