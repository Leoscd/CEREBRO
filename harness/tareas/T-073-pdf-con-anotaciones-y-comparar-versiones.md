---
id: T-073
titulo: PDF con anotaciones y comparar versiones
estado: en-curso
rama: codex/T-073-pdf-con-anotaciones-y-comparar-versiones
creada: 2026-12-07
depende: T-085
pr:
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
- [ ] CA1 Un resaltado en la página 2 queda guardado y aparece al recargar; el SHA-256 de la versión no cambia.
- [ ] CA2 Rectángulos vacíos, fuera de la hoja, no finitos o más de 50 → 422.
- [ ] CA3 Comparar v1 y v2 de un PDF de prueba marca la palabra cambiada en la página correcta y ninguna otra.
- [ ] CA4 Ruta nueva: versión inexistente, otra empresa, usuario sin acceso y archivo no visible para el cliente → 404.
- [ ] CA5 CA1 y CA3 probados en el navegador, también con las páginas sincronizadas. Evidencia en la bitácora.
- [ ] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Comparar imágenes y planos (T-086) o modelos 3D. Firmas digitales. Descargar el PDF con las anotaciones adentro.

## Bitácora del ejecutor
<!-- Codex escribe acá mientras trabaja: decisiones, supuestos, dudas, lo que no pudo hacer. -->

## Dictamen del auditor
<!-- Claude: APROBAR / CAMBIOS / RECHAZAR + motivos. Leo: merge sí/no. -->
