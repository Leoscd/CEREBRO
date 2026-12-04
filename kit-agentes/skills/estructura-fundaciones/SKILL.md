---
name: estructura-fundaciones
description: "Guía el análisis, la propuesta por módulos, las correcciones, la aprobación y la verificación de un plano de fundaciones en AutoCAD."
---

# Plano de estructura de fundación

El esquema es un predimensionado sujeto a la validación del calculista. Leo decide los casos que los criterios dejan abiertos.

## Flujo

### 0. Antes de empezar

- Leé [proceso](../../criterios/proceso.md) y [estructura de fundaciones](../../criterios/estructura_fundaciones.md), con sus preguntas abiertas y correcciones reutilizables. Para el cómputo consultá [criterios de cómputo](../../criterios/computo.md). Si hay diferencias, confirmá el criterio escrito antes de usar valores del motor.
- Dentro de la sesión, abrí estos mismos archivos desde `../criterios/` relativo a esta skill.
- Confirmá con Leo el nombre del DWG guardado y la copia que debe estar activa en AutoCAD, dentro de la carpeta vinculada. Indicale sobre qué archivo se va a trabajar.
- Consultá antes de avanzar si hay más de una planta, losa, subsuelo, acero, madera, otra condición sísmica o suelo especial.

### 1. Analizar

- Usá `analizar` sobre la copia acordada. El adaptador compara la ruta activa y genera el JSON de análisis y la imagen cuando está disponible. Revisá con Leo unidades reales, zonas, plantas, cortes y niveles.
- Separá muros portantes de tabiques. En la imagen de oficina, los portantes de 15 cm o más figuran en azul, los tabiques en celeste y los exteriores con relleno oscuro. Comprobá las excepciones con la planta.
- Revisá medianeras, línea municipal y encuentros cercanos. Una línea de ejes sin identificación de límite no alcanza para apoyar una base excéntrica.
- Si el DWG contiene varias plantas, pedí que Leo indique cuál se usa. El recorte por ventana de la propuesta original se resuelve fuera de la sesión, con la selección de Leo o las coordenadas de la zona.

### 2. Unidades espaciales

- Organizá los módulos como rectángulos o cuadrados cerrados por muros reales. Cada esquina prevista lleva columna. Revisá la grilla de portantes, coordenadas, espesor y encuentros antes de aceptar los módulos automáticos.
- Los portantes pueden tener aberturas o tramos de tabique. Los baños y núcleos suelen integrar un módulo mayor, con su muro principal fijo al exterior según el criterio. Los patios, galerías y garajes abiertos requieren decisión de Leo.
- Si un grupo en L se divide por una línea sin muro, replanteá los módulos para seguir muros reales. Para alas giradas, usá el ángulo del sistema y cajas en coordenadas locales.
- El registro de módulos aprobados usa nombre, caja sobre los ejes y nota. Un ala girada agrega el ángulo. Los módulos aprobados tienen prioridad sobre la detección automática. Pedile a Leo que prepare la grilla o actualice el registro fuera de la sesión cuando haga falta.

### 3. Propuesta

Prepará o pedile a Leo un esquema sobre la planta, con cantidad de columnas y bases por tipo, módulos y motivos de las columnas fuera de sus esquinas. Revisá antes de mostrarlo:

- Esquinas completas, separaciones de 3 a 5 m como criterio de replanteo y excepciones en encuentros. Repartí tramos largos con intermedias alineadas y separaciones parejas, del orden de 3,3 m si corresponde.
- Ejes a menos de 1,50 m en un mismo módulo requieren revisar la alineación. Entre módulos distintos pueden corresponder al diseño.
- En el límite de lote, bases excéntricas al ras. En esquina de lote, lado de 80 cm a lo largo de la medianera lateral según el criterio y bases sin superponer.
- Encuentros interiores sujetos a esquina de módulo o muro de núcleo. Identificá falsas intersecciones y vanos que condicionan columnas.

Mostrá el esquema y las preguntas concretas. La captura de la propuesta y la aprobación deben corresponder a la misma versión. Esperá el OK antes de dibujar.

### 4. Correcciones de Leo

