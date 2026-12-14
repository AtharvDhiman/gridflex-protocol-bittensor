FROM python:3.12.11-slim
WORKDIR /opt/gridflex
ENV PYTHONUNBUFFERED=1 GRIDFLEX_PROFILE=demo GRIDFLEX_HEAVY=0 PORT=8000
COPY apps/api/requirements-lite.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --require-hashes -r /tmp/requirements.txt \
    && useradd --create-home gridflex
COPY apps/api apps/api
COPY gridflex gridflex
COPY workers workers
COPY models/registry.json models/registry.json
COPY apps/web/public/benchmarks.json apps/web/public/benchmarks.json
COPY benchmarks/subnet-refresh/bittensor-local-round.json benchmarks/subnet-refresh/bittensor-local-round.json
USER gridflex
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.getenv('PORT','8000')+'/health/ready',timeout=3)"
CMD ["sh","-c","exec uvicorn apps.api.main:app --host 0.0.0.0 --port \"$PORT\" --workers 1"]
