---
id: T-070
titulo: DWG directo convertido en el servidor
estado: hecha
rama: codex/T-070-dwg-directo-convertido-en-el-servidor
creada: 2026-12-07
depende: — (etapa 2 en main)
pr: '#125'
---

## Objetivo
Se sube el **DWG tal cual** y el gestor lo convierte por detrás a DXF para mostrarlo, indexar sus textos y sus capas, sin que nadie exporte a mano.

## Contexto mínimo
- Decisión de Leo (2026-12-07): abrir DWG directo. Plan: `docs/PLAN.md` → "Visores", fila DWG (LibreDWG `dwg2dxf`, GPL, **solo como proceso aparte y sin modificar**) y riesgo 6 (licencias).
- Pipeline DXF existente: `app/services/dxf.py` y `app/worker.py` → `procesar_dxf` (T-038), proceso aislado (T-043).

## Alcance
- Tocar: `Dockerfile` (instalar LibreDWG, ver abajo), `app/services/dwg.py` (nuevo), `app/worker.py`, `app/routers/archivos.py` (encolar al subir `.dwg`), `app/config.py` y `.env.example`
  (`DWG_MAX_MB`), `tests/test_dwg.py` (nuevo), `docs/LICENCIAS.md` (nuevo o existente: dejar escrito que LibreDWG se usa como programa aparte).
- No tocar: `app/services/dxf.py` salvo para aceptar el DXF convertido, `app/permisos.py`, migraciones existentes.

## Diseño pedido
- Instalar `dwg2dxf` en la imagen desde el paquete oficial de Debian de la imagen base (`python:3.12-slim`); si no existe o no se puede fijar la versión, **pará y reportá**.
- `dwg.a_dxf(ruta) -> Path`: ejecuta `dwg2dxf` en el proceso aislado (tope de tiempo y memoria de T-043), en un temporal, sin red; DXF resultante → mismo pipeline que un DXF subido
  (SVG, capas, textos) y se guarda como derivado `dxf` del DWG (para el visor interactivo de T-071).
- DWG ilegible o demasiado grande → `vista="error"` como en T-038. En desarrollo sin `dwg2dxf` → `vista="sin_conversor"` con mensaje claro.

## Criterios de aceptación
- [x] CA1 Con un DWG de prueba (generalo convirtiendo el DXF de `tests/test_dxf.py` con `dxf2dwg` en CI, o incluí uno mínimo propio sin datos reales): subirlo → derivado `dxf` y `svg`, capas y textos en la búsqueda.
- [x] CA2 Sin `dwg2dxf` → `sin_conversor`; DWG roto → `error`, sin reintentos infinitos.
- [x] CA3 Aislamiento: el derivado de otra empresa → 404.
- [x] CA4 La prueba de humo de Compose sigue en verde con la imagen nueva.
- [x] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Guardar cambios en el DWG desde el navegador.

## Bitácora del ejecutor

- 2026-12-17. Parada por falta del paquete exigido. Desde main `2f5fc32`, la imagen oficial `python:3.12-slim` corresponde a Debian Trixie. El índice `trixie/main/Contents-amd64.gz` de deb.debian.org no contiene `dwg2dxf` ni `dxf2dwg`. Los índices `main/binary-amd64/Packages.xz` de trixie, trixie-updates y trixie-security tampoco ofrecen LibreDWG. Falta una fuente autorizada para fijar el conversor. T-071 depende de esta tarea.

- 2026-12-17. Leo autorizó cambiar la fuente del conversor.

  > Sí, autorizo compilar LibreDWG desde su código fuente oficial, fijando versión y SHA-256, y ejecutarlo como proceso independiente en Docker. Dejalo textual y con fecha en la Bitácora y seguí con T-070 y T-071 sin subagentes hasta tener CI verde.

- 2026-12-17. Compilé en Ubuntu (WSL) el tarball oficial de GNU LibreDWG 0.15 con SHA-256 `0be320387464f1ef272cd0fdfe89ef3cebe2f9e01de53371a98e4baf6e7784ac`. Usé pkg-config temporal para configurar la compilación. La imagen compila ambos programas y conserva dwg2dxf. Probé que el filtro seccomp deniega la creación de sockets y que el conversor rechaza un archivo roto.

- 2026-12-17. Generé un DWG R2000 propio de 3,85 × 2 m con dxf2dwg. Probé la subida con el gestor en Windows y el ejecutable en WSL. Se guardaron DXF y SVG, la búsqueda encontró «MUROS» y «turquesina» y otra empresa obtuvo 404. La prueba de pytest sustituye el proceso externo para correr también sin LibreDWG. El build de Docker prueba la ida y vuelta real y verifica capa y texto. El conversor reserva un DXF temporal por ejecución. Se elimina al fallar la conversión o al finalizar la lectura en el worker.

- 2026-12-17. Pasaron los sensores rápidos y la suite local con cuatro omisiones. Volví a probar la subida con el ejecutable real después del ajuste del archivo temporal. La prueba de Compose del [PR #125](https://github.com/Leoscd/CEREBRO/actions/runs/50181544198/job/154755450976) pasó con la imagen nueva.

## Dictamen del auditor

DICTAMEN: APROBAR (Claude, 2026-12-18). LibreDWG 0.15 compilado desde la fuente oficial con SHA-256 fijo, como programa aparte, sin red y con topes de tiempo y memoria. Probado con dos DWG reales del piloto (formato AC1032): 1.213 y 46.510 entidades, las mismas que contó AutoCAD; conversión en menos de 1 s y vista en unos 30 s. No bloquea: el DXF pesa unas 6 veces más que el DWG, así que `DXF_MAX_MB` (50) corta desde unos 9 MB de DWG, antes que `DWG_MAX_MB`. Merge: #125.
