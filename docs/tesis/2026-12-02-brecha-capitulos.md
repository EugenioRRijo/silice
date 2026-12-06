# Brecha entre los capítulos de septiembre y la v9, y plan de redacción hasta junio de 2027

**Fecha:** 2026-12-02 · **Estado:** propuesta para Eugenio; no reescribe la prosa de ningún capítulo · **Para:** el
orquestador (Claude) y Eugenio, para planificar la redacción de enero a mayo de 2027 · **Método:** `ub-mode` y
`ecc:scientific-thinking-scholar-evaluation`

**Por qué existe.** Los capítulos I, II y IV se escribieron en septiembre de 2026 para la tesis de las Bases (BIM‑5D,
IFC, aprendizaje automático y el caso didáctico de la clínica). Desde el 2026-11-29 la tesis es otra: la v9 del
anteproyecto pone en el centro **dos IA medidas, A (cotizaciones frente a MaPreX) y B (sentido de los APU)**, cada una
contra su regla, y la auditoría de libros ajenos medida contra un experto ([plan maestro](../planes/2026-11-29-plan-maestro-tesis.md),
§1 y «Qué cambia en la v9 (0.1)»). [plan_redaccion.md](plan_redaccion.md) sigue siendo el guion general de
septiembre; este archivo dice **qué falta para llegar a la v9** y **en qué orden se escribe**, con fechas reales.

**Qué leyó.** `plan_redaccion.md`, `esqueleto_tesis.md`, `capitulos/README.md`, `capitulos/01-el-problema.md`,
`02-marco-teorico.md` y `04-desarrollo.md`, el plan maestro, el
[protocolo de evaluación](2026-11-29-protocolo-evaluacion-ia.md), las especificaciones
[A](../especificaciones/2026-12-02-capacidad-a-design.md) y [B](../especificaciones/2026-12-02-capacidad-b-design.md)
(solo qué miden), la [rúbrica del tutor](rubrica_tutor.md) y [referencias.md](referencias.md). Para ubicar las fuentes
abrió además el [esqueleto del capítulo de resultados](2026-11-23-esqueleto-capitulo-resultados.md), la
[orquestación de la Etapa 0](../planes/2026-11-29-orquestacion-etapa0.md) (encargo E0-01) y `NORMAS.md` §1. **No abrió**
ningún `.docx` ni `.pdf`: la v8 y la v9 viven en Word, fuera del repositorio, y lo que de ellas se cita aquí sale de los
documentos del repositorio que las resumen.

**Regla de datos.** Ningún dato real de la empresa entra a este archivo ni a los capítulos del repositorio
(NORMAS §1; ver la decisión DR2 en §2.3).

---

## 0. Las cinco brechas más graves

1. **Los capítulos I y II responden a otra tesis.** La pregunta principal habla de automatizar «desde el modelo
   geométrico tridimensional hasta el presupuesto» ([01-el-problema.md:56](capitulos/01-el-problema.md)); los objetivos
   son OE1 a OE6 (más OE7) sobre IFC, BIM‑5D y aprendizaje automático en el drenaje de una clínica
   ([01:73-93](capitulos/01-el-problema.md)), con seis fases ([01:103-110](capitulos/01-el-problema.md)). El capítulo I
   no menciona la inteligencia artificial ni una vez. La v9 tiene cuatro objetivos (OE1 a OE4, en el resumen del
   [esqueleto de resultados](2026-11-23-esqueleto-capitulo-resultados.md), líneas 3, 9, 65 y 132), cuatro fases
   ([plan maestro](../planes/2026-11-29-plan-maestro-tesis.md), línea 24) y la IA en la interrogante. El título del
   repositorio todavía es el de las Bases ([esqueleto_tesis.md:3](esqueleto_tesis.md)).
2. **El marco metodológico y el capítulo de resultados no existen**, y la numeración choca: el repositorio tiene
   «IV Desarrollo, V Resultados» ([capitulos/README.md:48-49](capitulos/README.md)), mientras el esqueleto de
   resultados y el protocolo hablan del «Capítulo IV — Resultados»
   ([esqueleto de resultados:1](2026-11-23-esqueleto-capitulo-resultados.md);
   [protocolo:31](2026-11-29-protocolo-evaluacion-ia.md)). Ese esqueleto conserva la valoración por opinión que la
   v9 quita (Tabla 4.4, línea 108) y compara solo dos condiciones (Tabla 4.6, línea 209), como reconoce el propio
   protocolo ([protocolo:564](2026-11-29-protocolo-evaluacion-ia.md)).
3. **El capítulo IV describe el sistema del 23 de septiembre:** una interfaz Streamlit de nueve pantallas
   ([04-desarrollo.md:981](capitulos/04-desarrollo.md)), el asistente como trabajo futuro
   ([04:118-119](capitulos/04-desarrollo.md)) y el IFC y el aprendizaje automático como piezas centrales
   ([04:665-757](capitulos/04-desarrollo.md), [04:909-973](capitulos/04-desarrollo.md)). Faltan el libro de la
   empresa, la auditoría por reglas congeladas, el reajuste, la interfaz React, los ADR 13 a 18 y las capacidades A y B.
4. **No está decidido dónde vive el texto con cifras derivadas de la empresa.** NORMAS §1 prohíbe versionar lo
   derivado de un libro real, aunque esté anonimizado ([NORMAS.md:29-31 y 39-40](../../NORMAS.md)), y la v9 se evalúa
   con los economistas y los libros de la empresa. El diagnóstico (capítulo I) y los resultados (capítulo V) no pueden
   escribirse con sus cifras dentro de `docs/tesis/capitulos/`. Además, el capítulo I describe como «segundo
   ejercicio académico» un presupuesto de telecomunicaciones ([01:40](capitulos/01-el-problema.md)), que es ARENAZA, y el índice
   lo nombra así ([capitulos/README.md:22](capitulos/README.md)); NORMAS lo declara **real autorizado**
   ([NORMAS.md:27-28](../../NORMAS.md); enmienda 1.5 del 2026-10-13, [NORMAS.md:310](../../NORMAS.md)).
