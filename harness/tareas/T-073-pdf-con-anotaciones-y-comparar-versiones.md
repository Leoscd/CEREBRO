---
id: T-073
titulo: PDF con anotaciones y comparar versiones
estado: hecha
rama: codex/T-073-pdf-con-anotaciones-y-comparar-versiones
creada: 2026-12-07
depende: T-085
pr: '#141'
---

## Objetivo
**Resaltar** texto de un PDF y anotarlo sin modificar el archivo, y **comparar dos versiones** de un PDF lado a lado con las diferencias marcadas.
Imágenes y planos superpuestos van en T-086.

## Contexto mínimo
- Visor: `iniciarPdf` en `app/static/archivo.js`. Dibuja una página por vez en un canvas, sin capa de texto.
- `app/static/vendor/pdfjs/pdf.mjs` (6.5.438) **ya exporta `TextLayer`**: no hace falta sumar archivos del paquete ni tocar `ORIGEN.json`.
- Comentarios con ancla `pdf`: `app/services/comentarios.py` (T-072).
- `GET /archivos/{id}/contenido` y `/vista.pdf` sirven solo la versión actual (`_vista_derivada`, `_obtener_version` en `app/routers/archivos.py`). `_obtener_version` ya acepta un número.
- Pestaña Versiones: botón "Comparar" deshabilitado en `app/templates/archivo.html`.

## Alcance
- Tocar: `app/static/archivo.js`, `app/static/comparar.js` (nuevo), `app/static/comentarios.js`, `app/templates/archivo.html`, `app/static/style.css`,
  `app/routers/archivos.py`, `app/services/comentarios.py`, `tests/test_comparar.py` (nuevo), `tests/test_comentarios.py`.
- No tocar: `app/static/vendor/`, los bytes de las versiones, `app/permisos.py`, migraciones, bundles.

## Diseño pedido
- **Resaltar:** capa de texto sobre la página. Con texto seleccionado, "Resaltar" abre un comentario con `{"tipo":"pdf","pagina":n,"rects":[[x,y,ancho,alto],…]}`: valores entre 0 y 1
  relativos a la página, de 1 a 50 rectángulos, sin salirse de la hoja. Se dibuja encima al abrir y sigue el zoom. Si la hoja no tiene texto (escaneada), "Resaltar" lo avisa.
- **Ruta nueva:** `GET /archivos/{id}/versiones/{numero}/vista.pdf`, que sirve el PDF de esa versión (el original o el derivado) con `obtener_archivo` y los encabezados de `_vista_derivada`.
- **Comparar:** desde Versiones se eligen dos versiones que tengan PDF. El visor muestra las dos lado a lado, con página, zoom y desplazamiento sincronizados y un botón para volver. Sin página
  nueva. En pantallas angostas, una debajo de la otra.
- **Diferencias:** por página y por palabra, marcando lo que falta en una y lo que se agregó en la otra, con el texto que da pdf.js. Si una página pasa de 5.000 palabras o no tiene texto,
  avisar que no se comparó. Si las versiones tienen distinta cantidad de páginas, decirlo.
- Si una de las versiones no tiene PDF disponible, no se ofrece para comparar.

## Criterios de aceptación
- [x] CA1 Un resaltado en la página 2 queda guardado y aparece al recargar; el SHA-256 de la versión no cambia.
- [x] CA2 Rectángulos vacíos, fuera de la hoja, no finitos o más de 50 → 422.
- [x] CA3 Comparar v1 y v2 de un PDF de prueba marca la palabra cambiada en la página correcta y ninguna otra.
- [x] CA4 Ruta nueva: versión inexistente, otra empresa, usuario sin acceso y archivo no visible para el cliente → 404.
- [x] CA5 CA1 y CA3 probados en el navegador, también con las páginas sincronizadas. Evidencia en la bitácora.
- [x] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Comparar imágenes y planos (T-086) o modelos 3D. Firmas digitales. Descargar el PDF con las anotaciones adentro.

## Bitácora del ejecutor
2026-12-24

Resaltado con la capa de texto de pdf.js y rectángulos relativos guardados en el hilo. Ruta por versión para PDF original o derivado con las reglas del visor. Comparación por página con navegación sincronizada y diferencias por palabra hasta 5.000 palabras por lado.

Chromium, dos PDF propios de dos páginas. Seleccioné «Planta Sur Esc» en la segunda, guardé el hilo y volví desde la lista tras recargar. El SHA-256 del contenido se mantuvo. Sin diferencias en la primera página, sólo «Norte» y «Sur» en la segunda. Tras ampliar, ambos paneles quedaron a 35 px de desplazamiento horizontal. Volver recuperó el resaltado. Capturas locales en `.harness-runs/L010/t73/data/{resaltado,comparar1,comparar2}.png`. El primer pase detectó que un identificador inválido de un PDF derivado interrumpía el historial. Se omite ese derivado y se comprueba que la ficha siga accesible y la ruta responda 404 cuando no existe otro PDF. En un PDF sin texto de tres páginas aparecieron ambos avisos. Con 420 px de ancho las versiones quedaron una debajo de otra.

Pruebas en verde. 403 pruebas aprobadas y 4 omitidas. Incluye tests/test_permisos.py. Sensores locales sin errores.

Revisar límites de los rectángulos y alineación de las palabras. La comparación usa el texto disponible en pdf.js, sin OCR.

## Dictamen del auditor
DICTAMEN: APROBAR (Claude, 2026-12-24). Bloqueantes: ninguno. Revisé la ruta por versión, la validación de rectángulos y la comparación por palabra.
Miré la captura de la comparación; el resaltado en el navegador lo tomé de la bitácora. Merge: #141.
Calidad (no bloquea): sin texto en el PDF (escaneado) no hay resaltado ni comparación; el visor lo avisa.
