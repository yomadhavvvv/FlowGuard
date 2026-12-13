FROM node:22-bookworm-slim AS console
RUN --mount=type=bind,source=web,target=/source --mount=type=secret,id=proxy_ca \
    if [ -f /run/secrets/proxy_ca ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/proxy_ca; fi; \
    mkdir /build && cp -r /source/. /build/ && cd /build && npm ci --no-audit --no-fund && npm run build && cp -r dist /console

FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /srv/flowguard
RUN --mount=type=bind,target=/source --mount=type=bind,from=console,source=/console,target=/console --mount=type=secret,id=proxy_ca \
    if [ -f /run/secrets/proxy_ca ]; then export PIP_CERT=/run/secrets/proxy_ca; fi; \
    apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/* && \
    pip install --no-cache-dir -r /source/requirements.lock && \
    cp -r /source/app /source/migrations /source/ml /source/demo /source/artifacts /source/data . && \
    mkdir web && cp -r /console web/dist && chmod -R a+rX /srv/flowguard
USER 65532:65532
EXPOSE 3000
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","3000","--no-access-log"]
