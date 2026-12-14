FROM python:3.12.11-slim
COPY --from=ghcr.io/astral-sh/uv:0.8.17 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-default-groups --group subnet --group optimizer \
    && useradd --create-home gridflex \
    && install -d -o gridflex -g gridflex /app/.runtime /network
COPY gridflex gridflex
COPY neurons neurons
COPY packages packages
COPY scripts scripts
ENV PATH="/app/.venv/bin:$PATH"
USER gridflex
EXPOSE 9100
ENTRYPOINT ["python", "-m"]
CMD ["neurons.miner", "--host", "0.0.0.0"]
