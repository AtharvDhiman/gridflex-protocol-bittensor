FROM python:3.12.11-slim
WORKDIR /opt/gridflex
ENV PYTHONUNBUFFERED=1 GRIDFLEX_PROFILE=demo GRIDFLEX_HEAVY=0 PORT=8000
COPY apps/api/requirements-lite.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --require-hashes -r /tmp/requirements.txt \
    && useradd --create-home gridflex
COPY apps/api apps/api
COPY gridflex gridflex
COPY workers workers
COPY models models
COPY apps/web/public/benchmarks.json apps/web/public/benchmarks.json
USER gridflex
EXPOSE 8000
CMD ["sh","-c","exec uvicorn apps.api.main:app --host 0.0.0.0 --port \"$PORT\" --workers 1"]