5. **Las referencias y la rúbrica no alcanzan para la v9.** No están en [referencias.md](referencias.md) ni
   Picón y Hernández (2026), el antecedente que la v9 contrasta, ni Castagnone y Nitti (2026), ni el NASA-TLX
   (Hart y Staveland, 1988), ni Cohen (1960), Wilson (1927), Brooke (1996) o la Ley de Contrataciones Públicas
   (búsqueda del 2026-12-02: cero entradas de cada una). El protocolo marca «[verificar]» el NASA-TLX
   (Hart y Staveland; Hart, 2006), Cohen, Wilson y Brooke ([protocolo §10](2026-11-29-protocolo-evaluacion-ia.md)); Picón y
   Hernández, Castagnone y Nitti y la Ley de Contrataciones no figuran en el protocolo. La rúbrica solo define las secciones de los capítulos I y
   II ([rubrica_tutor.md:29](rubrica_tutor.md)) y su criterio T14 pide declarar la validación con presupuestos
   reales «fuera de alcance o como limitación» ([rubrica_tutor.md:62](rubrica_tutor.md)); el capítulo I ya lo cumple como
   limitación ([01:160](capitulos/01-el-problema.md)). El cambio lo trae la v9, que usa presupuestos de la empresa (D4):
   por eso T14 se revisa.

---

## 1. Brecha por capítulo

Cada fila dice qué sirve tal cual, qué contradice la v9 (con `archivo:línea`), qué falta y de qué documento del
repositorio sale. «v9 (Word)» quiere decir que el dato vive en el anteproyecto, fuera del repositorio, y lo aporta
Eugenio.

### 1.0 Antes de todo: la estructura del documento

| Tema | Estado | Qué hace falta |
|---|---|---|
| Numeración de capítulos | Dos esquemas en el repositorio (brecha 2) | **Decidido (Eugenio, 2026-12-02): seis capítulos** (DR1, §2.3): se conserva la división actual (IV desarrollo, V resultados); R0-01 solo cambia la numeración donde dice «Capítulo IV — Resultados» |
| Título | El del repositorio es el de las Bases ([esqueleto_tesis.md:3](esqueleto_tesis.md)) | D4 del plan maestro (viales u obras civiles) y la alternativa del encargo E0-01 ([orquestación:64](../planes/2026-11-29-orquestacion-etapa0.md)); si cambia, se rehace la carta del tutor |
| Matriz de trazabilidad | OE1 a OE6 y fases I a VI ([esqueleto_tesis.md:29-37](esqueleto_tesis.md)) y la nota de OE7 ([esqueleto_tesis.md:39-51](esqueleto_tesis.md)) | Rehacerla con OE1 a OE4 de la v9, las cuatro fases, las capacidades A y B y los indicadores del protocolo (tarea R0-04) |

### 1.1 Introducción (`00-introduccion.md`, no existe)

| Sirve tal cual | Contradice la v9 | Falta | Sale de |
|---|---|---|---|
| Nada escrito; el orden «se escribe al final» ([plan_redaccion.md:190-194](plan_redaccion.md)) sigue valiendo | El guion pide «el problema en un párrafo (con el caso y su monto)» y el aporte «verificación imposible por construcción y extensibilidad» ([plan_redaccion.md:192-193](plan_redaccion.md)) | Contexto (presupuestos viales, cotizaciones y reajustes), el problema con las cifras del diagnóstico, el aporte de la v9 (una IA acotada que propone y un núcleo que decide, medida contra reglas, más una auditoría medida contra un experto) y la estructura del documento | v9 (Word); [diseño de la cadena](../especificaciones/2026-11-29-cadena-ia-design.md) §1 y §2 (incluida la «frase para el jurado»); capítulos ya aprobados |

### 1.2 Capítulo I — El problema (`01-el-problema.md`, borrador de 2026-09-15)

| Sirve tal cual | Contradice la v9 | Falta | Sale de |
|---|---|---|---|
| La estructura del APU venezolano y los programas regionales ([01:15](capitulos/01-el-problema.md), con sus marcas de verificación); el origen estructural, la transcripción manual entre soportes que no se comunican ([01:44-46](capitulos/01-el-problema.md)), que es la misma idea del diseño de la cadena («cada módulo espera datos que una persona teclea»); cuatro de las cinco exclusiones de [01:156-159](capitulos/01-el-problema.md) (gemelo digital, digitalización de planos, evaluación financiera y generalización estadística) | El caso de la clínica como evidencia central ([01:17-40](capitulos/01-el-problema.md)); el presupuesto de telecomunicaciones (ARENAZA) como «segundo ejercicio académico» ([01:40](capitulos/01-el-problema.md); lo nombra [capitulos/README.md:22](capitulos/README.md)), frente a [NORMAS.md:27-28](../../NORMAS.md); la pregunta principal y las secundarias sobre LOD, reglas paramétricas, técnica de ML, AACE y multidominio ([01:56-65](capitulos/01-el-problema.md)); las variantes A y B de los objetivos y OE1 a OE7 ([01:69-93](capitulos/01-el-problema.md)); la Tabla 1.2 con seis fases ([01:101-110](capitulos/01-el-problema.md)); la justificación por imposibilidad geométrica y por integrar BIM, ML y APU ([01:118](capitulos/01-el-problema.md), [01:122](capitulos/01-el-problema.md)); la delimitación sanitaria con IFC ([01:143-148](capitulos/01-el-problema.md)); la validación con presupuestos reales como limitación ([01:160](capitulos/01-el-problema.md)) | El problema de los **errores en los presupuestos** y del **tiempo** de contrastar cotizaciones y preparar reajustes, sin cifras inventadas (las del diagnóstico de la Etapa 1, cuando existan); la IA en la interrogante central y en las específicas; los cuatro objetivos de la v9; las cuatro fases; la justificación nueva (el aporte ya no es «la Arquitectura Limpia, un enfoque poco explorado»); el alcance: viales u obras civiles (D4), P50/P80 y costo final exploratorios, C1 exploratoria, C4 y C5 a trabajo futuro, sin lectura de modelos de edificaciones, sin entrenar un modelo propio, la privacidad de las cotizaciones (D2) | v9 (Word); plan maestro, «Qué cambia en la v9» y §8; encargo E0-01 ([orquestación:55-66](../planes/2026-11-29-orquestacion-etapa0.md)); [diseño de la cadena](../especificaciones/2026-11-29-cadena-ia-design.md) §1, §2 y §7; literatura de errores en hojas de cálculo ([referencias.md:774-832](referencias.md); [investigación B](investigacion-b-literatura-estandares-2026-10-22.md) §3); el diagnóstico de la Etapa 1 (bitácora que aún no existe) |

**Advertencia.** El plan maestro cita del v8 «al menos cuatro horas por presupuesto»
([plan maestro:35](../planes/2026-11-29-plan-maestro-tesis.md)). Esa cifra no entra al capítulo I hasta que el
diagnóstico la mida o tenga una fuente citable (§3, fila C1).

### 1.3 Capítulo II — Marco teórico (`02-marco-teorico.md`, aprobado en revisión el 2026-09-28)

