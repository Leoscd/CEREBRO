# Estructura de fundación: columnas, bases, cimiento y encadenado inferior

**Alcance:** viviendas de mampostería portante con encadenados, en zona sísmica moderada.

**Producto:** un borrador de predimensionado para dibujar el plano de bases y encadenados. Las medidas finales las define el cálculo estructural.

El adaptador de la sesión expone `analizar`. La propuesta y el dibujo usan el flujo externo de la skill de fundaciones. El archivo `motor/estandar_estructura.json` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.

---

## 1. Elementos y medidas

| Elemento | Medida | Armadura | Fuente |
|---|---|---|---|
| Columna | 20 × 20 cm | 4 Ø10, estribos Ø6 | Leo, 2026-10-15 ("cumple tranquilamente las solicitudes") |
| Base centrada | 80 × 80 cm, **50 cm de alto** (talón de 25 + tronco de 25 hasta la columna, con 5 cm de borde), fondo a −1,00 | Parrilla Ø10 c/15 en las dos direcciones, con gancho en C de 10 cm en los extremos, recubrimiento 5 cm. Las barras de columna siguen en diagonal hasta las esquinas | Estándar preliminar de oficina (2026-10-26) |
| Base excéntrica (en un límite del lote) | 60 × 80 cm, 50 cm de alto (talón + tronco), fondo a −1,00 | Parrilla Ø10 c/15 | Ídem |
| Cimiento corrido (AC) | 26 cm de ancho, **40 cm de alto** (de −0,60 a −0,20) | — | Estándar preliminar de oficina (2026-10-26) |
| Encadenado inferior (v.e.) | 20 × 20 cm | 4 Ø10, estribos Ø6 c/20 cm | Estándar preliminar de oficina |

**Niveles** (Leo, 2026-10-26): son un estándar; la profundidad real depende del estudio de suelo. Los niveles de cada elemento están en [computo.md](computo.md), sección 2. La estructura puede cambiar según el diseño (vigas de apeo u otro sistema).

La separación de los estribos de columna (c/20 cm) sale de planos anteriores y falta confirmarla (ver Preguntas abiertas).

---

## 2. Dónde van las columnas

El estándar de predimensionado usa columna de 20 × 20 con 4 Ø10. Evitá densificar sin justificación y validá las dimensiones y separaciones con el cálculo del proyecto.

### 2.0 Primero, las unidades espaciales (módulos)
Es el criterio que ordena a todos los demás. La aprobación incluye los módulos y sus esquinas.

- **Qué es un módulo:** la planta se organiza en **unidades espaciales**, rectángulos o cuadrados cerrados por muros. Los lados pueden tener aberturas o tramos de muros finos.
- **Columnas:** cada módulo lleva **columna en sus cuatro esquinas**. Dos módulos vecinos comparten las columnas de las esquinas comunes.
- **Para empezar:** antes de ubicar columnas, se identifican los módulos y se muestran en el esquema, con un rectángulo y sus diagonales, como en el dibujo de Leo. Los módulos se aprueban junto con la propuesta.
- **Columnas muy cercanas o ejes casi superpuestos:** no se resuelven moviendo columnas a ojo. Se revisa a qué módulo pertenece cada una: cada módulo tiene sus esquinas, y dos módulos distintos pueden tener ejes cercanos.
- **Lados largos:** si un lado de un módulo mide más de 5 m, lleva intermedias según el punto 2.4.
- **Son razonamiento, no dibujo:** los módulos sirven para mostrarle a Leo cómo se llegó a cada columna y si falta alguna. Van en el esquema de propuesta y **no se dibujan en el DWG ni en la lámina** (Leo, 2026-10-15).
- **En la herramienta:**
  - **Detección automática** (`modulos_auto`):
    - los forman los muros exteriores portantes y los interiores de **20 cm o más**; los interiores de 15 a 18 cm se traban y no forman módulo, como el núcleo de baños;
    - patios, garajes abiertos y el exterior no son módulos.
  - **Módulos aprobados:** el archivo de módulos de la propuesta tiene prioridad sobre la detección automática. La actualización de ese archivo en el flujo externo queda a cargo de Leo.
  - **Propuesta:** pone columna en cada esquina y muestra los módulos con rectángulo y diagonales, en el esquema o en pantalla en AutoCAD.

### 2.1 En los encuentros de muros portantes
- Las columnas van, en general, **en los encuentros** de muros portantes (de 15 cm o más): esquinas (L), encuentros en T y cruces (X).
- Llevan columna los encuentros donde participa un muro exterior (perímetro o patio).
- **Los encuentros entre muros interiores no llevan columna**, salvo que sean esquina de un módulo (2.0).
- **Muro que organiza un núcleo de muros chicos (baños):** se fija con columna donde encuentra al muro exterior, para que los muros más chicos se traben contra él. Los muros interiores portantes llevan cimiento y encadenado.

