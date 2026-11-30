# Orquestación de la Etapa 0 del plan maestro (tablero de agentes)

**Fecha:** 2026-11-29 · **Método:** `ecc:team-agent-orchestration` sobre [docs/manual_orquestacion.md](../manual_orquestacion.md) (sus reglas de §5 y sus compuertas de §6 valen para cada tarjeta)
**Plan:** [2026-11-29-plan-maestro-tesis.md](2026-11-29-plan-maestro-tesis.md) · **Diseño:** [2026-11-29-cadena-ia-design.md](../especificaciones/2026-11-29-cadena-ia-design.md)
**Integrador:** Claude, en esta sesión. Integra, comprueba con comandos y hace los commits. **Los subagentes no hacen commits.**

## Decisiones vigentes que reciben todos los agentes

- **D1, del 2026-11-29, de Eugenio:** la IA de la tesis son **A y B**, medidas por separado y en este orden:
  - **A = C3**, leer cotizaciones de proveedores y contrastarlas con MaPreX (el dolor de «al menos 4 horas por presupuesto» del anteproyecto v8);
  - **B = C2**, la revisión de sentido de los APU.
  - Si el tiempo no alcanza, B pasa a exploratoria. A no.
- **Gemini (Antigravity, `agy`) no está disponible hasta ~2026-12-02.** No se usa en ningún encargo; las segundas opiniones las dan los revisores `silice-rev-*`.
- **Gasto de API (D3) sin autorizar:** ningún agente llama a una API de modelo de lenguaje.
- **Código del producto congelado hasta el 2026-12-16:** en la Etapa 0 solo se crean documentos, scripts de medición, pruebas y datos de prueba construidos. Nada en `api/`, `aplicacion/`, `asistente/`, `core/`, `ml/` ni `frontend-desktop/`.
- **Datos reales nunca al repositorio** (NORMAS §1). Los bancos son **ficticios**, y `scripts/meta_datos.py` debe seguir en verde.

## Tablero

| Tarjeta | Título | Dueño (agente y modelo) | Estado | Archivos (solo estos) | Compuerta para pasar a «Revisión» |
|---|---|---|---|---|---|
| E0-00 | Anotar D1 = A y B en el plan y en ESTADO | Claude (integrador) | **Hecha** | `docs/planes/2026-11-29-plan-maestro-tesis.md`, `docs/ESTADO.md` | — |
| E0-01 | **v9 del anteproyecto** con cambios controlados | `general-purpose`, Opus | **En curso** (ola 1) | Sale **fuera del repositorio**: `Anteproyecto_TEG-v9_nicolaz_eugenio.docx` en la raíz de TESIS (ignorado, como el v8) | El documento abre; los cambios están controlados por el autor «Claude»; `validate.py` está en verde; la lista de cambios está cumplida |
| E0-02 | **Protocolo de evaluación** de A y B | `general-purpose`, Opus | **En curso** (ola 1) | `docs/tesis/2026-11-29-protocolo-evaluacion-ia.md` | `silice-rev-hechos` y `silice-rev-requisitos` sin hallazgos bloqueantes |
| E0-03 | **Banco A y su línea base por reglas** (cotizaciones ficticias, extractor por reglas, métrica por campo), con TDD | `silice-pruebas`, Opus | **En curso** (ola 1) | `tests/fixtures/cotizaciones/` (nuevo), `scripts/medicion_ia/__init__.py`, `scripts/medicion_ia/banco_cotizaciones.py`, `scripts/medicion_ia/linea_base_cotizaciones.py`, `scripts/medir_cotizaciones.py`, `tests/unit/test_banco_cotizaciones.py`, `tests/unit/test_linea_base_cotizaciones.py` | Pruebas nuevas en verde con `-W error`; ruff limpio; `meta_datos.py` en verde; `silice-rev-pruebas` sin hallazgos bloqueantes |
| E0-04 | **Banco B y su línea base por palabras clave** (errores de sentido sembrados en libros construidos) | `silice-auditoria-forense`, Opus | Lista (ola 2, al cerrar E0-03) | `scripts/medicion_ia/banco_sentido.py`, `scripts/medicion_ia/linea_base_sentido.py`, `scripts/medir_sentido.py`, `tests/unit/test_banco_sentido.py`, `tests/unit/test_linea_base_sentido.py` | Igual que E0-03 |
| E0-05 | ADR 13 a 18 como enmienda de `docs/arquitectura.md` | Claude | **Bloqueada**: espera el sí de Eugenio | `docs/arquitectura.md` | Aprobación de Eugenio |
| E0-06 | Instrucciones de A y B probadas contra el banco | Claude, con AI Studio | **Bloqueada**: Gemini vuelve en ~3 días y D3 sin tope | `scripts/medicion_ia/instrucciones/` | Bancos E0-03 y E0-04 cerrados y D3 decidido |
| E0-07 | Borradores de la carta a la empresa y del experto | Claude | **Hecha** | fuera del repositorio | — |

