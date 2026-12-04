# Cómputo de materiales

**Objetivo:** calcular las cantidades de lo dibujado en el DWG. Las fórmulas están en este documento. El bloque de cómputo de `motor/estandar_estructura.json` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.

**Alcance actual:** estructura de fundación (bases, columnas hasta el encadenado, cimiento corrido y encadenado inferior). Otros sistemas (vigas de apeo, plateas, pilotes, estructura de elevación) se agregan como **tipos de elemento nuevos** con su propio cálculo: el diseño puede pedirlos (Leo, 2026-10-26).

Herramientas:
- `motor.metadatos` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `computo` del adaptador hace el cálculo de fundaciones sobre el DWG autorizado después del análisis en la misma sesión.

---

## 1. Metadatos: qué es cada elemento

Cada elemento de estructura lleva, dentro del objeto de AutoCAD, sus datos con la aplicación `OFICINA`:

| Elemento | Objeto que lo lleva | Datos |
|---|---|---|
| Base | Contorno (polilínea, capa `EST-BASES`) | código, tipo, alto, talón, borde del tronco, columna, parrilla (Ø, separación, recubrimiento) |
| Columna | Contorno (polilínea, capa `EST-COLUMNAS`) | código, lado, armado |
| Cimiento corrido | Líneas del contorno (capa `EST-CIMIENTO`) | ancho, alto |
| Encadenado inferior | Líneas del contorno (`EST-ENCADENADO`) y eje de cada tramo (`EST-ENCADENADO-EJE`) | sección, armado |

**Elementos girados** (alas giradas, 2026-10-26): el ángulo de una base o columna sale de su contorno. Las medidas se toman en sus propias coordenadas y los cruces con el cimiento y el encadenado se recortan en esas coordenadas. La prueba a mano girada 35° da lo mismo que la ortogonal.

**Las medidas en planta salen siempre de la geometría dibujada**, no de los metadatos. Así, si Leo corrige algo a mano (mueve una base, estira un encadenado), el cómputo lo toma. Los metadatos dicen **qué es** cada cosa y lo que no se ve en planta: alto, armado y material.

## 2. Niveles

Terreno natural = ±0,00. Es el estándar mientras no haya estudio de suelo (Leo, 2026-10-26):

| Elemento | Desde | Hasta | Alto |
|---|---|---|---|
| Base | −1,00 | −0,50 | 0,50 |
| Cimiento corrido | −0,60 | −0,20 | 0,40 |
| Encadenado inferior | −0,20 | ±0,00 | 0,20 |
| Columna (tramo de fundación) | −0,50 (cara superior de la base) | ±0,00 (cara superior del encadenado) | 0,50 |

- **Zanja del cimiento:** 0,60 m de profundidad, con el encadenado adentro, arriba del cimiento.
- **Pozo de cada base:** 1,00 m.

## 3. Hormigón: sin contar dos veces

Donde dos elementos se cruzan (encadenado con columna, cimiento con base, encadenados en una esquina), el hormigón se cuenta **una sola vez**.

**Método:**
1. La fundación se corta en **franjas de nivel**: −1,00/−0,60, −0,60/−0,50, −0,50/−0,20 y −0,20/±0,00.
2. En cada franja se toma la **planta** de los elementos que la atraviesan.
3. El volumen de cada elemento en esa franja es su área, menos lo que ya ocupa un elemento de mayor prioridad, por el espesor de la franja.

**Prioridad:** base > columna > encadenado > cimiento.

**Áreas en planta:**
- **Bases y columnas:** el rectángulo dibujado.
- **Cimiento y encadenado:** el **contorno unido** que dibuja ESTRUCTURA. Sus esquinas y cruces ya están resueltos, así que no hay solapes entre tramos.

**Forma de la base** (Leo, 2026-10-26): **talón recto de 0,25 m + tronco de pirámide de 0,25 m** que sube hasta la columna, con 5 cm de borde alrededor (30 × 30 arriba para una columna de 20).
- **Volumen del talón:** ancho × largo × 0,25.
- **Volumen del tronco:** h/6 × (A₁ + A₂ + (a₁ + a₂)(b₁ + b₂)), la fórmula del prismatoide. Es exacta para dos rectángulos paralelos unidos por caras planas, también en las bases excéntricas.
- **Base 80 × 80:** 0,1600 + 0,0808 = **0,2408 m³** (el prisma recto daba 0,32).
- **Donde el cimiento atraviesa el tronco:** el área que ocupa la base cambia con la altura, así que el descuento se integra (Simpson). Es exacto, porque el área de un rectángulo que se achica en línea recta es cuadrática.

**Resultado:** m³ por elemento y total.

## 4. Excavación

