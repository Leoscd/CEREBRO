---
id: T-086
titulo: Comparar imágenes y planos
estado: hecha
rama: codex/T-086-comparar-imagenes-y-planos
creada: 2026-12-23
depende: T-073
pr: '#142'
---

## Objetivo
Superponer dos versiones de una imagen o de un plano DXF/DWG y ver de un vistazo qué cambió.

## Contexto mínimo
- Comparar versiones en el visor: `app/static/comparar.js` y la ruta por número de versión (T-073).
- Plano interactivo: `frontend-vendor/entradas/cad.js`. Cada `DxfViewer` corre la escena según su propio `GetOrigin()`.
- **El SVG no sirve para superponer planos:** `app/services/dxf.py` → `svg` usa `Page(0, 0)`, que ajusta la hoja al contenido. Si una versión tiene una línea más afuera, todo el dibujo se corre.
- DXF de la versión actual: `vista_dxf` en `app/routers/archivos.py` (el propio archivo o el derivado del DWG). Tope del visor: 25 MiB (`iniciarCad` en `archivo.js`).

## Alcance
- Tocar: `frontend-vendor/entradas/cad.js`, `app/static/bundles/cad/` (solo regenerado), `app/static/comparar.js`, `app/static/archivo.js`, `app/templates/archivo.html`,
  `app/static/style.css`, `app/routers/archivos.py`, `tests/test_comparar.py`.
- No tocar: `app/services/dxf.py`, `app/worker.py`, `package.json` y su lock, `app/static/bundles/modelo/`, migraciones, `app/permisos.py`.

## Diseño pedido
- **Rutas** `GET /archivos/{id}/versiones/{numero}/vista.dxf`, `/vista.svg` y `/contenido`: mismas reglas, tipos y encabezados que las de la versión actual, compartiendo su código.
- **Planos:** dos visores superpuestos, alineados por coordenadas del dibujo (compensar la diferencia de `GetOrigin()`), con una sola cámara. Cada versión de un color, leyenda con su número y
  deslizador de opacidad. Al volver se liberan los dos.
- **Imágenes:** superpuestas desde la esquina superior izquierda, a la misma escala, con el mismo deslizador. Si miden distinto, avisar con las dos medidas.
- Si alguno de los DXF pasa el tope o no hay WebGL: los dos SVG lado a lado, **sin superponer**, con el motivo a la vista. Si las versiones declaran distinta unidad, avisar y no superponer.
- Los colores no son la única señal: la leyenda y el deslizador permiten distinguir las versiones sin depender del color.

## Criterios de aceptación
- [x] CA1 Dos versiones de un plano de prueba donde la segunda agrega una línea muy afuera del dibujo: las partes iguales coinciden exactamente (comprobar un vértice común en pantalla).
- [x] CA2 Zoom y movimiento mueven las dos versiones juntas; el deslizador va de ver solo una a ver solo la otra.
- [x] CA3 Con un DXF por encima del tope se ven los SVG lado a lado con el aviso.
- [x] CA4 Dos imágenes de distinta medida se superponen y avisan.
- [x] CA5 Rutas nuevas: versión inexistente, otra empresa, usuario sin acceso y archivo no visible para el cliente → 404.
- [x] CA6 `python -m scripts.verificar_bundle` pasa. CA1 a CA4 probados en el navegador con archivos propios, con la evidencia en la bitácora.
- [x] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Listar las diferencias entidad por entidad. Comparar modelos 3D.

## Bitácora del ejecutor
2026-12-24

Rutas de contenido, SVG y DXF por versión que reutilizan la autorización y respuesta del visor. Dos planos con cámara sincronizada y corrección de origen. Se separan si las unidades difieren, falta WebGL o se supera el tope. Imágenes a escala original con origen común. Leyenda y control de opacidad para aislar cada versión.

Chromium con dos DXF propios. Agregué una línea hasta x = 500045 y cambié el origen de escena. En los dos extremos del deslizador, el vértice común quedó en los mismos píxeles del visor (45,263), tras mover (85,283) y tras ampliar (63,267). Una tercera versión de 26.478.812 bytes con comentarios DXF activó el aviso de 25 MiB y dos SVG separados. Los PNG de 650 × 400 y 530 × 510 conservaron la escala y mostraron ambas medidas. Capturas locales en `.harness-runs/L010/t86/data/{planos,zoom,grande,fotos}.png`. También probé unidades declaradas diferentes (m y mm) y deshabilité WebGL en Chromium. Ambos casos presentaron los dos SVG con el motivo correspondiente.

Pruebas en verde. 404 pruebas aprobadas y 4 omitidas. Incluye tests/test_permisos.py. Sensores locales sin errores. python -m scripts.verificar_bundle produjo los mismos bytes en ambas compilaciones.

Revisar el desplazamiento relativo de los orígenes y los encabezados de las rutas históricas. Los SVG se usan sólo lado a lado.

## Dictamen del auditor
DICTAMEN: APROBAR (Claude, 2026-12-24). Bloqueantes: ninguno. Revisé la corrección de origen, la cámara única, la liberación de los visores y las rutas por versión.
Miré las capturas de los planos superpuestos y del respaldo de más de 25 MiB; unidades, WebGL e imágenes los tomé de la bitácora. Merge: #142.
