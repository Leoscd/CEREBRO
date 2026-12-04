# Proceso para cualquier tarea de dibujo

Regla principal: Leo aprueba el esquema antes de dibujar en AutoCAD. Presentá la propuesta y esperá su confirmación sobre esa versión.

## Pasos

2. **Analizar el dibujo en modo solo lectura**, con `analizar` cuando corresponda al alcance del adaptador:
2. **Analizar el dibujo, en modo solo lectura** (`motor.analizar`):
   - unidades reales;
   - planta, cortes y vistas;
   - muros, encuentros, vanos, límites del lote y niveles.

   Revisar la imagen del análisis: si leyó mal algo, se corrige antes de seguir.
3. **Preguntar lo que falte.** Si hace falta un criterio que no está escrito (cuántas columnas, dónde, qué medida), se le pregunta a Leo **antes** de proponer. No se inventan criterios estructurales.
4. **Proponer un esquema.** Es una imagen con la propuesta sobre la planta, con cada elemento numerado y el motivo de cada uno. Ejemplo: "C3: encuentro en T", "C5: tramo de 7,8 m, alineada con el eje H". Va acompañada de la lista de decisiones y dudas. No se dibuja nada en el DWG.
5. **Esperar la aprobación.** Si Leo corrige:
   - se ajusta la propuesta y se vuelve a mostrar;
   - si la regla es general, registrala como lección propuesta en el informe de sesión.
6. **Dibujar en AutoCAD** lo aprobado sobre el archivo que Leo indique. El ensayo se hace sobre una copia. El dibujo mediante el motor original — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
7. **Verificar:** revisá el PDF como imagen antes de informar que el plano está listo. Pedile a Leo que confirme la comprobación visual.
8. **Documentar:** registrá cambios, verificación y lecciones en el informe. Las fuentes de criterios y del motor se revisan fuera de la sesión.

## Siempre

- No modificar los planos originales sin permiso explícito.
- No tocar la seguridad de AutoCAD.
- El borrador de estructura es un predimensionado: lo valida el calculista.
- Si el flujo requiere una herramienta adicional, detenete y explicale a Leo qué operación necesita hacer fuera de la sesión.
