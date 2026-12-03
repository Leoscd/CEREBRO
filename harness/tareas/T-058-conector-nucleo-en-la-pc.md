---
id: T-058
titulo: Conector núcleo en la PC
estado: hecha
rama: codex/T-058-conector-nucleo-en-la-pc
creada: 2026-12-02
depende: — (etapa 1 de L-009 en main)
pr: #91
---

## Objetivo
Una app de bandeja de Windows que se vincula con el gestor usando el código de 8 caracteres, guarda su token en el
Credential Manager, mantiene el WebSocket con el servidor (reconectando sola), avisa qué programas hay en la PC y se puede
pausar. Todavía no ejecuta sesiones: eso es T-059.

## Contexto mínimo
- Plan → "Conector Local (Windows)" (bandeja en Python 3.12 con pystray, websockets y keyring; vinculación; canal; seguridad; log local y pausa).
- Servidor ya hecho: `POST /conector/vincular` y `GET /conector/yo` (`app/routers/conector.py`, T-054); WebSocket `/conector/ws` con
  `Authorization: Bearer` en el handshake y códigos de cierre 4401 (token inválido o revocado), 4409 (reemplazada por otra conexión),
  4400 (ráfaga de inválidos), 1009 (mensaje grande) (T-055).
- Protocolo v1: `app/conector_protocolo.py` (`Hola`, `Capacidades`, `Aplicacion`, `Ping`/`Pong`, `SesionIniciar`, `AprobacionRespuesta`, `SesionInterrumpir`).
- Estructura prevista: plan → "Estructura del repo" → `conector/conector_gsp/{bandeja,vinculacion,canal,...}.py`.

## Alcance
- Tocar: `conector/` (nuevo paquete `conector_gsp/`: `__main__.py`, `config.py`, `credenciales.py`, `vinculacion.py`, `canal.py`, `capacidades.py`,
  `bandeja.py`, `registro.py`; `conector/requirements.txt`; `conector/README.md`), `tests/test_conector_pc.py` (nuevo).
- No tocar: `app/` (el servidor no cambia en esta tarea), `spikes/`, `requirements.txt` del servidor.
- Dependencias: en `conector/requirements.txt` con versión fija `websockets` (la misma mayor que ya trae el servidor), `keyring`, `pystray` y `Pillow`.
  Permiso de descarga: esos cuatro de PyPI, instalados **solo** en `conector/.venv` (ignorado). Las pruebas del repo **no** pueden importar
  `keyring` ni `pystray` (CI no los instala): esos módulos se importan solo dentro de `credenciales.py` y `bandeja.py`, y las pruebas usan dobles.

## Diseño pedido
- Datos locales en `%APPDATA%\GSP-Conector\` (config JSON con la URL del servidor y el nombre del equipo; log rotativo). El token **solo** en el
  Credential Manager (`keyring`, servicio `GSP-Conector`); nunca en archivos ni en el log.
- `python -m conector_gsp vincular CODIGO --servidor https://...` → `POST /conector/vincular`, guarda el token y prueba `GET /conector/yo`.
  `python -m conector_gsp` arranca la bandeja; `--consola` corre sin bandeja (para pruebas y para ver el log).
- `canal.py`: cliente `websockets` con el header Bearer; al conectar manda `hola` con capacidades; responde `ping` con `pong`; reconecta con
  espera exponencial con jitter (tope 60 s). Con 4401 borra el token y pasa a "desvinculado" sin reintentar; con 4409 no reconecta en bucle
  (avisa que otra instancia tomó la conexión). Los mensajes de sesión (`sesion_iniciar`, `aprobacion_respuesta`, `sesion_interrumpir`) se entregan a
  un despachador inyectable (T-059 lo implementa); por ahora una sesión recibida se responde con `sesion_fin` `fallida` "El conector todavía no ejecuta sesiones".
- `capacidades.py`: detecta si Revit, AutoCAD y SketchUp están corriendo (lista de procesos con la biblioteca estándar o `tasklist`) y la versión del
  Codex instalado (`codex --version`); el documento activo queda `null` en esta tarea.
- Bandeja: estado (conectado / reconectando / pausado / desvinculado), Pausar/Reanudar (pausado = no acepta sesiones nuevas y lo dice en `hola`),
  Abrir log, Salir.
- `conector/README.md`: instalación en la PC, vinculación y cómo ver el log.

## Criterios de aceptación
- [ ] CA1 Con un servidor WebSocket falso (`websockets.serve` en la prueba): el cliente manda el header Bearer, envía `hola` válido según
  `app/conector_protocolo.py` y contesta `ping`.
- [ ] CA2 Al cortarse la conexión reconecta con espera creciente; con 4401 borra el token (doble de credenciales) y no reintenta; con 4409 no entra en bucle.
- [ ] CA3 Una `sesion_iniciar` recibida se contesta con `sesion_fin` `fallida` y el motivo; un mensaje desconocido se ignora y queda en el log.
- [ ] CA4 El token no aparece en el log ni en el config (prueba que busca el token en ambos).
- [ ] CA5 En la PC: `vincular` contra el servidor de desarrollo (`python -m scripts.dev`) y el dispositivo aparece conectado en `/cuenta/dispositivos`
  (registrarlo en la Bitácora; el auditor no lo repite).
- [ ] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Ejecutar sesiones (T-059), el kit (T-061), los adaptadores CAD (T-060), el instalador con PyInstaller y el arranque automático (piloto).

## Bitácora del ejecutor

- 2026-12-03 · Permiso de descarga recibido para T-058.

> Descargas permitidas: websockets, keyring, pystray y Pillow de PyPI, con versión fija, solo en conector/.venv.

- 2026-12-03 · Leo autorizó agregar el campo opcional `pausado` al protocolo v1 y mostrar el estado en Mis dispositivos mediante `app/conector_protocolo.py`, `app/routers/conector.py` y `app/templates/dispositivos.html`. Autorizó además descargar de PyPI `pywin32-ctypes`, `jaraco.classes`, `jaraco.functools`, `jaraco.context`, `more-itertools` y `six`, fijadas y solo en `conector/.venv`.

> si autorizo

- Prueba en Windows con `python -m scripts.dev`, una empresa demo aislada y el conector en consola. El código se canjeó, `/conector/yo` confirmó la identidad y Mis dispositivos mostró **Conectado**. El token estaba solo en Credential Manager. Al revocar el dispositivo, el canal cerró con 4401 y eliminó esa credencial.
- El servidor falso verificó el anuncio de pausa, reintentos crecientes, reemplazo por otra instancia e intercambio de mensajes v1. Instalación con versiones fijas y `pip check` sin dependencias faltantes.

## Dictamen del auditor
DICTAMEN: APROBAR (Claude, 2026-12-03). Token solo en Credential Manager; HTTP sin redirecciones y con tope; 4401 borra el token, 4409 no entra en bucle, reconexión exponencial con jitter; pausa anunciada en `hola`. Tocó el protocolo (`pausado`) y sumó dependencias de keyring/pystray con autorización citada. Prueba real en la PC registrada. Merge: #91.