| Sirve tal cual | Contradice la v9 | Falta | Sale de |
|---|---|---|---|
| La estructura del APU en Venezuela (§2.2.4, [02:104-117](capitulos/02-marco-teorico.md)); la verificación automática basada en reglas (§2.2.7, [02:134-141](capitulos/02-marco-teorico.md)), que sostiene la auditoría; COVENIN y la convención colectiva (§2.3.1 y §2.3.2, [02:146-158](capitulos/02-marco-teorico.md)); las revisiones de ML para costos como contexto ([02:27-29](capitulos/02-marco-teorico.md)); la normalización con embeddings (§2.2.6, [02:126-133](capitulos/02-marco-teorico.md)), que el ADR 17 reutiliza para proponer insumos | La organización de los antecedentes en BIM, ML, PLN y gemelo digital, sin IA generativa ni errores en hojas de cálculo ([02:9](capitulos/02-marco-teorico.md)); las síntesis que reclaman el vacío «BIM‑5D con la estructura venezolana» ([02:45](capitulos/02-marco-teorico.md), [02:65](capitulos/02-marco-teorico.md)), que no es el aporte de la v9; BIM‑5D, sombra y gemelo digital como base central ([02:77-103](capitulos/02-marco-teorico.md)), cuando la v9 quita la lectura de modelos; el aprendizaje automático con datos escasos presentado como la IA del trabajo ([02:118-125](capitulos/02-marco-teorico.md)), cuando el consejo del 2026-11-29 dejó la predicción y el Isolation Forest fuera de la IA; dos antecedentes de más de diez años, Ma et al. (2011) y Kim et al. (2004) ([02:15](capitulos/02-marco-teorico.md), [02:31](capitulos/02-marco-teorico.md)), frente a la regla de antigüedad de los antecedentes del manual USM [regla por confirmar: una nota de Eugenio del 2026-10-26, fuera del repositorio, dice de 5 a 10 años; verificar en el manual]: pasan a bases teóricas o salen | **Antecedentes:** IA generativa y LLM en costos, APU y extracción ([investigación B](investigacion-b-literatura-estandares-2026-10-22.md) §2); Picón y Hernández (2026), con el contraste que pide la v9 (IA generativa justificada con un cuestionario, [orquestación:61](../planes/2026-11-29-orquestacion-etapa0.md)); Castagnone y Nitti (2026), el LLM que delega lo crítico a algoritmos deterministas ([antecedentes-competidores:77](antecedentes-competidores-2026-10-22.md)); errores en hojas de cálculo (Panko y Halverson, 1996; Panko y Aurigemma, 2010; Rajalingham et al., 2000; Powell et al., 2008: [referencias.md:780-832](referencias.md)); los programas que ya generan o auditan APU con IA ([antecedentes-competidores](antecedentes-competidores-2026-10-22.md) §0). **Bases teóricas:** el reajuste de precios (fórmulas polinómicas, índices del BCV), la extracción estructurada con validación de la cita (ADR 16), el patrón «la IA propone y el núcleo decide» (ADR 13, [arquitectura.md:1562](../arquitectura.md)), la evaluación de sistemas con personas (NASA-TLX, SUS, kappa, intervalos de Wilson). **Bases normativas:** la Ley de Contrataciones Públicas y su reglamento para los reajustes; AACE solo si el P50/P80 queda como exploratorio. **Términos:** cotización, propuesta, cita, línea base por reglas, siembra a ciegas, verdad de referencia | [investigación A](investigacion-a-competidores-profundo-2026-10-22.md), [B](investigacion-b-literatura-estandares-2026-10-22.md) y [C](investigacion-c-ideas-unicas-2026-10-22.md) y [antecedentes-competidores](antecedentes-competidores-2026-10-22.md) (**sin versionar** a la fecha: ver R0-07); [antecedentes-reorientacion](antecedentes-reorientacion-2026-10-08.md); [arquitectura.md](../arquitectura.md) §6; protocolo §10; [referencias.md](referencias.md) |

### 1.4 Capítulo III — Marco metodológico (`03-marco-metodologico.md`, no existe)

| Sirve tal cual | Contradice la v9 | Falta | Sale de |
|---|---|---|---|
| La metodología de desarrollo de software ya escrita ([docs/metodologia.md](../metodologia.md): Scrum‑Cascada, DRY, Definition of Done, compuertas) y la idea de declarar el criterio antes de medir ([plan_redaccion.md:103-105](plan_redaccion.md)), que el protocolo lleva a la §7 | El guion de septiembre: indicador 3 con [protocolo_indicador3.md](../protocolo_indicador3.md), juicio de expertos Likert, compuertas G0–G2 y meta de sprint 12/12 como instrumentos ([plan_redaccion.md:96-107](plan_redaccion.md)); la v9 quita la valoración del asistente por opinión y mide en tres grupos | Todo el capítulo: tipo y diseño (cuasiexperimento cruzado de 3 × 3, solo descriptivo); las cuatro fases; población (los tres economistas, estudiados en su totalidad), el experto externo, quien siembra y el conductor; los seis instrumentos (con el NASA-TLX) y su validación por los tres expertos; los bancos A y B, la siembra a ciegas y la verdad de referencia; la estadística (Wilson, kappa, medianas); el criterio firmado y sellado; el plan si la IA pierde; las amenazas a la validez; la ética y el resguardo de datos; la declaración del uso de agentes de IA en el desarrollo y la redacción (DR4) | v9 §8 (Word); [protocolo de evaluación](2026-11-29-protocolo-evaluacion-ia.md) §0 a §9 y §12; [protocolo de medición de la auditoría](2026-11-23-protocolo-medicion-auditoria.md); [plan no circular](../planes/2026-11-23-plan-auditoria-no-circular.md); [guion de usuarios](2026-11-23-guion-prueba-con-usuarios.md); [guía de la taxonomía](2026-11-25-guia-taxonomia-tercero.md); [diseño de la corrida](../especificaciones/2026-12-02-corrida-api-design.md); [docs/metodologia.md](../metodologia.md); [manual de orquestación](../manual_orquestacion.md) |

### 1.5 Capítulo IV — Desarrollo de la propuesta (`04-desarrollo.md`, aprobado en revisión el 2026-09-28)

