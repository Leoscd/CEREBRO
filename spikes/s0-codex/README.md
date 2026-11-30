# Spike S0 de Codex

Cliente de diagnóstico para la versión instalada de Codex. Usa el protocolo que documenta `codex app-server generate-json-schema` y crea una sesión temporal por stdio.

Desde la raíz del repositorio:

```powershell
python -B -m unittest discover -s spikes/s0-codex -p test_cliente.py
python -B spikes/s0-codex/cliente.py
```

El cliente usa un directorio de Codex propio en `.codex-home/`. Ahí guarda el estado, los temporales y las carpetas de trabajo de la prueba. Si hace falta indicar el binario, pasá `--codex` con la ruta completa a la instalación existente.

`resultados/T-051.md` contiene la versión, los eventos, el inventario y la Bitácora. El código de salida `2` indica una comprobación pendiente o fallida. Un directorio aislado sin sesión permite abrir el hilo y consultar las skills. Los turnos con el modelo requieren autenticar ese directorio con autorización escrita.
