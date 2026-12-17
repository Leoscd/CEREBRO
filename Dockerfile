FROM node:22.18.0-bookworm-slim AS conversor
WORKDIR /srv/app/frontend-vendor
COPY frontend-vendor/package.json frontend-vendor/package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY frontend-vendor/convertir-ifc.mjs ./

FROM python:3.12-slim AS libredwg
RUN apt-get update && apt-get install -y --no-install-recommends build-essential pkg-config xz-utils
WORKDIR /build
ADD --checksum=sha256:0be320387464f1ef272cd0fdfe89ef3cebe2f9e01de53371a98e4baf6e7784ac https://ftp.gnu.org/gnu/libredwg/libredwg-0.15.tar.xz fuente.tar.xz
RUN tar -xf fuente.tar.xz --strip-components=1 \
    && ./configure CFLAGS=-O1 --disable-shared --disable-bindings --disable-docs --disable-json \
    && make -j2 -C src && make -C programs dwg2dxf dxf2dwg

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv/app

RUN apt-get update && apt-get install -y --no-install-recommends libseccomp2 \
    && rm -rf /var/lib/apt/lists/* && useradd --create-home --uid 10001 gsp
COPY --from=libredwg /build/programs/dwg2dxf /usr/local/bin/

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY scripts ./scripts
COPY kit-agentes ./kit-agentes
COPY --from=conversor /usr/local/bin/node /usr/local/bin/node
COPY --from=conversor /srv/app/frontend-vendor ./frontend-vendor

USER gsp
RUN --network=none --mount=type=bind,from=libredwg,source=/build/programs,target=/tools <<'SH'
set -eu
cd /tmp
python - <<'PY'
import ezdxf
doc = ezdxf.new("R2000", units=6)
doc.layers.add("COTAS", color=3)
doc.modelspace().add_line((0, 0), (3.85, 0))
doc.modelspace().add_text("Moldura turquesina", dxfattribs={"layer": "COTAS"})
doc.saveas("prueba.dxf")
PY
/tools/dxf2dwg -a r2000 -o prueba.dwg prueba.dxf
python -I /srv/app/app/services/dwg.py /usr/local/bin/dwg2dxf -o convertido.dxf prueba.dwg
python - <<'PY'
import ezdxf
doc = ezdxf.readfile("convertido.dxf")
assert "COTAS" in doc.layers
assert doc.modelspace().query("TEXT").first.dxf.text == "Moldura turquesina"
PY
rm prueba.dxf prueba.dwg convertido.dxf
SH
EXPOSE 8000
# Las migraciones corren antes de arrancar; si fallan, el contenedor no levanta.
CMD ["sh", "-c", "python -m app.db.migrar && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1 --proxy-headers --forwarded-allow-ips='*'"]
