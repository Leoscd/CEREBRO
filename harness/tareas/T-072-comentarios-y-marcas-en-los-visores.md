---
id: T-072
titulo: Comentarios y marcas en los visores
estado: hecha
rama: codex/T-072-comentarios-y-marcas-en-los-visores
creada: 2026-12-07
pr: '#139'
---

## Objetivo
El equipo puede **comentar** cualquier archivo desde la pestaña Comentarios y, en un PDF o una imagen, **marcar el lugar exacto** con un número.
Los comentarios se responden, se resuelven y quedan atados a la versión. Las marcas en planos CAD y modelos llegan en T-085.

## Contexto mínimo
- Diseño: `docs/diseno/PANTALLA-UNICA.md` (marcas en ámbar; todo pasa en el panel, sin páginas nuevas).
- Panel: `app/templates/archivo.html` → `#zona-comentarios`, hoy vacía. Al cliente le aparece como primera pestaña.
- Visores: `app/static/archivo.js` → `iniciarPdf` (redibuja `#pagina-pdf` en cada página, zoom o cambio de ancho) e `iniciarImagen` (mueve la imagen con `transform`).
  `#visor-imagen` también se usa como vista SVG de respaldo de los planos: ahí **no** hay marcas en esta tarea.
- Acceso: `obtener_archivo` y `puede_escribir_en_proyecto` en `app/permisos.py`. Un cliente llega solo a los archivos con `visible_cliente`.
- Avisos: `app/services/notificaciones.py` → `redes_listo` ya elige a quienes pueden escribir, sin el autor.
- Tabla de ejemplo con claves compuestas por empresa: `app/db/migraciones/0025_laminas_modelo.sql`.

## Alcance
- Tocar: `app/db/migraciones/0027_comentarios_archivo.sql` (nueva), `app/services/comentarios.py`, `app/routers/comentarios.py` y `app/static/comentarios.js` (nuevos),
  `app/services/notificaciones.py`, `app/main.py`, `app/static/archivo.js`, `app/templates/archivo.html`, `app/static/style.css`, `tests/test_comentarios.py` (nuevo).
- No tocar: `app/permisos.py`, migraciones existentes, `frontend-vendor/`, `app/static/bundles/`, `scripts/checks/migraciones.lock` (lo sella el auditor).

## Diseño pedido
- **Tabla `comentarios_archivo`:** empresa, proyecto, archivo, versión, `numero` (correlativo por archivo, solo en los que abren hilo), autor, `ancla` jsonb o NULL,
  `texto` (1 a 2.000), `padre_id` (un solo nivel de respuestas), `visible_cliente` (falso por defecto), `resuelto_en`, `resuelto_por`, `creado_en`.
- **Anclas:** NULL = comentario general, vale para cualquier archivo. Validar desde ahora las cuatro formas, con números finitos y sin claves de más:
  - `{"tipo":"pdf","pagina":n,"x","y"}` y `{"tipo":"imagen","x","y"}`: `x` e `y` entre 0 y 1, relativos a la página o a la imagen.
  - `{"tipo":"plano","x","y"}`: coordenadas del dibujo. `{"tipo":"modelo","punto":[x,y,z],"elemento":GlobalId o null}`.
- **Rutas:** `GET` y `POST /archivos/{id}/comentarios`, `POST .../{comentario_id}/responder`, `POST .../{comentario_id}/resolver` (resuelve o reabre). JSON, con CSRF y
  auditoría en la misma transacción; la auditoría guarda el id, no el texto. El alta manda el número de versión que se estaba viendo; si no existe en ese archivo → 404.
- **Quién ve qué:** los comentarios del equipo son **internos**. Al abrir un hilo, alguien del equipo puede marcar "Visible para el cliente"; las respuestas heredan del hilo.
  Lo que escribe un cliente es siempre visible para los dos. Un hilo interno no existe para el cliente: ni en la lista ni al responder o resolver (404).
- **Permisos:** comenta y responde quien accede al archivo. Resuelve el autor del hilo o quien puede escribir en el proyecto.
- **Aviso** a quienes pueden escribir en el proyecto, menos al autor, con enlace a `/archivos/{id}#comentarios`, que abre la pestaña.
- **Pantalla:** lista con número, autor, fecha, respuestas y estado. Los de otra versión dicen "versión anterior · vN" y no dibujan marca. "Marcar" activa la elección del punto;
  tocar un comentario lleva a su página y resalta la marca, y tocar la marca abre el comentario. Las marcas siguen el zoom, el cambio de ancho y el movimiento.
  Texto siempre con `textContent`. En láminas y en archivos sin visor queda solo el comentario general.

## Criterios de aceptación
- [x] CA1 Crear un comentario general y uno con ancla de PDF, responder, resolver y reabrir. La lista los devuelve en orden y con su número.
- [x] CA2 Ancla mal formada (tipo desconocido, `x` = 1.2, NaN, página 0, clave de más) → 422. Texto vacío o de 2.001 caracteres → 422.
- [x] CA3 Aislamiento: otra empresa, un usuario sin acceso al proyecto y un comentario de otro archivo → 404 al listar, crear, responder y resolver.
- [x] CA4 Cliente: no ve un hilo interno y recibe 404 al responderlo; ve y responde uno visible; no puede resolver uno ajeno (403).
- [x] CA5 Aviso a los que pueden escribir, ninguno al autor ni a los clientes.
- [x] CA6 Con una versión nueva, el comentario anterior sigue en la lista como "versión anterior".
- [x] CA7 En el navegador, con un PDF de dos páginas y una imagen propios: la marca queda en el mismo lugar con zoom, al cambiar el ancho y al recargar. Evidencia en la bitácora.
- [x] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada (salvo el aviso de la migración sin sellar, si aparece: anotalo).

## Fuera de alcance
- Marcas en planos y modelos (T-085), resaltados y comparar versiones (T-073 y T-086).
- Menciones con @, adjuntos, editar o borrar comentarios, avisos a clientes, comentarios dentro del ZIP del proyecto.

## Bitácora del ejecutor
2026-12-24

Hilos numerados por archivo, ligados a su versión. El bloqueo de la fila del archivo serializa la numeración. Permisos de lectura, visibilidad para clientes, respuestas y resolución en servidor. Auditoría sin texto y avisos a escritores. Marcas ámbar sobre PDF e imagen con coordenadas relativas, también al cambiar de página.

Chromium, archivos propios. En un PDF de dos páginas marqué la segunda. Repetí en una imagen de 900 × 480. Probé zoom, ancho de ventana de 1.490 a 1.250 px, recarga y selección del hilo. El desvío relativo por eje fue menor que 0,0011. Capturas locales en `.harness-runs/L010/t72/data/{pdf,imagen}.png`.

Pruebas en verde. 397 pruebas aprobadas y 4 omitidas. Incluye tests/test_permisos.py. Sensores locales sin errores.

Revisar el aislamiento de hilos internos, el correlativo y la migración nueva 0027. El sellado queda para el auditor.

## Dictamen del auditor
DICTAMEN: APROBAR (Claude, 2026-12-24). Bloqueantes: ninguno. Revisé aislamiento, hilos internos, correlativo con bloqueo de la fila y claves compuestas de la 0027.
Las pruebas de comentarios y permisos pasan sobre el conjunto; miré la captura del PDF. Merge: #139.
Calidad (no bloquea): cada comentario avisa a todos los que pueden escribir en el proyecto; con mucho movimiento puede ser ruidoso.
