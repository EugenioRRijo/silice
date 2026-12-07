# Antecedentes frente a los programas del mercado: ¿qué es único en Sílice?

Estudio hecho el 2026-10-22 (todas las consultas web son de esa fecha). Complementa, sin reemplazar, `antecedentes-reorientacion-2026-10-08.md`. No es una revisión sistemática: es una búsqueda dirigida, con las consultas declaradas, para que Eugenio y su tutor sepan qué pueden afirmar y qué no.

## 0. Respuesta corta para Eugenio

1. **Ninguna función suelta de Sílice es única.** Hay programas que ya generan APU con IA (CoPres, PresconIA, OPUS ai, metroKUBIKO, OneEstimate), uno que dice «auditar APU con IA» (Auditor APU Expert), uno venezolano con fórmulas polinómicas y familias del BCV (LuloWin), uno con Bs/USD y tasa BCV (Plomada), uno con valor ganado (OPUS), y hay literatura de LLM con verificación (Abdelsalam 2026).
2. **Lo que NO encontré en ningún lado** (con las consultas del §4) es la combinación: un presupuesto (hecho por persona, plano, Excel ajeno o IA) que viaja como **paquete con registro encadenado por huellas, firma verificable con la clave registrada y dictamen de un segundo rol**, y que un tercero puede comprobar **sin confiar en quien lo armó**; más una **medición de cuántos errores sembrados detecta el auditor de reglas** con banco y protocolo congelados.
3. «No lo encontré» **no** es «no existe». Casi todos los fabricantes solo tienen páginas comerciales, sin documentación técnica; lo que hay detrás de una demostración o de un manual de pago no lo pude ver.
4. Por eso la afirmación defendible no es «nadie lo hizo», sino «en la búsqueda declarada, ningún antecedente combina X, Y y Z» (ver §6).

## 1. Cómo leer las marcas

- **VERIFICADO (V)**: abrí la página o el registro (Crossref, arXiv, repositorio) y el dato sale de ahí. Aviso importante: para los fabricantes, una página comercial verificada prueba **lo que el fabricante dice**, no que funcione. Lo marco **V-m** (verificado, solo mercadeo). Ninguno de los programas de la matriz tiene documentación técnica pública que yo haya podido abrir.
- **INDICIO (I)**: lo vi en el resumen del buscador, en un tercero (p. ej. un blog competidor) o en una página que no pude abrir completa.
- **NO ENCONTRADO (NE)**: lo busqué en la(s) página(s) citadas y no aparece. No prueba que el programa no lo tenga.
- Las páginas se leyeron con la herramienta WebFetch, que resume la página con un modelo pequeño: las citas son paráfrasis fieles a ese resumen, no copias literales. Antes de citar en la tesis, abrir la página y cotejar.
- Términos técnicos la primera vez: **APU** (análisis de precios unitarios: cuánto cuesta una unidad de obra según materiales, mano de obra y equipo); **LLM** (modelo de lenguaje como los de ChatGPT o Claude); **hash/huella SHA-256** (un número de 64 caracteres calculado a partir de un archivo; si el archivo cambia un solo carácter, la huella cambia por completo); **firma Ed25519** (firma digital: solo quien tiene la clave privada puede producirla y cualquiera con la clave pública puede comprobarla); **valor ganado** (técnica que compara lo planificado, lo ejecutado y lo gastado para medir atraso y sobrecosto); **LCP** (Ley de Contrataciones Públicas); **IDS** (especificación abierta para exigir datos en un modelo IFC).

## 2. Qué hace Sílice de verdad (columna «Sílice»)

Fuente: árbol `.worktrees/s2madm` (rama de trabajo; último commit visto `d390e0f2`), leído el 2026-10-22. Solo lo implementado; no lo planeado. No ejecuté la suite de pruebas: lo que sigue sale de leer el código y los documentos.

