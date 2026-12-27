---
id: T-087
titulo: Actividad de la sesión legible
estado: hecha
rama: codex/T-087-actividad-de-la-sesion-legible
creada: 2026-12-24
pr: '#145'
---

## Objetivo
Que la actividad de una sesión de trabajo se lea como una conversación: lo que dice el agente en párrafos completos y el avance del motor en **una sola línea que se
actualiza** ("Leídas 44.338 de 46.510 entidades"), sin nombres técnicos ni JSON a la vista.

## Contexto mínimo
- `app/static/sesion.js` → `consultar`: cada evento agrega un `<li>` con `evento.tipo` y sus datos en JSON. Lo usan `app/templates/sesiones/panel.html` y `app/templates/archivo.html`
  (`#sesion-eventos`).
- Medido en el ensayo de T-077 (una sesión de 22 minutos): 337 renglones. **245 eran pedazos de una palabra** del texto del agente, 76 avisos del motor y 16 aperturas y cierres de elementos.
- Eventos que manda el conector (`conector/conector_gsp/sesion.py` → `_turno` y `_ejecutar`):
  - `item/agentMessage/delta` con `{"texto"}`: un pedazo del mensaje.
  - `item/started` e `item/completed` con `{"elemento"}`: `agentMessage` marca dónde empieza y termina cada mensaje.
  - `item/mcpToolCall/progress` con `{"texto"}`: fase o avance del motor. Pueden llegar otros eventos en el medio.
  - `exportacion_rvt.copia_lista` y otros que puedan sumarse.
- Al abrir la página se piden todos los eventos desde el principio (`desde=0`), de a tandas (`datos.mas`). En `archivo.js`, una sesión nueva vacía `#sesion-eventos` y vuelve a llamar a `iniciarSesion`.

## Alcance
- Tocar: `app/static/sesion.js`, `app/static/style.css`, `app/templates/sesiones/panel.html`, `app/templates/archivo.html` (solo el bloque de actividad), `tests/test_sesiones.py`.
- No tocar: `conector/`, `app/services/`, `app/routers/`, migraciones, `app/static/archivo.js`, `mostrarAprobaciones`.

## Diseño pedido
- **Texto del agente:** unir los pedazos en un solo párrafo por mensaje, que crece mientras llega. Un `item/started` de `agentMessage` abre un párrafo nuevo. Conserva saltos de línea.
- **Avance con números** (`Leídas N de M entidades`): una sola línea por análisis, que se actualiza en su lugar aunque lleguen otros eventos en el medio, con separador de miles y una barra
  `<progress>`. Si N baja o M cambia, empezó otro análisis: línea nueva.
- **Otras fases del motor** ("Dibujo verificado…", "puede tardar unos 20 minutos", un motivo de falla): cada una en su renglón, y no se pisan.
- **Ocultar** `item/started` e `item/completed` de la vista principal. Un tipo que la pantalla no conoce no rompe nada ni aparece ahí.
- **Detalle técnico:** todos los eventos siguen disponibles en un `<details>` cerrado, "Ver detalle técnico", y sus renglones se crean recién al abrirlo.
- Todo texto con `textContent`. El avance no se anuncia al lector de pantalla cada 15 segundos.
- Mismo resultado en vivo y al recargar, también cuando los eventos llegan en varias tandas.

## Criterios de aceptación
- [x] CA1 Con una sesión de prueba de dos mensajes partidos en 50 pedazos cada uno, se ven dos párrafos con el texto exacto.
- [x] CA2 Con 71 avances intercalados con otros eventos se ve una línea, con el último valor ("46.510 de 46.510"). Un segundo análisis agrega otra línea.
- [x] CA3 Un evento de tipo desconocido no aparece en la vista principal, sí en el detalle técnico, y la pantalla sigue actualizándose.
- [x] CA4 Un texto con `<img src=x onerror=…>` se muestra como texto.
- [x] CA5 Al recargar una sesión terminada, y al iniciar una segunda sesión desde la pantalla del archivo, la actividad queda correcta y sin restos de la anterior.
- [x] CA1 a CA5 probados en el navegador en las dos pantallas, con datos propios y la evidencia en la bitácora. `tests/test_sesiones.py` cubre el HTML de ambas.
- [x] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Las tarjetas de aprobación. Cambiar lo que manda el conector o lo que guarda el servidor. Dar formato Markdown a los mensajes.

## Bitácora del ejecutor
- Chrome con Playwright, HTML de ambas rutas de prueba y respuestas de estado simuladas. 250 eventos propios en tandas de 17 en vivo y 43 al reconstruir.
- CA1 y CA4 en ambas pantallas. Dos párrafos exactos de 50 fragmentos cada uno, saltos conservados e imagen con onerror como texto, sin nodos img.
- CA2 y CA3 en ambas. 71 avances intercalados dejaron una barra (46.510 de 46.510) y dos fases separadas. Al bajar N y luego cambiar M quedaron tres barras. Tipo desconocido solo en el detalle, vacío hasta abrir y con los 250 eventos al abrir tras recargar.
- CA5. El panel recargó al terminar. En la ficha se reprodujo el historial con la ruta activa y estado final simulado. El formulario inició otra sesión con un solo evento y detalle cerrado y limpio. La ficha real solo vincula sesiones activas. Sin cambios en servidor ni aprobaciones.
- Las dos pruebas de HTML fallaron antes y pasaron después. Sin conector ni AutoCAD reales. Fast sin salida. Pytest fuera del entorno restringido (tasklist y Bash) dio 404 aprobadas y 4 omitidas por Docker/Linux.

### Corrección del informe final en el PR #145
- Chrome con Playwright en panel y ficha, reproduciendo las respuestas de estado con los 337 eventos reales de T-077. Antes, el octavo renglón exponía el JSON. Después, quedaron 8 renglones y el último coincidió exactamente con `resumen` como texto.
- En vivo, tandas de 17 y pausas después de los eventos 175 y 336 mostraron «Preparando el informe…». Al completar y al recargar en tandas de 1, 43 y 337 se obtuvo la misma actividad. Se compararon los datos de los 337 eventos del detalle con los originales. El archivo quedó fuera del PR, solo lectura y SHA-256 sin cambios.
- Interrupción simulada en el evento 200 sin cierre del mensaje. Se recuperó el texto parcial exacto al terminar la última tanda. También se conservaron un mensaje común iniciado con `{` y JSON sin resumen o con resumen numérico. Un resumen con etiqueta HTML se mostró como texto. Pasó además la regresión de 250 eventos sintéticos en ambas pantallas.

## Dictamen del auditor
DICTAMEN: APROBAR (Claude, 2026-12-27), en segunda vuelta. Bloqueantes: ninguno.
Primera vuelta: CAMBIOS, porque el informe final (`outputSchema`) se veía como JSON crudo; la tarea no lo aclaraba. Corregido en e828ed9.
Reproduje los 337 eventos reales de T-077 con un DOM simulado: 8 renglones, el último es el resumen, y el mismo resultado en tandas de 1, 7, 50 y 337.
La prueba en el navegador la tomé de la bitácora. No bloquea: si la sesión se corta mientras llega el informe, se ve ese pedazo de JSON. Merge: #145.