Es la unión, por franja, de las plantas de los pozos de las bases y de la zanja del cimiento, más el sobreancho:

- **−1,00 a −0,60:** solo los pozos de las bases.
- **−0,60 a ±0,00:** pozos de las bases ∪ zanja (ancho del cimiento).

## 5. Acero

**El acero se computa por cantidad de barras comerciales de 12 m, no por kg** (Leo, 2026-10-26).

**Valores** (Leo, 2026-10-26):

| Qué | Valor |
|---|---|
| Recubrimiento | 3 cm en columnas y encadenado; 5 cm en la base, contra el suelo |
| Anclaje | 0,40 m (40 Ø) |
| Solape | 0,40 m (40 Ø) |
| Espera de la columna | 0,50 m |
| Ganchos de estribo | 0,10 m cada uno |

**1. Piezas.** Cada barra o estribo es una pieza con su largo:
- **Encadenado:**
  - los tramos de eje alineados y contiguos se unen en **recorridos continuos**, porque las barras siguen de largo por las columnas intermedias;
  - cada barra mide el largo del recorrido + 2 anclajes;
  - si pasa 12 m, se corta en piezas de 12 m y cada empalme suma un solape;
  - los ejes de menos de 0,50 m no se dibujan, así que no entran en el acero, pero sí en el hormigón, que sale del contorno.
- **Columnas:** cada barra baja hasta apoyar sobre la parrilla y se dobla en diagonal hasta la esquina de la base, a recubrimiento. Largo = espera + alto de la columna + bajada dentro de la base + diagonal. En el caso de prueba de base de 80 × 80 con columna de 20 × 20, da 0,50 + 0,50 + 0,425 + 0,41 = 1,84 m. Sin base con parrilla, el estándar preliminar usa anclaje recto de 0,40 m.
- **Bases: parrilla Ø10 c/15 en las dos direcciones**, en el fondo, con **gancho en C de 0,10 en los dos extremos**: lado − 2 × 0,05 + 2 × 0,10 (0,90 m en una base de 80).
- **Estribos:** 2 × (ancho − 2 × recubrimiento) + 2 × (alto − 2 × recubrimiento) + 2 ganchos.

**2. Cantidad de piezas repartidas** (estribos, barras de parrilla):
- (largo / separación) **redondeado hacia arriba** + 1, para que la separación real nunca pase la indicada;
- ejemplo: una columna de 0,50 con estribos c/20 lleva 4 (2,5 → 3 espacios), no 3;
- en una esquina, cada dirección lleva su propio estribo.

**3. Barras de 12 m.**
- Las piezas de cada diámetro se acomodan en barras de 12 m: primero las más largas, cada una en la primera barra donde entra.
- El resultado es la **cantidad de barras a comprar** y el **sobrante** de corte.
- Es lo que se haría en obra al cortar. Dividir los metros totales por 12 da una cantidad imposible de cortar cuando las piezas no encajan.

## 6. Salida

- **Excel** de cómputo. En el flujo de la sesión queda en su carpeta de trabajo. Revisá sus cuatro hojas:
  - **Resumen:** totales por rubro, con el acero en barras de 12 m;
  - **Detalle:** cada elemento con sus medidas y cantidades;
  - **Despiece:** piezas por diámetro, largo y destino;
  - **Parámetros:** los valores usados, para que se vea qué está confirmado y qué no.
- **Perspectiva** de conjunto, nodo y elementos tipo. `motor.perspectiva` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- **Las mismas tres con el hormigón transparente** (`_armaduras.png`): barras y estribos dibujados con las piezas de la sección 5, a su diámetro real.
  - **Columna:** de 0,40 adentro de la base hasta 0,50 de espera arriba del encadenado.
  - **Base:** parrilla en el fondo, en dos capas.
  - **Encadenado:** por recorrido continuo. **Supuesto de dibujo, a confirmar por Leo:** el anclaje entra recto en la columna del extremo hasta su cara opuesta y el resto baja como pata, para que el largo dibujado sea el del cómputo.
- Las cantidades son **netas**. El desperdicio se suma en una columna aparte, con los porcentajes del estándar.

## 7. Prueba

El cálculo manual de referencia es un caso chico. `pruebas/probar_computo.py` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- un módulo de 4 m × 3 m con 4 columnas, 4 bases y encadenado perimetral;
- las cuentas hechas a mano están escritas en la prueba, y el script tiene que dar lo mismo.

Contrastá las salidas con la cuenta manual. La prueba del motor externo se repite cuando se modifica el cálculo.

**Resultado esperado del caso** (2026-10-26: da exacto):

