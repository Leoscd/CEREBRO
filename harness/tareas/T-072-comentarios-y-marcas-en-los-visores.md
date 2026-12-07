---
id: T-072
titulo: Comentarios y marcas en los visores
estado: lista
rama: codex/T-072-comentarios-y-marcas-en-los-visores
creada: 2026-12-07
depende: T-071
pr:
---

## Objetivo
El equipo puede **marcar y comentar** sobre un plano, un modelo o un PDF: un número en el lugar exacto, un texto, y respuestas. Los comentarios quedan atados a la versión
y se ven en la pestaña Comentarios de la pantalla única.

## Contexto mínimo
- Maqueta (2026-12-07): marcas numeradas sobre el plano y pestaña **Comentarios** con autor y texto.
- Pantalla única (T-066), visor CAD (T-071), visor de modelos (T-067), visor PDF existente. Notificaciones: `app/services/notificaciones.py` (T-050). Auditoría.

## Alcance
- Tocar: `app/db/migraciones/0026_comentarios_archivo.sql` (nueva; ajustá el número al siguiente libre), `app/services/comentarios.py` y `app/routers/comentarios.py` (nuevos), `app/main.py`,
  `app/static/archivo.js` y bundles `cad`/`modelo` (solo para dibujar y crear marcas), `app/templates/archivo.html`, `tests/test_comentarios.py` (nuevo).
- No tocar: `app/permisos.py`, migraciones existentes.

## Diseño pedido
- Tabla `comentarios_archivo`: empresa, proyecto, archivo, versión, autor, `ancla` jsonb según el visor (`{"tipo":"plano","x","y"}`, `{"tipo":"modelo","punto":[x,y,z],"elemento":guid}`,
  `{"tipo":"pdf","pagina","x","y"}`), texto, `padre_id` para respuestas, `resuelto_en`, fechas. Un comentario de una versión anterior se muestra con la marca "versión anterior".
- Crear, responder y resolver (POST con CSRF); ver y comentar con acceso al archivo; resolver solo el autor o quien puede escribir en el proyecto. Cliente con acceso: ve y comenta (configurable después).
- Notificar a los miembros del proyecto con escritura cuando hay un comentario nuevo (no al autor).

## Criterios de aceptación
- [ ] CA1 Crear un comentario con ancla de plano, responderlo y resolverlo; la pestaña lo muestra y el visor dibuja la marca (prueba del API y del HTML).
- [ ] CA2 Un ancla mal formada → 422; un comentario sobre un archivo de otro proyecto → 404.
- [ ] CA3 Aislamiento: otra empresa no lista ni crea comentarios; un usuario sin acceso al proyecto → 404.
- [ ] CA4 Notificación al equipo, no al autor.
- [ ] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Menciones con @ y adjuntos en comentarios (después). Exportar comentarios a PDF.

## Bitácora del ejecutor

## Dictamen del auditor
