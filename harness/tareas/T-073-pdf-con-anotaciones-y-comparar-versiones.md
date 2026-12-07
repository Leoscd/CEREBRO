---
id: T-073
titulo: PDF con anotaciones y comparar versiones
estado: lista
rama: codex/T-073-pdf-con-anotaciones-y-comparar-versiones
creada: 2026-12-07
depende: T-072
pr:
---

## Objetivo
Los PDF se pueden **resaltar y anotar** sin modificar el archivo, y cualquier archivo se puede **comparar entre dos versiones**: PDF lado a lado sincronizados,
imágenes y planos superpuestos.

## Contexto mínimo
- Maqueta (2026-12-07), modo **PDF**: Resaltar, Comentar, "Comparar v2 / v3" con las diferencias marcadas. Pestaña **Versiones** con botón Comparar (T-066).
- Visor PDF actual: `pdfjs-dist` vendorizado (`app/static/vendor/pdfjs/`, `archivo.js` → `iniciarPdf`). El mismo paquete trae el visor con editor de anotaciones (`web/pdf_viewer.mjs`).
- Comentarios con ancla `pdf` (T-072).

## Alcance
- Tocar: `app/static/vendor/pdfjs/` (sumar los archivos del visor de `pdfjs-dist` **con la misma versión** y actualizar su `ORIGEN.json`), `app/static/archivo.js`, `app/templates/archivo.html`,
  `app/static/style.css`, `app/routers/archivos.py` (ruta para comparar dos versiones del mismo archivo), `app/services/comentarios.py` (resaltados como comentarios con ancla `pdf` y rectángulos),
  `tests/test_comparar.py` (nuevo).
- No tocar: los bytes de las versiones (las anotaciones nunca se escriben dentro del PDF), `app/permisos.py`.

## Diseño pedido
- Resaltar y anotar: el resaltado y la nota se guardan como comentario con ancla `{"tipo":"pdf","pagina","rects":[...]}`; al abrir, se dibujan como capa encima.
- Comparar: elegir dos versiones del mismo archivo. PDF → dos visores lado a lado con desplazamiento y página sincronizados, y diferencias de texto por página resaltadas.
  Imagen y plano (SVG/DXF) → superpuestos con un deslizador de opacidad y colores distintos para cada versión.
- La ruta de comparar valida que las dos versiones sean del mismo archivo y visible para el usuario.

## Criterios de aceptación
- [ ] CA1 Un resaltado en la página 2 queda guardado y aparece al recargar; el SHA-256 de la versión no cambia.
- [ ] CA2 Comparar v1 y v2 de un PDF de prueba marca la palabra cambiada en la página correcta.
- [ ] CA3 Comparar versiones de archivos distintos o de otro proyecto → 404.
- [ ] CA4 `verificar_vendor` sigue pasando con los archivos nuevos de `pdfjs-dist`.
- [ ] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Firmas digitales en PDF. Comparar modelos 3D (después).

## Bitácora del ejecutor

## Dictamen del auditor