| Sirve tal cual | Contradice la v9 | Falta | Sale de |
|---|---|---|---|
| El patrón de cada sección, «problema → decisión → evidencia» ([04:13-15](capitulos/04-desarrollo.md)); núcleo cerrado, contratos y guardias (§4.3.1 a §4.3.3, [04:285-378](capitulos/04-desarrollo.md)); la fórmula del motor y «las pruebas antes que el motor» (§4.4, [04:402-492](capitulos/04-desarrollo.md)); la curva que cierra por construcción (§4.5.2); la actualización masiva de precios (§4.6), antecesora del reajuste | La fecha de corte «al 23 de septiembre de 2026» ([04:7-8](capitulos/04-desarrollo.md)); la Tabla 4.1 con OE1 a OE7 y seis fases ([04:24-34](capitulos/04-desarrollo.md)); el asistente como trabajo futuro ([04:118-119](capitulos/04-desarrollo.md)); Streamlit, `ui/app.py` y nueve pantallas ([04:142](capitulos/04-desarrollo.md), [04:981](capitulos/04-desarrollo.md), [04:1001](capitulos/04-desarrollo.md), [04:1010-1011](capitulos/04-desarrollo.md)), retirados el 2026-10-21; el IFC como pieza central ([04:665-757](capitulos/04-desarrollo.md)), cuando la v9 quita la lectura de modelos; el aprendizaje automático como la IA del trabajo ([04:909-973](capitulos/04-desarrollo.md)); las decisiones D1 a D9 del G0 de septiembre ([04:1062](capitulos/04-desarrollo.md)) | Requerimientos con las enmiendas hasta la de la cadena con IA ([ERS.md:1815](../ERS.md)); arquitectura con los ADR 13 a 18 ([arquitectura.md:1562-1567](../arquitectura.md)); el libro de la empresa y la auditoría por reglas congeladas (`reglas-congeladas-2026-11-24`); el reajuste y el estudio de mercado (MaPreX, BCV); la capacidad A y la capacidad B **tal como se construyan** (enero a marzo); la interfaz React con un solo proceso Uvicorn; la privacidad (lista blanca, D2) y el costo por libro; los componentes heredados (IFC, ML y multidominio), resumidos o en anexo según DR6 | [ESTADO.md](../ESTADO.md) §1; [ERS.md](../ERS.md); [arquitectura.md](../arquitectura.md) §6; [modelo_datos.md](../modelo_datos.md); especificaciones [A](../especificaciones/2026-12-02-capacidad-a-design.md) y [B](../especificaciones/2026-12-02-capacidad-b-design.md); [diseño de la cadena](../especificaciones/2026-11-29-cadena-ia-design.md); [especificación 1.5](../especificaciones/2026-10-13-silice-1.5-fusion-design.md); `frontend-desktop/DESIGN.md`; [CHANGELOG.md](../../CHANGELOG.md); las bitácoras de cada PR de la Etapa 3 |

### 1.6 Capítulo V — Resultados (`05-resultados.md`, no existe)

| Sirve tal cual | Contradice la v9 | Falta | Sale de |
|---|---|---|---|
| El [esqueleto del 2026-11-23](2026-11-23-esqueleto-capitulo-resultados.md): la capa 1 de verificación (Tabla 4.1, con filas de CRAP, duplicación y mutación medidas el 2026-11-25), la detección de errores sembrados (§4.3.1) y el oráculo, la sensibilidad y los libros no interpretables (§4.3.4); la regla «se informa tal cual si sale negativo» (línea 126) | La Tabla 4.4, valoración por opinión de los economistas ([esqueleto de resultados:108](2026-11-23-esqueleto-capitulo-resultados.md)); la Tabla 4.6 con dos condiciones ([línea 209](2026-11-23-esqueleto-capitulo-resultados.md)); el P50/P80 y el costo final como resultado ([línea 222](2026-11-23-esqueleto-capitulo-resultados.md)), que la v9 deja como exploratorio; los cinco indicadores de la clínica ([plan_redaccion.md:149-157](plan_redaccion.md)), que en la v9 no prueban ningún objetivo | Las tablas de la Parte I.A (exactitud por campo, líneas inventadas, errores peligrosos, estabilidad, discordancias) y de la Parte I.B (detección, falsos avisos, kappa, prevalencia); la Parte II en tres condiciones (tiempo por subtarea, NASA-TLX, errores que quedan, SUS, uso de la IA); el resultado del criterio firmado (§7) y la lectura de la §8 si la IA pierde; el costo de la corrida; las desviaciones del protocolo | [protocolo de evaluación](2026-11-29-protocolo-evaluacion-ia.md) §3 a §8 y §11; [protocolo de la auditoría](2026-11-23-protocolo-medicion-auditoria.md); [guion del día de medición](2026-11-25-guion-dia-de-medicion.md); [acta de la cifra oficial](../bitacora/2026-11-25-cifra-oficial-de-deteccion.md); los registros de las corridas, **fuera del repositorio** |

### 1.7 Conclusiones y recomendaciones (`06-conclusiones.md`, no existe)

| Sirve tal cual | Contradice la v9 | Falta | Sale de |
|---|---|---|---|
| La regla «una conclusión por pregunta» ([plan_redaccion.md:167-168](plan_redaccion.md)); la capa en línea para precios como recomendación ([plan_redaccion.md:179-188](plan_redaccion.md)) | Las limitaciones G1, G2, RNF‑04, RNF‑09 y RNF‑10 y las recomendaciones de la clínica ([plan_redaccion.md:169-178](plan_redaccion.md)) | Una respuesta por objetivo de la v9; los límites del protocolo §12; el trabajo futuro de la lista cerrada (plan maestro §8: C4, C5, SaaS, pliego, sustitución de materiales) | Capítulos IV y V ya escritos; protocolo §8, §9 y §12; plan maestro §8 |

### 1.8 Documentos de apoyo que también quedan atrás

| Documento | Qué está viejo | Qué se hace |
|---|---|---|
| [esqueleto_tesis.md](esqueleto_tesis.md) | Título (línea 3), matriz (29-37), nota de OE7 (39-51) y preguntas (53-61) de septiembre | R0-04 |
| [plan_redaccion.md](plan_redaccion.md) §1 a §5 | Terminología BIM‑5D y sombra digital como eje (26-27), orden de escritura (34-50), guion por capítulo (52-194), dependencias del G0 (196-206) y cifras citables de la clínica (208-252) | R0-04; esta revisión solo cambió la §6 |
| [capitulos/README.md](capitulos/README.md) | «El proyecto en una página» con BIM y ML (13-40) y ARENAZA como ficticio (22) | R0-04 |
| [rubrica_tutor.md](rubrica_tutor.md) | T1 solo para I y II (29); T5 con ARENAZA como didáctico (38); T12 con BIM‑5D (55); T14 con la validación con datos reales como limitación (62), que la v9 cambia al usar presupuestos de la empresa (D4); ningún criterio para métodos ni resultados | R0-05 |
| [protocolo de evaluación](2026-11-29-protocolo-evaluacion-ia.md) | «Informar: Capítulo IV» (31) pasa a «Capítulo V» con DR1 (R0-01). La fecha de la línea 30 ya quedó corregida en la rama el 2026-12-02; solo conserva la nota «antes» | R0-01 |
| [diseño de la cadena](../especificaciones/2026-11-29-cadena-ia-design.md) | «ago-oct 2027» (192): ya corregido en la rama el 2026-12-02; solo conserva la nota «antes» | Nada |

