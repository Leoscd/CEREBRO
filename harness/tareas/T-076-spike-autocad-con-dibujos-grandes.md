---
id: T-076
titulo: Spike AutoCAD con dibujos grandes
estado: hecha
rama: codex/T-076-spike-autocad-con-dibujos-grandes
creada: 2026-12-09
pr: '#112'
---

## Objetivo
Entender, con mediciones, tres problemas que dejó el piloto T-063 en AutoCAD y proponer cómo arreglarlos: por qué `analizar` no termina en
un DWG grande, por qué el motor tomó metros en un dibujo que declaraba milímetros, y por qué cambió la huella de una copia DWG antes de
analizarla. **Es un spike: mide y propone; no arregla el motor.**

## Contexto mínimo
- Origen: `docs/PILOTO-M4.md` ("Hallazgos" y tabla de duración) y la Bitácora de `harness/tareas/T-063-piloto-de-sesion-de-trabajo.md`:
  - Sesión #6: copia de 46.510 entidades, `analizar` agotó 600 s. Sesión #7: con tope 1.200 s, el turno **falló a los 420,2 s sin informe**.
  - Sesión #10: copia de estructura (1.213 entidades), unidades inferidas = metros con INSUNITS = milímetros; seis encuentros inferidos y
    bases centradas por falta de límites.
  - "Copia DWG del primer intento": huella `11b0…` al copiar y `20ae…` antes del análisis #6, sin explicación.
- Adaptador: `conector/conector_gsp/mcp/motor_autocad.py` (`Motor`, `TOPE_SEGUNDOS`, `motor_activo`, `registrar_avance`); el tope sale de
  `GSP_AUTOCAD_TOPE` en `conector/conector_gsp/sesion.py` ~línea 83 (`tool_timeout_sec = tope + 10`).
- Motor (**solo lectura**): `D:\APLICACIONES\AUTOCAD-PYTHON\motor\analizar.py` (unidades ~línea 633: `detectar_unidad` de `motor/presentar.py`,
  "unidades reales del dibujo aunque INSUNITS diga otra cosa") y `motor/computo.py` (`leer_dwg`, `calcular`, avisos).
- Antecedente del harness: spikes S0 en `spikes/s0-codex/` con resultados en `spikes/s0-codex/resultados/T-05x.md`.

## Alcance
- Tocar: `spikes/s0-codex/autocad_grande/` (nuevo: scripts de medición) y `spikes/s0-codex/resultados/T-076.md` (nuevo).
- No tocar: `D:\APLICACIONES\AUTOCAD-PYTHON` (ni editar ni mover; se ejecuta con su `.venv`), `conector/`, `app/`, el kit, los originales.

## Diseño pedido
- **PARADA** antes de usar AutoCAD: pedile a Leo que abra una **copia** (nunca el original) y esperá su confirmación; verificá la ruta activa
  por COM y anotá SHA-256 de original y copia antes y después de cada medición.
- **Rendimiento:** corré `analizar` sobre copias de 1.213, ~10.000 y 46.510 entidades (Leo elige los archivos) **fuera** de una sesión de
  Codex, con un script que cronometre cada etapa del motor (las mismas que `registrar_avance`) y el uso de memoria. Repetí el caso grande
  dentro de una sesión del conector con `GSP_AUTOCAD_TOPE=1800` para separar "lento" de "se cae": capturá stderr del motor y el log del
  conector (`conector/conector_gsp/registro.py`) para explicar el fallo de los 420 s.
- **Unidades:** para el dibujo de la sesión #10 anotá INSUNITS, la extensión usada, las cotas leídas y la decisión de `detectar_unidad`.
  Concluí si la inferencia fue correcta (medí a mano 2 cotas con Leo) y qué aviso emitió el motor.
- **Huella de la copia:** reproducí: copiar → medir huella → abrir en AutoCAD sin tocar nada → cerrar sin guardar → medir; repetir con
  la verificación COM del adaptador (`motor_activo`) y con `analizar`. Identificá qué paso cambia el archivo (o si fue un guardado ajeno).
- `resultados/T-076.md`: tabla de tiempos por etapa y tamaño, causa del fallo de 420 s, veredicto de unidades, causa del cambio de huella,
  y una lista de **propuestas concretas** separadas en "en este repo (tarea GSP)" y "en AUTOCAD-PYTHON (lo decide Leo)".

## Criterios de aceptación
- [x] CA1 `resultados/T-076.md` con tiempos por etapa y memoria pico para los tamaños autorizados de 340, 1.213 y 46.510 entidades.
- [x] CA2 Causa del fallo de la sesión #7 (o hipótesis descartadas con evidencia, si no se reproduce).
- [x] CA3 Veredicto de unidades con INSUNITS, valor inferido, dos cotas verificadas a mano y el texto del aviso del motor.
- [x] CA4 Huellas SHA-256 de los DWG de ensayo existentes antes y después del cotejo COM, del análisis y del cierre. Las dos referencias conocidas conservaron su huella. Se verificó un cierre sin guardar para el DWG grande. Se usaron los archivos existentes por indicación de Leo.
- [x] CA5 Lista de propuestas; las de este repo redactadas como borrador de tarea (objetivo + CA) para que Claude las pase a `harness/tareas/`.
- [x] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Cambiar el motor, el adaptador o los topes por defecto. Optimizar. Cualquier dibujo que no sea copia de prueba.