### 2.2 Muros que casi se encuentran también se encuentran
Si el extremo de un muro apunta a otro muro perpendicular y los separa una abertura o un pequeño hueco de dibujo, **es un encuentro**. La columna va en el cruce de los ejes y el encadenado y el cimiento siguen continuos hasta ese cruce.

- Distancia máxima para considerarlo encuentro: **1,50 m**, provisoria hasta que Leo la confirme.

### 2.3 Separación entre columnas: de 3 a 5 m
- Entre columnas consecutivas de un mismo muro, la separación va de **3 a 5 m**; depende del cálculo y del diseño.
- **No se agregan columnas intermedias si el tramo entre dos columnas de encuentro no supera 5 m.**
- Columnas a menos de 3 m: solo si las dos están en encuentros.

### 2.4 Tramos de más de 5 m y alineación en ejes
- **Reparto:** llevan columnas intermedias repartidas parejas, de unos 3,3 m, con el criterio del plano de excavación hecho a mano.
- **Alineación:** las columnas tienen que quedar **alineadas en ejes**, formando filas con las columnas de los muros paralelos, y las cotas van entre ejes (Leo: "tenés que alinear eso y poner las cotas como corresponde"). Cada intermedia se corre a la línea de una columna existente cercana (hasta 1 m), siempre que los tramos sigan entre 2,5 y 5 m.
- **Prioridad para alinear:**
  1. las columnas de encuentro no se mueven;
  2. el reparto parejo de un tramo largo define la línea;
  3. las columnas de jamba se corren hasta esa línea, siempre que sigan sobre muro macizo y a menos de 0,60 m de la jamba.
- **Ejes casi superpuestos:** dos ejes a menos de 1,50 m entre sí es señal de que falta alinear.

### 2.5 Extremos de muro sin encuentro
- No llevan columna por el solo hecho de ser extremo.
- **Si el muro es largo** y la última columna queda a más de 5 m de la punta, la punta lleva columna (Leo, 2026-10-15).
- **Si la punta de un muro portante cae sobre un eje de columnas, lleva columna, aunque el muro sea interior.**
  - Regla provisoria: si se encuentran más casos, se precisa.

### 2.6 Vanos grandes
- Criterio vigente: vanos de 2,50 m o más en muros exteriores llevan columna en las jambas.

### 2.7 Puertas: sin columna pegada a la jamba
- **Regla:** una intermedia no va pegada a la jamba de una puerta.
- **Por qué:** empotrar el marco en el hormigón de la columna complica la obra y lleva más tiempo del que parece.
- **Si la única ubicación posible es la jamba**, pedí que Leo decida si omitir la intermedia o resolver el tramo de otra forma.
- **Las columnas de encuentro o de esquina de módulo junto a una puerta** se consultan antes de proponerlas.
- Una excepción en un tramo largo requiere aprobación específica para esa jamba y ese tramo.

### 2.8 Alas giradas
- **Sistema de ejes propio:** si la planta tiene un ala girada, sus módulos, ejes con burbujas, bases y cotas van girados con sus muros.
- **Las reglas de siempre se aplican en cada sistema:** esquinas de módulo, tramos de 3 a 5 m y alineación en ejes.
- **Muro oblicuo suelto:** un muro oblicuo que no forma sistema (el del hall) lleva columna en sus encuentros, y su cimiento y encadenado siguen su dirección.

---

## 3. Bases

- **Cantidad:** una base por columna.
- **Centrada (80 × 80):** bajo las columnas que no están sobre un límite del lote.
- **Excéntrica (60 × 80):** sobre medianeras, el fondo y la línea municipal. Va **al ras del límite**, con los 60 cm hacia adentro del lote y los 80 cm a lo largo del muro. La base nunca cruza el límite; si hace falta, la columna se corre hacia adentro.
- **Esquinas del lote:** conservá la misma orientación, con el lado de 80 a lo largo de la medianera lateral y el de 60 perpendicular a ella.
- **Bases que se superponen:** se consulta; puede corresponder una base combinada o mover una columna.
- **Límite del lote:** una línea de ejes cuenta como límite cuando tiene rótulo de medianera o línea municipal o una capa que la identifique (`*MEDIANER*`, `*MUNICIPAL*`). Una línea sin esa identificación se considera eje.

---

## 4. Cimiento corrido y encadenado inferior

- Van bajo **todos los muros portantes**, interiores y exteriores.
- Son **continuos bajo los vanos** y llegan hasta los encuentros, incluidos los encuentros cercanos del punto 2.2.
- Sobre un límite del lote quedan al ras del límite, hacia adentro.
- Los tabiques de menos de 15 cm no llevan cimiento ni encadenado.

---

## 5. Representación: plano de bases y encadenados, 1:50

Convenciones de la oficina:

- **Arquitectura de referencia:** en gris. Los límites del lote (medianeras, línea municipal) con su rótulo, del lado de afuera del lote.
- **Columnas:** rayadas, con código C1, C2…, numeradas de arriba hacia abajo y de izquierda a derecha.
- **Bases:** contorno con diagonales hacia la columna (tronco piramidal), código B1, B2… y medida (80x80, 60x80).
- **Cimiento y encadenado:**
  - el cimiento corrido se dibuja con su contorno y el código **AC**;
  - el encadenado, con su contorno, su eje y el código **v.e.**