---

## 2. Plan de redacción hasta junio de 2027

### 2.1 Cómo se trabaja con agentes

- **Eugenio escribe la prosa** (DR4, decidido el 2026-12-02: «este proyecto se usó herramientas para la construcción de la tesis, no que se redactó por la IA»). Los agentes son herramientas de apoyo: preparan
  el material y revisan; ninguno escribe el texto de un capítulo.
  - **Preparación (P):** `general-purpose` con `ub-mode` y `ecc:scientific-thinking-scholar-evaluation`; arma la ficha
    de la tarea (el esquema de la sección, las fuentes con `archivo:línea`, la tabla de hechos y cifras citables y las
    referencias por verificar); lee solo las fuentes de la fila y este archivo.
  - **Revisión de hechos (H):** `silice-rev-hechos`: cada cita `archivo:línea`, cada cifra contra la tabla de cifras
    citables, cada cita contra [referencias.md](referencias.md) (T6, T8, T9 y T10).
  - **Revisión de rúbrica (Rb):** `general-purpose` con `ecc:scientific-thinking-scholar-evaluation` y la
    [rúbrica](rubrica_tutor.md) (T1 a T14, más los criterios nuevos de R0-05). Deja el acta en `docs/tesis/revisiones/`.
  - **Trazabilidad (Rq):** `silice-rev-requisitos` en los capítulos III y IV (pregunta, objetivo, fase, instrumento,
    requisito y prueba).
  - **Escriba:** `silice-escriba` para el tablero, los índices y la bitácora.
- **Como máximo 3 agentes a la vez** ([manual de orquestación](../manual_orquestacion.md)). De enero a marzo la
  construcción de A y B usa al menos uno; la redacción usa dos.
- **Nada de prosa sin fuente:** cada párrafo nuevo cita su documento. Una cifra sin fila en la tabla de cifras
  citables no entra. Una referencia pendiente lleva «[verificación pendiente]».
- **Ningún dato real en el repositorio:** donde iría una cifra de la empresa, el borrador deja `[pendiente: <qué>,
  <de qué medición>]` (DR2).
- **Eugenio aprueba** cada capítulo antes de que vaya al tutor; el tutor aprueba en su acta.

### 2.2 Tareas

Fechas en días hábiles de 2027 salvo que se diga otra cosa. Se descuentan Carnaval (8 y 9 de febrero), Jueves y
Viernes Santo (25 y 26 de marzo), el 19 de abril y el 1 de mayo. **Decide:** E = Eugenio, T = el tutor, N = Nicolaz.

#### R0. Preparación (diciembre de 2026, sin prosa de capítulos; en paralelo con la Etapa 0, el diagnóstico y D-1)

| # | Fechas | Tarea y producto | Fuentes | Revisión | Decide | Depende de |
|---|---|---|---|---|---|---|
| R0-01 | 2026-12-09 (**hecho el 2026-12-02**) | Aplicar DR1 (seis capítulos): donde el esqueleto de resultados y el protocolo dicen «Capítulo IV — Resultados», pasa a «Capítulo V» | §1.0 de este archivo; manual de la USM (lo lee Eugenio) | — | E y T | — |
| R0-02 | 2026-12-09 (**hecho el 2026-12-02**: [nota](2026-12-02-nota-dr2-dr3.md)) | Nota de DR2 (dónde vive el texto con cifras derivadas) y lista de correcciones de ARENAZA según NORMAS (DR3) | NORMAS §1; protocolo §11 | H | E | — |
| R0-03 | 2026-12-14 → 12-15 (**hecho el 2026-12-03**: [ficha](2026-12-03-ficha-v9.md)) | Ficha de la v9 para redactar: título vigente, interrogantes, OE1 a OE4, fases e instrumentos, **sin el nombre de la empresa** | v9 (Word, la dicta Eugenio) | H | E | 0.1 del plan maestro (v9) |
| R0-04 | 2026-12-17 → 12-18 (**hecho el 2026-12-03**, acotado por Eugenio: título, interrogantes, objetivos, capítulo donde se informa cada uno y orden de los seis capítulos; «Capítulos III en adelante: se trabajan en clase con la vicerrectora (Eugenio, 2026-12-03)») | Rehacer `esqueleto_tesis.md` (título, matriz y preguntas), `capitulos/README.md` (§1) y las §1 a §5 de `plan_redaccion.md` (convenciones, orden, guion y cifras citables) | R0-03; protocolo; este archivo | H y Rq | E | R0-01, R0-03 |
| R0-05 | 2026-12-21 → 12-22 | Propuesta de rúbrica para la v9: T1 para los capítulos III a V; T5 con NORMAS 1.5; T12 y T14 revisados (los criterios nuevos van de T15 en adelante); criterios para métodos y resultados (criterio sellado antes de medir, resultado negativo informado, amenazas declaradas, la IA nunca escribe una cifra del cálculo) | rúbrica; protocolo §7 a §9 y §12 | Rb | T (lo propone E) | R0-04 |
| R0-06 | 2026-12-28 → 12-30 | Agregar a `referencias.md`, verificadas: Hart y Staveland (1988), Hart (2006), Cohen (1960), Wilson (1927), Brooke (1996), Picón y Hernández (2026), Castagnone y Nitti (2026), la Ley de Contrataciones Públicas y su reglamento, y una versión en español del NASA-TLX si existe. Verificar, sin duplicarlas, Landis y Koch (1977) y Sauro y Lewis (2016), que ya están con estado pendiente ([referencias.md:762](referencias.md) y [:735](referencias.md)) | protocolo §10; [antecedentes-competidores](antecedentes-competidores-2026-10-22.md); fuentes primarias | H | E | — |
| R0-07 | 2026-12-04 | Decidir si se versionan las investigaciones A, B y C y `antecedentes-competidores` (hoy sin versionar), que son la fuente del capítulo II | `git status` del 2026-12-02 | — | E | — |
| R0-08 | 2026-12-30 | Comprobar la norma de la USM sobre el uso de IA (DR4); DR1, DR2, DR4 y DR6 ya los decidió Eugenio el 2026-12-02 y están en `ESTADO.md` §4. DR7 vence antes, el 2026-12-06 (domingo; el último día hábil es el viernes 2026-12-04), con D6; DR5 se cierra en enero (tope 2027-01-15), cuando la escuela responda | §2.3 | — | E, T y N | — |

#### R1. Capítulo I (enero de 2027)

