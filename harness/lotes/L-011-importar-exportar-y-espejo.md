---
id: L-011
titulo: Importar, exportar y carpeta espejo
hito: M1
estado: abierto
etapa_activa: 1        # habilitado por Leo el 2026-12-17; empieza cuando la etapa 3 de L-010 (T-070, T-071) esté en `main`
---

# Lote L-011 · Importar, exportar y carpeta espejo

Pedido de Leo (2026-12-17): cargar al gestor los proyectos que el estudio ya tiene, trabajarlos y sacarles información en el sistema, que los archivos se
actualicen y que, al abrirlos fuera del sistema, esté todo lo que se hizo y ordenado. Respuesta de Leo a "¿Armo las tareas de importar y exportar proyectos
antes de seguir con los visores?": "Sí, armalas".

Decisión de diseño: **el gestor es la fuente de verdad.** La PC tiene una carpeta espejo que administra el conector; los originales del estudio no se pisan.

Codex: ejecutá las tareas de la etapa activa con la skill `.agents/skills/ejecutar-tarea/SKILL.md` ("Modo lote"). **No uses subagentes.**

Reglas del lote:
- Cada etapa es una cadena: la primera tarea sale de `main`; cada una de las siguientes sale de la rama de la anterior, con PR contra esa rama.
- Aislamiento en cada ruta nueva: otra empresa → 404; los permisos se comprueban con el usuario de la sesión o con el dueño del dispositivo, nunca con datos del pedido.
- Nada se borra: lo que sale del gestor o se reemplaza en la PC se aparta (`_versiones`, `_papelera`).
- Toda autorización de Leo que cambie el alcance se copia **textual y con fecha** en la Bitácora; si no la tenés escrita, pará y preguntá.

## Etapa 1 — entrar y salir del gestor (solo si `etapa_activa: 1`)
| Orden | Tarea | Depende de |
|---|---|---|
| 1 | `harness/tareas/T-079-importar-un-proyecto-existente.md` | — (sale de `main`, con la etapa 3 de L-010 ya mergeada) |
| 2 | `harness/tareas/T-080-bajar-el-proyecto-completo.md` | T-079 |

**PARADA 1:** PRs de T-079 y T-080 con CI en verde → pará y reportá (Leo prueba importar y bajar un proyecto de prueba).

## Etapa 2 — carpeta espejo (solo si `etapa_activa: 2`)
| Orden | Tarea | Depende de |
|---|---|---|
| 3 | `harness/tareas/T-081-indice-y-descarga-para-la-carpeta-espejo.md` | — (etapa 1 en `main`) |
| 4 | `harness/tareas/T-082-carpeta-espejo-en-la-pc.md` | T-081 (PARADA: prueba en la PC de Leo) |
| 5 | `harness/tareas/T-083-subir-cambios-de-la-carpeta-espejo.md` | T-082 (PARADA: prueba en la PC de Leo) |

**PARADA 2:** PRs de T-081 a T-083 con CI en verde → pará y reportá.

## Cuándo parar antes
- CI rojo que no lográs arreglar en 3 intentos.
- Una tarea pide tocar algo de su "No tocar" o un archivo protegido.
- El auditor dejó **CAMBIOS** en un PR: resolvelos primero y traé el arreglo a las ramas siguientes con `git merge`.