| Función | Estado | Evidencia (archivo) |
|---|---|---|
| IA propone | **Implementado** (Claude y modelo local Ollama; herramientas que solo *proponen* datos de entrada) | `asistente/herramientas.py`, `asistente/proveedores/claude.py`, `ollama_local.py`; `asistente/__init__.py` dice «La IA nunca escribe un número final» |
| Validación de lo que propone la IA en 4 capas (esquema, semántica, citas y supuestos, construcción) con catálogo cerrado de causas de rechazo | **Implementado** | `asistente/validacion.py` |
| Auditor determinista de presupuesto (reglas R1…R15) | **Implementado** | `core/verification/` (nombrado en `asistente/experimento/protocolo.json`), `adapters/espacio/reglas.py` |
| Auditoría de libros Excel ajenos (reglas L1–L9, hallazgo con celda de origen, determinista, sin ejecutar fórmulas) | **Implementado** | `adapters/hoja_empresa/reglas.py`, `lector.py`, `perfiles/arenaza.json` |
| Procedencia por cifra (de plano, DXF, IFC, levantamiento, supuesto o IA; regla R8 «origen sin referencia») | **Implementado** | `adapters/espacio/origen.py`, `core/contracts/item_computo.py` (`OrigenTipo`) |
| Responsable humano en cada cambio (se exige fuente y responsable; sellar sin usuario impide confirmar) | **Implementado** | `core/budget/edicion.py` (`_exigir_respaldo`), `core/budget/cadena.py` (`SelladoSinUsuario`) |
| Registro encadenado SHA-256 por versión (contenido, cambios, anexos, eslabón anterior) | **Implementado** | `core/budget/cadena.py`, `core/budget/canonico.py` |
| Paquete `.silice` firmado (Ed25519) y verificador de un tercero con 4 estados (verificado, no verificado, alterado, rechazado); la firma se comprueba con la clave **registrada**, nunca con la que trae el paquete | **Implementado** | `paquete/exportar.py`, `paquete/verificar.py`, `seguridad/firma` |
| Dictamen de un segundo rol atado a la huella del paquete (con marca `revisor_armo`: si quien revisa fue quien lo armó) | **Implementado** como registro; no verifiqué si se **impide** que el mismo usuario arme y dictamine | `paquete/modelo.py` (`paq_dictamen`), `seguridad/permisos.py` |
| Moneda por proyecto (Bs o USD), conversión con tasa BCV | **Implementado** | `core/budget/moneda.py`, `adapters/bcv/tasa.py`; «cada precio guarda moneda, fecha y tasa» es decisión del spec: verificar en `core/catalog/indices.py` antes de afirmarlo en la tesis |
| Reajuste: fórmula escalatoria con índices BCV y comprobación directa, lado a lado | **Implementado**; la fórmula `Vpm=Vo(Km−1)(1−R)` sigue siendo INDICIO y la norma está «a cotejar con la Gaceta» (lo dice el propio código) | `core/budget/reajuste.py`, `adapters/bcv/inpc.py` |
| Valor ganado con desvío por precio y por consumo; valuaciones; recuperación de retrasos | **Implementado** | `core/budget/valor_ganado.py`, `valuaciones.py`, `recuperacion.py` |
| Auditoría de planos al importar (ezdxf con recuperación, IDS/ifctester, coherencia geométrica con shapely) | **Implementado** | `adapters/espacio/planos/auditoria_archivo.py`, `ids.py`, `geometria_plano.py` |
| Banco de tareas, sembrador de errores E1–E8 con semilla fija, congelado con huellas y commit | **Implementado** | `asistente/experimento/banco.py`, `mutaciones.py`, `congelado.py`, `congelado.json` |
| **Experimento con modelos reales (Claude y local)** | **NO hecho** que yo haya podido ver: `protocolo.json` dice `"estado": "borrador"`, fecha de evaluación 2026-10-31, y el protocolo habla de T20 pendiente. Sí existe un resultado «controlado» de solo el auditor sobre mutantes sembrados | `docs/protocolo_asistente.md`, `docs/resultados_asistente_controlado.json` |

**Dos advertencias sobre el experimento (importan para la defensa).**
- `resultados_asistente_controlado.json` muestra detección 24/24 en E2, E4 y E7, **0/24 en E1, E3, E5 y E6** y 2/2 en E8. Las hipótesis de `protocolo.json` esperaban detección en E3 (R9, R10) y E5 (R10) y ninguna en E1 y E6. No sé si el archivo está desactualizado o si hay reglas que no disparan; hay que aclararlo antes de citarlo. Lo honesto es declarar los tipos que el auditor **no** detecta como límite.
- «Protocolo congelado» aquí significa huellas SHA-256 y commit guardados en el repositorio (`congelado.json`), no un **preregistro público** (OSF, AsPredicted). Si se usa la palabra «preregistrado», se debe registrar el protocolo en un sitio externo con fecha antes de correr.

## 3. Productos: qué dice cada fuente

Todas las consultas del 2026-10-22. «Página» = sitio del fabricante.

