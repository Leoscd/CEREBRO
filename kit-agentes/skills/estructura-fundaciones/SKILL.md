---
name: estructura-fundaciones
description: Ordena el diagnóstico, borrador y verificación de un plano de fundaciones en AutoCAD.
---

# Plano de fundaciones

<!-- Fuente AUTOCAD-PYTHON/.claude/skills/estructura-fundaciones/SKILL.md y criterios/estructura_fundaciones.md -->
1. Leé la planta de la copia. Identificá unidades, recintos, muros relevantes, encuentros, vanos, ejes y niveles. Requiere T-060 para el análisis con el motor.
2. Separá la planta en módulos espaciales y marcá decisiones abiertas en pendientes. Prepará un esquema de ejes, apoyos, bases, cimiento corrido y encadenado con su leyenda. Pedí al responsable los criterios de cálculo y suelo que hagan falta.
3. Mostrá el borrador y esperá el OK. El adaptador de lectura no dibuja. Para dibujar usá una herramienta habilitada sobre una copia autorizada.
4. Verificá posiciones, códigos y correspondencia entre plano, planilla y detalles. Revisá el PDF y el PNG del plano, y declaralos en `archivos_salida`.
