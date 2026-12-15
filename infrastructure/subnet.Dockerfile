FROM python:3.12.11-slim
COPY --from=ghcr.io/astral-sh/uv:0.8.17 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
# An empty, unreadable file at the bind target prevents mounting a directory
# of keys there by mistake. Each role receives one file at container creation.
RUN uv sync --locked --no-default-groups --group subnet --group optimizer \
    && groupadd --gid 1000 gridflex \
    && useradd --uid 1000 --gid gridflex --create-home gridflex \
    && install -d -m 0755 /wallets/gridflex/hotkeys \
    && install -m 0000 /dev/null /wallets/gridflex/hotkeys/signer \
    && install -d -m 0700 -o gridflex -g gridflex /run/peer1 /run/peer2 \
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
