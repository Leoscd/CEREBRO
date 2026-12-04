# Instalación eléctrica: bocas, cañerías, circuitos, potencia y cómputo

> **Borrador de referencia de oficina.** Los valores y las ediciones citadas requieren confirmación para la jurisdicción y la obra por el profesional matriculado. Las preguntas abiertas se resuelven antes de usar un valor provisorio.

**Alcance inicial (a confirmar):** viviendas unifamiliares en Argentina, con la **AEA 90364-7-770, edición 2017** (viviendas unifamiliares hasta 63 A) y su corrigendum de agosto de 2018. Oficinas, locales y lo que quede fuera de la 770 van con la **AEA 90364-7-771, edición 2006**. Después vienen otras normas (NEC, IEC 60364 o REBT, NOM, RIC), cada una con su propio estándar.

**Producto:** el proyecto y el cómputo de la instalación, listos para que los revise y firme un **profesional eléctrico matriculado**. El sistema no reemplaza esa firma. Siempre queda dicho en la lámina y en la entrega.

El flujo eléctrico original usa sus propios scripts y parámetros. El archivo `motor/estandar_electrica_AR_770.json` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.

---

## 1. Flujo (Leo, 2026-11-15)

Es el mismo proceso de [proceso.md](proceso.md), aplicado a la instalación:

1. **Analizar la planta con su equipamiento** (solo lectura): locales y su destino, muros, vanos y equipamiento dibujado (mesadas, artefactos sanitarios, electrodomésticos, muebles, camas). El equipamiento dice dónde hacen falta tomas y bocas.
2. **Proponer**, en un esquema sobre la planta y sin tocar el DWG:
   - bocas de iluminación y tomacorrientes, cada una con su motivo;
   - circuitos (tipo y número);
   - cañerías desde el tablero, con la cantidad de conductores en cada tramo;
   - cálculo de potencia (demanda por circuito y total, grado de electrificación).
   **La propuesta se arma y se aprueba por capas, en este orden** (Leo, 2026-11-16, al ver un borrador "muy crudo" con todo junto):
   1. bocas de iluminación;
   2. puntos de encendido (llaves), con qué boca comanda cada uno;
   3. tomacorrientes;
   4. especiales (aire acondicionado, horno, termotanque…) y corrientes débiles (fibra, TV, timbre…);
   5. recién después: circuitos, tablero, cañerías y cálculo.

   Cada capa se muestra sola, con cada elemento numerado y su motivo, y no se pasa a la siguiente sin el OK de Leo.
3. **Corregir con Leo:** él ajusta la propuesta según el equipamiento y su criterio de iluminación. Registrá la corrección general como lección propuesta en el informe de sesión.
4. **Corrientes débiles y especiales:** se proponen junto con el resto, en red separada de la de energía (a confirmar):
   - caja para fibra óptica / datos;
   - timbre;
   - electrodomésticos con circuito o toma propia (horno, anafe, aire acondicionado, termotanque, etc.).
5. **Con el OK de Leo**, se dibuja en AutoCAD: planta, unifilar, planillas de circuitos y cargas, cómputo.
6. **Visualización:** cada elemento relevado y dibujado (boca, caja, caño, conductor, protección, tablero) se puede consultar y computar, como el cómputo de estructura.

## 1.1 Criterios de ubicación

- **Simbología en el borrador:** distinguí a simple vista una toma de 10 A, una de 20 A y su tipo. Ver sección 2.2 bis.
- **Mesa de luz:** una toma por cada mesa de luz.
- **Mesada de cocina:** ubicá las tomas sobre la mesada. Identificala aunque esté dibujada con líneas.
- **Isla de cocina:** toma sobre la isla cuando la haya (se usa a veces).
- **Anafe eléctrico, horno eléctrico y otros artefactos de más potencia:** toma de 20 A. Cuando no se sabe si el artefacto es eléctrico, el borrador lo propone y lo marca como pregunta.
- **Aire acondicionado (toma de 20 A):** cerca de una pared que dé al exterior, para que la unidad exterior se instale fácil y la cañería no deteriore la fachada. Qué fachada conviene depende de cada obra: se propone y se marca para que Leo decida.
- **Personalizable por obra:** estas opciones (isla, anafe eléctrico, aire en cada dormitorio…) se eligen en cada proyecto. Lo que valga siempre va en el estándar y lo propio de una obra, en sus datos.
- **Cada propuesta, clara para corregir:** cada elemento numerado, con su motivo y, cuando es una suposición, marcado como pregunta.

