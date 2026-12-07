---
id: T-071
titulo: Visor CAD interactivo
estado: lista
rama: codex/T-071-visor-cad-interactivo
creada: 2026-12-07
depende: T-070
pr:
---

## Objetivo
Los planos DXF y DWG se ven en un visor CAD de verdad: **prender y apagar capas**, zoom y paneo fluidos, y **medir distancias y áreas** sobre el plano.

## Contexto mínimo
- Maqueta (2026-12-07), modo **Plano**: lista de capas con casillas a la izquierda, barra con Capas, Medir, Comentar, Zoom; medición dibujada sobre el plano.
- Bundle T-065 (`frontend-vendor/entradas/cad.js` → `app/static/bundles/cad/`, con `dxf-viewer`, MPL-2.0). DXF: el original o el derivado `dxf` del DWG (T-070).
- Hoy el DXF se ve como SVG en `<img>` (T-038); la lista de capas está cortada en pantalla (encontrado el 2026-12-04).

## Alcance
- Tocar: `frontend-vendor/entradas/cad.js` y su salida, `app/static/archivo.js` (modo Plano), `app/templates/archivo.html`, `app/static/style.css`, `app/routers/archivos.py`
  (ruta del DXF a mostrar con el mismo control de acceso), `tests/test_visor.py`.
- No tocar: el SVG derivado (queda como vista previa y respaldo), `app/permisos.py`.

## Diseño pedido
- Cargar el DXF por una ruta con `obtener_archivo` (para DWG, el derivado `dxf`); `Content-Type` correcto, `nosniff`, `private, no-store`.
- Capas: lista con casillas, color de cada capa, "mostrar todas / ninguna"; el estado se recuerda por archivo en el navegador.
- Medir: distancia entre dos puntos (con enganche a vértices) y área de un polígono, en las unidades del dibujo (`$INSUNITS`), con formato argentino.
- Si el visor no puede cargar el DXF (muy grande o con errores), mostrar el SVG de respaldo y avisarlo.

## Criterios de aceptación
- [ ] CA1 La ficha de un DXF carga el bundle `cad` local y lista las capas del dibujo (las de `meta.dxf.capas`).
- [ ] CA2 Prueba de navegador registrada en la Bitácora: apagar una capa, medir 3,85 m entre dos vértices conocidos de un DXF de prueba y un área.
- [ ] CA3 Un DWG muestra su derivado DXF; otra empresa → 404 en la ruta del DXF.
- [ ] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Editar el dibujo en el navegador. Comentarios sobre el plano (T-072).

## Bitácora del ejecutor

## Dictamen del auditor
