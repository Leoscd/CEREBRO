---
id: T-077
titulo: AutoCAD termina los dibujos grandes
estado: hecha
rama: codex/T-077-autocad-termina-los-dibujos-grandes
creada: 2026-12-14
pr: '#135'
---

## Objetivo
Que `analizar` termine en un DWG de unas 46.000 entidades sin tocar ninguna variable, que el panel muestre cuánto leyó y cuánto puede
tardar, y que el agente gaste muchos menos tokens mientras espera.

## Contexto mínimo
- Medición: `spikes/s0-codex/resultados/T-076.md`. 46.510 entidades: 1.222 s directo y 1.299 s con el conector; el 96 % es lectura COM
  (132 s de selección y 1.039 s consultando entidades). El total da entre 15 ms (340 y 1.213 entidades) y 26 ms por entidad (46.510).
- Tope actual: `conector/conector_gsp/mcp/motor_autocad.py` → `TOPE_SEGUNDOS = 600`. `_config_sesion` en `conector/conector_gsp/sesion.py`
  deriva de ahí `tool_timeout_sec` (tope + 10). `GSP_AUTOCAD_TOPE` lo reemplaza.
- Avance: `motor_activo` (mismo archivo) avisa por `avisar(fase)`; llega al panel por `registrar_avance` → `seguir_avance` → `publicar`.
  Durante la lectura no avisa nada: el último texto queda en "Analizando entidades y preparando el informe".
- El motor (`D:/APLICACIONES/AUTOCAD-PYTHON`, **fuera del repo, solo lectura**): `motor/analizar.py` → `leer` recorre
  `com.entidades(doc, zona)`, que devuelve una lista. `motor_activo` ya reemplaza `com.conectar` desde el adaptador; `com.entidades` se
  puede envolver del mismo modo.
- Tokens: la sesión #11 gastó 1.730.775 de entrada. Los registros locales de Codex muestran 80 llamadas `wait` mientras el motor trabajaba:
  20 de 1 s, 50 de 10 s y 10 de 50 s. Cada una es otro pedido al modelo con todo el contexto (unos 21.000 tokens).
- Instrucciones que recibe el agente: `kit-agentes/disciplinas/autocad/AGENTS.md`, que `_ejecutar` pasa en `developerInstructions`.

## Alcance
- Tocar: `conector/conector_gsp/mcp/motor_autocad.py`, `kit-agentes/disciplinas/autocad/AGENTS.md`, `kit-agentes/VERSION` (subir parche),
  `conector/README.md` (tope nuevo), `tests/test_motor_autocad_mcp.py`, `tests/test_kit.py` si hace falta.
- No tocar: `D:/APLICACIONES/AUTOCAD-PYTHON`, `sesion.py`, `seguridad.py`, `aprobaciones.py`, `app/`, el `AGENTS.md` de la raíz.

## Diseño pedido
- **Tope:** `TOPE_SEGUNDOS = 1800`. `GSP_AUTOCAD_TOPE` sigue mandando si está definida.
- **Aviso inicial:** con `doc.ModelSpace.Count`, estimar a 26 ms por entidad (constante con un comentario que cite T-076). Si da 60 s o más,
  avisar "N entidades: puede tardar unos M minutos". Si la estimación supera el tope en uso, decirlo en el mismo aviso e indicar
  `GSP_AUTOCAD_TOPE`. Es solo un aviso: el análisis corre igual. El subproceso tiene que conocer el tope real; hoy solo lo recibe el
  proceso `servir`.
- **Avance de lectura:** al analizar, envolver `com.entidades` para que el recorrido avise "Leídas N de M entidades" como máximo una vez
  cada 15 s (reloj inyectable) y una vez al terminar. No puede agregar consultas COM por entidad ni cambiar el orden o el contenido.
- **Espera del agente:** en las instrucciones de AutoCAD, pedir que llame a cada herramienta una sola vez, que mientras trabaje espere con el
  intervalo más largo que admita (50 s o más), y que no escriba mensajes de espera porque el panel ya muestra el avance.

## Criterios de aceptación
- [x] CA1 Sin `GSP_AUTOCAD_TOPE`, el motor usa 1.800 s y `tool_timeout_sec` da 1.810; con la variable en `7` sigue dando 17.
- [x] CA2 Con un documento falso de 46.510 entidades, el aviso inicial dice unos 20 minutos; con 340 no hay estimación; con una cantidad que
  no entra en el tope, el aviso nombra `GSP_AUTOCAD_TOPE`.
