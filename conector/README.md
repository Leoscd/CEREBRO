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
