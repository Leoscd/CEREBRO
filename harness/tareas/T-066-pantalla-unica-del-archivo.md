---
id: T-066
titulo: Pantalla única del archivo
estado: en-revision
rama: codex/T-066-pantalla-unica-del-archivo
creada: 2026-12-07
depende: T-065
pr:
---

## Objetivo
La ficha de un archivo se convierte en la pantalla de trabajo de la maqueta aprobada por Leo: el visor grande a la izquierda y un panel a la derecha
con pestañas **IA**, **Sesión**, **Comentarios** y **Versiones**, con un diseño a la altura de un estudio de arquitectura.

## Contexto mínimo
- **Diseño aprobado por Leo (2026-12-07): `docs/diseno/PANTALLA-UNICA.md` y la imagen `docs/diseno/maqueta-pantalla-unica.png`.** Es la referencia obligatoria de estructura,
  jerarquía y tono (tema oscuro por defecto). Si algo de la especificación no se puede hacer, pará y preguntá antes de cambiar el diseño.
- Hoy: `app/templates/archivo.html` (121 líneas) y `app/static/archivo.js` (visores actuales), `app/static/agente.js` (panel del Documentador),
  `app/templates/sesiones/panel.html` y `app/static/sesion.js` (panel de sesión, T-056), lanzar sesión `app/routers/sesiones.py` (`/proyecto/{codigo}/sesiones/nueva?archivo_id=`),
  historial de versiones en `pagina_archivo` (`app/routers/archivos.py`). Estilos: `app/static/style.css`.

## Alcance
- Tocar: `app/templates/archivo.html`, `app/static/archivo.js`, `app/static/style.css`, `app/static/agente.js` y `app/static/sesion.js` (solo para embeberlos),
  `app/routers/archivos.py` y `app/routers/sesiones.py` (solo datos para la pantalla y la sesión activa del archivo), `tests/test_visor.py`, `tests/test_sesiones.py`.
- No tocar: la lógica de los visores existentes más allá de moverlos al nuevo marco, `app/permisos.py`, migraciones.

## Diseño pedido
- Pestaña **IA**: el Documentador de siempre y un campo "Pedir un cambio" que abre una sesión de trabajo sobre este archivo (misma validación que T-056: PC propia, conectada, capaz).
- Pestaña **Sesión**: la sesión activa de este archivo embebida (eventos y tarjetas Aprobar/Rechazar), sin salir de la pantalla. Al terminar, la pantalla recarga el visor con la versión nueva.
- Pestaña **Comentarios**: contenedor vacío listo para T-072. Pestaña **Versiones**: lista con autor, fecha y origen (subida, sesión, agente) y botón "Comparar" (se activa en T-073).
- Panel redimensionable y plegable; en pantallas angostas, el panel pasa abajo. Teclado: las pestañas se recorren con flechas.
- Diseño: seguí `docs/diseno/PANTALLA-UNICA.md` punto por punto (tema oscuro por defecto con modo claro, colores con significado, sin estilos en línea nuevos, todo en `style.css` con variables).

## Criterios de aceptación
- [ ] CA1 La ficha de un PDF, un DXF, un IFC y un GLB muestra el visor y las cuatro pestañas (prueba sobre el HTML).
- [ ] CA2 "Pedir un cambio" sin PC conectada → mensaje claro; con el conector falso de T-055 → la sesión aparece en la pestaña Sesión de la misma pantalla.
- [ ] CA3 Al terminar la sesión con una versión nueva, la pantalla muestra la nueva versión sin navegar (prueba del endpoint de estado que usa la pantalla).
- [ ] CA5 Captura de la pantalla real (modo Modelo con un IFC de prueba y la pestaña IA con una tarjeta de aprobación) junto a la maqueta en la Bitácora, para que Leo compare.
- [ ] CA4 Aislamiento: cliente y otra empresa siguen recibiendo 404; un cliente con acceso ve el visor pero no las pestañas IA ni Sesión.
- [ ] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Los visores nuevos (T-067 en adelante), comentarios (T-072) y comparar (T-073).

## Bitácora del ejecutor

## Dictamen del auditor
