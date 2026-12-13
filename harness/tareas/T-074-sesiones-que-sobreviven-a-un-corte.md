---
id: T-074
titulo: Sesiones que sobreviven a un corte
estado: hecha
rama: codex/T-074-sesiones-que-sobreviven-a-un-corte
creada: 2026-12-09
pr: #110
---

## Objetivo
Que un corte de la PC (desconexión, reinicio del conector o apagado) no deje sesiones de trabajo "activas" para siempre ni pierda
el consumo de tokens: el panel muestra la sesión cerrada con un motivo claro y con los tokens que se llegaron a gastar.

## Contexto mínimo
- Origen: piloto T-063 (`docs/PILOTO-M4.md`, paso 5 y "Hallazgos"). La sesión #3 perdió el turno al desconectarse, quedó activa con la
  tarjeta #6 pendiente y su consumo quedó en 0: el conector solo lo informa en `sesion_fin`.
- Conector: `conector/conector_gsp/sesion.py` → `Orquestador._turno` (el uso se acumula en `uso` con `thread/tokenUsage/updated`, ~línea 220)
  y `_informar` (manda `tokens_entrada/salida` solo al cerrar). `self.activas` = sesiones vivas en el proceso.
- Saludo: `conector/conector_gsp/canal.py` → `_hola`; capacidades del saludo en `conector/conector_gsp/capacidades.py`.
- Protocolo: `app/conector_protocolo.py` → `Capacidades`, `Hola`, `Evento`, `SesionFin` (modelos estrictos, `extra="forbid"`).
- Servidor: `app/routers/conector.py` ~línea 188 (manejo de `Hola`); `app/services/sesiones.py` → `ACTIVAS`, `_cambiar_estado`,
  `recibir`, `finalizar` (escribe tokens), `interrumpir` (exige `conectado`).
- Esquema: `app/db/migraciones/0022_sesiones_trabajo.sql` (estados de `sesiones_trabajo` y `sesion_aprobaciones`).

## Alcance
- Tocar: `conector/conector_gsp/sesion.py`, `conector/conector_gsp/canal.py` o `capacidades.py` (lo mínimo para el saludo),
  `app/conector_protocolo.py`, `app/services/sesiones.py`, `app/routers/conector.py`, `tests/test_conector_sesion.py`,
  `tests/test_sesiones.py` (casos nuevos). Migración nueva solo si hace falta un estado nuevo en las aprobaciones.
- No tocar: `seguridad.py`, `aprobaciones.py` del conector, el kit, `app/static/` salvo un texto de estado si hiciera falta.

## Diseño pedido
- **Consumo durante el turno:** cuando llega `thread/tokenUsage/updated`, el conector manda un mensaje nuevo `consumo` (`sesion_id`,
  `tokens_entrada`, `tokens_salida`), como máximo uno cada 10 s por sesión (el último siempre se manda al cerrar con `sesion_fin`, como hoy).
  El servidor lo guarda en `sesiones_trabajo` **solo si es mayor** que lo guardado (nunca baja) y solo para sesiones del dispositivo.
- **Reconciliación al saludar:** `Hola` suma `sesiones_activas: list[int]` (opcional para conectores viejos; tope 20).
  Al recibirlo, el servidor marca como `fallida` cada sesión de **ese dispositivo** que esté en `ACTIVAS` y no figure en la lista, con
  error "La PC se reinició o perdió la sesión durante el trabajo.", y pasa sus aprobaciones pendientes a `rechazada` (decidida_en = now()).
  Se registra con `auditoria.registrar` (`sesion.perdida`, con `usuario=None` y `empresa_id` explícito, como `_pedir_aprobacion` en `app/services/sesiones.py` ~línea 189).
- Si el `Hola` no trae `sesiones_activas` (conector viejo), no se reconcilia nada.

## Criterios de aceptación
- [x] CA1 Conector: con un app-server falso que emite tres `thread/tokenUsage/updated` en el turno, se envía al menos un `consumo`
  antes de `sesion_fin` y nunca más de uno cada 10 s (reloj inyectable).
- [x] CA2 Servidor: `consumo` actualiza tokens solo hacia arriba; un `consumo` de otro dispositivo o de otra empresa no cambia nada.
- [x] CA3 Reconciliación: sesión `esperando_aprobacion` con tarjeta pendiente + `Hola` con `sesiones_activas=[]` → sesión `fallida`
  con el mensaje pedido, tarjeta `rechazada`, fila en `auditoria`; una sesión de **otro dispositivo** del mismo usuario no se toca.
- [x] CA4 `Hola` sin `sesiones_activas` sigue validando y no cambia estados (compatibilidad).
- [x] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Reanudar el turno perdido en Codex (retomar el hilo). Reintentos automáticos. Cambios visuales del panel.

## Bitácora del ejecutor

- 2026-12-09. El saludo inicial incluye las sesiones que el proceso conserva. El gestor reconcilia por dispositivo y audita las pérdidas. Los contadores conservan el máximo por campo al recibir consumo parcial o el cierre. Pasaron las pruebas de canal, sesiones y permisos.
- 2026-12-09. Se encontró una carrera entre guardar el lanzamiento y enviarlo por ID de dispositivo durante un reemplazo de conexión. Se consultó a Leo para ajustar el hub y la ruta de lanzamiento.

- 2026-12-09. Leo autorizó tocar `app/conector_hub.py` y `app/routers/sesiones.py` para corregir esa carrera.

  > Sí, autorizo esos dos archivos para T‑074

  La regresión reprodujo un HTTP 303 después de reconciliar la sesión como perdida. El envío queda ligado a la conexión elegida al crear la sesión. Si se reemplaza, responde 409 y la conexión nueva solo recibe lanzamientos posteriores. Se verificaron los flujos de sesión, cierre y permisos.

- 2026-12-10. Pasaron los sensores y la suite completa en tres grupos. Se abrió el PR #110 en borrador. La plantilla ya muestra el error al recargar tras el cierre. Se pidió autorización para agregar los contadores al panel.

- 2026-12-10. Leo autorizó el cambio de plantilla y el cierre del PR.

  > Sí, autorizo agregar la línea con los tokens en `app/templates/sesiones/panel.html`. Terminá T‑074 y dejá el PR #110 listo para revisión con CI en verde.

  El panel cerrado muestra los tokens de entrada y salida guardados. La prueba de reconexión verifica los dos contadores junto al motivo del cierre.

## Dictamen del auditor
DICTAMEN: APROBAR (Claude, 2026-12-10). Consumo informado durante el turno (máx. uno cada 10 s) y guardado solo hacia arriba; al saludar, las sesiones activas de esa PC que no informa pasan a `fallida`, con tarjeta rechazada y auditoría `sesion.perdida`; saludo viejo sin cambios. Otra PC u otra empresa no modifican nada. Fuera de 'Tocar' con autorización citada: `conector_hub.py` y `routers/sesiones.py` (lanzamiento ligado a la conexión elegida, 409 si se reemplazó) y `panel.html` (tokens al cerrar). Límite: un corte de red breve también cancela la sesión. Merge: #110.