| # | Fechas | Tarea y producto | Fuentes | Revisión | Decide | Depende de |
|---|---|---|---|---|---|---|
| R1-01 | 01-04 → 01-06 | §1.1 Planteamiento: errores en presupuestos y tiempo de cotizaciones y reajustes; literatura de hojas de cálculo; el diagnóstico solo con lo medido | R0-03; diseño de la cadena §1; referencias de hojas de cálculo; diagnóstico de la Etapa 1 | H y Rb (T4, T5, T6) | E | D7 (el tutor aprueba la v9), diagnóstico |
| R1-02 | 01-07 → 01-08 | §1.2 y §1.3: interrogantes y objetivos de la v9; tabla de correspondencia con las cuatro fases | R0-03 | Rq y Rb (T2, T3) | T | D7 |
| R1-03 | 01-11 → 01-13 | §1.4 Justificación (el aporte de la v9) y §1.5 Alcance y delimitación (D4, exploratorios, trabajo futuro, privacidad) | plan maestro §1 a §3 y §8; encargo E0-01 | H y Rb (T14 revisado) | E | D4 |
| R1-04 | 01-14 → 01-15 | Ronda de revisión y correcciones; **entrega del capítulo I al tutor el 01-15** | actas de R1-01 a R1-03 | H y Rb | E | — |

#### R3. Capítulo III (enero y febrero de 2027)

| # | Fechas | Tarea y producto | Fuentes | Revisión | Decide | Depende de |
|---|---|---|---|---|---|---|
| R3-01 | 01-18 → 01-20 | §3.1 Tipo y diseño (cuasiexperimento cruzado, descriptivo) y §3.2 Fases | v9 §8; protocolo §0, §1, §5.3 y §6 | Rq y Rb | E y T | D7 |
| R3-02 | 01-21 → 01-22 | §3.3 Población y papeles (economistas, experto, quien siembra, conductor) | protocolo §2 | H | E y N | D5, D6 |
| R3-03 | 01-25 → 01-27 | §3.4 Técnicas e instrumentos (los seis, con el NASA-TLX) y su validación | protocolo §5.4 y §5.5; guion de usuarios; protocolo de la auditoría | H y Rb | T | Q9 del protocolo |
| R3-04 | 01-28 → 01-29 | §3.5 Bancos A y B, siembra a ciegas y verdad de referencia; §3.6 Análisis, criterio sellado, plan si la IA pierde y amenazas | protocolo §3, §4 y §6 a §9; guía de la taxonomía | H y Rq | T | §7 del protocolo firmada |
| R3-05 | 02-01 → 02-03 | §3.7 Metodología de desarrollo (TDD, revisores, orquestación con agentes, declaración DR4) y §3.8 Ética y resguardo de datos | [metodologia.md](../metodologia.md); manual de orquestación; NORMAS §1 | H y Rb | E y T | DR4 |
| R3-06 | 02-04 → 02-05 | Ronda de revisión; **entrega del capítulo III al tutor el 02-05** | actas | H, Rb y Rq | E | — |

#### R2. Capítulo II (febrero de 2027)

| # | Fechas | Tarea y producto | Fuentes | Revisión | Decide | Depende de |
|---|---|---|---|---|---|---|
| R2-01 | 02-10 → 02-12 | §2.1.1 Antecedentes internacionales: IA generativa en costos y APU, errores en hojas de cálculo, LLM con núcleo determinista; poda de lo que solo apoyaba el IFC | investigaciones A, B y C; referencias.md | H y Rb (T7) | E | R0-06, R0-07 |
| R2-02 | 02-15 → 02-16 | §2.1.2 y §2.1.3 Antecedentes latinoamericanos y nacionales, con Picón y Hernández (2026) y la regla de antigüedad de los antecedentes [por confirmar en el manual USM] | antecedentes-competidores; referencias.md | H y Rb | E y N | R0-06 |
| R2-03 | 02-17 → 02-19 | §2.2 Bases teóricas: el APU venezolano (se conserva §2.2.4), el reajuste, la auditoría por reglas (se conserva §2.2.7), la extracción con cita, «la IA propone y el núcleo decide», la evaluación con personas; BIM‑5D como contexto breve | capítulo II actual; arquitectura §6; protocolo §10 | H y Rb (T12 revisado) | E | DR6 |
| R2-04 | 02-22 → 02-23 | §2.3 Bases normativas (COVENIN, convención, LCP; AACE si queda) y §2.4 Términos | capítulo II actual; R0-06 | H | E | — |
| R2-05 | 02-24 → 02-26 | Ronda de revisión; **entrega del capítulo II al tutor el 02-26** | actas | H y Rb | E | — |

#### R4. Capítulo IV, la propuesta (marzo de 2027, a medida que A y B se fusionan)

| # | Fechas | Tarea y producto | Fuentes | Revisión | Decide | Depende de |
|---|---|---|---|---|---|---|
| R4-01 | 03-01 → 03-03 | Requerimientos (ERS y enmiendas) y arquitectura (núcleo, contratos, guardias y ADR 13 a 18) | ERS; arquitectura; capítulo IV actual (§4.3) | Rq y H | E | DR1 |
| R4-02 | 03-04 → 03-05 | Modelo de datos y motor (se conservan §4.2 y §4.4, ajustados); el libro de la empresa y la auditoría por reglas congeladas | modelo_datos; especificación 1.5; ESTADO §1 | H | E | — |
| R4-03 | 03-08 → 03-10 | La capacidad A tal como se construyó (propuesta, cita, validación, aceptación, contraste con MaPreX) | especificación A; bitácoras y PR de la Etapa 3 | H y Rq | E | A fusionada (fin de febrero) |
| R4-04 | 03-11 → 03-12 | Reajuste, estudio de mercado e interfaz React (sin Streamlit) | ESTADO §1; DESIGN.md; ERS | H | E | — |
| R1/R2/R3-C | 03-15 → 03-17 | Correcciones de los capítulos I a III según las actas del tutor | actas del tutor | H y Rb | E y T | Actas del tutor |
| R5-01 | 03-18 → 03-19 | Esqueleto del capítulo V a la v9: tablas de la Parte I y Parte II en tres condiciones, solo con marcadores (Q10 del protocolo) | protocolo §3 a §5 y §11; esqueleto de resultados | H y Rq | E | DR1 |
| R4-05 | 03-22 → 03-24 | La capacidad B tal como se construyó; privacidad, topes y costo (el costo, con «[pendiente: costo de la corrida, C9]» hasta fin de marzo) | especificación B; diseño de la corrida; bitácoras | H y Rq | E | B en su rama con la suite en verde (se redacta antes de la fusión de fin de marzo; si la fusión cambia algo, se corrige en R4-06) |
| R4-06 | 03-29 → 03-31 | Componentes heredados según DR6 y ronda de revisión del capítulo IV | capítulo IV actual §4.7 a §4.10 | H, Rb y Rq | E | DR6 |

