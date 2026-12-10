---
id: T-076
titulo: Spike AutoCAD con dibujos grandes
estado: en-curso
rama: codex/T-076-spike-autocad-con-dibujos-grandes
creada: 2026-12-09
pr:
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
- [ ] CA1 `resultados/T-076.md` con tiempos por etapa de los tres tamaños y la memoria pico; el caso grande con resultado o con la etapa donde muere.
- [ ] CA2 Causa del fallo de la sesión #7 (o hipótesis descartadas con evidencia, si no se reproduce).
- [ ] CA3 Veredicto de unidades con INSUNITS, valor inferido, dos cotas verificadas a mano y el texto del aviso del motor.
- [ ] CA4 Experimento de la huella con la secuencia de SHA-256 de cada paso; los originales con la misma huella al principio y al final.
- [ ] CA5 Lista de propuestas; las de este repo redactadas como borrador de tarea (objetivo + CA) para que Claude las pase a `harness/tareas/`.
- [ ] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Cambiar el motor, el adaptador o los topes por defecto. Optimizar. Cualquier dibujo que no sea copia de prueba.

## Bitácora del ejecutor

- 2026-12-09. Se preparó un guion que toma huellas y mide el adaptador sobre copias verificadas por COM. Se pidió a Leo elegir los tres dibujos. El análisis histórico descartó el vencimiento de los topes configurados en #7 y encontró un respaldo de la copia grande con la huella inicial.

## Dictamen del auditor
