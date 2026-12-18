---
id: T-071
titulo: Visor CAD interactivo
estado: hecha
rama: codex/T-071-visor-cad-interactivo
creada: 2026-12-07
depende: T-070
pr: '#127'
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
- [x] CA1 La ficha de un DXF carga el bundle `cad` local y lista las capas del dibujo (las de `meta.dxf.capas`).
- [x] CA2 Prueba de navegador registrada en la Bitácora: apagar una capa, medir 3,85 m entre dos vértices conocidos de un DXF de prueba y un área.
- [x] CA3 Un DWG muestra su derivado DXF; otra empresa → 404 en la ruta del DXF.
- [x] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Editar el dibujo en el navegador. Comentarios sobre el plano (T-072).

## Bitácora del ejecutor

- 2026-12-17. Probé en Chromium el DXF y el DWG R2000 del ensayo de T-070. Apagué COTAS, recargué y comprobé que siguiera apagada solo en ese archivo. Probé Todas, Ninguna, zoom, paneo y encuadre. Medí 3,85 m en los dos archivos con clics próximos a los vértices y 7,70 m² al cerrar el rectángulo de 3,85 × 2 m. Probé la apertura de una capa congelada en otro DXF. La copia en memoria permite al visor conservar su geometría.

- 2026-12-17. El visor carga el DXF en un worker local y reutiliza la fuente Liberation Sans de PDF.js. Para limitar el consumo al conservar entidades y geometría elegí mostrar el SVG por encima de 25 MiB de DXF. Forcé un error de descarga y verifiqué el aviso y la vista SVG. En móvil el panel de capas se abre a pedido. Capturas locales en `data/t071-evidencia/` de la carpeta compartida: `area.png`, `distancia.png`, `dwg.png`, `movil.png`, `congelada.png` y `respaldo.png`.

- 2026-12-17. Pasaron los sensores rápidos y la suite completa con cuatro omisiones. `scripts.verificar_bundle` comprobó el manifiesto y la igualdad byte por byte de las dos compilaciones. La prueba privada de DXF y DWG comprueba el 404 entre empresas, el tipo de contenido, nosniff y la política de caché.

- 2026-12-17. Integré la rama del PR #125 con el ajuste de limpieza de temporales y repetí las 41 pruebas de DWG, DXF, visor y permisos. Pasaron todas.

## Dictamen del auditor

DICTAMEN: APROBAR (Claude, 2026-12-18). Recorrido en el navegador con los dos planos reales del piloto: 106 capas, abre en menos de 8 s con 46.510 entidades, capas y zoom correctos. Cumple lo pedido, pero la tarea pedía usar `$INSUNITS` y eso rotula mal los planos que declaran mm y están en metros: se corrige en T-084. No bloquea: el enganche ignora vértices dentro de bloques; desde 25 MiB de DXF (unos 4 MB de DWG) se ve el SVG; el SVG se saltea 11 textos en cada plano. Merge: #127.