## 1.2 Correcciones generales de la primera revisión

- **Espacios semicubiertos:** el sistema tiene que reconocer **voladizos, cocheras, aleros y galerías** como espacios propios, aunque no estén cerrados por muros, y proponerles iluminación.
   - En galerías o cocheras, verificá la iluminación según superficie y estructura. Coordiná su llave cerca del acceso.
- **Iluminación exterior con artefactos tipo dicroica LED**, de distintas potencias según lo que haya que iluminar. En el borrador se indican con su símbolo y la potencia queda para definir.
- **Brazos exteriores** en fachadas laterales donde se necesiten según la planta y el criterio de iluminación confirmado.
- **Asador:** lleva una boca adentro.
- **Llave del baño:** nunca dentro de la ducha ni lejos de la puerta. Va **en el muro, al lado de la puerta**, para encender rápido al entrar. Vale para todos los locales: la llave al lado de la puerta, del lado del picaporte.
- **Dormitorio:** llave al lado de la puerta y **tira LED frente al vestidor** (placard), con su propio encendido.
- **Aire acondicionado en un estudio:** proponé la ubicación en una pared exterior cuando corresponda y confirmá el equipo previsto.

## 1.3 Correcciones generales de la segunda revisión

- **La llave nunca detrás de la hoja de la puerta.** Si queda del lado donde la hoja abierta la tapa, hay que entrar, cerrar la puerta y recién ahí encender: no es práctico. Va en un sector del muro **de fácil acceso al entrar**: del lado contrario a la bisagra (lado del picaporte), sin que la hoja abierta la cubra.
- **Cocina con dicroicas:** una línea de dicroicas sobre la isla y otra sobre la mesada, para iluminar bien el plano de trabajo. Reemplazan a la boca única de la isla y al aplique de la mesada.
- **Brazos (no dicroicas)** para los artefactos del asador y para las paredes exteriores del dormitorio. La dicroica queda para techos de semicubiertos y cocina.

## 1.4 Semicubiertos: tamaño real y bocas según la estructura (Leo, 2026-11-18)

- **El semicubierto abarca todo el techo.** Verificá la cubierta con la planta y la estructura, incluida la parte que queda fuera de los muebles.
  - Mientras el sistema no lea los techos (aleros, voladizos, losa), el contorno lo marca Leo y se guarda como dato de la obra.
- **Las bocas del semicubierto se distribuyen según la estructura:** alineadas con columnas y vigas, en módulos parejos.
  - Si hay plano de estructura, las columnas salen de ahí (capa `EST-COLUMNAS`). Si no, las marca Leo.

## 1.5 Plano definitivo: color, espesor, cajas y tablero (Leo, 2026-11-18)

- **Todo lo eléctrico en rojo** para que sea un plano original (coincide con COPAIPA: rojo para la instalación eléctrica, azul para la muy baja tensión y verde para la puesta a tierra). Los circuitos se distinguen por su rótulo (C-I, C-II…), no por color.
- **Líneas de representación de 0,50 mm** ("punto cinco"): cañerías y símbolos. Los textos y rótulos, finos.
- **Cajas de distribución.** Según COPAIPA, que cita la AEA 771.12.3:
  - los empalmes y las derivaciones se hacen solo dentro de cajas, nunca dentro del caño;
   - la tabla de la sección 2.3 cita separaciones máximas de 12 m en tramos horizontales y 15 m en verticales. Confirmalas para el caso con la norma aplicable.
  - no más de 3 curvas entre bocas, cajas o gabinetes;
  - cajas siempre accesibles, con 150 mm de conductor en cada una; el cambio de sistema de canalización se hace en una caja;
  - cada boca sirve a un solo circuito: se puede usar como caja de paso, pero no de derivación de otro circuito;
  - las medidas de las cajas salen de las Tablas 771.12.X a XII (pendiente: AEA).
  - **En el borrador:**
    - las tomas de un mismo circuito en un local se alimentan desde una **caja de derivación** en la losa (CD) y bajan a cada toma;
    - se agrega una **caja de paso** (CP) donde un tramo supera los 12 m.
- **Detalle del tablero con sus interruptores**, verificado con lo recomendado:
  - gabinete Clase II, IP41 o más y 20 % de reserva por tipo de módulo;
  - cabecera que corte el neutro;
  - interruptores bipolares por circuito (no "1P+N");
  - diferencial de 30 mA o menos en todos los circuitos terminales;
  - interruptor de cada circuito no mayor que la corriente admisible del cable (In ≤ Iz).

