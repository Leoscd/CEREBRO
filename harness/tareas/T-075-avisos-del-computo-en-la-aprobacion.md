---
id: T-075
titulo: Avisos del cómputo en la aprobación
estado: hecha
rama: codex/T-075-avisos-del-computo-en-la-aprobacion
creada: 2026-12-09
pr: #109
---

## Objetivo
Que quien aprueba ítems de presupuesto importados de un cómputo de AutoCAD vea, en la misma tarjeta de aprobación, los avisos del motor
(unidades inferidas distintas de las declaradas, bases asumidas, objetos sin metadatos, etc.). Hoy esos avisos se descartan y se puede
aprobar una cantidad dudosa sin saberlo.

## Contexto mínimo
- Origen: piloto T-063 (`docs/PILOTO-M4.md`, "Hallazgos"): el motor tomó el dibujo en metros aunque declaraba milímetros y asumió bases
  centradas; los ítems #1 y #2 se aprobaron sin que nadie viera esos avisos.
- El motor ya los produce: `analizar` guarda `aviso_unidades` en `<dibujo>_analisis.json`; `computo` agrega un bloque `Avisos` al final de la
  hoja `Resumen` del XLSX (`D:\APLICACIONES\AUTOCAD-PYTHON\motor\computo.py` ~línea 501, **solo lectura de referencia**).
- Conector: `conector/conector_gsp/mcp/motor_autocad.py` → `_exportar_computo` lee `<dibujo>_analisis.json` (`datos`) y arma
  `resultado["avisos"]`, pero no incluye `datos["aviso_unidades"]`.
- Servidor: `app/services/computo_sesion.py` → `_filas_resumen` corta en la fila `Avisos` (~línea 62) y descarta lo que sigue;
  `leer()` devuelve `{"filas", "archivo"}`.
- Aprobación: `app/agentes/herramientas_presupuestos.py` → `agregar_items` (con `origen_sesion_id`) y `_validar_items`;
  `app/agentes/aprobaciones.py` → `_solicitudes` arma las tarjetas (`descripcion` + `argumentos`); `app/static/agente.js` ~línea 46 las dibuja.

## Alcance
- Tocar: `conector/conector_gsp/mcp/motor_autocad.py` (solo `_exportar_computo`), `app/services/computo_sesion.py`,
  `app/agentes/aprobaciones.py`, `app/agentes/herramientas_presupuestos.py`, `app/static/agente.js` (+ CSS mínimo si hace falta),
  `tests/test_motor_autocad_mcp.py` y `tests/test_computo_sesion.py` (casos nuevos).
- No tocar: `D:\APLICACIONES\AUTOCAD-PYTHON`, el formato de columnas de `Resumen`, los modelos de IA, migraciones.

## Diseño pedido
- **Conector:** si `datos.get("aviso_unidades")` no está vacío, va primero en `resultado["avisos"]` con el prefijo "Unidades: ".
- **Lectura:** `_filas_resumen` sigue leyendo después de la fila `Avisos` y junta los textos no vacíos de la primera columna
  (tope 20 avisos, 300 caracteres c/u, sin `\x00`). `leer()` devuelve también `"avisos": [...]` (lista vacía para `computo.json` de Revit).
- **Tarjeta:** las reglas de `aprobaciones.Escritura` admiten un gancho opcional `detalle(db, usuario, proyecto, argumentos) -> dict`.
  Para `agregar_items` con `origen_sesion_id`, el detalle trae los avisos **leídos del archivo en el servidor** (no los que diga el modelo).
  `_solicitudes` lo agrega a cada tarjeta y `agente.js` lo muestra arriba de los botones como lista con el título
  "Avisos del cómputo — revisalos antes de aprobar" (`textContent`, nunca `innerHTML`).
- Si el cómputo no tiene avisos, la tarjeta queda igual que hoy.

## Criterios de aceptación
- [x] CA1 `_exportar_computo` con un análisis que trae `aviso_unidades` → el XLSX generado (motor falso) tiene ese aviso primero.
- [x] CA2 `computo_sesion.leer` sobre un XLSX con filas, totales y bloque `Avisos` → mismas filas que hoy y los avisos en orden; con 25 avisos
  devuelve 20; un XLSX sin bloque `Avisos` devuelve `avisos=[]`.
- [x] CA3 Una propuesta `agregar_items` con `origen_sesion_id` produce una tarjeta pendiente cuyo detalle trae los avisos del archivo, aunque
  los argumentos del modelo no los mencionen; sin `origen_sesion_id` no hay detalle.
- [x] CA4 Aislamiento: el detalle se calcula con el usuario de la sesión; una sesión de otro proyecto u otra empresa → la propuesta falla
  como hoy (404) y no se filtra ningún aviso.
- [x] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Corregir la inferencia de unidades o los supuestos del motor (es otro repo; ver T-076). Bloquear la aprobación por tener avisos.

## Bitácora del ejecutor

- 2026-12-09. El motor falso reprodujo la falta del aviso de unidades. La exportación lo agrega antes de los demás avisos.
- 2026-12-09. La tarjeta consulta la versión del cómputo con los permisos vigentes. Las pruebas verificaron avisos en el historial, límite de 20 textos, ausencia de detalle en propuestas manuales y 404 para sesiones de otro proyecto o empresa. Pasaron los sensores y las pruebas de computo, conector, Presupuestos y permisos.
- 2026-12-09. Pasó la suite completa en la PC. Se abrió el PR #109 contra `main`.

## Dictamen del auditor
DICTAMEN: APROBAR (Claude, 2026-12-10). Aviso de unidades primero en el XLSX; avisos leídos del archivo en el servidor (tope 20 de 300 caracteres) y mostrados con `textContent` antes de los botones; cantidades sin cambios; otro proyecto u otra empresa → 404 sin avisos. Pendiente menor: si el archivo deja de poder leerse, falla la conversación entera en vez de la tarjeta. Merge: #109.