- [x] CA3 Con un motor y un reloj falsos, el avance informa cantidades crecientes, respeta los 15 s y cierra con el total. El analizador
  recibe las mismas entidades, en el mismo orden.
- [x] CA4 El kit publica la versión nueva y `tests/test_kit.py` pasa.
- [x] CA5 **Con Leo:** una sesión real sobre una copia del DWG de 46.510 entidades, con el tope por defecto. Termina, el panel muestra el
  avance y el JSON es igual al del spike (SHA-256 `22e42f2f7fc3311874bbb4d4d4b36ef9c14e4d537852de1037fb3e65c8758eb9`). Anotar en la bitácora
  duración, tokens de entrada y cantidad de `wait`. Meta: menos de 700.000 tokens; si no se llega, informar el número y por qué, sin forzarlo.
- [x] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

CA5 necesita que Leo abra el dibujo y deje la PC unos 25 minutos. Hacé todo lo demás primero, abrí el PR en borrador y pedíselo ahí.

## Fuera de alcance
- Bajar el tiempo de lectura: depende de `leer` en AUTOCAD-PYTHON, que está fuera de este repo.
- Analizar por zonas, pasar el DWG a DXF y registrar el motivo de los fallos (T-078).

## Bitácora del ejecutor
- 2026-12-24 · CA5 con Leo, AutoCAD 2024, sesión local #1 de PR-2026-002 sobre la copia «AutoCAD - PILOTO T063.dwg». Verifiqué ruta activa, 46.510 entidades y SHA-256 del DWG antes de empezar. Usé el perfil aislado de T-069 con el conector idéntico en los demás módulos Python, el adaptador de T-077 y el kit 1.3.1. Sin GSP_AUTOCAD_TOPE, el motor recibió 1.800 s y MCP 1.810 s.
- Una llamada a `analizar` duró 1.303,9 s (21 min 44 s). Desde el pedido hasta `turn/completed` transcurrieron 1.326,5 s (22 min 7 s). El panel estimó 20 minutos, mostró 71 avisos crecientes desde 685 hasta 46.510 de 46.510 y terminó sin error. [Captura local de la lectura](D:/APLICACIONES/GESTION-SISTEMATICA-PROYECTOS/.harness-runs/T077/data/lectura.png).
- El panel registró 326.495 tokens de entrada y 842 de salida. En el registro del hilo conté 13 llamadas a `wait` con 100 s solicitados en cada una. Frente a las 80 esperas y 1.730.775 tokens de entrada de T-076, el consumo de entrada bajó un 81,1 % y cumplió la meta de menos de 700.000.
- El JSON coincidió byte por byte con el de la sesión #11 de T-076 (SHA-256 `22e42f2f7fc3311874bbb4d4d4b36ef9c14e4d537852de1037fb3e65c8758eb9`). La copia en disco conservó su SHA-256 `20ae4b9005ac85da170cda0775fa182fadb5562fac9e964bad528ea964c79f4a` al terminar.
- 2026-12-23 · Control rápido sin salida. Suite completa con 394 pruebas aprobadas y 4 omitidas.
- 2026-12-23 · Las cinco pruebas de configuración y avance fallaron antes del cambio. Pasaron las 34 pruebas de motor y kit con la versión 1.3.1.
- El adaptador consulta ModelSpace.Count una vez. El avance cuenta los objetos que consumió el analizador tras la selección COM y usa el tamaño de la lista devuelta. Con reloj simulado informó 3, 6 y 8 de 8 a los 15, 30 y 40 segundos. La última notificación cierra la lectura aunque hayan pasado menos de 15 segundos.
- Probé el subproceso con un motor simulado y un tope explícito de 7 segundos. Informó la estimación de 20 minutos para 46.510 entidades, advirtió del tope y completó la prueba. Sin cambios en AUTOCAD-PYTHON ni en la política de seguridad.
<!-- Codex escribe acá mientras trabaja: decisiones, supuestos, dudas, lo que no pudo hacer. -->

## Dictamen del auditor
DICTAMEN: APROBAR (Claude, 2026-12-24). Bloqueantes: ninguno. Contrasté CA5 con los archivos del ensayo: JSON y DWG con las huellas esperadas, 71 avisos crecientes hasta 46.510 y
326.495 tokens de entrada. Las 13 esperas las tomé de la bitácora. Merge: #135.
Calidad (no bloquea): el panel muestra el avance como eventos técnicos (`item/mcpToolCall/progress` con JSON), uno por renglón; convendría una sola línea legible que se actualice.