| Rubro | m³ |
|---|---|
| Bases (talón + tronco) | 0,9633 |
| Columnas | 0,08 |
| Encadenado | 0,528 |
| Cimiento | 1,3664 |
| Pozos | 2,56 |
| Zanjas | 1,6848 |

Acero:
- **Ø10: 13 barras de 12 m** (141,38 m de piezas, sobrante 14,62 m);
- **Ø6: 6 barras de 12 m** (90 estribos de 0,76 m).

El acomodo de las piezas está explicado paso a paso en la prueba.

## Uso

- En la sesión, primero `analizar` sobre la copia activa y después `computo` en la misma sesión. Verificá los metadatos y revisá los avisos del Excel.
- `motor.metadatos --estructura` y `motor.metadatos --ver EST-BASES` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `motor.perspectiva` y `pruebas/probar_computo.py` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.

Por ahora el etiquetado se corre después de dibujar. Cuando Leo lo apruebe, ESTRUCTURA lo hace sola al dibujar.

## 8. Preguntas abiertas

1. **Hormigón:** ¿tipo (H-21, H-17…) y elaborado o hecho en obra? ¿El cimiento es de hormigón ciclópeo? Si es en obra, ¿con qué dosificación, para computar cemento, arena y piedra?
2. **Desperdicio** por material (hoy 0 %). En el acero, el sobrante del corte ya está calculado.
3. **Sobreancho de excavación** (hoy 0).
4. **Encofrado:** ¿se computa? En zanja, el encadenado suele ir contra el terreno.
5. **Forma del anclaje del encadenado** en los extremos: ¿pata hacia abajo dentro de la columna (como se dibuja hoy), en L hacia el encadenado perpendicular o con gancho?
6. **Muros de 20 y 45 cm:** ¿qué ladrillo llevan? Verificá el material y el ancho útil en los datos de la obra.
7. **Anclaje de barras desde los datos de obra:** validá anclajes de columna según el modelo. Para fundaciones dibujadas, verificá el recorrido diagonal hasta las esquinas de la base cuando corresponda.
8. **Pasos sin carpintería:** hoy la mampostería empieza a 2,05. ¿Llevan dintel o viga?

## 9. Mampostería y columnas desde obra como datos

Para estimaciones desde datos de obra se requieren muros, aberturas, columnas y parámetros validados. `motor.computo_obra` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.

**Cómo se mide:**
- **Sin contar dos veces:** la planta de los tramos macizos se parte en celdas con todos los bordes de muros y columnas. Cada celda es de un solo elemento: columna primero, después el muro más grueso. Las esquinas y cruces se cuentan una vez y lo que ocupa una columna no es ladrillo.
- **m² de un muro** = largo neto × altura + por cada abertura: ancho × (altura − alto de la abertura). Es lo que queda arriba y abajo de la abertura.
- **Ladrillos por m²** = 1 / ((largo + junta) × (alto + junta)): con juntas de 1 cm, 15,48 u/m².
- **Mortero por m²** = (1 − ladrillos × largo × alto) × ancho del ladrillo. Materiales: volumen × 1,30 (rendimiento), repartido por partes; cemento 1400 kg/m³, cal 600 kg/m³; bolsas de 50 y 25 kg hacia arriba.
- **Columnas:** hormigón = lado² × alto. Barras de alto + anclajes; estribos `cantidad(alto, sep)` de `computo.estribo` (recubrimiento y gancho aprobados). Barras de 12 m acomodadas como en el cómputo de estructura.
- **Un frente es vidriado** cuando todos sus tramos macizos caen dentro de columnas: no lleva ladrillo.

**Prueba externa:** un caso de 4 × 3 con un tabique, calculado a mano, más un frente vidriado de columna a columna. `pruebas/probar_computo_obra.py` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.

**Todavía no se computa:** vigas sobre los frentes vidriados, dinteles, revoques, contrapisos, cubierta y desperdicio (cantidades netas).

## Historial

- La geometría del DWG gobierna las medidas, y los metadatos identifican el elemento y su armado.
  - Define los niveles (sección 2) y que la estructura puede cambiar según el diseño (vigas de apeo u otros sistemas).
- **2026-10-26 · Segunda ronda:**
  - El acero va **por cantidad de barras**, no por kg.
  - La base es talón de 0,25 + tronco de 0,25 hasta la columna con 5 cm de borde.
  - La parrilla de la base es Ø10 c/15.
- **2026-10-26 · Tercera ronda** (croquis de Leo):
  - Las barras de la columna siguen en diagonal hasta las esquinas de la base.
  - La parrilla lleva gancho en C de 0,10 en los dos extremos.
  - Se aprueban los valores de acero de la demo.
  - Las separaciones se redondean hacia arriba.