**Paralelismo:** como máximo 3 agentes a la vez (hookify falla cerrado con carga, nota del 2026-11-25). Las tarjetas de la ola 1 no comparten archivos.

---

## Encargo E0-01: v9 del anteproyecto

**Manual:** la skill `anthropic-skills:docx` (edición con cambios controlados: desempacar, editar `word/document.xml`, reempacar y validar con `--author "Claude"`), y la evaluación de tutor del 2026-11-29 (resumida en la directriz).

**Contexto que lee:**
- `Anteproyecto_TEG-v8_nicolaz_eugenio.docx` (raíz de TESIS). Tiene 14 inserciones, 7 borrados y 3 comentarios de «Claude» pendientes.
- El plan maestro §3, «Qué cambia en la v9».
- El diseño de la cadena con IA, §1 a §4 y §7.

**Directriz:**
1. Parte de una copia del v8 con sus cambios pendientes **aceptados** (`scripts/accept_changes.py` de la skill). Los 3 comentarios se conservan.
2. Cada cambio nuevo va como **cambio controlado del autor «Claude»** y con fecha 2026-11-29. Nada se cambia sin marca.
3. Los cambios que hay que hacer:
   - La interrogante central y las específicas mencionan la IA: un asistente que **extrae y contrasta cotizaciones** (A) y que **revisa el sentido de los APU** (B). La IA propone y el núcleo determinista calcula.
   - Los objetivos específicos 3 y 4 dicen lo mismo. El 4 se evalúa en **tres grupos** (procedimiento tradicional, sistema sin IA y sistema con IA) con: errores detectados, tiempo de contraste de cotizaciones y de preparación de reajustes, **esfuerzo con NASA-TLX** (Hart y Staveland, 1988) y usabilidad con SUS.
   - Se quita la valoración de la utilidad del asistente por **opinión** de los economistas (juicio de expertos): la reemplaza la comparación con y sin IA. Los instrumentos pasan a ser seis, sumando el NASA-TLX. El SUS se mantiene.
   - El acierto del P50/P80 y la comparación con el costo final pasan a **exploratorios**: se reportan si hay datos; si no, son un límite del estudio.
   - Se quita del alcance la lectura de modelos de edificaciones.
   - La justificación ya no reclama «la Arquitectura Limpia, un enfoque poco explorado». El aporte es **una IA acotada (neurosimbólica: propone, valida y acepta), medida contra reglas, más una auditoría medida contra un experto**. Castagnone y Nitti (2026) siguen como apoyo.
   - El párrafo de Picón y Hernández (2026) agrega que su sistema usa IA generativa (Gemini 2.5 Flash y embeddings) y que la justifica con un cuestionario, y en qué se diferencia esta investigación.
   - El planteamiento agrega, en una o dos frases, el problema de los **errores en los presupuestos**, que el diagnóstico medirá. **Sin cifras inventadas.**
   - Se agrega un antecedente o una referencia sobre errores en hojas de cálculo **solo si se puede citar con exactitud** (por ejemplo, Panko, 1998, *Journal of End User Computing*). Si no estás seguro de los datos bibliográficos, deja un comentario «[verificar referencia]» en vez de inventarla.