Volcá los cambios de ubicación, tipo y motivos en la propuesta o en los módulos. El flujo original regenera el esquema con la revisión que conserva las posiciones corregidas. Pedile a Leo esa ejecución y mostrá el resultado corregido para una nueva aprobación. Si surge un criterio general, dejá la lección propuesta con contexto sin datos de clientes. Si es un dato de la obra, dejalo en el informe de esa sesión. Registrá la respuesta a las preguntas abiertas sin actualizar las fuentes.

### 5. Aprobar y dibujar

Leo ejecuta la aprobación del motor antes del dibujo externo. Confirmá que el archivo y la propuesta todavía coincidan. Si la planta cambió o hay cambios sin guardar, volvé a mostrar la propuesta actualizada y pedí otro OK. El dibujo aprobado queda al costado de la planta, sobre arquitectura gris, a escala 1:50 salvo indicación. Los módulos se usan para razonar y quedan fuera del dibujo. Consultá por separado antes de reemplazar capas EST existentes. El guardado del DWG queda a cargo de Leo.

### 6. Verificar y cerrar

Revisá con Leo el PDF convertido a imagen. Controlá rótulos de columnas, bases y sus medidas, AC, v.e. y ejes sin choques. Los ejes van en trazo y punto. Confirmá cotas horizontales por fila, total y cadena vertical. Si falla una regla general, registrá qué debe corregirse en el flujo externo. Entregá el resumen, el layout y las salidas comprobadas en `archivos_salida` al cerrar. Incluí pendientes y lecciones propuestas.

### 7. Cómputo, perspectivas y detalles

- Si Leo lo pide, verificá que las bases y columnas dibujadas tengan metadatos y que correspondan a la propuesta. La etiqueta de metadatos se ejecuta fuera de la sesión. Si aparecen elementos sin etiquetar, pedí revisión antes de computar.
- Usá `computo` únicamente para fundaciones en la copia activa, después de `analizar` en la misma sesión. Revisá el Excel y sus avisos contra los criterios de cómputo. La planilla no se valida si hay elementos pendientes de identificar.
- Pedile a Leo las perspectivas de conjunto, nodo y elementos tipo, con armaduras, y revisalas antes de entregar. Para el corte tipo, pedí primero el esquema y un OK separado. Después corresponde la lámina 1:20 con corte, perspectivas, notas y PDF.
- Para armar esas láminas en AutoCAD, pedile que maximice la ventana. Revisá el PDF como imagen para comprobar niveles, referencias, cotas y que no haya textos encimados.

## Aprobación

Esperá la confirmación de la propuesta mostrada y cualquier cambio posterior. Guardá en el panel las aprobaciones de herramientas habilitadas. El OK del panel es parte del flujo de trabajo y Leo aplica además el paso de aprobación del motor externo antes de dibujar. Tratá el reemplazo de capas y la lámina de detalles como decisiones explícitas separadas.

## Verificación

Contrastá la propuesta aprobada con la copia y las salidas. Informá qué se verificó visualmente, qué falta comprobar y si el cómputo coincide con los elementos dibujados. Si solo hay análisis de lectura, informá el alcance real y las operaciones externas pendientes.

## Cuándo parar a preguntar

- El alcance estructural, zona sísmica o suelo exige una decisión ajena a los criterios.
- Hay varias plantas, límites ausentes o inferidos, un muro portante dudoso, un encuentro forzado o un módulo ambiguo.
- Dos columnas quedan a menos de 3 m sin ser de encuentro, dos bases se superponen o una intermedia caería en un vano.
- Falta un dato de las preguntas abiertas, como la profundidad de fundación del corte tipo.
- Cambió el DWG, hace falta reemplazar capas, se propone usar otro archivo o falta un OK sobre la versión que se dibujará.

## Disponibilidad en la sesión

- `analizar` — disponible en la sesión.
- `computo` — disponible en la sesión.
- `motor/estandar_estructura.json` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `motor.estructura` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `motor.estructura --ventana` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `motor.estructura --grilla` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `motor.estructura --revisar` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `motor.estructura --aprobar` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `motor.estructura --dibujar --lamina --pdf` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `motor.estructura --reemplazar` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `motor.metadatos --estructura` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `motor.perspectiva` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `motor.detalles --esquema` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `motor.detalles --lamina --pdf` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `SendUserFile` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `AskUserQuestion` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `pymupdf` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `botón Estructura de AutoCAD` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
