# SketchUp

<!-- Fuente chat gpt-sketchup/engine/README.md -->
Identificá el modelo activo y confirmá la escala con una medida conocida. Revisá sólidos y dimensiones antes de exportar. Presentá las vistas afectadas y esperá el OK antes de sincronizar una actualización.

Verificá que las vistas se calculen desde la geometría y que cada hoja respete la escala solicitada. Si una vista queda vacía o no entra, pedí acordar un recorte o una hoja adecuada. Conservá las anotaciones ajenas a los bloques administrados.

La sincronización del puente se confirma con `workflow.py estado` cuando esté disponible. El kit no presupone lectura de geometría activa ni sincronización automática de CAD hacia SketchUp.
