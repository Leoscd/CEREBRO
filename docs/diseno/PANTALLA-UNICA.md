# Pantalla única del archivo — dirección de diseño aprobada

Aprobada por Leo el 2026-12-07: "me gustó esto, encaminemos para ahí el desarrollo".
Referencia visual: [maqueta-pantalla-unica.png](maqueta-pantalla-unica.png) (modo Modelo, tema oscuro).

Es una maqueta: los cuadraditos vacíos son íconos que en la captura no cargaron, el modelo 3D es un dibujo de muestra y los datos son de ejemplo.
Lo que manda es la **estructura**, la **jerarquía** y el **tono**.

## Estructura
1. **Encabezado** (una fila): ruta del proyecto (`PR-AAAA-NNN · Nombre ›`), nombre del archivo destacado, insignia de versión (`v3 · actual`, verde suave)
   y, a la derecha, el selector de modo: **Modelo · Plano · PDF** (y **Láminas** cuando existan). Solo aparecen los modos que el archivo tiene.
2. **Cuerpo en dos columnas**:
   - **Izquierda, visor** (la mayor parte del ancho): barra de herramientas propia del modo arriba, el lienzo debajo, ocupando todo el alto disponible.
   - **Derecha, panel** (~30 % del ancho, redimensionable y plegable): pestañas **IA · Sesión · Comentarios · Versiones**.
3. Sin pie: la pantalla ocupa el alto de la ventana; el visor nunca obliga a desplazarse la página.

## Barra de herramientas por modo
- **Modelo:** 3D · Corte · Piso ▾ · Medir · Planos y láminas. La herramienta activa se marca con el color de acento.
- **Plano:** Capas (lista con casillas a la izquierda del lienzo) · Medir · Comentar · Zoom.
- **PDF:** Página n de N · Resaltar · Comentar · Comparar vX / vY.

## Elementos clave
- **Ficha flotante del elemento** (modo Modelo, al tocar un elemento): arriba a la izquierda del lienzo, tarjeta oscura con borde sutil.
  Título en negrita (tipo · espesor), material en gris, medidas y cantidades en texto normal, ubicación (piso · exterior/interior) en gris.
- **Selección**: el elemento elegido se resalta con el color de acento (azul) translúcido; el plano de corte se dibuja como línea punteada roja con su etiqueta.
- **Panel IA**: el pedido del usuario en una burbuja con fondo; la respuesta de la IA en una tarjeta con borde; la **tarjeta de aprobación** con borde de acento,
  la herramienta y su objetivo en negrita (`create_sheet · A-101`), el documento en gris (`Documento: modelo-casa (copia)`) y los botones **Aprobar** y **Rechazar**.
  Abajo, el campo "Pedile algo a la IA".

## Tono visual
- **Tema oscuro por defecto** (como la captura), con modo claro disponible.
- Superficies planas, sin degradados ni sombras fuertes; bordes finos y esquinas redondeadas suaves (8 px controles, 12 px tarjetas).
- Una sola tipografía sin serifa; dos pesos (normal y semibold); jerarquía por tamaño y por gris, no por colores.
- Colores con significado: acento azul para selección y herramienta activa, verde para "actual"/correcto, rojo solo para el plano de corte y errores, ámbar para marcas de comentario.
- Botones con borde, sin rellenos llamativos; un solo botón destacado por zona como máximo.

## Lo que no hay que hacer
- No llenar la pantalla de botones: lo que no se usa en el modo actual no se muestra.
- No abrir ventanas o páginas nuevas para aprobar, comentar o ver versiones: todo pasa en el panel.
- No mezclar estilos en línea nuevos: todo en `app/static/style.css` con variables (colores, espacios, radios).
