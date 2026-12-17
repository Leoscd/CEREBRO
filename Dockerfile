FROM node:22.18.0-bookworm-slim AS conversor
WORKDIR /srv/app/frontend-vendor
COPY frontend-vendor/package.json frontend-vendor/package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY frontend-vendor/convertir-ifc.mjs ./

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv/app

RUN useradd --create-home --uid 10001 gsp

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY scripts ./scripts
COPY kit-agentes ./kit-agentes
COPY --from=conversor /usr/local/bin/node /usr/local/bin/node
COPY --from=conversor /srv/app/frontend-vendor ./frontend-vendor

USER gsp
EXPOSE 8000
# Las migraciones corren antes de arrancar; si fallan, el contenedor no levanta.
CMD ["sh", "-c", "python -m app.db.migrar && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1 --proxy-headers --forwarded-allow-ips='*'"]
