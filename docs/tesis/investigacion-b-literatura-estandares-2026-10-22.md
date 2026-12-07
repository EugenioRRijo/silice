# Investigación B: literatura, estándares y campos adyacentes para Sílice

Hecha el 2026-10-22 (todas las consultas son de esa fecha). Es la corriente B de tres en paralelo. Complementa `antecedentes-competidores-2026-10-22.md` y `antecedentes-reorientacion-2026-10-08.md`. No es una revisión sistemática: es una búsqueda dirigida, con las consultas declaradas, solo con la web y lectura (no se tocó código ni se corrió nada de Sílice).

## 0. Resumen (10 líneas)

1. La literatura de IA para presupuestos de obra sigue siendo, en lo que pude abrir, **de medición o de generación**, no de auditoría con reglas: CEQuest, Ghimire 2026, Abdelsalam 2026, Borkowski 2026. Las «guardas deterministas» de Abdelsalam **siguen sin confirmarse** (el texto completo de MDPI da 403 por todas las vías; ver §1.2).
2. El estudio de auditoría de hojas con LLM que el primer informe no pudo abrir **sí existe y lo leí**: FLARE (Thorne, EuSpRIG 2025). 20 modelos, una hoja con 12 errores sembrados, de 2 a 12 detectados. Es el modelo de diseño más cercano a la «Candidata B».
3. La base de la inspección humana de hojas está **verificada en el texto**: humanos hallan 54 de 97 errores naturales (56 %); las herramientas de revisión de Excel fueron «casi inútiles» con errores humanos reales (Aurigemma y Panko 2010). Eso da un contrapeso concreto para comparar contra el auditor L1–L9.
4. La **inferencia de unidades/dimensiones en hojas de cálculo** es una línea académica establecida (Chambers y Erwig 2009: errores de dimensión en 17 de 40 hojas; Williams et al. 2020). Ninguna que yo haya visto está aplicada a presupuestos de obra. Es la idea transferible con mejor relación valor/esfuerzo.
5. Hay **antecedentes directos del «paquete firmado»** que el primer informe no vio: firmas digitales a nivel de objeto en IFC (Fakour, Jaud, Poirier, EC3 2025; Fakour y Poirier, CIB W78 2024) y un hilo de buildingSMART de 2023 que pide firma de clave pública para IFC. Argumentan que **firma > blockchain** para construcción, lo que respalda el diseño de Sílice, pero obliga a matizar «nadie lo hizo».
6. Ningún estándar de costos que abrí (GAEB DA XML, IFC cost, ISO 19650 en guías de proveedores) define firma, huella o verificación por un tercero. El contenedor ISO 21597 (ICDD) es el análogo más cercano a un «paquete», pero no vi que exija firma.
7. De fuera de la construcción hay patrones directamente adoptables: **sellado de tiempo RFC 3161 / OpenTimestamps**, **atestaciones in-toto/SLSA** (roles autorizados y umbral de firmantes) y **C2PA** (manifiesto con enlace duro por huella). Todos advierten lo mismo: verificar la firma prueba autoría e integridad, **no** que lo firmado sea cierto.
8. Para el experimento: ya hay literatura para **preregistrar con sellado criptográfico** (un estudio de 2026 selló su preregistro con RFC 3161 y OpenTimestamps) y para **preregistrar contra el «próximo modelo»** (Thomas, Gligoric y Shah 2026), útil porque los modelos cambian.
9. Reajuste de precios: la fórmula con parte fija y pesos por rubro es práctica internacional (FIDIC/bancos multilaterales) y en Perú hay estudios de que el reajuste polinómico **no concuerda con los cambios reales del presupuesto** (LACCEI 2024). No encontré software ni estudio de software de reajuste verificable en LatAm.
10. Lo que sigue **sin encontrar**: benchmark público de APU/presupuestos con errores sembrados, alucinación numérica específica de construcción, conformal prediction aplicada a costos, y cualquier trabajo que firme presupuestos (no modelos BIM).

## 1. Cómo leer las marcas y qué se consultó

- **VERIFICADO (V)**: abrí la fuente primaria (PDF, página oficial del estándar, registro Crossref/arXiv/Semantic Scholar) y el dato sale de ahí.
- **INDICIO (I)**: solo resumen del buscador, título/metadatos o fuente de tercero.
- **NO ENCONTRADO (NE)**: lo busqué y no apareció (no prueba que no exista).
- Distingo **revisado por pares** (artículo de revista o actas arbitradas), **actas de congreso** (EuSpRIG, LACCEI, EC3: arbitraje de intensidad variable), **preprint** (arXiv, SSRN, Preprints.org, sin revisión) y **blog/mercadeo**.
- Términos técnicos la primera vez: **LLM** (modelo de lenguaje tipo ChatGPT/Claude); **APU** (análisis de precios unitarios); **huella/hash SHA-256** (número de 64 caracteres calculado de un archivo; si cambia una coma cambia todo); **firma Ed25519** (firma digital: solo quien tiene la clave privada firma, cualquiera con la pública comprueba); **cadena de huellas / árbol de Merkle** (cada registro incluye la huella del anterior, o las huellas se combinan en pares hasta una raíz; alterar uno cambia todo lo que sigue); **sellado de tiempo** (un tercero firma «esta huella existía a esta hora»); **registro de transparencia** (bitácora pública que solo se puede ampliar); **atestación** (declaración firmada sobre un artefacto); **procedencia (provenance)** (de dónde viene un dato y quién lo transformó); **mutation testing / siembra de errores** (alterar a propósito algo correcto para ver si el verificador lo detecta); **prueba metamórfica** (probar sin saber la respuesta correcta, usando relaciones del tipo «si duplico la cantidad, el costo se duplica»); **predicción conforme (conformal prediction)** (método estadístico para dar rangos con una cobertura garantizada, p. ej. 90 %).

### Herramientas y bases consultadas

WebSearch general; WebFetch sobre las páginas y PDF citados (resumidas por un modelo pequeño: las citas son paráfrasis; cuando el PDF salió ilegible lo extraje yo con `pdftotext` y lo leí); API de Crossref (metadatos y resúmenes de DOI); API de arXiv (resúmenes); API de Semantic Scholar y Unpaywall y Europe PMC (para Abdelsalam). No consulté Scopus, Web of Science, IEEE Xplore ni ACM Digital Library con cuenta (solo lo visible sin cuenta).

### Consultas declaradas (todas 2026-10-22)

