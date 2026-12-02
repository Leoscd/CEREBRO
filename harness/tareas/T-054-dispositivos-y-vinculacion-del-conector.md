---
id: T-054
titulo: Dispositivos y vinculación del conector
estado: hecha
rama: codex/T-054-dispositivos-y-vinculacion-del-conector
creada: 2026-12-02
depende: —
pr: #83
---

## Objetivo
Cada persona puede vincular su PC al gestor con un código de un solo uso y revocarla cuando quiera. La PC queda con un
token propio (el servidor guarda solo su hash) que usará el conector para hablar con el servidor.

## Contexto mínimo
- Plan: `docs/PLAN.md` → "Conector Local (Windows)" → "Vinculación" y "Seguridad"; modelo de datos "Sesiones de trabajo" (`dispositivos`, `codigos_vinculacion`).
- Decisión de S0: `spikes/s0-codex/INFORME.md`.
- Sesión web y helpers: `app/security.py` (`require_user`, `check_csrf`, `iguales`); cuenta del usuario: `app/routers/auth.py` y `app/templates/account.html` (`/mi-cuenta`).
- Auditoría: `app/services/auditoria.registrar`. Última migración: `0020`.

## Alcance
- Tocar: `app/db/migraciones/0021_dispositivos.sql` (nueva), `app/services/dispositivos.py` (nuevo), `app/routers/conector.py` (nuevo),
  `app/routers/auth.py` o un router nuevo para `/cuenta/dispositivos`, `app/templates/dispositivos.html` (nueva), `app/templates/account.html` (enlace),
  `app/main.py`, `tests/test_dispositivos.py` (nuevo).
- No tocar: `app/permisos.py`, migraciones existentes, `scripts/checks/**`.
- **Excepción de CSRF:** `POST /conector/vincular` no tiene sesión web. El auditor ya dejó `conector.py:vincular` en `scripts/checks/post_sin_csrf.txt`; la función tiene que llamarse así.

## Diseño pedido
- Tablas: `codigos_vinculacion` (empresa, usuario, hash del código, `vence_en` a 10 min, `usado_en`) y `dispositivos` (empresa, usuario, nombre,
  `token_hash`, `capacidades` jsonb, `herramientas_permitidas` jsonb, `carpetas_vinculadas` jsonb, `creado_en`, `ultimo_contacto_en`, `revocado_en`).
- `/cuenta/dispositivos` (sesión web): generar un código de 8 caracteres sin caracteres ambiguos (se muestra una sola vez), listar mis dispositivos y revocar uno (POST con CSRF).
- `POST /conector/vincular` (JSON `{codigo, nombre_equipo}`): canjea un código vigente y no usado → crea el dispositivo y devuelve `{token}` (32 bytes aleatorios, url-safe).
  Se guarda solo `sha256(token)`. Código vencido, usado o inexistente → 400 con el mismo mensaje. Límite de intentos con `app/services/limitador.py`.
- Dependencia `dispositivo_actual` (header `Authorization: Bearer <token>`): busca por hash, rechaza revocados (401) y actualiza `ultimo_contacto_en`.
  Devuelve el dispositivo con `empresa_id` y `usuario_id` **de la base**. `GET /conector/yo` la usa (sirve para probarla y para el conector).
- Auditoría: `dispositivo.vinculado`, `dispositivo.revocado`.

## Criterios de aceptación
- [ ] CA1 Generar código → canjearlo → `GET /conector/yo` con el token responde con el usuario dueño; en la base no hay ningún token en claro.
- [ ] CA2 Código usado, vencido (reloj adelantado) o inventado → 400; demasiados intentos → 429.
- [ ] CA3 Revocar desde la web → el token deja de servir (401); un usuario no puede revocar ni ver dispositivos de otro (404).
- [ ] CA4 Aislamiento: un usuario de otra empresa no ve ni revoca dispositivos de la empresa A.
- [ ] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- El canal WebSocket (T-055), las sesiones (T-056) y la app de la PC (etapa 2).

## Bitácora del ejecutor

- 2026-12-02 · El código se muestra en la respuesta del formulario, con `Cache-Control: no-store`. Se guarda su HMAC y se canjea con un único `UPDATE`; el token de la PC se guarda como SHA-256.
- La lista, la revocación y el canje toman la empresa y el usuario de la sesión web o de la fila vinculada. La revocación y el canje se auditan en la misma transacción.
- Se probaron el código vencido adelantando su vencimiento en PostgreSQL, el tope de intentos y el aislamiento con clientes HTTP de prueba.

## Dictamen del auditor
DICTAMEN: APROBAR (Claude, 2026-12-02). Código con HMAC y canje atómico en un UPDATE; token solo como SHA-256; empresa y usuario de la sesión o de la fila; revocación y canje auditados; límite de intentos. Merge: #83.