## 1.6 Unifilar y cálculo de potencia para la distribuidora (Leo, 2026-11-18)

- **El tablero lleva su esquema unifilar**, con esta organización:
  - la alimentación entra por arriba con su cable rotulado;
  - el tablero va dentro de un recuadro punteado;
  - abajo, la cabecera, los diferenciales y la barra;
  - una bajada por circuito, con su interruptor y su corriente;
  - el cable rotulado en vertical a lo largo de la bajada y el destino escrito abajo;
  - la puesta a tierra.
- **Cálculo de potencia para la solicitud de suministro a la distribuidora**, en una planilla de cargas:
  - **DPMS por circuito:**

    | Circuito | DPMS | Fuente |
    |---|---|---|
    | IUG | bocas × 60 VA × 0,66 | AEA 770 vía ERSEP, carpeta técnica modelo |
    | TUG | 2200 VA por circuito | ídem |
    | TUE | 3300 VA por circuito | ídem |
    | IUE | 66 % de (bocas × 500 VA) | AEA 771, Tabla 771.9.I, vía COPAIPA |

  - **Total:** suma de circuitos × coeficiente de simultaneidad (Tabla 770.8.II: 0,8 para 4 circuitos; **falta el resto de la tabla**).
  - **Verificación:** Ib = DPMS / 220 V; Ib ≤ In ≤ Iz, con Iz de la IRAM NM 247-3 en cañería × 0,8 si hay más de un circuito por caño (771.16.II.b). Si no verifica, se sube la sección.
  - **Grado de electrificación:** por superficie (cubierta + 50 % de la semicubierta) y por DPMS; manda el mayor.
  - **Se declara a la distribuidora:** la DPMS en kW (cos φ 0,85) y la corriente, de donde sale el tipo de suministro (monofásico o trifásico).
  - Todo es **provisorio** hasta tener el texto de la AEA 770: Tabla 770.8.II completa, Tabla 770.7.I de grados y tablas de Iz.

## 1.7 Recorrido de las tomas y tipo de línea (Leo, 2026-11-18)

- **Las tomas no se alimentan cruzando el ambiente.** El circuito llega por losa o cielorraso a una **caja de distribución** del local, en el muro y del lado por donde entra el circuito, para facilitar las conexiones. Desde ahí **corre por los muros** de toma en toma, siguiendo el perímetro. A veces sube por arriba del cielorraso. La toma de una isla va **por piso**.
- **Tipo de línea (Leo, 2026-11-18):** la planta se corta a **1,20 m**. Lo que va **por cielorraso o losa** queda arriba del corte y no se ve: va en **línea de trazos**. Todo lo demás (por muro o por piso) va en **línea llena**. Se puede confirmar con el Anexo 771-K de la AEA cuando lo tengamos.
- **Circuitos de tomas (Leo, 2026-11-19):** van a una altura promedio de **0,40 m** del piso (la mesada, a 1,10 m), es decir, por debajo del corte. Todo su recorrido, desde el tablero a la caja de distribución y de ahí a cada toma, es **por muro y en línea llena**, pegado a los muros. Solo van en trazos los circuitos que suben por cielorraso: iluminación y **aire acondicionado**, porque su toma va alta, a unos 2,20 m (confirmado por Leo, 2026-11-19).
- **Anafe a gas:** confirmá ese equipamiento con Leo antes de definir si requiere solamente una toma de encendido. La instalación de gas corresponde a otro plano.

## 1.8 Cómputo de materiales (2026-11-19, supuestos PROVISORIOS a confirmar por Leo)

- **Se computa lo dibujado:** leé los datos ocultos de cada elemento y el largo de cada cañería del DWG, incluidas las correcciones manuales. `pruebas/electrica_computo.py` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- **Cañería:** largo en planta + subidas y bajadas según la altura de cada extremo.
  - Alturas supuestas: cielorraso 2,60 m · llave 1,20 m · toma 0,40 m · mesada 1,10 m · aire 2,20 m · brazo 2,00 m · tablero 1,50 m.
  - Una curva en cada quiebre y en cada subida o bajada; dos conectores por tramo.
  - Tiras de 3 m con 10 % de desperdicio.