| # | Consulta exacta (abreviada solo si es muy larga) | Base | Resultado |
|---|---|---|---|
| 1 | `Abdelsalam "AI-Driven Automation of Construction Cost Estimation: Integrating BIM with LLMs" Buildings 2026` | WebSearch | No devolvió el artículo; sí Ghimire, Wu 2026, Jafary 2026 |
| 2 | Crossref `10.3390/buildings16030485`; Semantic Scholar `DOI:10.3390/buildings16030485`; Europe PMC `DOI:10.3390/buildings16030485`; Unpaywall | APIs | Metadatos y resumen: V. Texto completo: solo MDPI (403). Europe PMC: 0 resultados |
| 3 | `Model Context Protocol Revit cost estimation Craftsman National Building Cost Manual 187 elements LLM validation extended cost tolerance` | WebSearch | Nada que confirme guardas/tolerancia |
| 4 | `units of measure spreadsheets dimension inference unit checking error detection` | WebSearch | Chambers-Erwig, Williams et al. |
| 5 | `LLM construction cost estimation hallucination numerical systematic review 2025` | WebSearch | Sin revisión sistemática de alucinación; sí Jafary 2026, CEQuest |
| 6 | `EuSpRIG spreadsheet error taxonomy Panko research summary error rates field audits` | WebSearch | Panko, Aurigemma |
| 7 | `ExceLint spreadsheet static analysis find formula errors Berger Zorn Curtsinger` | WebSearch | ExceLint (OOPSLA 2018) |
| 8 | `LLM spreadsheet error detection benchmark injected errors formula bugs` | WebSearch | FLARE, MBABench, reparación de fórmulas |
| 9 | `UCUM Unified Code for Units of Measure QUDT Ontology of units of Measure OM comparison` | WebSearch | OM, QUDT, UCUM |
| 10 | `units of measure type system Kennedy "Types for units-of-measure" F# Pint Frink dimensional analysis software engineering study unit errors` | WebSearch | Kennedy, Danish et al. 2024 |
| 11 | `GAEB DA XML 3.3 Datenaustausch Leistungsverzeichnis Kostenanschlag XML schema digital signature OR Signatur` | WebSearch | Solo librerías; luego WebFetch a gaeb.de |
| 12 | `buildingSMART IFC4.3 IfcCostItem IfcCostSchedule IfcCostValue documentation` | WebSearch | Resúmenes de las páginas oficiales (las páginas dieron 403 al abrirlas) |
| 13 | `ISO 19650 information container common data environment suitability status revision audit trail digital signature` | WebSearch | Solo guías de proveedores |
| 14 | `W3C PROV-O provenance construction BIM cost estimation data provenance` | WebSearch | PROV-O sí; nada de PROV en costos de construcción |
| 15 | `blockchain construction industry critical review systematic literature review hype limitations pilot implementations` | WebSearch | Revisiones (Celik 2024 y otras) |
| 16 | `Rekor transparency log Sigstore Merkle tree inclusion proof signed tree head paper "Sigstore: Software Signing for Everybody"` | WebSearch | Fuentes secundarias; artículo CCS 2022 por Crossref |
| 17 | `in-toto attestation framework supply chain layout functionary signed links SLSA provenance specification` | WebSearch | Resúmenes de terceros; luego USENIX y SLSA directos |
| 18 | `Open Contracting Data Standard OCDS amendments contract modification price change audit open data procurement red flags Latin America` | WebSearch | Blog de OCP (solo resumen) |
| 19 | `open dataset construction unit price analysis composições SINAPI Caixa composições de custos unitários dados abertos` | WebSearch | SINAPI como referencia legal brasileña |
| 20 | `LLM bill of quantities generation validation construction arXiv 2025 quantity takeoff language model errors benchmark` | WebSearch | Sin benchmark de BoQ |
| 21 | `neuro-symbolic LLM verifier engineering calculation deterministic checker civil engineering code compliance 2025 arXiv` | WebSearch | Nada de ingeniería civil |
| 22 | `price adjustment formula public works contracts escalation index polynomial formula Latin America Colombia Chile Peru fórmula polinómica reajuste software estudio` | WebSearch | Perú, Chile; sin software |
| 23 | `IFC file digital signature hash integrity buildingSMART "IfcOwnerHistory" OR "digital signature" BIM model authenticity tamper` | WebSearch | **Hallazgo**: Fakour et al., foro buildingSMART |
| 24 | `World Bank standard bidding documents price adjustment formula Pn = a + b Lc/Lo + c Mc/Mo fixed element non-adjustable` | WebSearch | Estructura FIDIC por terceros |
| 25 | `verifiable credentials OR blockchain BIM construction information integrity timestamp RFC 3161 contract documents evidence admissibility` | WebSearch | Solo blogs de evidencia digital |
| 26 | `buildingSMART Information Delivery Specification IDS 1.0 standard ifctester BCF 3.0 COBie` | WebSearch | Solo listados de implementaciones |
| 27 | `LLM conformal prediction calibration uncertainty numeric estimation engineering OR construction "conformal" large language model` | WebSearch | Sin aplicación a construcción |
| 28 | `preregistration AsPredicted OSF registered report evaluation LLM benchmark pre-registered study software engineering` | WebSearch | Thomas 2026, Panossian 2026, Bett 2026 |
| 29 | `mutation testing LLM-based error detection fault injection benchmark documents "injected errors" ...` | WebSearch | FLAWS, DSDBench, Tricky2 |
| 30 | `detecting unbalanced bids construction mathematically unbalanced bid detection method Benford's law bill of quantities fraud detection public works` | WebSearch | Polat/Gul et al. |
| 31 | `RICS NRM1 new rules of measurement ...; ISO 12006-2 CCI ...; CPIC Canada; Uniclass 2015` | WebSearch | NRM1 e ISO 12006-2 sí; CCI/CPIC/Uniclass no |
| 32 | `ISO 21597-1 ICDD information container for linked document delivery ...` | WebSearch | Ficha del estándar |
| 33 | `ISO 12006-2:2015 ...; CCI Construction Classification International ...` | WebSearch | Sin CCI |
| 34 | `FDA 21 CFR Part 11 audit trail ALCOA+ data integrity ...` | WebSearch | Solo terciarias |
| 35 | `arXiv FLAWS benchmark LLM detect claim-invalidating errors ...` | WebSearch | FLAWS (arXiv 2511.21843) |
| 36 | Crossref `query.bibliographic` para Sigstore, Celik, Williams, Chambers, ExceLint, Kennedy, Hamledari, Rijgersberg, Jafary, RFC 6962/9162, conformal, SelfCheckGPT, Ji, QuickCheck, Chen, Jia-Harman, Stark, Polat, Gul | Crossref | Metadatos confirmados (marcados abajo) |

## 2. Bloque 1: LLM e IA generativa en costos, APU, cuantificación y verificación (2021–2026)

### 2.1 Qué dice la literatura

| Trabajo | Tipo | Qué prueba | Marca | Lección para Sílice |
|---|---|---|---|---|
| Abdelsalam, Ashmawi, Nguyen (2026-01-24). *AI-Driven Automation of Construction Cost Estimation: Integrating BIM with Large Language Models*. Buildings 16(3):485. DOI 10.3390/buildings16030485, https://www.mdpi.com/2075-5309/16/3/485 (CC BY) | Artículo de revista | LLM conectado a Revit por MCP (protocolo que deja al LLM llamar herramientas); cantidades de BIM, emparejadas con el *Craftsman National Building Cost Manual 2025* y modificadores por código postal; caso eléctrico de 187 elementos; tiempo de 2,5–3,5 h manual a ~42 s; USD 13.945,81, diferencia de 5,1 % con la estimación manual | Metadatos, resumen y licencia: **V** (Crossref y Semantic Scholar). Texto completo: **no abierto** (403). Guardas deterministas: **NE/I** | Es la comparación natural («el LLM acierta a ~5 %») pero la validación que reportan es contra la estimación manual, **no** contra una verificación de reglas. Sílice puede decir: «medimos qué errores se escapan, no cuánto se parece al manual». |
| Wu, Wang, Liu (2025). *CEQuest*. arXiv:2508.16081 | Preprint | Banco de preguntas para LLM en estimación | V (08-10) | Solo mide respuestas. |
| Ghimire, Kim, Stentz, Roy (2026). *Modular CoT…* Buildings 16(2):396. DOI 10.3390/buildings16020396 | Revista | Cadena de razonamiento sube confianza de 64 % a 84 % | V (Crossref) | Métricas de texto, no de errores sembrados. |
| Borkowski y Buniewicz (2026). SSRN, DOI 10.2139/ssrn.6805069 | Preprint | LLM mapea IFC a catálogo y calcula; admiten que «expert monitoring remains essential» | V (Crossref) | Confirma que la verificación queda a una persona. |
| Jafary, Shojaei, Rajabifard (2026-04-16). *AI and ML in BIM-based construction cost estimation: a systematic review*. Geo-spatial Information Science. DOI 10.1080/10095020.2026.2651578 | Revista | Revisión sistemática de 77 artículos | Título, fecha: V (Crossref). «77 artículos»: I (resumen del buscador) | Cita útil para decir «las revisiones no destacan verificación determinista»; **no la leí**. |
| Jafary et al. (2025). *AI-augmented construction cost estimation: an ensemble NLP model to align quantity take-off…* Int. J. Construction Management. DOI 10.1080/15623599.2025.2558070 | Revista | Alinea cantidades con partidas | Solo título/metadatos (Crossref): I | Mismo problema de emparejar partidas que Abdelsalam. |
| Castagnone y Nitti (2026). *SYNAPSE*. Buildings 16(534) | Revista | LLM delega operaciones críticas a algoritmos deterministas (estructuras) | V (08-10) | Misma arquitectura «proponer/verificar». |
| Cobbe et al. (2021). *Training Verifiers to Solve Math Word Problems*. arXiv:2110.14168 | Preprint | Entrenar un verificador que elige entre soluciones mejora el resultado; introduce GSM8K | Resumen: V (arXiv) | Fundamento clásico de «proponer y verificar», pero con verificador **aprendido**, no de reglas. |
| Kambhampati et al. (2024). *LLMs Can't Plan, But Can Help Planning in LLM-Modulo Frameworks*. arXiv:2402.01817 | Preprint | Posición: el LLM genera candidatos y críticos externos (verificadores) los validan y devuelven la crítica | Resumen: V (arXiv). Detalles del bucle: I | Es el nombre académico de lo que hace Sílice. Se puede citar para justificar la arquitectura. |
| Huang et al. (2023). *LLMs Cannot Self-Correct Reasoning Yet*. arXiv:2310.01798 | Preprint | Examina la autocorrección sin ayuda externa | Inicio del resumen: V. Conclusión (que sin retroalimentación externa no mejora): I | Justifica que el revisor sea **externo y determinista** y no otro LLM. |
| Gao et al. (2022). *PAL: Program-aided Language Models*. arXiv:2211.10435 | Preprint (ICML 2023 según mi memoria; no verificado) | El LLM escribe programa, un intérprete calcula | Resumen: V (arXiv) | Respalda «la IA propone entradas, el núcleo calcula». |
| Ji et al. (2023). *Survey of Hallucination in Natural Language Generation*. ACM Computing Surveys. DOI 10.1145/3571730 | Revista | Encuesta de alucinación | Metadatos: V (Crossref). Contenido: no leído | Marco conceptual (alucinación intrínseca vs extrínseca) para la tesis. |
| Manakul, Liusie, Gales (2023). *SelfCheckGPT*. EMNLP. DOI 10.18653/v1/2023.emnlp-main.557 | Actas arbitradas | Detecta alucinaciones por consistencia entre muestras, sin acceso interno | Metadatos: V (Crossref) | Alternativa barata a un verificador de reglas cuando no hay regla; no la leí. |