- **Tipos de línea:**

  | Elemento | Tipo de línea | Patrón (mm de papel) |
  |---|---|---|
  | Ejes de columnas | `EJE_OFICINA`, trazo y punto | 12 / 1,5 / punto / 1,5 |
  | Ejes de vigas y encadenados | `EJE_OFICINA`, trazo y punto | 12 / 1,5 / punto / 1,5 |
  | Medianeras y línea municipal | `MEDIANERA_OFICINA`, trazo y dos puntos | 10 / 1,5 / punto / 1,5 / punto / 1,5 |
  | Elementos ocultos | `OCULTA_OFICINA`, trazos | 3 / 1,5 |

  Cada objeto lleva escala de tipo de línea igual a 1. En el layout los patrones se ven con PSLTSCALE = 1.
- **Ejes:**
  - van por filas de columnas, con burbujas: 1, 2, 3 los verticales y A, B, C los horizontales;
  - las columnas alineadas comparten eje;
  - si dos ejes están más cerca que dos burbujas, la burbuja se escalona hacia afuera.
- **Cotas:** se tienen que leer **todas las nomenclaturas, sin que ninguna pise a otra** (Leo, 2026-10-15).
  - total horizontal arriba;
  - cadena vertical entre ejes a la izquierda, más la total;
  - **una cadena horizontal por cada fila de columnas** (eje horizontal), ubicada arriba o abajo de la fila, donde no pise códigos, columnas, burbujas ni otras cotas.
- **Códigos:**
  - C va en una esquina de afuera de su base, y B con su medida en otra;
  - AC y v.e. van a un costado de cada tramo.

   Probá varias posiciones de rótulo y elegí la que quede libre de superposiciones.
- **Planilla de fundaciones:**
  - tipo, cantidad, ancho, largo, profundidad, volumen y bases de cada tipo;
  - notas de armado de columnas, encadenado y cimiento;
  - la aclaración de que es un borrador de predimensionado.

### 5.1 Lámina de detalles: corte tipo y perspectivas 3D

- **Corte tipo, ESC. 1:20, dos cortes:**
  - **1-1, por el eje del muro, a través de la base y la columna.** El cimiento y el encadenado siguen a los costados, cortados con línea en Z. Se ven: base (talón + tronco), columna hasta ±0,00 con su espera, cimiento, encadenado con sus barras continuas a través de la columna, estribos de columna y de encadenado, parrilla con ganchos en C (barras en un sentido a lo largo y las del otro de punta) y las barras de la columna bajando hasta la parrilla y siguiendo en diagonal.
  - **2-2, transversal al muro**, por el cimiento y el encadenado, fuera de las bases: sección con 4 barras y el estribo.
  - **Arriba del ±0,00:** solo un muro de referencia en gris ("según planta"). Sin capa aisladora ni contrapiso.
  - **Cotas y niveles:** anchos (base, columna, cimiento, encadenado), cadenas verticales (cimiento + encadenado, talón + tronco, espera) y niveles ±0,00, −0,20, −0,60 y −1,00.
  - **Referencias** con línea a cada elemento: medida, niveles y armadura.
  - Todas las medidas salen del estándar (las mismas del cómputo y la perspectiva). El corte no tiene números propios.
- **Lámina "DETALLES DE FUNDACIÓN"** (PRESENTAR, carátula a la izquierda): los dos cortes arriba; abajo las perspectivas con armaduras (conjunto con códigos, nodo y elementos tipo) y las notas: predimensionado, niveles sin estudio de suelo, hormigón y acero a definir por el calculista, perspectivas sin escala.
- `motor.detalles --esquema` y `motor.detalles --lamina` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.

---

## 6. Preguntas abiertas

1. **Encuentros cercanos:** ¿hasta qué distancia se consideran encuentro? Provisoriamente, 1,50 m.
2. **Corte tipo de fundación:** ~~profundidad del fondo de la base y alto del cimiento~~. Respondida el 2026-10-26 (niveles en `computo.md`); representación aprobada el 2026-11-04 (punto 5.1).
3. **Estribos de columna:** ¿c/20 cm?
4. **Cotas de detalle:** ¿van también las medidas de cada base y del ancho del cimiento, como en el plano de excavación a mano?
5. **Tramo máximo:** ¿el máximo de 5 m tiene tolerancia, o se decide caso por caso?

---

## 7. Historial de correcciones

- El esquema de módulos explica cada columna y se verifica antes de generar la lámina.
- En tramos largos, las filas de columnas y sus cotas deben compartir ejes cuando corresponda al módulo.
- Las alas giradas conservan su propio sistema. En planta en L, los lados de los módulos siguen muros reales.
- Las medidas del corte y el cómputo comparten los criterios aprobados. Las excepciones de cada obra quedan en su informe.