- **Conductores por tramo, según su rótulo:**
  - hacia una llave van la fase y los retornos;
  - entre bocas van fase, neutro y retornos;
  - el PE nunca es menor que 2,5 mm².
  - Se suman 0,15 m de reserva por caja en cada extremo y 5 % de desperdicio; se compra en rollos de 100 m.
  - Colores supuestos: fase marrón, neutro celeste, retorno negro, PE verde-amarillo.
- **Cajas:**
  - octogonal grande con gancho en las bocas de techo;
  - octogonal chica en dicroicas y brazos;
  - mignon 10x5 en llaves, tomas y bocas débiles;
  - cuadrada 10x10 en cajas de distribución y de paso.
- **Mecanismos:** un módulo por efecto de cada llave y por cada toma (dos en la doble); un bastidor con tapa por caja.
- **Preguntas para Leo:**
  1. ¿Altura de cielorraso y de llaves?
  2. ¿Tipo de caño (PVC rígido, corrugado, acero semipesado)?
  3. ¿Color de los retornos?
  4. ¿Qué desperdicio usa la oficina?

## 1.9 Rótulos legibles (Leo, 2026-11-19)

- Revisá que los rótulos de cañerías no pisen símbolos, números ni otros rótulos. Buscá posiciones libres a lo largo y a ambos lados de los tramos.
- Los tramos cortos por muro (menos de 1,2 m) no llevan rótulo.

## 1.10 bis Nombres de los locales escritos en la planta

- **Si el local tiene su nombre escrito en la planta, ese nombre manda** sobre el destino que se deduce del equipamiento. Confirmá los casos donde el rótulo y el uso no se correspondan.
- Se reconocen palabras como dormitorio, baño, cocina, comedor, living o estar, lavadero, depósito, estudio, hall o pasillo, vestidor, quincho, galería y cochera. Si hay cocina dibujada y el texto no la nombra, se agrega (COCINA-COMEDOR).
- **Qué cambia según el nombre:**
  - **estar o living:** aire acondicionado en una pared exterior y tomas en el circuito de estar (C-II);
  - **lavadero:** toma para el lavarropas junto a la pileta, aunque no esté dibujado, y se pregunta si va de 10 A o de 20 A;
  - un mueble dibujado con líneas en un local que no es estudio ni dormitorio no es un escritorio: no lleva toma de escritorio ni datos.
- **La toma del aire no cuenta como toma de uso general:** va alta y es exclusiva.
- **El bloque `z52-18`** (pileta o bacha) entra al catálogo como pileta.

## 1.11 Puntos de encendido: separar el control por uso

- **No todas las luces se encienden desde un mismo punto.** En el estar-comedor-cocina integrado:
  - **en el acceso**, la llave enciende las luces del **living-comedor** (estar/general y comedor);
  - **la cocina tiene su propia llave cerca de la mesada**, para sus luces (dicroicas).
- Ubicación de la llave de la cocina: sobre el muro de la mesada, pasando el extremo más cercano al acceso
  (0,25 m). Si los dos extremos dan contra una esquina, sobre la mesada a 1,20 m, en el extremo.
- Revisá con Leo la distribución de encendidos de cada vivienda o departamento.

## 1.10 Proceso completo de referencia

AutoCAD se usa **dos veces**: una lectura al principio y el dibujo final. Todo lo demás se itera en el motor gráfico (PNG), en segundos.

| Paso | Comando | Qué deja |
|---|---|---|
| 1. Leer la planta por zona | `pruebas/electrica_leer_planta.py` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta. | análisis e inventario |
| 2. Exportar la arquitectura | `pruebas/electrica_exportar_base.py` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta. | trazos y bloques transformados |
| 3. Datos de la obra | Datos confirmados por Leo | llaves, tablero seccional, semicubiertos, columnas, equipamiento |
| 4. Borrador para corregir | `pruebas/electrica_borrador.py` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta. | PNG y JSON de propuesta, tendido, cajas, tablero y cálculo |
| 5. Aprobación | Leo confirma el borrador y congela su versión en el flujo externo | versión autorizada |
| 6. Dibujo en AutoCAD sobre copia | `pruebas/electrica_dibujar_cad.py` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta. | bloques, XData y layout listo |
| 7. Cómputo | `pruebas/electrica_computo.py` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta. | materiales leídos del DWG |

La referencia gráfica de símbolos se mantiene en el flujo externo. `pruebas/electrica_simbolos.py` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.

El flujo único `pruebas/electrica_proceso.py` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta. El procedimiento del kit conserva los pasos, las consultas y la aprobación antes de dibujar sobre copia.

## 2. Fuentes

