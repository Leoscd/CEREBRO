---
id: L-009
titulo: M4 — Conector y sesiones de trabajo
hito: M4
estado: abierto
etapa_activa: 4        # etapas 1 a 3 mergeadas; etapa 4 = seguimientos del piloto (T-074 a T-076 ya mergeadas)
---

# Lote L-009 · M4 conector y sesiones de trabajo

Base: la decisión de S0 en `spikes/s0-codex/INFORME.md` — Codex app-server con sandbox `workspace-write`, herramientas CAD como MCP acotadas
en el escritorio, aprobaciones por ID que pasan al panel web. El plan B (Agents SDK + `MCPServerStdio`) queda de reserva.

Codex: ejecutá las tareas de la etapa activa con la skill `.agents/skills/ejecutar-tarea/SKILL.md` ("Modo lote").

Reglas del lote:
- Cada etapa es una cadena: la primera tarea sale de `main`; cada una de las siguientes sale de la rama de la anterior, con PR contra esa rama.
- Migraciones en orden: `0021` (T-054), `0022` (T-056), `0023` (T-057, solo si hace falta).
- `empresa_id` y `usuario_id` salen **siempre** de la sesión web o del dispositivo en la base, nunca del mensaje. Una sesión solo va a dispositivos **del mismo usuario**.
- Las rutas del conector sin sesión web (`vincular`, `subir_archivo_sesion`) ya tienen su excepción en `post_sin_csrf.txt`; no agregues otras.
- Toda autorización de Leo que cambie el alcance se copia **textual y con fecha** en la Bitácora; si no la tenés escrita, pará y preguntá.
- Sin descargas nuevas en la etapa 1 (`uvicorn[standard]` ya trae WebSocket).

## Etapa 1 — servidor, con conector falso (solo si `etapa_activa: 1`)
| Orden | Tarea | Depende de |
|---|---|---|
| 1 | `harness/tareas/T-054-dispositivos-y-vinculacion-del-conector.md` | — (sale de `main`) |
| 2 | `harness/tareas/T-055-canal-websocket-del-conector.md` | T-054 |
| 3 | `harness/tareas/T-056-sesiones-de-trabajo-en-el-panel.md` | T-055 |
| 4 | `harness/tareas/T-057-cierre-de-sesion-con-informe-y-versiones.md` | T-056 |

**PARADA 1:** PRs de T-054 a T-057 abiertos con CI en verde → pará y reportá.

## Etapa 2 — el conector en la PC (solo si `etapa_activa: 2`)
Cadena (el orden importa: la orquestación usa el kit):
| Orden | Tarea | Depende de |
|---|---|---|
| 5 | `harness/tareas/T-058-conector-nucleo-en-la-pc.md` | — (sale de `main`) |
| 6 | `harness/tareas/T-061-kit-de-agentes.md` | T-058 |
| 7 | `harness/tareas/T-059-conector-orquestacion-de-codex-app-serve.md` | T-061 |
| 8 | `harness/tareas/T-060-motor-autocad-mcp-productivo.md` | T-059 (PARADA: AutoCAD con una copia de prueba) |
| 9 | `harness/tareas/T-064-kit-completo-skills-con-su-flujo.md` | T-060 (agregada por la auditoría de T-061) |

Reglas de la etapa 2:
- El código de la PC vive en `conector/conector_gsp/` y sus dependencias en `conector/requirements.txt`, instaladas solo en `conector/.venv`.
  **Permiso de descarga:** de PyPI, con versión fija, `websockets`, `keyring`, `pystray` y `Pillow`. Nada más sin pedir permiso.
- Las pruebas del repo (`tests/`) no importan `keyring` ni `pystray`: CI no los instala. Usan dobles y servidores falsos.
- Las carpetas fuente (AUTOCAD-PYTHON, REVIT-MCP, REVIT-ADD-INS, chat gpt-sketchup, memorias de Claude) son **solo lectura**.
- Nunca se copia `auth.json` ni se toca el `CODEX_HOME` real del usuario. Nada se escribe en un documento original de Revit o AutoCAD.
- Si el protocolo del servidor (`app/conector_protocolo.py`) no alcanza para algo, pará y reportá antes de cambiarlo.

**PARADA 2:** PRs de T-058, T-061, T-059, T-060 y T-064 abiertos con CI en verde → pará y reportá.

## Etapa 3 — integración y piloto (solo si `etapa_activa: 3`)
| Orden | Tarea | Depende de |
|---|---|---|
| 10 | `harness/tareas/T-062-computo-a-items-de-presupuesto.md` | — (sale de `main`) |
| 11 | `harness/tareas/T-063-piloto-de-sesion-de-trabajo.md` | T-062 (PARADAS: Revit y AutoCAD con **copias**) |

Reglas de la etapa 3:
- Migración `0024` (T-062).
- T-063 está autorizada a ampliar `conector/conector_gsp/seguridad.py` **solo** con las herramientas de láminas de Revit que lista la tarea; cualquier otro cambio de política, pará y preguntá.
- En el piloto nunca se abre ni se escribe un original: antes de cada escritura verificá la ruta activa contra la copia y anotá las huellas.

**PARADA 3 (fin de M4):** PRs de T-062 y T-063 abiertos con CI en verde y `docs/PILOTO-M4.md` completo → pará y reportá.

## Etapa 4 — seguimientos del piloto (solo si `etapa_activa: 4`)
| Orden | Tarea | Depende de |
|---|---|---|
| 12 | `harness/tareas/T-074-sesiones-que-sobreviven-a-un-corte.md` | — (mergeada, #110) |
| 13 | `harness/tareas/T-075-avisos-del-computo-en-la-aprobacion.md` | — (mergeada, #109) |
| 14 | `harness/tareas/T-076-spike-autocad-con-dibujos-grandes.md` | — (mergeada, #112) |
| 15 | `harness/tareas/T-077-autocad-termina-los-dibujos-grandes.md` | — (sale de `main`; PARADA: CA5 con Leo y AutoCAD) |
| 16 | `harness/tareas/T-078-motivo-claro-cuando-falla-una-sesion.md` | T-077 **mergeada** |

**PARADA 4:** PR de T-077 abierto con CI en verde → pará y reportá. T-078 arranca cuando T-077 esté en `main`.

## Cuándo parar antes
- CI rojo que no lográs arreglar en 3 intentos.
- Una tarea pide tocar algo de su "No tocar" o un archivo protegido.
- El diseño del protocolo choca con algo del informe de S0: pará y explicá antes de elegir.
- El auditor dejó **CAMBIOS** en un PR: resolvelos primero y traé el arreglo a las ramas siguientes con `git merge`.