| Producto | País / tipo | Lo verificado en su página (V-m) | Fuente |
|---|---|---|---|
| **CoPres** | Plataforma en la nube; no se indica país | La IA propone APU «adaptados a la región», sugiere insumos y partidas, «detecta inconsistencias entre cantidades, unidades y descripciones»; historial de quién creó/modificó cada partida; módulo «Control de tiempos» (avance físico vs. programado, alertas). **No menciona**: firma, moneda, reajuste, valor ganado, valuaciones, cómo se valida la salida de la IA | https://sistemacopres.com/ y https://sistemacopres.com/blog/copres-brochure-software-constructoras |
| **Esfera AI** | Miami (Esfera Solutions LLC) | Módulo APU: catálogo de más de 400 ítems y 2.000 materiales editables, APU desde catálogo/Excel/cero. La IA es un **chat que responde preguntas sobre los datos del proyecto**. **No dice** que la IA proponga o revise APU, ni trazabilidad, versiones ni moneda | https://esfera.ai/modulos/apu/ y https://esfera.ai/ (docs.esfera.ai no se abrió) |
| **PresconIA** | LATAM; Venezuela figura entre los países; catálogo precargado solo de Argentina | El asistente (DONNA) arma ítems con APU desde pliegos, planos, IFC o descripción; extrae cantidades de modelos BIM; «detecta inconsistencias y errores potenciales»; precios tomados de la web quedan con fuente y fecha; nada entra al catálogo sin aprobación del usuario; multimoneda. **No describe** auditoría formal ni reajuste | https://www.presconia.com/ |
| **OPUS (Ecosoft, México)** | México | «APU con inteligencia artificial» («lo que no tiene equivalente lo analiza la IA»; «OPUS ai lee el concurso y arma el catálogo»); **valor ganado** «concepto por concepto»; control integral de obra. **No aparece**: multimoneda, escalatorias, bitácora, auditoría, versiones (solo un enlace «Historial de cambios» en Soporte) | https://www.ecosoft.com.mx/ (el PDF `opusv24.pdf` dio 404) |
| **Neodata** | México | Solo vi una ficha de distribuidor: «precios unitarios» y «análisis por obra: monitoreo de costos y rentabilidad». No encontré su sitio oficial. Sin IA, valor ganado, escalatorias ni auditoría en lo que leí | https://multion.com/producto/neodata (distribuidor, INDICIO sobre el fabricante) |
| **metroKUBIKO** | España | Su agente «Laura» elabora presupuestos «con análisis de precios unitarios» y cotiza materiales. **No menciona** mediciones, auditoría, trazabilidad, versiones ni moneda | https://www.metrokubiko.com/ |
| **OneEstimate** | Vende para Venezuela y LATAM | «Describe la actividad y la IA arma el APU completo»; «memorias de cálculo, rendimientos y desgloses que respaldan cada número» (sin explicar verificación); historial automático. **No aparece**: trazabilidad, auditoría, firma, multimoneda ni reajuste. Su artículo sobre Venezuela recomienda hacer los APU en USD y convertir con el BCV al facturar y **no describe cómo se verifica lo que genera la IA**; su comparativa admite que la fiabilidad de la IA «depende de datos locales correctos y de la revisión de un profesional» | https://oneestimate.ai/es/software-presupuestos-construccion , https://oneestimate.ai/es/blog/apu-construccion-venezuela-2026 , https://oneestimate.ai/es/blog/inteligencia-artificial-presupuestos-construccion |
| **LuloWin (Lulo Software)** | Venezuela | «Coeficientes de incidencia» para fórmulas polinómicas; insumos agrupados por «Familias del Banco Central de Venezuela» para escalatorias; valuaciones con y sin acumulados; cuadro de cierre (aumentos, disminuciones, obras extras, reconsideraciones). **No aparece**: moneda/dólares, auditoría, IA, historial de cambios. (El 08-10 la página no abrió; hoy sí) | http://www.lulo.com.ve/LuloWin.htm |
| **DataLaing MaPreX** | Venezuela | APU y presupuesto, exportación en dos monedas, precios zonificados, miles de partidas. **Discrepancia**: hoy mi lectura de la página dice que enumera entre sus funciones «APU, 2 monedas, tasa, escalatoria/reconsideración, valuaciones, auditoría e IA» sin explicarlas; el informe del 08-10 había leído que no decía nada de reconsideraciones, auditoría ni avance. Queda como **INDICIO** hasta abrir la página a mano o probar el programa | https://datalaing.com/site/datalaing-maprex-4/ |
| **Plomada** | Venezuela | Presupuesta en USD y Bs a la vez con «tasa BCV integrada y congelable por proyecto»; versiona partidas; valuaciones parciales con fotos y actas de pago; alertas de desviación. **No tiene** IA, reajuste (solo «actualización masiva de precios»), trazabilidad ni registro de auditoría | https://plomada.com.ve/ |
| **Presto (RIB Spain)** | España | Presupuesto, planificación, certificaciones, control económico, importa modelos CAD/BIM. Multimoneda y revisión de precios: no confirmados | https://www.rib-software.com/pdf/es/planificacion-economica-temporal.pdf y resúmenes del buscador (INDICIO) |
| **S10 / Delphin Express** | Perú | S10: su página oficial habla de presupuestos, seguimiento y gerencia de proyectos, **sin** APU, valorizaciones, IA ni auditoría. Delphin: solo vi un folleto de un revendedor (`hingenia.com`) y una evaluación estatal peruana que lo clasifica como software propietario BIM de presupuestos (la evaluación dio 403 al abrirla). Un blog competidor dice que S10 calcula fórmulas polinómicas con índices INEI (otro país) | https://www.s10peru.com/ ; INDICIO para el resto |
| **Auditor APU Expert** | Probablemente México (LOPSRM, CMIC; el autor no dice el país) | Publicado en Product Hunt por una persona (Cristopher Téllez). Dice que audita con IA matrices de APU: duplicidades en cuadrillas, factor de salario real, precios fuera de mercado, estructura de costos según la LOPSRM; emite «dictámenes». No describe reglas ni arquitectura; sin firma ni trazabilidad. **Es el competidor más parecido en la palabra «auditar»**, pero es auditoría **con IA**, no con reglas deterministas | https://www.producthunt.com/p/auditor-apu-expert/auditor-apu-expert |
| **Zebel AI Bid Review** (adyacente, EE. UU.) | EE. UU.; **no hace APU**: nivela ofertas de subcontratistas | Cada cifra extraída queda enlazada al texto exacto del documento de origen; «nada se mueve hasta que el estimador lo aprueba»; anunciado el 2026-10-19. Muestra que **procedencia por cifra + aprobación humana** ya se vende en otro nicho | https://www.constructionowners.com/ca/press-release/zebel-launches-ai-bid-review-cutting-a-week-of-manual-bid-entry-out-of-every-project |
| **Buildxact «AI Estimate Reviewer»** (adyacente, EE. UU.) | EE. UU. | Solo por un resumen del buscador: marca partidas faltantes antes de enviar la oferta. La página dio 403. INDICIO | https://www.buildxact.com/us/blog/ai-tech-estimating/ |