## Bitácora del ejecutor

- 2026-12-09. Se preparó un guion que toma huellas y mide el adaptador sobre copias verificadas por COM. Se pidió a Leo elegir los tres dibujos. El análisis histórico descartó el vencimiento de los topes configurados en #7 y encontró un respaldo de la copia grande con la huella inicial.

- 2026-12-13. Leo autorizó usar directamente el archivo de ensayo propuesto para el tamaño intermedio.

  > no hagas copias, hace con ese. No hay problema en que lo uses

  Se registran las huellas de los archivos de ensayo existentes. Se mantiene la confirmación de apertura y el cotejo COM antes de cada análisis. La secuencia que empieza al crear una copia nueva queda fuera de esta ejecución.

- 2026-12-13. Leo confirmó que el dibujo de ensayo estaba activo e informó que quitó entidades.

  > si ya esta activo y borre lo que estaba de mas en el archivo asi sea mas rapido

  El conteo de 340 quedó fuera del tamaño de 10.000 entidades previsto. Se midió como muestra adicional.

- 2026-12-13. Leo confirmó que abrió el DWG de estructura del piloto.

  > listo ya abri la que me diste ahora

  Se cotejó por COM la ruta activa y se contaron 1.213 entidades. La referencia de estructura mantuvo la huella histórica. La copia existente ya tenía una huella distinta al comenzar este ensayo.

- 2026-12-13. Leo pidió una captura para medir a mano. Se ubicaron la cota horizontal de 23,47 y la vertical de 2,99 en el modelo activo. Se compartió la captura y se pidió confirmar por separado las dos lecturas de DIST.

  > Sí, DIST devolvió 23,47 y 2,99

- 2026-12-13. Leo confirmó que abrió el archivo de ensayo grande.

  > ahi esta abierto pero no cerre los demas.

  Se verificó por COM que el documento activo era el DWG grande previsto y que tenía 46.510 entidades. Los otros dibujos quedaron abiertos fuera del documento activo.

- 2026-12-13. Leo aprobó el cambio de tamaños del ensayo.

  > Cerrá con 340, 1.213 y 46.510

  El análisis directo del DWG grande terminó en 1.222,316 s, con 1.171,477 s en lectura COM y pico de 410,0 MiB en Python. Se comprobó la igualdad de las huellas previas y posteriores para la referencia y el archivo de ensayo. La sesión #11 repite el análisis con el conector instrumentado y un tope de 1.800 s.

- 2026-12-13. La sesión #11 cerró en 1.299,3 s, con `completed`, error nulo y stderr vacío. El JSON devuelto coincide byte a byte con el de la corrida directa. El corte histórico de 420,2 s no se reprodujo.

- 2026-12-13. Leo informó cómo cerró los tres ensayos.

  > cerre y guarde

  Las huellas posteriores a ese cierre corresponden a un guardado del operador.

  El DWG de 340 y el de 1.213 entidades cambiaron entre el análisis y el guardado. El DWG grande y las dos referencias conocidas conservaron sus huellas. Se pidió una reapertura y un cierre sin guardar del DWG grande para aislar esa acción.

- 2026-12-13. Leo informó cómo cerró la copia grande en el control adicional.

  > Reabrí y cerré la copia grande sin guardar

- 2026-12-14. Se verificó que la copia grande estaba cerrada. Su SHA-256 siguió en `20ae4b90…` y la referencia en `11b0620b…`.

- 2026-12-14. Pasaron `python -m scripts.checks.fast` y `python -m pytest -q`, incluida la prueba de permisos. Se abrió el PR #112 contra `main`.

## Dictamen del auditor

DICTAMEN: APROBAR (Claude, 2026-12-14). Tiempos y huellas del informe cotejados con los `mediciones.jsonl`. El DWG de 46.510 entidades tarda unos 20 minutos (96 % en lectura COM) y no entra en el tope de 600 s; inferir metros era correcto (DIST 23,47 y 2,99); ni la lectura COM ni el análisis cambian el archivo, lo cambia un guardado desde AutoCAD. Leo aprobó los tamaños 340, 1.213 y 46.510. Queda abierto: el corte de 420 s del piloto no se reprodujo y su causa sigue sin conocerse. En el cierre se corrigió la huella del DWG de estructura, transcripta con 63 caracteres en `docs/PILOTO-M4.md` y en el informe. Merge: #112.