#### R5. Resultados (abril y mayo de 2027; la evaluación con personas es en abril)

| # | Fechas | Tarea y producto | Fuentes | Revisión | Decide | Depende de |
|---|---|---|---|---|---|---|
| R5-02 | 04-05 → 04-07 | Capa 1: verificación del sistema en la versión medida (suite, cobertura, guardias, tiempos) | CI de la etiqueta medida; esqueleto §4.1 | H | E | Etiqueta de la versión medida (Q6) |
| R5-03 | 04-12 → 04-14 | Diagnóstico (OE1) y auditoría medida (detección, falsos positivos, kappa, libros no interpretables) | registros fuera del repositorio; protocolo de la auditoría; acta de la cifra oficial | H y Rb | E y N | Medición de la auditoría |
| R5-04 | 04-26 → 04-28 | Parte I: bancos de A y de B, con la tabla de discordancias | registros de las corridas (fuera del repositorio) | H y Rb | E | Corrida oficial (fin de marzo o inicio de abril) |
| R5-05 | 05-03 → 05-05 | Parte II: tres condiciones (tiempo, NASA-TLX, errores, SUS y uso de la IA), economista por economista | hojas de sesión (fuera del repositorio) | H y Rb | E | Sesiones de abril |
| R5-06 | 05-06 → 05-07 | El criterio firmado aplicado, la lectura de la §8, las desviaciones y los límites; P50/P80 si hay datos | protocolo §7, §8, §9 y §12 | H y Rb | E y T | R5-04, R5-05 |
| R5-07 | 05-10 → 05-11 | Ronda de revisión; **entrega de los capítulos IV y V al tutor el 05-11** | actas | H, Rb y Rq | E | — |

#### R6. Cierre (mayo y junio de 2027)

| # | Fechas | Tarea y producto | Fuentes | Revisión | Decide | Depende de |
|---|---|---|---|---|---|---|
| R6-01 | 05-12 → 05-14 | Conclusiones (una por objetivo) y recomendaciones (lista cerrada del plan maestro §8) | capítulos IV y V | Rb | E y N | R5-06 |
| R6-02 | 05-17 → 05-18 | Introducción y resumen | todo lo anterior | H y Rb | E | R6-01 |
| R6-03 | 05-19 → 05-21 | Correcciones de los capítulos IV y V según el tutor | actas del tutor | H y Rb | E y T | Actas del tutor |
| R6-04 | 05-24 → 05-26 | Unificación: referencias APA, numeración de tablas y figuras, todas las cifras contra la tabla de cifras citables, anexos | todo el documento | H | E | — |
| R6-05 | 05-27 → 05-28 | Paso a Word con el formato de la USM y llenado de los marcadores con las cifras locales (DR2), **fuera del repositorio** | plantilla de la USM; `anthropic-skills:docx` | H (sobre la copia local) | E | DR2, DR5 |
| R6-06 | 05-31 → 06-02 | Lectura final de Eugenio y Nicolaz; firma del tutor | documento completo | — | E, N y T | — |
| — | **06-04 (supuesta)** | **Entrega** | — | — | E | DR5 (fecha real) |

### 2.3 Decisiones que este plan necesita

| # | Decisión | Recomendación | Decide | Tope |
|---|---|---|---|---|
| DR1 | Estructura y numeración de los capítulos | **Decidido (Eugenio, 2026-12-02): seis capítulos**, con el desarrollo (IV) aparte de los resultados (V), como hoy en el repositorio. El esqueleto de resultados y el protocolo, que dicen «Capítulo IV — Resultados», pasan a «Capítulo V» en R0-01 | E | Hecho |
| DR2 | Dónde vive el texto con cifras derivadas de la empresa | **Decidido (Eugenio, 2026-12-02), como se recomendó:** en el repositorio, solo texto con casos construidos y marcadores `[pendiente: …]`; las cifras reales, en un archivo local fuera del repositorio, y el Word final se arma en local (R6-05). Si se quiere automatizar el llenado, un script pequeño con prueba, que lea ese archivo local | E | 2026-12-11 |
| DR3 | ARENAZA en la tesis | **Ya no es una decisión abierta:** NORMAS §1 fija que es un caso real autorizado ([NORMAS.md:27-28](../../NORMAS.md); enmienda 1.5 del 2026-10-13, [NORMAS.md:310](../../NORMAS.md)). Queda solo corregir el capítulo I, el índice y T5 de la rúbrica | — (lo decidió Eugenio el 2026-10-13) | Con R0-02 |
| DR4 | Qué se declara sobre las herramientas de IA | **Decidido (Eugenio, 2026-12-02):** «este proyecto se usó herramientas para la construcción de la tesis, no que se redactó por la IA». La tesis declara las herramientas usadas para construir el sistema; la prosa la escribe Eugenio (§2.1). Antes de redactar el capítulo III, comprobar si la USM tiene una norma sobre el uso de IA y cumplirla | E | 2027-01-08 (la norma de la USM) |
| DR5 | Fecha exacta de entrega en junio y plantilla de Word | Pedirlas a la escuela en enero; el plan supone el 2027-06-04 | E | 2027-01-15 |
| DR6 | Qué queda de la tesis de septiembre (IFC, ML, multidominio) | **Decidido (Eugenio, 2026-12-02), como se recomendó:** una sección breve de «componentes heredados» en el capítulo IV y el detalle en anexo; ninguno es objetivo | E | 2026-12-18 |
| DR7 | Reparto de la redacción con Nicolaz (amplía D6) | **Pendiente: Eugenio lo habla con Nicolaz** (2026-12-02). La propuesta: Nicolaz redacta el diagnóstico (OE1) y la siembra; Eugenio, el sistema, la IA y la evaluación | E y N | 2026-12-06, domingo; el último día hábil es el viernes 2026-12-04 (el tope de D6 en `ESTADO.md` y en el plan maestro) |

Además siguen abiertas, del plan maestro: D4 (los datos de la empresa; el título ya lo fijó Eugenio el 2026-12-03, ver la [ficha de la v9](2026-12-03-ficha-v9.md)), D5 (experto externo) y D7 (el tutor aprueba la v9 y el
protocolo antes de enero).

---

## 3. Cifras que dependen de mediciones que aún no existen

Ninguna de estas cifras se escribe antes de medirla; el borrador lleva el marcador hasta entonces. Las cifras de la
clínica (7 de 7, 0,00 %, MAPE 12,46 %, 1,17 s; [plan_redaccion.md:227-249](plan_redaccion.md)) existen, pero en la v9 no
prueban ningún objetivo: a lo sumo aparecen en el capítulo IV como verificación del motor.

