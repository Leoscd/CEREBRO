# Kit de agentes

Incluye el `AGENTS.md` común, instrucciones para Revit, AutoCAD y SketchUp, y ocho skills con los flujos de la oficina.

El gestor entrega los archivos en un ZIP autenticado por el token del dispositivo. El ZIP incluye `MANIFIESTO.json` con el SHA-256 de cada archivo. El conector verifica el paquete y el manifiesto antes de sustituir el kit local.

Incrementá `VERSION` al cambiar el contenido publicado. El manifiesto se genera con los bytes incluidos en el ZIP, de modo que representa el paquete servido en cada sistema operativo.

Desde la carpeta del conector, `python -m conector_gsp.kit_sync` consulta la versión y sincroniza el kit. La orquestación de T-059 reutiliza la misma sincronización antes de preparar una sesión.
