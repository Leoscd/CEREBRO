---
id: T-084
titulo: Unidades reales al medir planos
estado: hecha
rama: codex/T-084-unidades-reales-al-medir-planos
creada: 2026-12-18
depende: —
pr: '#129'
---

## Objetivo
Que el visor de planos mida en la unidad en que el plano está **dibujado**, no en la que declara. Hoy una cota de 23,47 m se muestra como
"23,49 mm" en un plano que declara milímetros y está dibujado en metros, algo habitual en los planos del estudio.

## Contexto mínimo
- Encontrado al auditar T-071 (2026-12-18) con un DWG real del piloto. El mismo caso está medido en `spikes/s0-codex/resultados/T-076.md` → "Unidades":
  INSUNITS 4 (mm), extensión de 38 unidades, cota típica 2,78, y Leo confirmó metros con DIST.
- Visor: `frontend-vendor/entradas/cad.js` → `prepararMedicion` (`unidad = unidades[doc.header?.$INSUNITS]`). Panel: `#visor-cad` en `app/templates/archivo.html`.
- Servidor: `app/worker.py` → `_extraer_dxf` y `procesar_dxf` (guarda `meta.dxf`, para DXF y DWG); `app/services/dxf.py`.
- Regla de referencia, ya validada por el estudio: `detectar_unidad` en `D:/APLICACIONES/AUTOCAD-PYTHON/motor/presentar.py` (línea 72, **solo lectura**, fuera del
  repo). Una unidad es plausible si el dibujo mide entre 1,5 m y 1 km y la cota mediana entre 5 cm y 60 m; si la declarada es plausible, se respeta.

## Alcance
- Tocar: `app/services/dxf.py`, `app/worker.py` (guardar el resultado en `meta.dxf`), `frontend-vendor/entradas/cad.js` y su salida en `app/static/bundles/cad/`,
  `app/templates/archivo.html`, `app/static/style.css` si hace falta, `tests/test_dxf.py`, `tests/test_visor.py`.
- No tocar: `app/static/vendor/**`, `app/permisos.py`, migraciones, `D:/APLICACIONES/AUTOCAD-PYTHON`, el motor de AutoCAD del conector.

## Diseño pedido
- `dxf.unidades(doc)` devuelve la unidad declarada, la de dibujo (`m`, `cm` o `mm`) y un aviso o nada. Usa la regla de arriba con la extensión del espacio modelo y la
  mediana de las medidas de las `DIMENSION`, sin contar las que no se puedan leer. Se guarda en `meta.dxf.unidades`.
- Si la declarada es otra unidad conocida (pulgadas, pies, km…), se respeta. Si no hay datos para decidir, se usa la declarada y el aviso dice que no se pudo confirmar.
- El visor usa la unidad de dibujo y **muestra siempre en metros y m²** cuando es `m`, `cm` o `mm`, con formato argentino. Para las demás, como hoy.
- Si la de dibujo difiere de la declarada, un aviso corto y visible: "El plano declara milímetros, pero está dibujado en metros. Medimos en metros."
- Selector "Unidad del dibujo" (m, cm, mm) al lado de Medir, con la detectada elegida. El cambio recalcula la medición en pantalla y se recuerda por archivo en el navegador,
  igual que las capas.
- Un plano procesado antes de esta tarea no tiene `meta.dxf.unidades`: el visor usa la declarada, avisa que no está confirmada y deja elegir.

## Criterios de aceptación
- [ ] CA1 DXF propio que declara mm, con un recinto de 23,47 × 8 unidades y cotas de 2,78 y 2,99 → `dibujo = "m"` con aviso. El mismo plano en mm de verdad
  (23.470 × 8.000) → `"mm"` sin aviso. Uno en cm → `"cm"`.
- [ ] CA2 Sin cotas ni unidad declarada, o con una extensión ambigua → no falla y el aviso dice que no se pudo confirmar.
- [ ] CA3 En el navegador, con el primer plano de CA1: medir el lado largo da **23,47 m** y el recinto **187,76 m²**; con el plano en mm, los mismos valores. Captura en la Bitácora.
- [ ] CA4 Cambiar el selector a cm recalcula la medida en pantalla y se mantiene al recargar, solo en ese archivo.
- [ ] CA5 `python -m scripts.verificar_bundle` pasa.
- [ ] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

Los planos de prueba se generan en el código: no uses archivos del estudio ni de clientes.

## Fuera de alcance
- Cambiar las unidades dentro del DWG, enganchar la medición a vértices dentro de bloques, subir los topes de tamaño del visor.

## Bitácora del ejecutor

- La evidencia y las decisiones del ejecutor están en el cuerpo del PR #129.

## Dictamen del auditor

DICTAMEN: APROBAR (Claude, 2026-12-23). Probado con el plano real en el que apareció el error: la misma medición pasó de "23,49 mm" a "23,49 m", con el aviso de que declara milímetros y está dibujado en metros. La detección acierta en los dos planos del piloto (1.213 y 46.510 entidades); el selector recalcula al instante y el área sale en m². No bloquea: sin cotas se usa la unidad declarada, con aviso; los planos ya procesados no se vuelven a analizar hasta que haya una versión nueva. Merge: #129.