| Fuente | Qué aporta | Estado |
|---|---|---|
| AEA 90364-7-770 (2017) + corrigendum 1 (2018) | Reglas para vivienda unifamiliar | Referencia indicada por la oficina. Confirmar edición y tablas aplicables. |
| AEA 90364-7-771 (2006) | Oficinas y locales. Anexos F, H y K | El original documenta el prólogo y el índice. |
| COPAIPA (Salta): CTM-001 a CTM-004, plano modelo y guías de tableros y canalizaciones | Planillas modelo y reglas citadas de la 771 | Referencias consultadas por la oficina en noviembre de 2026. |
| Distribuidora local (por ejemplo EDET, Tucumán) | Acometida, pilar, medidor, ubicación del tablero principal | Depende de la jurisdicción. El PDF de EDET de 2019 es solo gráfico |

Consultá la documentación aplicable para cada jurisdicción. Las tablas de normativa de terceros se referencian por edición y cláusula.

## 2.1 Lo que tiene que tener el plano para que lo aprueben (COPAIPA, CTM-001 rev. 3, 06/2021)

Vale para Salta; cada colegio tiene lo suyo, pero sirve de lista base. **El colegio no revisa los cálculos:** son responsabilidad del profesional.

1. Memoria técnica descriptiva según el modelo de CTM-002, con el grado de electrificación (según DPMS y m²).
2. En los planos:
   - carátula: título, destino de la obra y número de lámina (1/3, 2/3…);
   - locales con nombre según su función, iguales a la planilla de locales;
   - **artefactos de baño, cocina y lavadero y el equipamiento dibujados** (confirma tu paso 1: el equipamiento manda);
   - alturas de montaje de lo especial (toma de baño y de lavadero, aire acondicionado, luz de emergencia) y la zona 2 de la bañera con su cota;
   - carpinterías con el sentido de apertura;
   - bocas y tomas, cada una con su circuito;
   - trazado de cañerías y conductores, con sus datos;
   - tableros identificados (TP, TS1…);
   - referencias: cada símbolo con su descripción y su norma IRAM o IEC;
   - planilla de locales y planilla de análisis de cargas (modelos en CTM-002);
   - esquemas unifilares de la acometida, los tableros y la puesta a tierra (CTM-003).
3. Telefonía, TV, alarma y demás no los revisa el colegio, salvo en lo que toca a la seguridad eléctrica (por ejemplo, la distancia a la red de energía).

## 2.2 Cómo se representa (plano modelo de COPAIPA, `ctm001_contenido_plano.pdf`)

Es una vivienda chica con TP en el pilar, TS adentro y 5 circuitos. Lo que muestra:

- **Cada tramo de caño lleva su rótulo:** tipo y diámetro, y debajo los conductores. Ejemplo: `(pR)Ø20` y `2x1,5+T` (dos de 1,5 mm² más tierra). `(pR)` es caño aislante rígido; `(a)RS` es acero semipesado.
- Cada boca lleva su circuito (C1, C2…).
- Bocas de techo y de pared, llave de efecto, tomas simples y dobles de 10 A, toma de 20 A para aire acondicionado, timbre y pulsador, bocas de teléfono y TV con su acometida.
- **Colores:** rojo para la instalación eléctrica, azul para la muy baja tensión (teléfono, TV, timbre), verde para la puesta a tierra y negro para los textos. Texto impreso de 1,5 mm como mínimo. Escala recomendada: 1:50 o 1:75.
- Planilla de locales: local, superficie, cantidad de bocas IUG, TUG y TUE, condiciones de uso (BA1-BA2, BD1, BE1) y materiales.
- Planilla de análisis de cargas, por circuito: bocas, potencia unitaria, largo, sección, corriente admisible, caída de tensión en %, potencia instalada, factor de simultaneidad y potencia simultánea.
- Detalle del tendido subterráneo y de la puesta a tierra: jabalina de 1,5 m en caja de inspección, Rpat ≤ 40 Ω.

**Importante:** los valores de potencia del ejemplo (60 W por boca de iluminación, 150 W por toma, los factores de simultaneidad) son de ese ejemplo. **No se adoptan** hasta compararlos con el método de cálculo de la AEA 770/771.

## 2.2 bis Cómo quiere Leo el borrador (plano de referencia, 2026-11-18)

La referencia de oficina es un plano municipal a 1:50 junto con su tabla de símbolos IEC. Usá símbolos reconocibles y un fondo de arquitectura verificable.

