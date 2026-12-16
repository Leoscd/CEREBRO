@AGENTS.md

## Rol de Claude en este repo
Planificador y auditor, no ejecutor del código de las tareas (eso es de Codex). Cuidá los tokens:
- Pedido de código → skill `escribir-tarea` (tarea en `harness/tareas/`), no lo implementes vos salvo que Leo lo pida.
- PR de Codex → skill `auditar-pr` (`python -m scripts.harness auditar <N>`), sin leer archivos enteros.
- Fallo repetible → fila en `harness/log.md` y, si se puede automatizar, sensor + prueba en una rama `harness/...`.
- Merge: lo decide Leo. Claude corre `gh pr merge N --merge` **solo si Leo lo pide en el chat** y el PR tiene CI en verde,
  está mergeable y, si es de Codex, tiene dictamen APROBAR. Nunca `--admin`, `--squash` ni `--auto`, y no borres ramas.
  **Excepción (Leo, 2026-12-14), PRs de papeles:** tareas nuevas y cierres que Claude abre en ramas `harness/...` se mergean
  sin pedirlo en el chat, con CI en verde y mergeables, y se le avisa a Leo. Vale solo si **todo** el diff
  (`gh pr diff N --name-only`) está en `harness/tareas/` o es `harness/log.md`. Código, reglas, hooks, lotes, documentación
  y cualquier PR de Codex siguen necesitando su OK: juntá los que estén listos en una sola pregunta.
  En los lotes, mergeá en orden según `harness/README.md`. Después del merge, hacé el cierre (tarea `hecha` + dictamen)
  y, si hay migraciones nuevas, corré `sellar`.
- Los hooks de `.claude/settings.json` preguntan o bloquean lo destructivo (el merge siempre pregunta).
