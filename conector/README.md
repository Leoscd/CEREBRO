# Conector local del gestor

## Instalación en Windows

Desde la carpeta `conector`, con Python 3.12:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-deps --only-binary=:all: --index-url https://pypi.org/simple -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

## Vinculación y uso

1. En el gestor, abrí **Mi cuenta → Mis dispositivos** y generá un código.
2. Reemplazá el código y la dirección en este comando dentro de `conector`.

```powershell
.\.venv\Scripts\python.exe -m conector_gsp vincular AB23CD45 --servidor https://gestor.example
.\.venv\Scripts\python.exe -m conector_gsp
```

La bandeja muestra el estado del equipo y permite pausar, reanudar, abrir el log y salir. Al pausar, la etapa actual del conector rechaza nuevas sesiones y avisa al gestor. Mis dispositivos muestra **Conectado** o **Pausado** mientras el canal esté abierto.

Si se pierde la conexión, el conector reintenta automáticamente. Si el gestor revoca el dispositivo, generá un código nuevo y repetí la vinculación. Si otra instancia tomó la conexión, cerrala antes de reiniciar el conector.

Usá `--consola` para ver el registro en la terminal. Para desarrollo local, se admite `http://127.0.0.1:8000` con el gestor levantado por `python -m scripts.dev`.

La configuración y el log rotativo viven en `%APPDATA%\GSP-Conector\`. El token se guarda en el Credential Manager de Windows bajo el servicio `GSP-Conector`.

## Sesiones de trabajo

Vinculá la carpeta de una copia desde el menú de la bandeja con el código que muestra el gestor. En consola también podés usar `python -m conector_gsp carpeta CODIGO carpeta-de-prueba`.

Iniciá sesión una vez con `python -m conector_gsp login`. Abrí luego el perfil aislado con `python -m conector_gsp login --revisar-controles`, escribí `/hooks` y revisá el control local de GSP. El conector arranca una sesión cuando ese control figura habilitado y confiable en el perfil aislado.

Las decisiones llegan en el panel del gestor. La lista de herramientas local se aplica antes de mostrar una aprobación. Los borrados admitidos por la herramienta requieren además una confirmación local. La sesión usa el kit instalado y deposita sus temporales en `.gsp-sesiones/<id>/` dentro de la copia vinculada.

Para usar Revit, configurá `GSP_REVIT_MCP_INDEX` con el archivo de entrada del MCP instalado. Cuando una escritura pide aprobación, el conector consulta el documento activo y lo vuelve a verificar al recibir la decisión. Un modelo fuera de la carpeta vinculada requiere confirmación local explícita.

Para AutoCAD, abrí la copia DWG que figura en la sesión. También podés vincular una carpeta con una sola copia DWG y arrancar la sesión desde el proyecto. `analizar` deja el informe en la carpeta de la sesión y `computo` usa ese análisis para generar el Excel. Cada llamada verifica la ruta del dibujo activo y muestra su avance.

El motor usa el Python instalado en `D:/APLICACIONES/AUTOCAD-PYTHON/.venv`. Si está instalado en otra carpeta, indicá esa ruta con `GSP_AUTOCAD_MOTOR`. El tope por herramienta es de 1.800 segundos (30 minutos). Podés ajustarlo con `GSP_AUTOCAD_TOPE`, en segundos. En dibujos grandes el panel estima la duración y muestra las entidades leídas cada 15 segundos una vez terminada la selección.

### Diagnóstico de sesiones

Si una sesión falla, el panel indica la causa disponible, el último avance y el tiempo transcurrido. Un corte de Codex puede incluir el estado HTTP. Si el proceso local de Codex se cierra, se muestra su código de salida cuando está disponible. Un fallo del motor de AutoCAD aparece en la actividad aunque el agente termine bien. Si se agotó el tiempo, revisá el tope y la última etapa antes de repetir la operación.

Buscá el identificador de sesión en el registro rotativo del conector. Cada fallo indica tipo, etapa, duración y código. El mensaje técnico de Codex queda solo en el registro local, con credenciales y parámetros de URL ocultos y un máximo de 500 caracteres.

Para AutoCAD, revisá también `.gsp-sesiones/<id>/motor-stderr.log` en la copia vinculada. Si el motor escribió en stderr, se conservan los últimos 64 KiB al cerrar el proceso. Es salida de diagnóstico local que puede incluir datos del dibujo. El conector la excluye de las subidas al gestor.
