---
id: T-070
titulo: DWG directo convertido en el servidor
estado: lista
rama: codex/T-070-dwg-directo-convertido-en-el-servidor
creada: 2026-12-07
depende: — (etapa 2 en main)
pr:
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
- [ ] CA1 Con un DWG de prueba (generalo convirtiendo el DXF de `tests/test_dxf.py` con `dxf2dwg` en CI, o incluí uno mínimo propio sin datos reales): subirlo → derivado `dxf` y `svg`, capas y textos en la búsqueda.
- [ ] CA2 Sin `dwg2dxf` → `sin_conversor`; DWG roto → `error`, sin reintentos infinitos.
- [ ] CA3 Aislamiento: el derivado de otra empresa → 404.
- [ ] CA4 La prueba de humo de Compose sigue en verde con la imagen nueva.
- [ ] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Guardar cambios en el DWG desde el navegador.

## Bitácora del ejecutor

## Dictamen del auditor
