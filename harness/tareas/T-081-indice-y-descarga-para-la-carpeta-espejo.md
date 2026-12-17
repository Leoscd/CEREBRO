---
id: T-081
titulo: Índice y descarga para la carpeta espejo
estado: lista
rama: codex/T-081-indice-y-descarga-para-la-carpeta-espejo
creada: 2026-12-17
depende: T-080
pr:
---

## Objetivo
Que un usuario pueda elegir, desde la web, qué proyectos se copian a qué PC suya, y que esa PC pueda pedir la lista de archivos y bajarlos.
Es la parte del servidor de la carpeta espejo (T-082).

## Contexto mínimo
- Pedido de Leo (2026-12-17), lote L-011: el sistema es la fuente de verdad y la PC tiene una copia ordenada y al día.
- Dispositivos: `app/db/migraciones/0021_dispositivos.sql` (`dispositivos.carpetas_vinculadas jsonb`, hoy sin uso), `app/routers/conector.py`
  (`dispositivo_actual`, `CUENTA = /cuenta/dispositivos`), `app/templates/dispositivos.html`.
- Árbol y nombres de archivo: los mismos que usa la exportación de T-080 (`app/services/exportar.py`); reusalos, no los copies.
- Patrón de descarga con token de dispositivo: `descargar_modelo_rvt` en `app/routers/archivos.py` (T-069).

## Alcance
- Tocar: `app/routers/conector.py`, `app/templates/dispositivos.html`, `app/services/exportar.py` (solo exponer el árbol), una migración nueva si
  hace falta para guardar los proyectos del espejo, `tests/test_espejo.py` (nuevo).
- No tocar: `app/permisos.py`, el conector de la PC (es T-082), el protocolo del WebSocket.

## Diseño pedido
- En "Mis dispositivos", por PC: lista de proyectos visibles con una casilla "Copiar a esta PC". Guardar con CSRF y auditoría (`dispositivo.espejo`).
  Se guarda por dispositivo; solo proyectos que el dueño del dispositivo puede ver.
- `GET /conector/espejo` (token de dispositivo): los proyectos marcados para esa PC con su código y nombre.
- `GET /conector/espejo/{codigo}/indice`: un elemento por archivo visible con `archivo_id`, ruta relativa (la del zip de T-080), versión, SHA-256, tamaño, fecha,
  y la lista de archivos que pasaron a la papelera desde la última vez (para que la PC los aparte).
- `GET /conector/espejo/archivos/{archivo_id}/versiones/{numero}`: el contenido, con `X-Contenido-SHA256`, `Cache-Control: private, no-store`.
- Cada consulta vuelve a comprobar los permisos del **usuario** dueño del dispositivo: si pierde acceso al proyecto, el índice da 404 aunque siga marcado.
  Un proyecto no marcado para esa PC → 404.

## Criterios de aceptación
- [ ] CA1 Marcar un proyecto en una PC → aparece en `/conector/espejo` de esa PC y no en otra PC del mismo usuario.
- [ ] CA2 El índice trae rutas iguales a las del zip de T-080 y la descarga devuelve los bytes con su SHA-256.
- [ ] CA3 Aislamiento: token de otro usuario u otra empresa, proyecto no marcado, usuario que perdió acceso o dispositivo revocado → 404 o 401.
- [ ] CA4 Un archivo enviado a la papelera aparece en la lista de apartados del índice.
- [ ] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- El conector (T-082), subir cambios desde la PC (T-083), avisos en tiempo real por WebSocket.

## Bitácora del ejecutor

## Dictamen del auditor