| # | Cifra | Capítulo | De qué medición sale | Cuándo existe |
|---|---|---|---|---|
| C1 | Tiempo actual de contrastar cotizaciones y de preparar un reajuste en la empresa (incluida la afirmación del v8 «al menos cuatro horas por presupuesto») | I y V | Diagnóstico de la Etapa 1 (plan maestro §4) | Diciembre de 2026 |
| C2 | Número de presupuestos viales y de costos finales disponibles | I (alcance) | D4, carta de la empresa | Tope 2026-12-13 (domingo: el último día hábil es el viernes 2026-12-11) |
| C3 | Detección de errores sembrados (todas a la vez y una por vez), falsos positivos, kappa y libros no interpretables de la auditoría | V | Protocolo de la auditoría, sobre `medicion-v1` | Después del 2026-12-16 |
| C4 | SUS y comprensión de las alertas de la prueba con personas | V | [Guion de usuarios](2026-11-23-guion-prueba-con-usuarios.md) | Después del 2026-12-16 |
| C5 | Valores del criterio de éxito y de fracaso (A1 a A6, B1 a B4, G1 a G5), k y tamaños de los bancos | III y V | Firma del tutor y de Eugenio (protocolo §7) | Antes de enero de 2027 (D7) |
| C6 | Exactitud por campo de A (moneda, tasa, precio), líneas inventadas, errores peligrosos, estabilidad pass^k y rechazos de la validación | V | Banco de evaluación de A (protocolo §3) | Corrida oficial, fin de marzo o inicio de abril |
| C7 | Detección de lo sembrado, falsos avisos, kappa con el experto, prevalencia y acuerdo bruto de B | V | Banco de evaluación de B (protocolo §4) | Igual que C6 |
| C8 | Tiempo por subtarea (T-A, T-R y T-B) en Excel, Sílice sin IA y Sílice con IA; NASA-TLX; errores que quedan; SUS por condición; aceptadas, editadas y rechazadas | V | Parte II (protocolo §5) | Abril de 2027 |
| C9 | Costo real de la corrida con la API y costo por libro | IV y V | [Diseño de la corrida](../especificaciones/2026-12-02-corrida-api-design.md) | Fin de marzo de 2027 |
| C10 | Suite, cobertura y guardias en la versión medida | V (capa 1) | CI de la etiqueta medida | Al etiquetar, antes de abril |
| C11 | Acierto del P50/P80 y comparación con el costo final (exploratorios) | V | Datos de la empresa, si los hay (D4) | Sin fecha; si no hay datos, es un límite |
| C12 | Acuerdo entre la clave de quien siembra y el experto | III y V | Protocolo §3.4 y §4.4 (D5) | Con los bancos de evaluación |

---

## 4. Riesgos de plazo y cómo se cubren

| Riesgo | Prob. | Efecto en la redacción | Cómo se cubre |
|---|---|---|---|
| El tutor no aprueba la v9 ni firma el criterio antes de enero (D7) | Media | Los capítulos I y III se escriben sobre objetivos que pueden cambiar | R0-03 congela la ficha de la v9; R1 y R3 empiezan por las secciones que no dependen de los objetivos (planteamiento, población, instrumentos); los objetivos se pegan al final de R1-02 |
| La construcción de A o B se atrasa | Media | R4-03 y R4-05 se corren; la evaluación de abril se aprieta | La regla del plan maestro §6: si el tiempo no alcanza, B pasa a exploratoria (A no); R5-01 deja listo el esqueleto de resultados antes de medir |
| No hay experto externo (D5) | Alta | Cambia la verdad de referencia y el kappa | El plan del protocolo §12 ya está escrito; R3-04 redacta las dos variantes hasta que D5 se cierre |
| La empresa da pocos datos (D4) | Alta | Cambia el título y el alcance | Título «obras civiles» con menos de 4 o 5 presupuestos; R1-03 no se cierra sin D4; la carta del tutor se rehace en enero si hace falta |
| Falta un economista en abril o las sesiones caen en feriados | Media | La Parte II se corre o queda con 2 | Agendar del 5 al 23 de abril, fuera del 19; la regla de reemplazo se firma en la §7 |
| Cuello de botella de Eugenio: construye y aprueba a la vez | Alta | Las rondas de revisión se acumulan | Rondas fijas (01-15, 02-05, 02-26, 05-11); como máximo 3 agentes; la revisión de rúbrica deja el capítulo depurado antes de que lo lea Eugenio |
| Un agente inventa una referencia o una cifra | Media | Un capítulo vuelve del tutor | Revisión de hechos obligatoria; ninguna cifra sin fila en la tabla de cifras citables; T9 y T10; nada de memoria |
| Un dato de la empresa se filtra al repositorio | Baja | Incumple NORMAS §1 | DR2; marcadores en el repositorio; `scripts/meta_datos.py` en la CI y las reglas de hookify contra libros, que no vigilan `docs/tesis/` (`scripts/meta_datos.py:121` la excluye): ahí la defensa es la revisión de datos de cada capítulo antes del commit |
| El formato de la USM y el paso a Word toman más de lo previsto | Media | Se come la semana de entrega | Pedir la plantilla en enero (DR5); probar el paso a Word con el capítulo I en marzo, no en mayo |
| Las investigaciones A, B y C se pierden (no están versionadas) | Baja | El capítulo II pierde su fuente | R0-07 |
| Fechas viejas en el protocolo y en el diseño de la cadena («ago-oct 2027») | Baja | Un lector ve dos calendarios | Ya corregidas en la rama el 2026-12-02; solo queda la nota «antes» (§1.8) |

---

## Registro (ub-mode, «Keep a Log»)

| # | Acción | Por qué |
|---|---|---|
| 1 | Cargué `ub-mode` y `ecc:scientific-thinking-scholar-evaluation` | Lo pidió el encargo |
| 2 | Leí los doce documentos del encargo y, para ubicar fuentes, el esqueleto de resultados, la orquestación de la Etapa 0 y NORMAS §1 | Cada brecha tenía que citar `archivo:línea` del árbol actual |
| 3 | No abrí `.docx` ni `.pdf` | Regla del encargo; lo de la v8 y la v9 se tomó de los documentos que las resumen |
| 4 | Busqué en `referencias.md` las referencias que pide la v9 | Para la brecha 5, sin afirmar de memoria que faltan |
| 5 | Calculé los días de la semana de 2027 y desconté los feriados venezolanos fijos y móviles | Para que las fechas del plan sean reales |
| 6 | Escribí este archivo y cambié solo la §6 de `plan_redaccion.md` | Lo pidió el encargo; el resto del guion se rehace en R0-04 con la aprobación de Eugenio |
| 7 | Sin commit | Lo pidió el encargo |