**La tesis o plugin de AutoCAD** (redes, optimización de planos, exporta APU): NO ENCONTRADO. Dos consultas extendidas («tesis plugin AutoCAD optimiza planos redes exporta análisis de precios unitarios APU Venezuela»; «plugin AutoCAD tesis redes hidrosanitarias eléctricas optimización trazado exporta metrados APU presupuesto repositorio universidad»). Lo más cercano que salió (no es lo mismo): una tesis peruana de 2022-2024 sobre herramientas CAD en AutoLISP para esquematizar redes hidráulicas (UNSCH, https://alicia.concytec.gob.pe/vufind/Record/UNSJ_37a544650acaba54c3d0fa4663e9df9a/Details; INDICIO por el resumen), una tesis de la URU sobre diseño automatizado de redes de agua blanca en AutoCAD (https://documentos.uru.edu/pdf/2301-04-00595.pdf; INDICIO) y plugins comerciales brasileños (AditivoCAD, Auto Hidro). No revisé uno por uno los repositorios de UCV, UCAB, USB, LUZ ni UNEXPO.

## 4. Literatura académica (2022–2026)

| Trabajo | Qué aporta | Relación con Sílice | Marca |
|---|---|---|---|
| Abdelsalam, Ashmawi y Nguyen (2026-01-24). *AI-Driven Automation of Construction Cost Estimation: Integrating BIM with LLMs*. Buildings 16(3):485. DOI 10.3390/buildings16030485 | LLM conectado a Revit por MCP que toma cantidades, las empareja con una base de costos y estima; caso eléctrico de 187 elementos, 5 corridas, USD 13.945,81, 5,1 % de diferencia con el manual | Es el antecedente más cercano a «LLM + presupuesto». Un resumen del buscador dice que incluye guardas deterministas (validación de esquema, costo extendido = unitario × cantidad ±0,01 USD) y que el emparejamiento de partidas seguía requiriendo un experto. **Esas guardas no las pude confirmar en el texto completo (MDPI dio 403)**. Si es cierto, matiza la afirmación del informe del 08-10 de que «no hay LLM + verificación determinista en presupuestos»: sí hay, pero aritmética y de esquema, no auditoría de origen, unidades o geometría | Título, autores, fecha y resumen: V (Crossref). Guardas: I |
| Ghimire, Kim, Stentz y Roy (2026-01-18). *Modular Chain-of-Thought for LLM-Based Conceptual Construction Cost Estimation*. Buildings 16(2):396. DOI 10.3390/buildings16020396 | Compara cuatro LLM; la cadena de razonamiento sube la confianza de 64 % a 84 % | Mide texto, no verifica con reglas. (Es la versión publicada del preprint citado el 08-10) | V (Crossref) |
| Wu et al. (2025). *CEQuest*. arXiv:2508.16081 | Banco de preguntas para LLM en estimación | Solo mide; no es un auditor | V (08-10) |
| Castagnone y Nitti (2026). *SYNAPSE*. Buildings 16(534) | LLM delega operaciones críticas a algoritmos deterministas, en cálculo estructural | Misma arquitectura «proponer/verificar», otro dominio | V (08-10, Crossref) |
| Zhang (2026-06-18). *ML/AI in construction project cost prediction: scientometric analysis and qualitative review*. Frontiers in Built Environment 12. DOI 10.3389/fbuil.2026.1867673 | Revisión de 138 artículos; barreras: calidad de datos, generalización, interpretabilidad | Sirve para decir que la interpretabilidad es una brecha reconocida. La parte de LLM no la pude leer completa | V (parcial) |
| Thorne (2025-06-19). *LLMs for Spreadsheets: Benchmarking Progress and Evaluating Performance with FLARE*. arXiv:2506.17330 | Banco que evalúa LLM en lógica, **auditoría** y razonamiento de hojas de cálculo; «resultados plausibles pero incorrectos» | Antecedente de evaluar IA sobre hojas con banco; no es de construcción. Para medir *detección de errores sembrados por LLM en hojas* la búsqueda mostró otro estudio que no pude abrir | V (resumen arXiv) |
| Panko (varios): errores en hojas de cálculo, 2–5 % de las fórmulas; la inspección humana halla 50–80 % de los errores sembrados. arXiv:1009.2785 compara humanos vs. software de inspección | Base clásica para justificar un auditor de libros Excel y para diseñar un experimento de errores sembrados | Cifras vistas solo en resúmenes del buscador | I |
| Cao, Xia y Wang (2025). *Blockchain-based change management in EPC projects*. ICE Proc., Engineering Sustainability 178(2):91-108 | Gestión de órdenes de cambio con blockchain (Hyperledger Fabric, IPFS, BIM) | Antecedente de **registro de cambios a prueba de alteración** en obra; usa blockchain (cadena distribuida), no paquete firmado verificable por un tercero con clave registrada; el resumen no explica el mecanismo | V (resumen en https://scholars.cityu.edu.hk/en/publications/blockchain-based-change-management-in-engineering-procurement-and/) |
| Hamledari y Fischer (2021). *Construction payment automation using blockchain-enabled smart contracts and robotic reality capture*. Autom. Constr. 103926 | Pagos de avance con contratos inteligentes, 7 subcontratistas en dos obras | Hash/blockchain en pagos, no en presupuestos | V (CIFE y arXiv:2010.15232) |
| Liu, Das, Tao, Zhou y Cheng (2024). Blockchain + re-cifrado para información de costos de construcción. Springer LNOR | Equilibrio entre transparencia y confidencialidad del costo | Escenario ilustrado, sin evaluación | I (resumen del buscador) |

**Búsquedas académicas sin resultado (NE).** (1) «LLM unit price analysis construction verification rule-based» y «LLM hallucination construction cost estimate deterministic verification audit bill of quantities»: nada que combine una IA que propone APU con un auditor de reglas que mide errores detectados (lo más cercano: Abdelsalam 2026). (2) «spreadsheet error detection construction cost estimate Excel audit bill of quantities automated»: solo mercadeo de proveedores y los trabajos genéricos de Panko; ningún trabajo de detección de errores específico de libros de presupuesto de obra. (3) «preregistered evaluation seeded errors benchmark AI assistant cost estimation quantity surveying detection rate»: ningún estudio de construcción; lo más cercano son bancos de revisión de código y de hojas de cálculo. (4) «LLM agent construction estimating traceability data provenance each cost figure source drawing»: nada de construcción; solo trabajos de ingeniería de software. (5) «construction estimate audit trail signed verifiable package third party independent reviewer hash» y la versión en español: nada de presupuestos; solo firma electrónica genérica, y un caso análogo fuera de obra, la huella encadenada de facturas VeriFactu en España (INDICIO).

## 5. Contexto venezolano

- **Reajuste bajo la LCP con índices del BCV.** No es terreno vacío: **LuloWin** ya trae coeficientes de incidencia para fórmulas polinómicas y agrupa los insumos por familias del BCV (V-m); **MaPreX** lista «escalatoria/reconsideración» (I); Plomada no tiene reajuste (V-m). Lo que no encontré en ninguno: los **dos mecanismos de la LCP lado a lado** (escalatoria y comprobación directa), con la tasa y el índice usados guardados como evidencia, ni su combinación con valor ganado. Para el texto de los arts. 133-134 de la LCP, sigue pendiente cotejar con la Gaceta (ver informe del 08-10); no lo repetí hoy.
- **Presupuestos en Bs y USD.** Plomada (tasa BCV congelable por proyecto) y MaPreX (dos monedas) ya lo hacen según su mercadeo. Sílice lo hace por proyecto con tasa y fecha. No es diferenciador por sí solo.
- **Valor ganado en Venezuela con dos monedas.** Consulta «valor ganado earned value dos monedas bolívares dólares inflación software control de obra Venezuela»: NE (solo salieron noticias económicas). OPUS (México) sí ofrece valor ganado (V-m), sin multimoneda.
- **Motivo de la urgencia del contexto** (INDICIO, prensa): el dólar oficial pasó de 301,37 a 549,37 Bs entre enero y el 29-05-2026 (https://eldiario.com/2026/05/29/bolivar-dolar-2026/) y el BCV publicó 859,02 Bs/USD el 01-10-2026 (lectura propia del 08-10).

## 6. Matriz de funciones por producto

Clave: **V-m** = lo afirma la página del fabricante (verificado como mercadeo); **I** = indicio; **NE** = no encontrado en lo consultado; **Sí/Parcial/No** para Sílice según el código leído. Columnas de productos con poca información se agrupan.

| Función | CoPres | Esfera | PresconIA | OPUS | Neodata | metroKUBIKO | OneEstimate | LuloWin | MaPreX | Plomada | Presto, S10, Delphin | Auditor APU Expert | **Sílice** |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| IA propone APU | V-m | NE (solo chat) | V-m | V-m | NE | V-m | V-m | NE | I | NE | NE (blog competidor dice «sin IA» para Presto y S10: I) | no aplica | **Sí** |
| IA revisa/audita APU | V-m parcial (inconsistencias) | NE | V-m parcial | NE | NE | NE | NE | NE | I | NE | NE | **V-m** (IA, sin reglas publicadas) | No (el revisor es determinista, no IA) |
| Auditoría **determinista por reglas** de un presupuesto/Excel ajeno | NE | NE | NE | NE | NE | NE | NE | NE | I (menú «auditoría») | NE | NE | NE (dice IA) | **Sí** (L1–L9, R1–R15) |
| La IA nunca escribe cifras finales (separación proponer/verificar) | NE (hay aprobación humana: «el equipo conserva el control final») | NE | NE (aprobación del usuario para el catálogo) | NE | NE | NE | NE | NE | NE | NE | NE | NE | **Sí** (herramientas que solo proponen entradas; las cuentas las hace el núcleo) |
| Procedencia por cifra (de qué plano/fila salió) | NE | NE | V-m parcial (fuente y fecha de precios web) | NE | NE | NE | V-m parcial («memorias de cálculo… respaldan cada número») | NE | NE | NE | NE | NE | **Sí** (origen por cantidad; R8) |
| Registro encadenado con huellas y paquete firmado verificable por un tercero sin confiar en el autor | NE | NE | NE | NE | NE | NE | NE | NE | NE | NE | NE | NE (no menciona firma) | **Sí** |
| Responsable humano en cada cambio | V-m (historial por usuario) | NE | NE | NE | NE | NE | NE | NE | NE | NE (versiona partidas) | NE | NE | **Sí** (obligatorio) |
| Revisión independiente del paquete por un segundo rol | NE | NE | NE | NE | NE | NE | NE | NE | NE | NE | NE | NE | **Parcial** (dictamen registrado; no verifiqué que impida el mismo usuario) |
| Bs/USD con tasa y fecha por precio | NE | NE | V-m (multimoneda) | NE | NE | NE | NE | NE | V-m («2 monedas», tasa) | V-m (tasa BCV congelable por proyecto) | NE | NE | **Sí** (por proyecto; por precio según spec) |
| Reajuste LCP / índices BCV | NE | NE | NE | NE | NE | NE | NE | **V-m** (polinómicas + familias BCV) | I | No (solo alza masiva) | I (S10: polinómicas con INEI, Perú) | NE | **Sí** (escalatoria + comprobación directa) |
| Control de obra por valor ganado / valuaciones | V-m (control de tiempos, no EV) | NE | NE | **V-m** (valor ganado) | I (control de obra) | NE | NE | V-m (valuaciones) | I | V-m (valuaciones) | I (certificaciones en Presto; «ConstrucSoft – Valor Ganado» aparece en una evaluación estatal peruana) | NE | **Sí** (EV con precio vs. consumo) |
| Auditoría de planos DXF/IFC al importar | NE | NE | NE (lee IFC y planos; no declara auditarlos) | NE | NE | NE | NE | NE | NE | NE | NE (Presto importa CAD/BIM) | NE | **Sí** (ezdxf, IDS, shapely). IDS 1.0 es estándar abierto desde 2024-06-01 (V: https://www.buildingsmart.org/standards/bsi-standards/information-delivery-specification-ids/), así que la pieza en sí no es nueva |
| Evaluación con banco de errores sembrados y protocolo congelado | NE | NE | NE | NE | NE | NE | NE | NE | NE | NE | NE | NE | **Parcial** (banco y congelado listos; falta correr con modelos reales; ver §2) |

**Qué dice la matriz con honestidad.**
- Sílice **no es pionero** en: IA que propone APU, IA que «detecta inconsistencias», historial de quién cambió, multimoneda con tasa BCV, reajuste con familias BCV (LuloWin), valor ganado (OPUS), procedencia de cifras con aprobación humana (Zebel en otro nicho), auditoría de IFC (IDS), hash/blockchain en construcción (Hamledari, Cao).
- Las celdas «NE» en la fila de **paquete firmado verificable** y **banco de errores sembrados** vienen de páginas comerciales que no suelen documentar internos. Por eso el hueco es real *en lo que se ve públicamente*, pero es el tipo de afirmación que un demo o un manual podría desmentir.

## 7. Afirmación de aporte

### Candidata A (recomendada): paquete de presupuesto verificable por un tercero

**(i) Qué se afirma.** «En la búsqueda declarada en este estudio (consultas del 22-10-2026) no encontré un sistema de presupuestos de obra que entregue un presupuesto —sea armado a mano, desde un plano, desde un libro Excel ajeno o por una IA— como un paquete con: auditoría determinista con la celda u origen de cada cifra, registro encadenado por huellas SHA-256 con responsable humano en cada cambio, firma Ed25519 comprobada con la clave registrada del emisor y dictamen de un segundo rol, de modo que un tercero pueda comprobar su integridad y su autoría sin confiar en quien lo armó. Sílice lo implementa.»

**(ii) Evidencia de este estudio.** Las filas de la matriz sobre registro encadenado/paquete firmado, segundo rol y determinismo dan NE en los 13 productos revisados; la literatura de blockchain en construcción (Cao 2025, Hamledari 2021) cubre pagos y órdenes de cambio con cadenas distribuidas, no un paquete de presupuesto firmado verificable fuera de línea; OneEstimate admite que verificar es tarea del profesional; el competidor con la palabra «auditar» (Auditor APU Expert) usa IA y no menciona firma.

**(iii) Qué la debilitaría.** Que un fabricante tenga en su documentación o manual un paquete firmado y verificable (OPUS, Neodata, Presto, S10 o LuloWin no se probaron); un trabajo académico de firma/huellas de presupuestos que mis búsquedas no alcanzaron (Scopus/Web of Science no se consultaron); que el verificador tenga una falla de diseño (clave registrada, revocación) que un revisor de seguridad encuentre; o que el tutor considere que las huellas y firmas son «técnica conocida» (el informe del 08-10 ya advertía aporte académico bajo en la cadena SHA-256 por sí sola).

**(iv) Qué ya demuestra Sílice y qué falta.** Demuestra: `core/budget/cadena.py`, `paquete/exportar.py`, `paquete/verificar.py` (cuatro estados y uso de la clave registrada), `paq_dictamen`. Falta: (1) confirmar que el mismo usuario no puede armar y dictaminar (o declararlo como límite); (2) una prueba con una persona real distinta de Eugenio que verifique un paquete sin ayuda (el protocolo `docs/protocolo_indicador_administrador.md` existe; no vi resultados); (3) un modelo de amenazas escrito (qué se ataca y qué no: la cadena prueba que no se alteró, **no** que las cifras sean correctas ni que la fuente sea verdadera); (4) una búsqueda más sistemática (Scopus/WoS, patentes).

### Candidata B: cuánto detecta un auditor de reglas de lo que proponen los LLM

**(i)** «Medí, con un banco de tareas construido y un protocolo congelado por huellas, qué fracción de ocho tipos de error sembrados en propuestas de presupuesto de redes e instalaciones detecta un auditor determinista, para un modelo comercial y uno local.»

**(ii)** NE en construcción para IA + auditor con detección medida; solo existen bancos de otros dominios (FLARE en hojas, banco de revisión de código) y bancos que solo miden respuestas de LLM (CEQuest, Ghimire 2026).

**(iii)** Que aparezca un trabajo con diseño parecido (Abdelsalam 2026 podría tener una evaluación que no pude leer); que el campo avance antes de la defensa; que el n sea pequeño o el banco poco representativo (12 tareas de evaluación, todas ficticias); que los resultados muestren detección nula en varios tipos.

**(iv)** Falta lo esencial: **correr el experimento con los modelos reales** (aún pendiente; T20 requiere autorización de gasto), aclarar los 0/24 de E1, E3, E5 y E6, y decidir si se registra el protocolo en un sitio público antes de correr. Sin esto no se puede afirmar nada medido.

### Candidata C: auditor determinista de libros Excel de pymes con hallazgos por celda

**(i)** «Un auditor determinista de libros Excel de presupuestos de pymes venezolanas que detecta, con la celda implicada, seis causas raíz de error de fórmula (reglas L1–L9) sin ejecutar el libro.»

**(ii)** NE de herramienta equivalente específica de construcción; solo hojas de cálculo genéricas (Panko; software de inspección de hojas).

**(iii)** Que existan auditores genéricos de Excel que detecten lo mismo (el dominio de aplicación sería entonces la única novedad); que la validación dependa de libros reales de una empresa, que por regla del proyecto nunca se suben al repositorio y no pueden citarse como evidencia reproducible.

**(iv)** Está implementado (`adapters/hoja_empresa/reglas.py`). Falta medir su detección con errores sembrados en libros ficticios y comparar contra una revisión humana (el tiempo de revisión es el indicador previsto en el spec).

### Recomendación

**A como afirmación central, B como su prueba empírica, C como caso de uso.** Razón: A es lo que ningún producto ni artículo revisado muestra y se puede demostrar con lo ya construido (más tres tareas pequeñas); B es lo único que convierte «el auditor sirve» en un dato, y sin B la tesis sería ingeniería sin medición; C aporta el contexto venezolano pero depende de datos que no se pueden publicar. Mi frase sugerida para el tutor:

> «Ningún antecedente hallado entrega un presupuesto de obra como un paquete auditado y firmado que un tercero pueda verificar sin confiar en quien lo armó, ni mide cuántos errores de las propuestas de una IA detecta un auditor de reglas. Sílice implementa lo primero y mide lo segundo.»

La segunda mitad («mide») **no es cierta todavía**: depende de correr el experimento.

**No recomiendo** afirmar «no se ha probado ni implementado nada así en esta área». Eso no se sostiene: hay IA que propone APU, IA que revisa APU (Auditor APU Expert), reajuste con familias BCV (LuloWin), valor ganado (OPUS) y Bs/USD (Plomada), y mis búsquedas no cubren documentación interna ni bases como Scopus.

## 8. Lo que NO pude verificar

- MDPI (Buildings 16(3):485 y 16(2):396), Buildxact y el PDF estatal peruano dieron 403; OPUS `opusv24.pdf` dio 404. Para MDPI usé Crossref (título, autores, fecha, resumen).
- Ningún fabricante tiene documentación técnica pública que yo haya abierto. No probé demos ni versiones de prueba de ningún programa.
- No encontré el sitio oficial de Neodata ni la documentación de Delphin Express; S10 solo mostró una página comercial general; Procore y otros programas de gestión no se analizaron.
- MaPreX: discrepancia entre el informe del 08-10 y mi lectura de hoy (ver §3). Hay que abrir la página a mano o probar el programa.
- Las guardas deterministas de Abdelsalam 2026 salen de un resumen del buscador, no del texto completo.
- La tesis/plugin de AutoCAD no apareció; los repositorios venezolanos no se revisaron uno por uno.
- LCP arts. 133-134: sin cotejo con la Gaceta en esta sesión.
- Estado de Sílice: leí código y documentos; no corrí pruebas ni el experimento. `resultados_asistente_controlado.json` puede estar desactualizado. No verifiqué qué rige realmente en `core/catalog/indices.py` sobre moneda/fecha/tasa «por precio».
- No consulté Scopus, Web of Science ni bases de patentes: una revisión sistemática podría encontrar lo que esta búsqueda no.

## 9. Decisiones que quedan para Eugenio y su tutor

1. ¿Se adopta la afirmación A (con B como prueba) y la frase sugerida del §7, o se prefiere otra?
2. ¿Se autoriza el gasto del experimento con modelos reales (T20) y se registra antes el protocolo en un sitio público si se quiere usar la palabra «preregistrado»?
3. Aclarar los 0/24 de E1, E3, E5 y E6: ¿son límites a declarar o fallas a corregir?
4. ¿Se hace una prueba externa del verificador con una persona real y un modelo de amenazas escrito?
5. Pedir demo o prueba de OPUS, Neodata, MaPreX, LuloWin y CoPres, y probar Auditor APU Expert, para convertir los NE en V o en una afirmación más firme.
6. ¿Quién cotejará los arts. 133-134 de la LCP con la Gaceta, y se mantiene el reajuste como soporte (no como aporte), dado LuloWin?
7. ¿El tutor acepta la separación entre «técnica conocida» (huellas, firmas, valor ganado) y «aporte» (la combinación verificable y la medición)?