### 2.2 Abdelsalam 2026: qué intenté y qué queda

Intenté: Crossref, Semantic Scholar (API), Europe PMC (0 resultados: no está en PMC), Unpaywall (solo la copia del editor), búsqueda de la descripción por otras palabras, descarga directa con `curl` (403), OUCI y CORE (403). **No existe copia abierta fuera de MDPI** que yo pueda alcanzar; tampoco preprint. Semantic Scholar lista 7 trabajos que lo citan, pero sin frases de contexto, y solo vi sus títulos (incluyen, como I, «A Multimodal Model- and Retrieval-Guided Framework for BIM Model Cost Estimation», Buildings 2026, y «An openBIM-Based Integrated Process for Quantity Take-Off and Schematic Cost Estimation…», Buildings 2026).

**Conclusión honesta**: el resumen oficial no menciona validación de esquema ni la tolerancia de ±0,01 USD que el primer informe atribuyó a un resumen del buscador. No pude reproducir esa afirmación con ninguna fuente. Debe tratarse como **NO CONFIRMADA** hasta que Eugenio o el tutor abran el PDF (es acceso abierto, CC BY: basta abrir https://www.mdpi.com/2075-5309/16/3/485 en un navegador).

### 2.3 Lo que NO existe (en lo buscado)

- **Revisión sistemática de alucinación numérica de LLM en estimación de costos de construcción**: NE (consulta 5). Lo más cercano son las revisiones de IA/ML en estimación BIM (Jafary 2026; una de ECPPM/CIB W78 2025 con 75 publicaciones, I).
- **Benchmark público de APU/BoQ con errores o verdad de terreno**: NE (consulta 20). Hay un estudio de LLM «grabando» partidas de libros de medición (tesis de maestría de la Univ. de Liubliana, I) y artículos de GPT en construcción (Prieto et al. 2023, arXiv:2305.18997, I).
- **Datasets públicos de costos**: la referencia más cercana a un banco abierto de composiciones es **SINAPI** de Brasil (Caixa/IBGE), que por el Decreto 7.983/2013 es la referencia legal de obras con fondos federales (I; no abrí el sitio de Caixa ni verifiqué licencia o formato). Es candidato para una **evaluación con datos reales sin problema de confidencialidad**, pero con precios de otro país.
- **Verificación neurosimbólica en ingeniería civil**: NE más allá de SYNAPSE. Resultados recientes de neurosimbólico son de matemática y software (SymCode, arXiv:2510.25975; VeriBMC, I).

## 3. Bloque 2: auditoría y errores en hojas de cálculo

### 3.1 Taxonomía y tasas (base clásica)

| Fuente | Dato | Marca |
|---|---|---|
| Aurigemma y Panko (2010). *The Detection of Human Spreadsheet Errors by Humans versus Inspection (Auditing) Software*. EuSpRIG 2010, arXiv:1009.2785 | Con errores **humanos reales** (no sembrados) la inspección humana halló **54 de 97 (56 %)**, «similar a los estudios con errores sembrados». «Excel Error Check y Spreadsheet Professional fueron casi inútiles» para errores humanos naturales. Menciona que los desarrolladores dejan 2–5 % de errores por fórmula y que la inspección con entrenamiento halla 50–80 % de los errores sembrados. Resume el estudio de Anderson (2004): 15 errores sembrados, **humanos 37 % vs 11 herramientas 27 %**, con diferencias fuertes por tipo; y que la eficacia de las marcas de Excel varió de 0 % a 82 % según el error | **V** (leí el PDF) |
| Panko (2008–2010), EuSpRIG; 0802.3457; 0809.3613; 1009.2775 | Auditorías de campo: errores en 24 % de 367 hojas (siete auditorías) y en ≥ 86 % en las posteriores a 1997; Panko–Halverson 1996 taxonomía; Panko y Aurigemma 2010: errores de **planificación** vs **ejecución** | I (resúmenes del buscador) |
| Thorne (2025). *LLMs for Spreadsheets… FLARE*. EuSpRIG 2025 / arXiv:2506.17330 | Ver §3.2 | **V** (leí el PDF) |

**Lección**: dos hechos verificados sirven a la tesis. (1) La inspección humana de hojas está por **debajo del 60 %**, así que un auditor determinista no necesita ser perfecto para aportar. (2) Las herramientas genéricas funcionaron mal con errores naturales, así que **comparar el auditor L1–L9 contra Excel Error Check y contra una revisión humana** es un diseño con precedente (Anderson 2004; Aurigemma-Panko 2010). Panko y Sprague (1998) usaron una tarea de modelo de costos de una pared («Wall Task», citada en FLARE); no la leí, pero es un caso con sabor de presupuesto que puede servir de referencia externa (I).

### 3.2 FLARE: lo que el primer informe no pudo abrir

Thorne, S. (2025). *Large Language Models for Spreadsheets: Benchmarking Progress and Evaluating Performance with FLARE*. Actas EuSpRIG 2025 (ISBN 978-1-905404-60-5), arXiv:2506.17330, https://arxiv.org/abs/2506.17330. **V.**

- Tarea «Computer Chip Factory»: **una** hoja de pérdidas y ganancias con **12 errores sembrados** de tres clases: **mecánicos** (datos de entrada inconsistentes, p. ej. precio unitario 50 en vez de 500, «Decemeber»), **lógicos** (referencias o costo de ventas mal calculado) y de **omisión** (fórmulas que olvidan costos fijos).
- **20 LLM**: Gemini 2.5 Pro halló 12/12; ChatGPT 4.5 y o3 mini high 11/12; Claude, GROK3, ChatGPT 4 legacy 10/12; los peores 2–4/12 (ChatGPT 4o mini 2/12).
- Los errores **lógicos** se detectan bien; los **mecánicos** (valores atípicos, ortografía) y de **omisión** se pierden.
- Tarea «Triángulo»: 4 errores de fórmula (con rangos con nombre); cada modelo podía sumar hasta 8 puntos (detectar y corregir). Observación: ningún modelo detectó ni corrigió los errores sutiles del operador lógico (texto del propio artículo).
- Límite: **una hoja, un autor, sin repetición**. Es ilustrativo, no estadístico. Los prompts están en un Drive del autor.

**Lecciones**: (a) la clasificación mecánico/lógico/omisión se puede mapear a E1–E8; (b) «los LLM fallan en valores atípicos» es justo donde un auditor determinista (R de rango, L de consistencia) es complementario; (c) el protocolo de Sílice (n tareas × semillas) es **más fuerte** que FLARE: se puede decir sin exagerar.

### 3.3 Herramientas de análisis de hojas

| Herramienta | Qué hace | Marca | Transferible |
|---|---|---|---|
| **ExceLint** (Barowy, Berger, Zorn, OOPSLA 2018, DOI 10.1145/3276518) | Análisis estático que marca fórmulas que «rompen» las regiones rectangulares vecinas (teoría de la información); 70 hojas, mediana de 8 s por hoja; complemento de Excel; repositorio archivado en 2021 | **V** (resumen Crossref) | Idea: detectar la fórmula **disonante** dentro de un bloque de filas iguales. Sílice (L1–L9) ya tiene reglas por causa; ExceLint es una regla **estadística** de «no se parece a su vecina». Útil para libros ajenos con la fila copiada y editada. |
| **CheckCell** (OOPSLA 2014) | Depuración de **datos** en hojas (errores tipográficos) | I (página de SPLASH) | Detección de datos atípicos. |
| **Melford** (Singh, Livshits, Zorn, MSR 2017) | Redes neuronales para hallar errores de hoja | Solo la búsqueda de Crossref no lo devolvió; I | Aprendido: no es determinista. |
| **Dimension inference / XeLda / UCheck** (Chambers y Erwig 2008–2010; Abraham y Erwig) | Ver §4 | V parcial | Idea principal de §4. |
| **XLAnalyst** | Pedido por Eugenio; **no encontré su ficha** (no la busqué por separado más allá de las consultas 4–8) | **NE** | — |
| **Excel formula repair** (arXiv:2508.11715) | Banco de 618 muestras para **reparar** errores de ejecución de fórmulas con LLM | Título/resumen del buscador: I | No es detección de errores sembrados. |
| **MBABench** (arXiv:2605.22664) | Evalúa agentes de LLM en hojas financieras; valida su juez con variantes con errores inyectados | I | Muestra siembra de errores como técnica. |

**Presupuestos de obra específicamente**: **NE** un trabajo de detección de errores propio de libros de presupuesto (coincide con el primer informe; consultas 6–8).

## 4. Bloque 3: análisis dimensional, tipos de unidades y APU

### 4.1 En hojas de cálculo (lo más pertinente)

- **Chambers y Erwig (2009).** *Automatic detection of dimension errors in spreadsheets*. J. Visual Languages & Computing, DOI 10.1016/j.jvlc.2009.04.002 (**V**, leí el PDF; antes, VL/HCC 2008, DOI 10.1109/vlhcc.2008.4639072). Infiere la **dimensión** (longitud, tiempo, moneda) de las celdas a partir de las etiquetas (encabezados) y la propaga por las fórmulas. En 40 hojas del corpus EUSES halló **21 errores de dimensión en 17 hojas (42,5 %)**, **3 falsos positivos y 0 falsos negativos** según su revisión manual; 18 errores distintos, 105 ocurrencias por copia. Las falsas alarmas vinieron del análisis de etiquetas demasiado agresivo. Aviso: su corpus tenía pocas hojas con dimensiones (muchas de calificaciones).
- **Williams, Negreanu, Gordon, Sarkar (2020).** *Understanding and Inferring Units in Spreadsheets*. IEEE VL/HCC, DOI 10.1109/vl/hcc50065.2020.9127254 (**V**, leí el PDF). Infiere la **unidad** (no solo la dimensión) por resolución de restricciones más aprendizaje; «alta precisión, baja recall» de la parte de restricciones; un modelo de palabras sube la recall 30 % con pérdida de precisión. Menciona que XeLda exige anotar **cada celda numérica** con su unidad.
- **Lección para Sílice**: en un APU las unidades están **estructuradas** (el rendimiento «m2/día», el precio «Bs/m2», la cantidad «m2»). No hace falta aprendizaje: se puede escribir una **regla de dimensión** determinista («precio × cantidad = moneda»; «cantidad/rendimiento = días»; «no sumar Bs con USD») y medir su detección con errores sembrados. Eso sería una **regla nueva en el catálogo (no existe en las L1–L9 que describe el primer informe)**. Es mi propuesta, no un hallazgo.

### 4.2 Sistemas de tipos y bibliotecas de unidades

| Herramienta | Qué es | Marca | Nota |
|---|---|---|---|
| **Kennedy**: *Types for Units-of-Measure: Theory and Practice* (2010), DOI 10.1007/978-3-642-17685-2_8; en F# desde 2008 (DOI 10.1145/1411304.1411305) | El compilador rechaza sumar metros con segundos; las unidades se borran en ejecución | Metadatos: V (Crossref). Detalles: I (diapositivas) | Referencia teórica de «los errores de unidad se atrapan antes de correr». |
| Danish, Orchard, Rice (2024). *Incremental units-of-measure verification*. arXiv:2406.02174 | Verificación de unidades en Fortran con anotaciones incrementales; observa que la verificación de unidades **sigue siendo rara en computación científica** | V (resumen arXiv) | Respalda decir que casi nadie verifica unidades en software real. |
| **Pint** (Python) | Magnitudes con unidades, conversión, extensión a pandas e incertidumbre; licencia BSD | V parcial (README en GitHub; la página de docs no listaba funciones) | Candidato directo: Sílice es Python. Ojo: no trae «moneda» como unidad por defecto (es mi inferencia; no la probé). |
| **Frink** (Alan Eliasen) | Lenguaje de cálculo físico; **moneda como dimensión** (USD) con tipos de cambio en vivo o archivo estático | V (página oficial) | La idea «moneda es una dimensión» es la que Sílice necesita para impedir sumar Bs y USD. |
| **UCUM** (v2.2, 2024-06-17; Regenstrief Institute) | Código para escribir unidades de forma inequívoca entre máquinas; distingue mayúsculas | V (página oficial). Que no cubra moneda: la página no la menciona | Útil para **serializar** unidades en el paquete. |
| **QUDT** y **OM** (Rijgersberg, van Assem, Top, *Ontology of units of measure and related concepts*, Semantic Web, 2013, DOI 10.3233/sw-2012-0069) | Ontologías (vocabularios formales) de magnitudes y unidades; OM busca integrar y verificar datos cuantitativos | Metadatos: V; comparación: I | Solo si se quiere exportar semántica (RDF). |

### 4.3 Específicamente APU/presupuestos

**NE** un trabajo que aplique sistemas de tipos o verificación de unidades a APU o presupuestos de obra (consultas 4 y 10). No se debe afirmar «novedad» sin cuidado: solo «no lo encontré».

## 5. Bloque 4: procedencia, estándares de intercambio de costos y «paquete verificable»

### 5.1 Procedencia (W3C PROV)

- **PROV** es la familia de la W3C para describir quién (agente) hizo qué (actividad) sobre qué dato (entidad). Cuatro Recomendaciones del **2013-04-30**: PROV-DM (modelo), PROV-N (notación), **PROV-O** (ontología OWL/RDF) y PROV-CONSTRAINTS. **V** (https://www.w3.org/TR/prov-overview/).
- **PROV en BIM o costos**: **NE** (consulta 14). Solo apareció «O2E2» (framework de estimación en BIM, no menciona procedencia; I).
- **Lección**: la procedencia por cifra de Sílice (origen: plano, DXF, IFC, supuesto, IA) se puede **exportar** como PROV-O (JSON-LD) con una correspondencia sencilla: cifra = *Entity*; cálculo/importación = *Activity*; usuario o IA = *Agent*; «wasDerivedFrom» = origen. Es una exportación, no un cambio de núcleo. La correspondencia es mi inferencia, no una fuente.

### 5.2 Estándares de intercambio de costos

| Estándar | Qué es / qué vi | ¿Define huella, firma o verificación por terceros? | Marca |
|---|---|---|---|
| **GAEB DA XML** (Alemania) | Fases X80–X89 (X81 descripción, X82 estimación de costos, X83 solicitud de oferta, X84 oferta, X86 adjudicación, X89 factura); versiones 3.1, 3.2 y 3.3 (2021 y 2023) | **No**: la página oficial de gaeb.de no menciona firma ni hash ni validación; las librerías (Rust/PHP) solo validan contra XSD. (La firma electrónica de la oferta se hace en la plataforma de licitación, no en el archivo: afirmación mía, sin fuente) | V (página oficial); resto I |
| **IFC 4.3: IfcCostItem, IfcCostSchedule, IfcCostValue** (buildingSMART) | Partida de costo con valores (unitario/total) y cantidades; el cronograma de costos agrupa partidas (p. ej. estimación); anidación con suma por categoría | No vi atributos de procedencia ni firma | I (resúmenes del buscador de las páginas oficiales; las páginas dieron 403) |
| **IDS 1.0** (buildingSMART) | Estándar abierto desde 2024-06-01 (según el primer informe) para exigir datos en un IFC; hay implementaciones (xBIM IDS Validator, I) | No es de integridad, es de **requisitos** | I aquí (V en el primer informe) |
| **BCF 3.0, COBie** | Solo vi listados de herramientas | — | I |
| **ISO 19650** (gestión de información BIM) | Estados de contenedor (en curso, compartido, publicado, archivado) e **idoneidad (suitability)**; control de revisiones | Las guías de proveedores **no mencionan firma digital**; un proveedor dice que cumplirla es propiedad de los procesos | I (solo proveedores; el texto de la norma no lo abrí) |
| **ISO 12006-2:2015** | Marco para construir sistemas de clasificación, no una clasificación | — | I (fichas de venta) |
| **NRM1 (RICS)** | Orden de estimación de costos y plan de costos; 3.ª edición oct. 2021, vigente desde 2021-12-01 | — | I |
| **CCI, Uniclass, MasterFormat/Uniformat, CPIC** | No pude confirmar nada | — | **NE** en esta sesión |
| **5D BIM** | Costos ligados al modelo; ver la revisión de Jafary 2026 | — | I (solo título) |
| **ISO 21597-1 (ICDD)** | Contenedor abierto para intercambiar archivos heterogéneos con **enlaces entre documentos**; uso listado: paquete de licitación y control de versiones entre socios; confirmada en 2025 | Lo que leí **no menciona firma** | I (fichas) |

**¿Existe algo como un «paquete verificable» en estos estándares?** En lo que abrí, **no para presupuestos**. Lo más parecido y su límite:

- **ICDD (ISO 21597)**: contenedor con enlaces, pero la integridad criptográfica no aparece (I).
- **ARINC 827 (EDS Crate), ARINC 835 (firmas de software cargable)** y **PDF/A-3 con archivos incrustados**: contenedores usados en aeronáutica y archivo; los menciona Fakour y Poirier (2024) como soluciones basadas en «archivo con memoria de cubierta», que **no soportan cofirma ni avales** entre varios autores. No los abrí (I).
- **BagIt (RFC 8493)**: manifiestos con SHA-256/512 por archivo; el propio RFC dice que **no está diseñado para resistir ataques activos** y deja la firma fuera. **V.**
- **RO-Crate 1.2 (2025-06-04; hay 1.3)**: paquete de investigación con `ro-crate-metadata.json` (JSON-LD) y sección de procedencia; en lo que leí **no menciona sumas de verificación ni firmas**. **V** (parcial).
- **C2PA 2.2** (mayo 2025): para contenido multimedia; ver §6.

### 5.3 Antecedente directo y crítico: firma digital en IFC

Este es el hallazgo que más cambia el primer estudio.

- **Fakour, Jaud y Poirier (2025).** *Exploring the Possibility of Integrating Digital Signatures into IFC-Based Built Asset Information Models to Achieve Authentication and Data Integrity Verification at the Object-Level*. EC³ 2025. DOI 10.35490/EC3.2025.332 (https://ec-3.org/publication/ec32025_332/). Propone usar una estructura existente del esquema IFC como contenedor de firmas, para firmar cada objeto. **V** del resumen. Actas de congreso.
- **Fakour y Poirier (2024).** *Exploring the digital authentication of built asset information models at the object level*. CIB W78, Marrakech, 1–3 oct. 2024 (paper 40, https://eres.scix.net/pdfs/w78-2024-paper_40.pdf). **V** (leí el PDF). Puntos que importan: (i) las soluciones basadas en memorando/contenedor soportan autenticación **de archivo**, no cofirma ni «avales» entre varios autores; (ii) compara firma digital con blockchain y concluye que la firma es **más prometedora** para construcción por los requisitos legales de **validación a largo plazo**, la complejidad y el mantenimiento; (iii) advierte: «las firmas digitales no crean un ecosistema a prueba de alteración: permiten una **foto del modelo en una fecha y hora** para detectar modificaciones posteriores». Lo escribe como análisis del esquema, no como sistema funcionando («destacan los retos que existen en la estructura IFC»).
- **Foro buildingSMART, «Ensuring IFC Data Integrity» (19–22 jun 2023)**, https://forums.buildingsmart.org/t/ensuring-ifc-data-integrity/4809. **V.** Usuarios piden integridad tras archivos IFC modificados sin aviso; un participante señala que una suma de verificación protege el transporte y no la manipulación, y propone firma de clave pública; se propone discutirlo en una reunión técnica. Es discusión, no estándar.
- Hay además un hilo de patentes y tesis (tesis de maestría ÉTS de Fakour; el sistema de búsqueda lo señaló, no la abrí por separado; el PDF espace.etsmtl.ca/3710 dio error de certificado): I.

**Efecto sobre la afirmación A del primer estudio**: sigue sin encontrarse un sistema que firme **presupuestos** con auditoría y dictamen, pero la **idea** de firmar activos BIM (por objeto, con cofirma y avales) ya está planteada en la literatura y en buildingSMART. Conviene escribir: «Sílice lleva al presupuesto una línea de trabajo que la literatura de BIM propone para modelos, con firma en vez de blockchain (justificación: Fakour y Poirier 2024)». El «dictamen de un segundo rol» de Sílice coincide con la necesidad de **cofirma y aval** (*vouching*) que Fakour y Poirier dicen que los contenedores no cubren.

## 6. Bloque 5: integridad y atestación verificable de artefactos

Lo central: cada una de estas piezas **prueba una cosa y NO otra**. Esa frontera debe estar en el modelo de amenazas de Sílice.

| Pieza | Qué es, año | Qué prueba | Qué NO prueba | Marca |
|---|---|---|---|---|
| **RFC 3161** (sellado de tiempo, 2001) | Un tercero (TSA) firma la huella de un dato junto con la hora; token CMS | Que esa huella **existía a esa hora o antes** | El contenido, **quién lo pidió** (la solicitud no identifica al peticionario), ni validez indefinida (la clave de la TSA caduca; se recomienda re-sellar) | **V** (leí el RFC) |
| **OpenTimestamps** | Sellado anclado a Bitcoin con servidores de calendario gratuitos; archivos `.ots` | Que el dato existía antes de cierto momento | Autoría. Si la verificación puede ser offline: no consta en la página | **V** (página oficial), parcial |
| **Certificate Transparency** RFC 6962 (2013) y RFC 9162 (v2.0, 2021) | Registros públicos de solo-añadir (árboles de Merkle) para certificados, con pruebas de inclusión y consistencia | Que un certificado fue registrado | — | Metadatos: V (Crossref). Contenido: I |
| **Sigstore / Rekor** (Newman, Meyers, Torres-Arias, ACM CCS 2022, DOI 10.1145/3548606.3560596) | Firma de software con identidades efímeras y un registro de transparencia Rekor; se puede «grapar» una prueba de inclusión al artefacto y verificarla sin conexión | Que la firma se registró públicamente | Un registro comprometido puede mostrar **vistas distintas a clientes distintos** (split view); se mitiga con «testigos» que cosignan la cabeza del árbol | Artículo: título/DOI V (Crossref). Mecánica: I (terciarias) |
| **in-toto** (Torres-Arias et al., USENIX Security 2019, pp. 1393–1410) | Un *layout* firmado por el dueño del proyecto lista los **pasos** y los **funcionarios autorizados**; cada paso produce un *link* firmado con materiales y productos (con huellas); se puede exigir **umbral** de firmantes | Que cada paso lo hizo quien debía y que lo producido de un paso es lo recibido en el siguiente. Evaluado contra 30 compromisos reales de cadena de suministro | Que lo hecho sea correcto | **V** (resumen oficial USENIX); layout/umbral: I (terciarias) |
| **SLSA Provenance v1.0** | Predicado de in-toto: `buildDefinition`, `resolvedDependencies`, `builder.id`, `subject` (huella) | Qué construyó qué, con qué insumos, en qué plataforma | **No** verifica los parámetros externos (el verificador debe hacerlo) ni garantiza que la lista de dependencias esté completa; la confianza en el constructor es decisión del consumidor | **V** (página oficial; ojo: esa versión figura «retirada», la vigente es la 1.2) |
| **W3C Verifiable Credentials 2.0** (Recomendación, 2025-05-15) | Emisor firma afirmaciones sobre un sujeto; titular las guarda; verificador las comprueba | Autoría e integridad | Textualmente: «la verificabilidad de una credencial **no implica la verdad** de las afirmaciones» | **V** |
| **C2PA 2.2** (mayo 2025) | Manifiesto (afirmaciones + reclamo + firma X.509) con **enlace duro por huella** al activo, lista de confianza de anclas y sello RFC 3161 opcional | Que el manifiesto corresponde al activo, no se alteró y viene de un firmante en la lista | Que las afirmaciones sean ciertas; sin sello de tiempo el manifiesto deja de ser válido cuando caduca o se revoca la credencial | **V** (especificación, hasta donde cabe en la lectura) |
| **«Proof-carrying data/documents»** | Lo busqué en el plan; **no hice una búsqueda específica separada** | — | — | **NE** (no se cubrió) |
| **BagIt RFC 8493** | ver §5.2 | Integridad ante errores | Ataques activos | V |

### 6.1 Lo que se ha probado de verdad y lo que es humo, en blockchain para obra

- Celik et al. (2024), *Unlocking Blockchain in Construction: A Systematic Review of Applications and Barriers*. Buildings 14(6):1600, DOI 10.3390/buildings14061600. Revisión PRISMA de **109** artículos, 23 temas en 8 áreas; subraya inmutabilidad, trazabilidad y los obstáculos de adopción. **V** (resumen Crossref).
- Otras revisiones (una de 2023 de la base WoS/Scopus, una TOE 2010–2025, una de *Automation in Construction* de 2023 con 78 artículos) coinciden, según los resúmenes que vi, en que la investigación es **mayormente conceptual, con pocas pruebas reales** y con obstáculos de integración, pericia y regulación. **I** (no las abrí).
- Hamledari y Fischer (2021), *Construction payment automation using blockchain-enabled smart contracts and robotic reality capture technologies*, Automation in Construction, DOI 10.1016/j.autcon.2021.103926: pagos con contratos inteligentes (V del primer informe y Crossref).
- Cao et al. (2025), órdenes de cambio con blockchain (en el primer informe, V del resumen).
- **Veredicto cuidadoso**: lo «probado» son **prototipos y estudios de caso pequeños** (pagos, órdenes de cambio); lo que **no encontré** es una evaluación en producción a escala ni una validez legal consolidada. «Humo» sería afirmar adopción real: no la vi. La crítica más concreta que leí es la de Fakour y Poirier: validez **a largo plazo**, requisitos legales y complejidad (su opinión de autores, respaldada con citas que no abrí).
- **Evidencia legal de sellos**: solo blogs sobre sellado de tiempo y admisibilidad (I); un blog dice que la regulación eIDAS europea da presunción de integridad y orden cronológico a los registros electrónicos calificados (**no verificado**). En Venezuela, la validez de firma electrónica/sellado: **NE** en esta sesión.

### 6.2 Contratación pública abierta: OCDS

- **OCDS (Open Contracting Data Standard)**: estándar de datos para publicar el ciclo de contratación; lo desarrolla Open Contracting Partnership; la documentación (v1.1.5) tiene licencia Apache 2.0. **V** (https://standard.open-contracting.org/latest/en/), pero la página no cubrió cómo se registran las enmiendas.
- **«Banderas rojas»** con datos OCDS en LatAm: el blog de OCP (2019) y una presentación de 2024 (BAD) listan indicadores como **alto porcentaje de contratos con enmiendas** y **brecha entre el valor adjudicado y el final**; Puerto Rico («Contratos En Ley») marca enmiendas que suben el monto más de 30 %. **I** (solo resúmenes del buscador).
- **Transferible a Sílice (propuesta mía)**: el reajuste y las modificaciones (escalatoria + comprobación directa) podrían **exportarse como datos OCDS** de enmiendas y, a la inversa, el cálculo de «desvío vs. adjudicado» ser una verificación contra el expediente público. No verifiqué si Venezuela publica OCDS: **NE** (consulta 18 apuntó a otros países).

## 7. Bloque 6: evaluación experimental de asistentes de IA

### 7.1 Preregistro y rigor

- **Thomas, Gligoric, Shah (2026-06-26).** *Mitigating LLM-based p-Hacking by Preregistering for the Next LLM*. arXiv:2606.27687 (preprint, **V** del resumen). Proponen preregistrar el experimento y el conjunto de modelos elegibles, y correr el análisis confirmatorio **con el primer modelo elegible lanzado después**. Según el resumen del buscador, el protocolo bloqueó la transferencia de «hacks» en ~73 % de los casos (I): es un filtro, no una cura. **Lección**: para T20, fijar de antemano el conjunto de modelos elegibles y el criterio de «mismo modelo, fecha y parámetros».
- **Panossian (2026-08-10).** Estudio aleatorizado preregistrado sobre traducción teoría-programa con LLM (arXiv:2608.10314, preprint). Según el buscador, **selló su preregistro con RFC 3161 y OpenTimestamps** y obtuvo un resultado nulo reportado sin maquillaje (I; solo vi el resumen). **Lección**: Sílice podría sellar su `congelado.json` con RFC 3161/OpenTimestamps **además de** (o en vez de) OSF/AsPredicted, y se resuelve la objeción «solo huellas en el repo» del primer estudio.
- **Bett et al. (2026-02-10).** Plantilla de *Registered Report* en OSF para experimentos de ingeniería de software, arXiv:2602.09292 (preprint, resumen V). Útil como esqueleto de documento.

### 7.2 Benchmarks con errores sembrados (fuera de construcción)

| Trabajo | Tipo | Qué hace | Marca |
|---|---|---|---|
| FLARE (Thorne 2025) | Actas | 12 errores sembrados en una hoja; ver §3.2 | V |
| FLAWS (Xi, Rao, Payan, Shah, 2025). arXiv:2511.21843 | Preprint | 713 pares artículo-error, errores que invalidan una afirmación insertados con LLM en artículos ICML 2025; mejor modelo (GPT-5) **39,1 %** de identificación con k=10; los autores reconocen que los errores sintéticos pueden no transferirse a errores humanos | I (resumen del buscador; el id arXiv sí lo verifiqué en la búsqueda) |
| DSDBench (Yang et al. 2025), arXiv:2503.22388 | Preprint | Errores inyectados en código de ciencia de datos, 1.117 muestras | Resumen: V |
| Tricky² (Granger et al. 2026), arXiv:2601.18949 | Preprint | Errores de LLM inyectados sobre errores humanos de programas | Resumen: V |
| Reducto, «LLM judges table OCR false positives» | **Blog** de empresa | 538 tablas limpias y 538 corruptas; mide falsas alarmas y detección | I |

**Lección clave**: FLAWS y Tricky² avisan del mismo riesgo para Sílice: **los errores sembrados por una máquina o por el equipo no equivalen a errores humanos reales**. Mitigación: incluir una pequeña muestra de errores **naturales** (como Aurigemma-Panko 2010), declarar que E1–E8 son sintéticos, y reportar también **falsos positivos** (alarmas sobre presupuestos correctos), como hace el estudio de tablas. Esto último falta en la descripción del primer informe (reporta detección, no falsas alarmas).

### 7.3 Pruebas sin oráculo y siembra sistemática (técnicas)

- **Mutation testing**: Jia y Harman (2011), *An Analysis and Survey of the Development of Mutation Testing*, IEEE TSE, DOI 10.1109/tse.2010.62 (metadatos V; no leída). Aplicable al sembrador E1–E8: calcular una **puntuación de mutación** (fracción de mutantes que el auditor «mata») con el mismo vocabulario que usa esa literatura.
- **Pruebas metamórficas**: Chen et al. (2018), *Metamorphic Testing: A Review of Challenges and Opportunities*, ACM Computing Surveys, DOI 10.1145/3143561 (metadatos V). Relaciones aplicables sin saber el «presupuesto correcto»: duplicar todas las cantidades duplica el costo directo; cambiar la moneda y la tasa no cambia el valor equivalente; reordenar partidas no cambia el total.
- **Pruebas por propiedades**: Claessen y Hughes (2000), *QuickCheck*, ICFP, DOI 10.1145/351240.351266 (metadatos V). En Python, la biblioteca equivalente es Hypothesis (no la verifiqué aquí).

### 7.4 Confianza calibrada

- Angelopoulos y Bates (2023). *Conformal Prediction: A Gentle Introduction*. Foundations and Trends in ML, DOI 10.1561/2200000101 (metadatos V).
- Kumar et al. (2023). *Conformal Prediction with LLMs for Multi-Choice Question Answering*. arXiv:2305.18404 (resumen V): la incertidumbre conforme se correlaciona bien con la exactitud y permite filtrar respuestas de baja calidad. Otros trabajos para modelos de caja negra (EMNLP Findings 2024) y TECP (2025): I.
- Aplicación a **estimación numérica en ingeniería/construcción**: **NE**. Idea para Sílice: dar para cada APU propuesto un **rango** de rendimiento o precio con cobertura declarada, usando como calibración el historial de APU del catálogo; y marcar «sin respaldo» lo que caiga fuera. Es una propuesta de investigación futura, no de la tesis actual.

## 8. Bloque 7: reajuste de precios por índices

- **Estructura internacional**: la fórmula FIDIC y la de los bancos multilaterales es `Pn = a + b·(Ln/Lo) + c·(En/Eo) + d·(Mn/Mo)…`, con un componente fijo `a` no ajustable y pesos `b, c, d` por rubro; índices de la fecha base y de la fecha del pago. Fuente: una tesis tailandesa y un artículo indonesio, vía buscador. **I** (no abrí documentos oficiales del BM, FIDIC ni BAD; las guías del BAD sobre ajuste de precios y un resumen TRID sobre «Costs and Benefits of Price Adjustment Clause in FIDIC MDB» salieron en la consulta, I).
- **Perú**: el Decreto Supremo 011-79-VC (1979) limita a **8 monomios** las fórmulas polinómicas y restringe los agrupamientos preliminares. **Layza Mendiola et al. (2024).** *Initial Categorization of Consolidated Indices for Enhancing Price Adjustments in Road Construction Projects for the Year 2021.* LACCEI 2024, DOI 10.18687/LACCEI2024.1.1.100 (**V**, leí el PDF; actas de congreso). Compara tres obras viales; dice que el reajuste polinómico **no concuerda con las variaciones del presupuesto contractual** por deductivos y adicionales; la variable de agrupamiento óptimo correlaciona 0,74; 0,996; 0,905 con los reajustes ejecutados. Cita una tesis de Araujo (2017, PUCP) con una fórmula alternativa (I).
- **Chile**: reajuste transitorio del MOP en 2022 (DS 75) para ~1.423 contratos (I, notas oficiales y prensa).
- **Colombia, Ecuador**: **NE** sustancial; solo un curso de Excel para reajuste polinómico (ESPE, I).
- **Software/estudios de software de reajuste en LatAm**: **NE** (consulta 22), aparte de LuloWin y MaPreX ya vistos en el primer informe.
- **Lecciones transferibles (propuestas mías, con base en los hechos anteriores)**: (a) una regla de **validación de coeficientes** (los pesos más el componente fijo suman 1; ningún peso negativo; los índices base y vigente de la misma serie y moneda); (b) mostrar la **comparación escalatoria vs. comprobación directa** como control cruzado: la discrepancia entre ambas es en sí un indicador (el estudio peruano sugiere que la fórmula puede alejarse del costo real); (c) guardar con cada reajuste **las series de índices y su fecha** como evidencia, porque el estudio peruano muestra que la estructura de la fórmula es discutible. La LCP (arts. 133–134) **sigue sin cotejarse con la Gaceta**.

## 9. Campos adyacentes con ideas «únicas en la construcción»

| Campo | Idea | Qué vi | Marca | Cómo se adoptaría |
|---|---|---|---|---|
| **Licitaciones: ofertas desbalanceadas (*unbalanced bids*)** | Detectar precios unitarios inflados en partidas tempranas y bajos en las tardías, comparando con el estimado del ingeniero y con otros ofertantes | Polat, Turkoglu, Damci (2019), *A Grading System-based Model for Detecting Unbalanced Bids during the Tendering Process*, Periodica Polytechnica Architecture, DOI 10.3311/ppar.12669; y la mejora de 2020 (OTMCJ, DOI 10.2478/otmcj-2020-0004, con Akin) | Títulos/resumen: V (Crossref); contenido: I | Reglas de «PU fuera de banda» frente a la propia base de Sílice. No requiere IA. |
| **Auditorías de elecciones (risk-limiting audits)** | Muestreo estadístico para comprobar un resultado con una confianza declarada | Stark (2008), *Conservative statistical post-election audits*, Annals of Applied Statistics, DOI 10.1214/08-aoas161 | Título: V (Crossref). Contenido: no leído | Elegir cuántas partidas debe revisar a mano el segundo rol para dar una garantía estadística; mi propuesta. |
| **Farmacia/GxP: 21 CFR Part 11, ALCOA+** | Registros electrónicos con huella de auditoría segura, con hora, valor anterior y nuevo, usuario y razón; firma con nombre, fecha y significado | Solo resúmenes de proveedores | I | La «razón» y el «significado de la firma» (por qué firma: preparó, revisó, aprobó) pueden ser campos del dictamen. |
| **Cadena de suministro de software** | Atestaciones, roles autorizados, umbral de firmantes, registros de transparencia | in-toto, SLSA, Sigstore (§6) | V/I | Modelar el flujo «armó → revisó → aprobó» como layout con funcionarios autorizados. |
| **Archivística digital** | Manifiestos con huellas por archivo | BagIt RFC 8493 (V) | V | Estructura simple del `.silice` si no existe ya. |
| **Ciencia abierta** | Paquetes con metadatos de procedencia | RO-Crate 1.2 (V parcial) | V parcial | Metadatos JSON-LD alineados con PROV. |
| **Contratación abierta** | Datos de enmiendas y banderas rojas | OCDS, OCP (§6.2) | I | Exportar enmiendas. |
| **Facturación electrónica con huella encadenada (VeriFactu, España)** | Cadena de huellas de facturas | Mencionada en el primer informe (I) | I | Precedente regulatorio de cadena de huellas; no la volví a abrir. |

## 10. Las 10 ideas/herramientas transferibles más prometedoras

Ordenadas por valor/esfuerzo para la tesis. «Ya lo hace / podría adoptarlo» según el primer informe y la lectura que Sílice permite inferir (no leí el código en esta sesión).

1. **Sellar la huella del paquete (y del protocolo del experimento) con RFC 3161 u OpenTimestamps.** Cierra la brecha de «la cadena la puede reescribir quien tenga la clave»: la hora sellada la da un tercero. Fuentes: RFC 3161 (V, https://datatracker.ietf.org/doc/html/rfc3161); OpenTimestamps (V, https://opentimestamps.org/); uso en un preregistro: arXiv:2608.10314 (I). *Sílice hoy: sí cadena y firma; sellado de tiempo de un tercero: no verificado, pregunta abierta.* Costo bajo; se declara como límite lo que no prueba (RFC 3161: no identifica al peticionario).
2. **Regla de dimensión/unidad para APU y libros de Excel** (precio × cantidad = moneda; cantidad ÷ rendimiento = tiempo; no mezclar Bs y USD). Fuentes: Chambers y Erwig 2009 (V, 17/40 hojas), Williams et al. 2020 (V), Frink (moneda como dimensión, V), Pint (BSD, V parcial). *Podría adoptarlo como regla nueva del catálogo.* Mide su detección con el sembrador.
3. **Modelo de atestación tipo in-toto para el flujo armó→revisó→aprobó:** un *layout* que lista roles autorizados, umbral de firmantes y que el dictamen firme la huella del paquete como `subject`. Fuentes: in-toto USENIX 2019 (V), SLSA v1.0 (V). *Sílice ya tiene el registro del dictamen; adoptaría el vocabulario y el verificador de umbral* (y cerraría la pregunta abierta de que «el mismo usuario arme y dictamine»).
4. **Tres brazos de comparación del auditor L1–L9:** auditor vs. Excel Error Check vs. revisión humana, con errores sembrados y con una muestra pequeña de errores naturales; reportar detección **y falsos positivos**. Fuentes: Aurigemma y Panko 2010 (V), Anderson 2004 (vía Panko, V), FLARE (V), estudio de tablas de Reducto (blog, I).
5. **Pruebas metamórficas y por propiedades para el núcleo y las propuestas de IA** (relaciones de escala, moneda, orden; sin saber la respuesta correcta). Fuentes: Chen et al. 2018 (V metadatos), Claessen y Hughes 2000 (V metadatos). *Complementa los 6048 tests con relaciones que no dependen de oráculos escritos a mano.*
6. **Preregistro sellado y «contra el próximo modelo» para T20.** Fuentes: Thomas, Gligoric, Shah 2026 (V resumen), Bett et al. 2026 (V resumen), Panossian 2026 (I). Define el conjunto de modelos elegibles y la fecha antes de correr.
7. **Bucle LLM-Modulo con medición de «tasa de reparación»:** devolver los hallazgos del auditor al LLM y medir cuántos errores corrige en una segunda pasada, frente a la autocorrección sin ayuda. Fuentes: Kambhampati et al. 2024 (V resumen), Huang et al. 2023 (V parcial, conclusión I), PAL (V resumen). *Sílice ya separa proponer/verificar; esto añadiría un dato medible nuevo.*
8. **Reglas de «precio unitario fuera de banda» inspiradas en detección de ofertas desbalanceadas** y banderas rojas de OCDS (enmiendas, brecha adjudicado/final). Fuentes: Polat et al. 2019 y Gul/Polat et al. 2020 (V metadatos), OCP 2019 (I). *Podría ser un complemento determinista barato, no un aporte central.*
9. **Exportaciones de interoperabilidad:** procedencia como PROV-O (V, W3C), el paquete con manifiesto tipo BagIt/RO-Crate y metadatos (V parcial), y partidas hacia GAEB DA XML o IFC cost (GAEB: V página; IFC: I). Aumenta credibilidad ante revisores sin tocar el núcleo. Prioridad media.
10. **Muestreo estadístico para la revisión del segundo rol** (inspirado en auditorías limitadoras de riesgo): decidir cuántas partidas revisa a mano la persona que dictamina para dar un nivel de confianza declarado. Fuente: Stark 2008 (V título/DOI, contenido no leído). Es la idea más especulativa de la lista; solo como línea futura.

Mención: **validación de coeficientes de la fórmula escalatoria** (pesos + parte fija = 1, series de índices guardadas como evidencia), apoyada en la estructura FIDIC (I) y el estudio peruano (V, LACCEI 2024).

## 11. Lo que NO se pudo verificar

- Texto completo de **Abdelsalam 2026** (403 en MDPI y en espejos; sin copia abierta alternativa). Las guardas deterministas no están confirmadas ni refutadas.
- Páginas oficiales de **buildingSMART** (IfcCostItem, IfcCostValue) dieron 403; su contenido es de resúmenes del buscador. Lo mismo para el artículo de la ÉTS de Fakour (error de certificado) y el JVLC 2010 de Chambers-Erwig (error de certificado; el de 2009 sí).
- **ISO 19650, ISO 12006-2, ISO 21597**: no abrí las normas (de pago); solo fichas y guías de proveedores. **CCI, Uniclass, MasterFormat/Uniformat, CPIC, COBie, BCF**: no pude confirmar nada propio.
- **XLAnalyst**: no encontré ficha. **Melford**: no verificado. **Proof-carrying documents**: no se buscó específicamente.
- **Sigstore, Certificate Transparency, in-toto layout/umbral**: la mecánica salió de resúmenes de terceros (salvo la ficha oficial de in-toto y los RFC por Crossref); no abrí RFC 6962/9162 ni los artículos completos.
- **Panko**: tasas de error de auditorías de campo salen de resúmenes; solo el estudio de 2010 lo leí entero.
- **FLAWS, DSDBench, Tricky²**: leí resúmenes (arXiv API), no los artículos. **Thomas 2026 y Panossian 2026**: resúmenes; la cifra del 73 % y el sellado con RFC 3161/OpenTimestamps vienen del buscador.
- **Blockchain**: no leí las revisiones salvo el resumen de Celik et al.
- **OCDS**: no abrí la referencia de enmiendas; las «banderas rojas» salen de resúmenes.
- **Reajuste**: no abrí documentos del BM/FIDIC/BAD ni ninguna ley latinoamericana; Chile, Perú y la fórmula FIDIC son de buscador (salvo LACCEI 2024). **LCP arts. 133–134 sigue sin cotejarse con la Gaceta.**
- **Pint** y **UCUM**: no probé las bibliotecas; que Pint no trae moneda por defecto es una inferencia mía.
- **Venezuela**: sin repositorios universitarios revisados uno por uno; sin validez legal de firma electrónica/sellado local.
- **No consulté** Scopus, Web of Science, IEEE Xplore ni ACM con cuenta, ni patentes.

## 12. Qué cambia respecto al primer estudio

1. **FLARE sí se pudo abrir**: es el diseño más cercano a «detección de errores sembrados por LLM en hojas». Ahora hay cifras (20 LLM, 12 errores, 2–12 detectados) y una clasificación de errores. Esto refuerza la Candidata B como «medición» y obliga a citar FLARE como antecedente directo y a declarar que Sílice difiere en que **mide un auditor de reglas** y no solo LLM.
2. **Panko ya no es solo indicio**: 56 % de detección humana en errores naturales y «casi inútiles» las herramientas de Excel con errores naturales (leídos). La Candidata C (auditor de libros Excel) gana un diseño de evaluación con precedente (tres brazos) y una taxonomía.
3. **La Candidata A tiene antecedentes y aliados que el primer informe no vio**: firma de modelos IFC por objeto (EC3 2025; CIB W78 2024) y el hilo de buildingSMART 2023. No refutan «no encontré firma de presupuestos», pero conviene reformular el aporte como «llevar al presupuesto, con auditoría, procedencia por cifra y dictamen de segundo rol, una línea que la literatura de BIM propone para modelos». Y dan argumento para elegir **firma sobre blockchain**.
4. **El hueco real del paquete es de *anclaje en el tiempo*, no de firma**: RFC 3161 / OpenTimestamps (idea 1) y la lección de Rekor sobre la vista dividida muestran que una cadena local firmada por el mismo emisor no demuestra *cuándo* se hizo. El primer informe lo tocaba solo como «modelo de amenazas pendiente».
5. **Abdelsalam: se retira la afirmación de las guardas** hasta que alguien lea el PDF. El primer informe la marcaba I; aquí queda **NO CONFIRMADA** tras intentar todas las vías reproducibles.
6. **«Preregistrado»**: hay literatura para sellar el preregistro con sellado de tiempo criptográfico y para fijar el conjunto de modelos elegibles; refuerza la recomendación del primer informe de registrar externamente antes de correr T20.
7. **Nuevo**: falsos positivos como métrica obligatoria; errores naturales como muestra de control (lecciones de FLAWS, Tricky² y Aurigemma-Panko).
8. **Reajuste**: no hay software verificable; la validación de coeficientes y el control cruzado escalatoria/comprobación directa son lo que se puede decir con base (LACCEI 2024, FIDIC por terceros). No cambia que LuloWin ya cubre las polinómicas.
9. **Estándares de costos**: se confirma que **GAEB** y los demás que pude abrir no definen paquete verificable; ICDD es el contenedor más cercano. El primer informe no cubría estos estándares.

## 13. Pendientes para Eugenio y el tutor

1. Abrir el PDF de Abdelsalam (https://www.mdpi.com/2075-5309/16/3/485) y confirmar o desmentir las guardas y la tolerancia de ±0,01 USD.
2. Decidir si el verificador incorpora **sellado de tiempo de un tercero** (RFC 3161 u OpenTimestamps) y si el protocolo del experimento se sella así.
3. Decidir si se añade la **regla de dimensión/unidad** al catálogo (idea 2) y a E1–E8.
4. Añadir **falsos positivos** y una muestra de **errores naturales** al protocolo antes de T20.
5. Cotejar **LCP arts. 133–134** con la Gaceta.
6. Pedir al tutor una lectura de los dos artículos de la ÉTS (EC3 2025 y CIB W78 2024) para decidir cómo posicionar el aporte frente a la firma de modelos BIM.