4. **El título no se cambia.** Deja un comentario con la alternativa *«Sistema de auditoría de presupuestos de obras viales con asistencia de inteligencia artificial para la preparación de reajustes…»* y la advertencia de que cambiarlo obliga a rehacer la carta del tutor.
5. Prosa formal en español de Venezuela, tercera persona, números en letras y cifras como en el v8 («cuatro (4)»), y citas en el formato del v8.
6. No copies el contenido del v8 a ningún archivo del repositorio, y no hagas commits.

**Entregable:** `Anteproyecto_TEG-v9_nicolaz_eugenio.docx` en la raíz de TESIS, más un informe con: (a) la lista de cambios con el párrafo de cada uno; (b) la salida literal de `validate.py --author "Claude"`; (c) cada referencia que quedó como «[verificar]».

---

## Encargo E0-02: protocolo de evaluación de A y B

**Manual:** la skill `ecc:eval-harness` (definir antes la tarea, las métricas, las líneas base y el criterio). Imita la estructura de `docs/tesis/2026-11-23-protocolo-medicion-auditoria.md`.

**Contexto que lee:**
- el diseño de la cadena con IA (§7 y §13);
- el plan maestro;
- `docs/tesis/2026-11-23-protocolo-medicion-auditoria.md`, `docs/tesis/2026-11-23-guion-prueba-con-usuarios.md` y `docs/tesis/2026-11-25-guion-dia-de-medicion.md`;
- `docs/planes/2026-11-23-plan-auditoria-no-circular.md`.

**Directriz:**
1. Hay dos partes:
   - **(I) Banco por capacidad.** A contra el extractor por reglas (exactitud por campo, sobre todo moneda y tasa). B contra (a) las reglas de hoy y (b) reglas por palabras clave (detección, falsos avisos y kappa con el experto).
   - **(II) Tres grupos con personas.** Excel, Sílice sin IA y Sílice con IA, cada economista en orden cruzado por presupuesto, como dice el v8, con cronómetro, NASA-TLX, SUS y errores que quedan en el resultado.
2. **La IA del grupo «sin IA» se apaga** con el interruptor de Administración. El cronómetro y los cuestionarios van fuera del producto.
3. **La siembra** de los libros de prueba la hace el autor que no escribió las reglas (Nicolaz), a ciegas, con un catálogo de tipos de error fijado antes. La verdad de referencia la marca el **experto externo**.
4. **El criterio de éxito y de fracaso queda EN BLANCO**, con campos para que lo firmen el tutor y Eugenio. Puedes proponer valores en un anexo, rotulados como «propuesta».
5. **Plan si la IA pierde:** se mide en dos ejes (acierto, y tiempo y esfuerzo). Si pierde en los dos, se reporta como hallazgo.
6. **Estadística descriptiva** (medianas, rangos, intervalos de Wilson para proporciones). Sin pruebas de hipótesis con 3 personas.
7. Las amenazas a la validez van explícitas: la interna, el sesgo de quien construyó el sistema, el aprendizaje entre grupos, el efecto de saberse observado y la externa (una empresa).
8. Coma decimal y punto de miles. Sin datos de la empresa.

**Entregable:** `docs/tesis/2026-11-29-protocolo-evaluacion-ia.md`, más un informe con lo que quedó en blanco para firmar y las preguntas abiertas.

---

## Encargo E0-03: banco A y su línea base por reglas (TDD)

**Manual:** `superpowers:test-driven-development` (prueba en rojo antes del código), `.agents/skills/pruebas-cobertura/` y `.agents/skills/metodologia-silice/`. Imita el patrón de `scripts/medir_inyeccion.py`: es una herramienta local, guarda los resultados como JSON fuera del repositorio con `--salida` e imprime con coma decimal.

**Contexto que lee:**
- el diseño de la cadena con IA (§3, fila C3; §4, reglas 2 y 5; §7, B; §13, punto 4);
- `aplicacion/cifras.py` (`cifra_escrita` lee las cifras con coma decimal y punto de miles; es la regla única);
- `aplicacion/mercado.py` (qué es una observación de precio en Sílice);
- `scripts/medir_inyeccion.py` y `tests/unit/test_medir_inyeccion.py` (el estilo).

