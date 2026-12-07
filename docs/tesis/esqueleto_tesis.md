# Esqueleto del trabajo de grado y matriz de trazabilidad

Título vigente (lo fijó Eugenio el 2026-12-03; fuente única: [ficha de la v9](2026-12-03-ficha-v9.md), §1):

> **SISTEMA DE AUDITORÍA DE LOS PRESUPUESTOS DE OBRAS VIALES Y DE ANTICIPACIÓN DEL AUMENTO DE SUS COSTOS EN UNA
> EMPRESA PRODUCTORA DE ASFALTO Y AGREGADOS DEL ESTADO MIRANDA**

Si la carta de la empresa (D4 del plan maestro) obliga a cambiarlo, se cambia primero en la ficha y después aquí.

Este archivo relaciona las interrogantes y los objetivos con su fase y el capítulo donde se informan. El texto literal
de las interrogantes, los objetivos y el método vive en la [ficha de la v9](2026-12-03-ficha-v9.md) (§2 a §4) y no se
copia aquí: la matriz los nombra en forma corta. La brecha con los capítulos de septiembre está en la
[brecha de capítulos](2026-12-02-brecha-capitulos.md).

## 1. Capítulos (DR1: seis)

| Capítulo | Archivo |
|---|---|
| Introducción | `00-introduccion.md` |
| I. El problema | `01-el-problema.md` |
| II. Marco teórico | `02-marco-teorico.md` |
| III. Marco metodológico | `03-marco-metodologico.md` |
| IV. Desarrollo de la propuesta | `04-desarrollo.md` |
| V. Resultados | `05-resultados.md` |
| VI. Conclusiones y recomendaciones | `06-conclusiones.md` |
| Referencias | [referencias.md](referencias.md) |

Capítulos III en adelante: se trabajan en clase con la vicerrectora (Eugenio, 2026-12-03).

## 2. Interrogantes, objetivos y capítulo donde se informan

**Interrogante central** (ficha §2) → **objetivo general** (ficha §3): desarrollar un sistema de auditoría de los
presupuestos de obras viales y de anticipación del aumento de sus costos en la empresa. Se responde en el capítulo VI.

| Interrogante (ficha §2) | Objetivo específico (ficha §3) | Fase | Capítulo donde se informa (ficha §3, DR1) |
|---|---|---|---|
| 1. Situación actual de la presupuestación, el reajuste y el control de costos (errores, tiempos y número de reajustes) | OE1 Diagnosticar el procedimiento actual, como línea base | 1 | V (Parte I); el método, en III |
| 2. Componentes del modelo de costos y de verificación por módulos (agregados y mezcla asfáltica, APU, tasa del BCV, FCAS por componentes) | OE2 Diseñar el modelo de costos y de verificación | 2 | IV |
| 3. Cómo construir el sistema: auditoría determinista, proyección probabilística del riesgo de precios y asistente de IA que propone y explica mientras el núcleo calcula | OE3 Construir el sistema informático | 3 | IV |
| 4. Resultados del sistema, con y sin el asistente de IA, frente al procedimiento tradicional | OE4 Evaluar el sistema en tres condiciones | 4 | V (Parte II); el método, en III |

Los capítulos I y II no informan un objetivo: el I plantea las interrogantes y los objetivos, y el II los sostiene.

## 3. Retirado por la v9 (2026-12-03)

Lo que el esqueleto de septiembre decía y la v9 sacó. Los componentes construidos (IFC, aprendizaje automático y
multidominio) no se borran del sistema; ninguno es objetivo (DR6).

- Título de las Bases: *Modelo BIM‑5D asistido por aprendizaje automático para la generación y validación de Análisis
  de Precios Unitarios en proyectos de instalaciones sanitarias. Caso: obra civil del sistema de drenaje de una
  clínica*.
- El caso de la clínica como evidencia central del problema.
- La ampliación multidominio (civil, telecom, industrial, sistemas) como eje del trabajo.
- OE1 de las Bases: diagnosticar las inconsistencias del proceso manual sobre el caso de la clínica.
- OE2 de las Bases: el modelo paramétrico y la extracción automática en IFC.
- OE3 de las Bases: la base de datos bajo COVENIN con FCAS, bono y depreciación explícitos.
- OE4 de las Bases: normalización, predicción y detección de anomalías con aprendizaje automático como la IA del
  trabajo.
- OE5 de las Bases: la verificación automática de consistencia como objetivo propio.
- OE6 de las Bases: la exactitud frente a la línea base y al mercado con la clase 3 de la AACE.
- OE7 (nota de la §3 vieja): la extensibilidad multidominio como objetivo o como resultado complementario.
- Las fases I a VI de las Bases (§8.2) y la columna de sesiones del PLAN (la v9 tiene cuatro fases).
- Los indicadores 1 a 5 de septiembre y la columna de productos verificables de la matriz vieja.
- La pregunta sobre el LOD que necesita el modelo para una extracción confiable.
- La pregunta sobre las reglas paramétricas que derivan cantidades de la geometría.
- La pregunta sobre qué técnica de aprendizaje automático conviene con datos escasos.
- La pregunta sobre qué verificaciones aporta el conocimiento geométrico.
- La pregunta sobre la exactitud del presupuesto generado según la AACE.
- La columna «Contenido / Fuente ya disponible» de la tabla de capítulos de septiembre (BIM‑5D, sombra digital, ML,
  NLP, AACE 18R‑97, IFC, indicadores 1 a 5, juicio de expertos, ISO/IEC 25010, IEEE 829, las líneas futuras y los
  anexos G y H): el contenido de los capítulos I y II lo dice la brecha (§1.2 y §1.3); el de III en
  adelante se trabaja en clase.