- **Arquitectura real de fondo**, en negro y fino: muros, puertas con su arco, ventanas, artefactos sanitarios, nombres de locales.
- **Un color por circuito** (en el modelo: C-I rojo, C-II azul, C-III verde) para bocas, cañerías y rótulos.
- **Centro (boca de techo):** círculo relleno, con el número de la boca arriba y el circuito en números romanos abajo.
- **Brazo (aplique de pared):** círculo relleno chico con su vástago contra el muro.
- **Llave:** punto en el muro, junto a la puerta y del lado del picaporte, con una patita por cada efecto. Al lado de cada patita, el número de la boca que comanda ("llave de 2 puntos").
- **Toma con tierra:** medio círculo contra el muro. **Punto y toma:** llave y toma en la misma caja.
- **Cañerías dibujadas:** rectas de centro a centro por losa y bajadas a llaves y tomas, con las curvas redondeadas.
- **Rótulo en cada tramo:** arriba los conductores (`2x2.5+T`, `3x1.5`, `2x2.5+1x1.5+T` cuando comparten caño), una raya, y abajo el diámetro del caño y el circuito (`20. C-I.`).
- **Tableros:** principal y seccional con su símbolo, medidor, acometida subterránea con su rótulo (`2x6+T`, profundidad) y puesta a tierra.
- **Al costado de la planta:** referencias (símbolo y descripción), **cómputo de bocas** por circuito (centros, brazos, tomas, total, potencia y coeficiente de simultaneidad), esquema de tableros (unifilar) y detalle de la puesta a tierra.
- **Lámina 1:50** con carátula.

## 2.3 Reglas de canalización y tablero citadas por COPAIPA (de la AEA 771)

Salen de las guías de COPAIPA (2011 y 2014), que citan la 771 de 2006. **Se confirman contra la 770 cuando la tengamos.**

| Regla | Valor | Cláusula citada |
|---|---|---|
| Curvas entre cajas | 3 como máximo, nunca menores de 90° | 771.12.3 |
| Cajas de paso | Cada 12 m en tramos horizontales y cada 15 m en verticales, como máximo | 771.12.3 |
| Recorrido | Ortogonal a los ambientes; un cambio de sistema de caño se hace en una caja | 771.12.3 |
| Ocupación de caños redondos | Tabla 771.12.IX; si un caso no está en la tabla, 35 % de la sección interior | 771.12.3 |
| Diámetro interior mínimo | 13 mm en circuitos terminales; 15 mm en principales y seccionales | 771.12.3 |
| Distancia entre energía y otros servicios (enterrados) | 0,5 m | 771.12.4 |
| Reserva en tableros | 20 % como mínimo, por cada tipo de módulo. Ejemplo de la guía: (14 + 4) × 1,2 = 21,6, o sea gabinete de 22 módulos | 771.20 |
| Grado de protección del tablero | IP41 o IP31D como mínimo sin personal calificado; sin partes con tensión al abrir la puerta | 771.20 |
| Protecciones | Térmica según IEC 60898 en cada circuito; diferencial de 30 mA o menos en todos los circuitos terminales | 771.18 y 771.20.5 (CTM-004) |
| Conductor de protección | PE verde y amarillo (IRAM-NM 247-3) en toda la instalación | CTM-004 |
| Tomacorrientes | IRAM 2071 o IEC 60309. Los IRAM 63072 están prohibidos | CTM-004 |

## 3. Preguntas abiertas

Se preguntan de a una, antes de proponer:

1. ¿Qué jurisdicción va primero (provincia, distribuidora, colegio que aprueba)?
2. ¿Siempre vivienda unifamiliar hasta 63 A (AEA 770), o también departamentos, oficinas y locales (AEA 771)?
3. ¿Qué simbología: la de la norma, la del colegio o una propia de la oficina?
4. ¿Cuál es tu criterio de iluminación por local: cantidad y ubicación de bocas, apliques, exterior?
5. ¿Qué cañería es la habitual: PVC rígido, corrugado ignífugo o acero semipesado? ¿Embutida en muro y losa?
6. ¿Cómo representás la cantidad de conductores en cada tramo de caño?
7. ¿Dónde va el tablero principal y cuándo hay tableros seccionales?
8. ¿Alimentación monofásica, o en qué casos trifásica?
9. ¿Qué corrientes débiles van siempre: fibra o datos, TV, timbre, portero, alarma, cámaras?
10. ¿De dónde salen los precios para comparar alternativas?