**Directriz:**
1. **Banco ficticio de 40 cotizaciones o más** en `tests/fixtures/cotizaciones/`, generado por `scripts/medicion_ia/banco_cotizaciones.py` con una semilla fija. Proveedores, insumos y montos inventados, verosímiles para obras viales en Venezuela.
   - Formatos: **texto tipo WhatsApp** (la mayoría), **PDF** (con `reportlab`, del extra `informes`) e **imagen PNG** (con `matplotlib`). **No agregues dependencias.**
   - Variaciones que debe cubrir: «$», «USD», «Bs», «Bs.S», «a tasa BCV», «a BCV del día», «tasa 36,5», precios con punto de miles y coma decimal, y también con formato anglosajón («1,250.00»); IVA incluido o no; flete aparte; validez («válido por 3 días»); varias líneas por cotización.
2. **Verdad de cada cotización**, en un JSON junto a ella. Por línea: `insumo`, `unidad`, `precio` (texto decimal con coma), `moneda` (`Bs` o `USD`), `tasa_declarada` (texto o `null`), `fecha` (ISO), `validez_dias` (entero o `null`), `proveedor`, `iva_incluido` (bool o `null`) y `flete_aparte` (bool o `null`).
3. **Línea base por reglas** en `scripts/medicion_ia/linea_base_cotizaciones.py`, con la función `extraer_por_reglas(texto: str) -> list[dict]` (expresiones regulares y palabras clave). Solo lee **texto**; en PDF e imagen devuelve vacío y lo declara, porque una regla no lee una imagen. **Las cifras se leen con `cifra_escrita`**, y si una no se puede leer, se descarta (no se adivina).
4. **Métrica** `exactitud_por_campo(propuestas, verdad) -> dict[str, tuple[int, int]]` (aciertos y total por campo), con emparejamiento de líneas por insumo normalizado. Los precios se comparan normalizados, así que «1.250,00» y «1250» valen igual.
5. `scripts/medir_cotizaciones.py --banco <dir> --salida <dir fuera del repo>` corre la línea base sobre el banco, guarda un JSON y un resumen con coma decimal. **No llama a ninguna IA**: la interfaz deja el lugar para un extractor con IA (por ejemplo, un parámetro `--extractor reglas`).
6. **TDD:** las pruebas van primero y deben fallar; después el código. Corre `uv run pytest -W error -q tests/unit/test_banco_cotizaciones.py tests/unit/test_linea_base_cotizaciones.py`, `uv run ruff check scripts/medicion_ia scripts/medir_cotizaciones.py tests/unit` y `uv run python scripts/meta_datos.py`, y entrega su **salida literal**.
7. No toques ningún archivo fuera de la lista de la tarjeta. No hagas commits.

**Entregable:** los archivos de la tarjeta y un informe con: la salida literal de las pruebas, de ruff y de `meta_datos`; la exactitud por campo de la línea base sobre el banco (como referencia, no como cifra de la tesis); y las decisiones que tomaste.

---

## Encargo E0-04 (ola 2): banco B y su línea base por palabras clave

Se escribe al cerrar E0-03, con el esquema que ese banco deje. **Por adelantado:**
- los errores de sentido se siembran sobre los libros construidos de `tests/fixtures/libros_empresa.py`: un componente obligatorio que falta, un rendimiento fuera de rango, una unidad que no corresponde a la descripción y una partida duplicada con otra redacción;
- la línea base es un conjunto de reglas por palabras clave, razonable y declarado (por ejemplo, «concreto → cemento»);
- **este banco es de desarrollo.** La cifra oficial sale de la siembra a ciegas de Nicolaz (protocolo E0-02).

## Cierre de la ola 1 (lo hace el integrador)
1. Comprobar cada entregable con sus comandos, no con el informe.
2. Revisores, en paralelo como máximo 3: `silice-rev-pruebas` (E0-03), y `silice-rev-hechos` y `silice-rev-requisitos` (E0-02).
3. Commits del integrador por tarjeta: primero `test(...)` en rojo, después `feat(...)`.
4. Actualizar este tablero y `ESTADO.md` §4.
