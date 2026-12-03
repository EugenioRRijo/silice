# Plan de redacción de los capítulos

Guión operativo para escribir el trabajo de grado. La **estructura** y la **matriz de
trazabilidad** viven en [esqueleto_tesis.md](esqueleto_tesis.md) y no se repiten aquí (DRY);
este documento añade lo que hace falta para sentarse a redactar: el guión de cada capítulo, las
cifras ya medidas listas para citar con su comando de regeneración, las dependencias con las
decisiones del [dossier de G0](../dossier_g0.md) y el tablero de avance.

**Título vigente** (lo fijó Eugenio el 2026-12-03; fuente única: [ficha de la v9](2026-12-03-ficha-v9.md) §1):
**Sistema de auditoría de los presupuestos de obras viales y de anticipación del aumento de sus costos en una empresa
productora de asfalto y agregados del estado Miranda.**

**Dónde se escribe:** un archivo por capítulo en `docs/tesis/capitulos/`, seis capítulos (DR1): `01-el-problema.md`
(I), `02-marco-teorico.md` (II), `03-marco-metodologico.md` (III), `04-desarrollo.md` (IV, Desarrollo de la
propuesta), `05-resultados.md` (V, Resultados) y `06-conclusiones.md` (VI, Conclusiones y recomendaciones), más
`00-introduccion.md`, que se escribe de última. Cada archivo abre con la tabla `capítulo / estado / última revisión`
y se registra en el tablero de la sección 6.

**Vigencia (R0-04, 2026-12-03).** De este guion solo se rehicieron el título y el orden de los capítulos (§2). Las
secciones 1, 3, 4 y 5 son de septiembre de 2026, de la tesis de las Bases: para los capítulos I y II manda la
[brecha de capítulos](2026-12-02-brecha-capitulos.md) (§1.2 y §1.3). Capítulos III en adelante: se trabajan en clase
con la vicerrectora (Eugenio, 2026-12-03).

---

## 1. Convenciones de redacción

- **Voz:** impersonal («se diseñó», «se verificó»), pasado para lo hecho, presente para lo que el
  sistema hace. Nada de primera persona.
- **Cifras:** coma decimal en el texto («12,46 %»); toda cifra citada debe aparecer en la tabla de
  la sección 5 con su comando de regeneración — una cifra irrepetible no entra al documento.
- **Citas:** norma institucional (Bases §12). Las bases normativas mínimas: COVENIN 2000,
  convención colectiva de la construcción (pendiente D4), AACE 18R‑97 (clase 3), IEEE 830,
  IEEE 829, ISO/IEC 25010.
- **Terminología:** BIM‑5D y «sombra digital»; jamás «gemelo digital» (decisión D8, pendiente de
  confirmación del tutor — si cambia, se corrige en un solo lugar: aquí).
- **Figuras:** cada capítulo lista las suyas en su guión; se generan desde las fuentes (diagramas
  de `docs/arquitectura.md`, ER de `docs/modelo_datos.md`, capturas de la UI, tablas de
  resultados) y se guardan en `docs/tesis/figuras/`.
- **DRY documental:** los capítulos citan y resumen; no copian páginas de la ERS ni de los
  manuales — esos van como anexos (esqueleto §1, fila «Anexos»).

## 2. Orden de escritura

Los seis capítulos van en este orden (DR1): I El problema, II Marco teórico, III Marco metodológico, IV Desarrollo de
la propuesta, V Resultados y VI Conclusiones y recomendaciones; la introducción, de última.

| Orden | Capítulo | Cuándo |
|---|---|---|
| 1.º | I. El problema | enero de 2027; al tutor el 2027-01-15 ([brecha](2026-12-02-brecha-capitulos.md) §2.2, R1) |
| 2.º | II. Marco teórico | febrero de 2027; al tutor el 2027-02-26 (brecha §2.2, R2) |
| — | III a VI e introducción | Capítulos III en adelante: se trabajan en clase con la vicerrectora (Eugenio, 2026-12-03) |

**Retirado por la v9 (2026-12-03):** el orden de septiembre (IV, V, III, II, I, conclusiones, introducción), que
suponía la tesis de las Bases con el capítulo IV ya escrito y la dependencia de la decisión D3 del G0 (OE7).

## 3. Guión por capítulo

### Capítulo I — El problema

Secciones: planteamiento · formulación (pregunta principal y secundarias, Bases §2.4) ·
objetivos (general + OE1–OE6, **más OE7 según D3**) · justificación · alcance y delimitación.

- **La evidencia va en dos planos**
  (spec del Sprint R1 §3). La
  **literatura** sostiene, con citas verificadas, que el problema ocurre en la práctica. El
  **caso didáctico** de la clínica, un ejercicio académico ficticio de 1 586,61 USD
  ([NORMAS.md §1](../../NORMAS.md)), muestra el **mecanismo** con siete inconsistencias
  documentadas en [linea_base.md](../linea_base.md) (curva que cierra en 99,30 %, encofrado 5,92
  vs 4,48 m², concreto 0,415 vs 0,224 m³, «mts» vs «Pieza», 3/4" vs 4", 9,74 m³ excavados vs
  1,30 rellenados, depreciación 1,00 vs 0,03). El planteamiento no argumenta en abstracto, pero
  tampoco presenta el caso como obra real.
- **Delimitación honesta:** caso de estudio único y didáctico (drenaje de una clínica), dominio
  sanitario como línea base, extensión multidominio según D3, datos de mercado escasos (declarado
  en G2) y **validación con presupuestos reales como limitación** hasta que se suministren.
- Figuras: tabla de las siete inconsistencias con montos; foto/plano del caso si las Bases lo traen.

### Capítulo II — Marco teórico

Secciones: antecedentes (internacional → latinoamericano → nacional, desde el PDF de estado del
arte) · bases teóricas · bases normativas · definición de términos.

- **Bases teóricas, en este orden:** ciclo de vida del proyecto y estimación de costos; BIM y la
  dimensión 5D; sombra digital vs gemelo digital (D8: por qué este sistema es lo primero);
  estructura venezolana del APU (FCAS, bono, administración/utilidad en cascada); aprendizaje
  automático para costos (y por qué la escasez de datos degrada a reglas — prepara G2);
  NLP y similitud del coseno para normalización de partidas.
- **Bases normativas:** COVENIN 2000 (mediciones y codificación), convención colectiva (**D4:
  fuente del FCAS 600 %** — hasta la decisión, redactar con la nota «parámetro del caso de
  estudio»), AACE 18R‑97 (qué es clase 3 y por qué el rango −20 %/+30 %).
- Anclar cada antecedente a qué le aporta a ESTE trabajo (una línea), no resumir papers sueltos.

### Capítulo III — Marco metodológico

Secciones: tipo y diseño de la investigación (Bases §8) · fases I–VI · técnicas e instrumentos ·
fuentes de datos · criterios de validación · metodología de desarrollo.

- El corazón ya está escrito: [metodologia.md](../metodologia.md) (Scrum‑Cascada, DRY, sesiones,
  Definition of Done, indicadores §8, riesgos y compuertas §9). El capítulo lo **narra**, no lo
  duplica.
- **Instrumentos, con nombre y apellido:** pruebas automatizadas (pytest con `-W error`; el conteo
  vigente y su corrida de CI, en la sección 5),
  metas de sprint automatizadas (`scripts/meta_alpha.py`, 12/12), observación estructurada
  (indicador 3, con su protocolo: [protocolo_indicador3.md](../protocolo_indicador3.md)), juicio de
  expertos (instrumento Likert del [dossier G0, anexo A](../dossier_g0.md), aplicado con
  [protocolo_rnf04.md](../protocolo_rnf04.md)), medición reproducible de desempeño
  (`scripts/medir_rnf03.py`).
- **Las compuertas G0–G2 como decisión metodológica:** criterios de degradación declarados antes
  de conocer el resultado (G2 es el ejemplo estrella: la tabla de degradación existía desde la
  Fase 0 y se aplicó tal cual). Esto distingue el trabajo de un desarrollo ad hoc.
- Figura: el diagrama de trazabilidad objetivo → fase → sesión → UC → RF → prueba → commit →
  indicador (metodologia §7).

### Capítulo IV — Desarrollo de la propuesta

El más largo. Orden sugerido (el mismo del PLAN, que es el orden causal). **Nota de vigencia
(2026‑09‑23, INV‑034):** los conteos de este guion son los de la ERS vigente, no los de G0 (8 UC,
31 RF, 9 RNF, ocho pantallas); la fuente única de los conteos es [docs/ERS.md](../ERS.md) y la tabla
de la sección 5. Borrador escrito: [capitulos/04-desarrollo.md](capitulos/04-desarrollo.md).

1. **Requerimientos** — ERS: once UC (UC‑09 vacante), 42 RF (RF‑32 vacante), 10 RNF; el criterio de
   aceptación medible por RF.
2. **Modelo de datos** — decisiones que valen la pena contar: versionado híbrido (congelar y
   recomputar), variantes de insumos homónimos (el precio no uniforme de un insumo, sin ordinal
   para no confundirlo con el hallazgo adicional 8 → candidata R8, D2),
   rendimiento medido con clave foránea a la ejecución.
3. **Arquitectura** — núcleo cerrado / adaptadores abiertos; los contratos como única frontera;
   las dos guardias automáticas (las pruebas de `tests/unit/test_arquitectura.py`, conteo en la
   sección 5, + `scripts/guardia_nucleo.py` en la CI).
4. **Motor de costos** — la fórmula (la de jornal en NORMAS.md §4; la vigente, con destajo, en el
   docstring de `core/costing/motor.py` y la decisión D9; desfase registrado en INV‑074) y los dos errores clásicos que las pruebas
   vigilan (materiales divididos por rendimiento; administración y utilidad sumadas). La línea
   base como oráculo: pruebas antes que implementación.
5. **Presupuesto y curva** — cierre al 100 % por construcción (el caso didáctico cerraba al 99,30 %).
6. **Actualización masiva de precios (UC‑02)** — recalcular sin editar composiciones; histórico
   de cambios e incidencias (el dato que luego alimenta ML).
7. **Adaptador civil** — IFC (G1, con su salvedad) y reglas paramétricas con expresión y
   parámetros registrados en cada cantidad (lo que hace posible R1).
8. **Verificación R1–R7 y el informe** — una regla por inconsistencia del caso; el informe se
   genera siempre; hallazgos con severidad, impacto y `origen_id`.
9. **Extensibilidad (I5)** — tres adaptadores nuevos con el núcleo intacto; guía para terceros
   en el manual técnico.
10. **Módulos ML** — normalización (umbral 0,5; RF‑17 5/5), anomalías (Isolation Forest,
    semilla 42, abstención con n < 8), predicción (G2 → reglas con sensibilidad, limitación).
11. **Interfaz y API** — diez pantallas en dos secciones desde U1 (el Inicio de UC‑12 más las
    nueve anteriores); la API con 18 operaciones sobre 14 rutas; montos como texto en la frontera
    JSON; escenarios UC‑08 sin persistencia (D6).

Cada sección: el problema → la decisión → la evidencia (prueba o bitácora). Las bitácoras de
`docs/bitacora/` son la memoria de las decisiones: citarlas como anexo H.

### Capítulo V — Resultados y evaluación

Un apartado por indicador, con su cifra y su procedencia (tabla de la sección 5):

| Indicador | Resultado a redactar |
|---|---|
| 1. Inconsistencias | **7 de 7** detectadas, una por regla; más los hallazgos adicionales 8 (unidad del encofrado, R3) y 9 (las cinco discrepancias diarias que explican la brecha de 11,11 USD, sustento de R7/D1) de [linea_base.md §5](../linea_base.md), y el precio no uniforme de un insumo (sin ordinal; candidata R8, D2) |
| 2. Exactitud | desviación **0,00 %** frente a la línea base corregida; muy dentro de clase 3 AACE (−20 %/+30 %) |
| 3. Tiempo | la mediana de la reducción relativa del tiempo de la tarea de referencia T3, manual frente a sistema, con n, perfil, fecha y commit, medida en la fase Med con [protocolo_indicador3.md](../protocolo_indicador3.md) (enmienda de C4: ya no queda para la defensa). El recálculo de 100 partidas en **1,17 s** es RNF‑03, tiempo de máquina, y se cita como complemento, no como el indicador |
| 4. Extensibilidad | `git diff --stat core/` **vacío** tras telecom, industrial y sistemas; las pruebas de arquitectura (conteo en la sección 5) lo re‑verifican en cada corrida |
| 5. Desempeño predictivo | MAPE **12,46 %** · RMSE **5,10 USD** · R² **0,9974** — presentados como resultado de la **degradación declarada** (reglas), no como logro de ML |

Además: la evaluación ISO/IEC 25010, con el conteo de veredictos tal como lo da su fuente única,
la tabla de [calidad_iso25010.md §9](../calidad_iso25010.md) (no se reproduce aquí: se cita; contarlo
con las brechas a la vista es más fuerte que esconderlas), el plan IEEE 829 (suite y cobertura según
la sección 5, con su corrida de CI) y el juicio de expertos de RNF‑04, que se aplica en la fase Med
con [protocolo_rnf04.md](../protocolo_rnf04.md) sobre el anexo A del dossier.

### Conclusiones y recomendaciones

- Responder la pregunta principal y las cinco secundarias **una por una** (la tabla del
  esqueleto §4 dice dónde está cada respuesta; conclusión sin pregunta es relleno).
- **Limitaciones = las salvedades del dossier §4**, con nombre: G1 (IFC programático), G2
  (degradación por datos), RNF‑04 pendiente (juicio de expertos), RNF‑09 parcial (G1 contra un
  modelo programático) y RNF‑10 pendiente (CP‑07), con su fuente en
  [plan_pruebas.md §9](../plan_pruebas.md) y [calidad_iso25010.md §4, §8 y §9](../calidad_iso25010.md);
  RF‑16 acotado (según D5); RF‑20 no implementado (decisión C1‑7). RNF‑07 ya no es limitación: la
  CI lo verifica en Linux y Windows en cada cambio.
- **Recomendaciones que ya tienen semilla en el repo:** regla R8 (D2), flujo de creación de
  partidas (D5), IFC de modeladores reales, conectores de listas de precios (cada conector
  produce una lista que entra por UC‑02), evolución hacia sombra digital con rendimientos
  medidos (UC‑06 ya registra la realimentación de obra).
- **Capa en línea separada para el estudio de mercado (2026-11-25):** un recolector aparte, fuera de
  Sílice, que busca precios publicados y deja un archivo fechado (insumo, precio, moneda, fuente,
  enlace, fecha), compatible con la importación de listas (UC‑02 por lista; UC‑17 con fecha y fuente
  por fila) o con la futura entrada de cotizaciones al estudio de mercado; Sílice lo importa sin conexión,
  de modo que el programa sigue funcionando sin red (RNF‑08). Además del congelamiento que decidió el
  consejo del 2026-11-24, el sondeo del 2026-11-25
  ([bitácora](../bitacora/2026-11-25-sondeo-precios-en-linea.md)) confirmó que el raspado web no sirve
  hoy: Mercado Libre Venezuela y la tienda venezolana consultada bloquean la lectura automática, y el
  buscador general no devuelve precios venezolanos observados. La lista del proveedor queda como hipótesis
  de trabajo del consejo, en la lista cerrada de después de la defensa.

### Introducción

Una página de contexto, el problema en un párrafo (con el caso y su monto), el aporte en un
párrafo (verificación imposible-por-construcción + extensibilidad), y la estructura del
documento. Se escribe al final, cuando ya se sabe qué se está introduciendo.

## 4. Dependencias con G0 (qué bloquea qué)

| Decisión | Capítulo que la espera | Mientras tanto |
|---|---|---|
| D3 (OE7 vs complementario) | I (objetivos), título | redactar ambas variantes de los objetivos |
| D4 (fuente FCAS) | II (bases normativas) | nota «parámetro del caso de estudio» |
| D8 (BIM‑5D / sombra digital) | II, título, resumen | usar la terminología actual (ya declarada) |
| D1, D2 (R7, R8) | V (indicador 1 y hallazgos 8–9) | redactar con R7 dentro y R8 como candidata |
| D5, D6 (RF‑16, UC‑08) | IV §11 y conclusiones | describir lo implementado + la decisión documentada |

Nada de esto impide empezar: el orden de la sección 2 existe precisamente para eso.

## 5. Cifras citables y cómo regenerarlas

Toda cifra del texto sale de aquí. Si una medición se repite y cambia, se actualiza esta tabla
y se buscan sus usos en los capítulos.

Valores medidos el 31/08/2026 salvo que la fila indique otra fecha o corrida. Las cifras de pruebas
y cobertura citan su corrida de CI ([metodologia.md §6](../metodologia.md)); su fuente única es
[plan_pruebas.md §10](../plan_pruebas.md) ([metodologia.md §5.1](../metodologia.md#5-dry)).

**Enmienda de la fase C4 del cierre (2026‑09‑28).** El indicador 3 ya no queda «como medición de la
defensa»: la spec de cierre §5 (fila Med) lo mide antes de congelar, con el protocolo
[protocolo_indicador3.md](../protocolo_indicador3.md), escrito antes de medir; lo mismo el juicio de
expertos de RNF‑04 ([protocolo_rnf04.md](../protocolo_rnf04.md)). Sus filas, al final de la tabla,
quedan en «pendiente de Med» hasta que la fase Med las llene con su registro; ninguna cifra de esas
filas entra a un capítulo antes. Se actualizan, además, las filas de la suite, de las pruebas de
arquitectura y de la interfaz, a la corrida de CI con que se cruzó GC3.

| Cifra | Valor | Comando / fuente |
|---|---|---|
| Inconsistencias detectadas | 7 de 7 | `uv run pytest tests/integration/test_auditoria_7_de_7.py` |
| Desviación vs línea base | 0,00 % (± 0,01 por PU) | `uv run pytest tests/unit/test_costing.py tests/integration/test_presupuesto_linea_base.py` |
| Precios unitarios de la línea base | excavación 8,60 · tubería 10,19 · encofrado 33,24 · concreto 242,64 · relleno 52,58 USD (precios del caso al 28/04/2026; reproducidos en la CI del 2026‑09‑23) | [NORMAS.md §4](../../NORMAS.md) · `tests/fixtures/apu_linea_base.py` · `uv run pytest tests/unit/test_costing.py` (7 casos: los cinco PU y los dos errores clásicos) |
| Núcleo intacto | diff vacío | `git diff --stat <rama-adaptador> -- core/` · `uv run python scripts/guardia_nucleo.py --base main` |
| Pruebas de arquitectura | 83 casos (2026‑09‑28, commit `e7a0569` de la compuerta GC4, corrida de CI [36489551508](https://github.com/EugenioRRijo/tesis-apu-multidominio/actions/runs/36489551508); C5 no los cambia: 83 en `f629f94`) · 65 en `308eca5` (cierre de C3, corrida [36427904452](https://github.com/EugenioRRijo/tesis-apu-multidominio/actions/runs/36427904452)) · 66 en la verificación de GC1 del 2026‑09‑23 | `uv run pytest --collect-only -q tests/unit/test_arquitectura.py` · [bitácora del cierre, GC1](../bitacora/2026-09-23-cierre.md) |
| MAPE · RMSE · R² | 12,46 % · 5,10 USD · 0,9974 | `uv run python scripts/generar_resultados_ml.py` → [resultados_ml.md](../resultados_ml.md) |
| Recálculo masivo | 1,17 s / 100 partidas (31/08/2026, equipo de desarrollo); repetición del 23/09/2026 en otro equipo, tras la corrección del núcleo: 1,34 s. Depende del equipo; se vuelve a medir al congelar | `uv run python scripts/medir_rnf03.py` · [bitácora F.2](../bitacora/2026-08-31-F2-plan-pruebas.md) · [acta R2, T6.1](revisiones/R2-capitulo-4.md) |
| Suite y cobertura | 1 045 pruebas, 0 omitidas, en Linux y Windows · cobertura de `core/` 99 % (1 901 sentencias, 28 sin cubrir) (2026‑09‑29, commit `7545914`, fusionado a prueba con `main` = `503fec6`) · 735 pruebas y 98 % en la corrida [35950215309](https://github.com/EugenioRRijo/tesis-apu-multidominio/actions/runs/35950215309) (2026‑09‑23), referencia del capítulo IV hasta su resincronización | CI del PR #16, [corrida 36520879630](https://github.com/EugenioRRijo/tesis-apu-multidominio/actions/runs/36520879630) (`pytest -W error --cov=core …` y `coverage report --include="core/*"`, en su registro) · fuente única: [plan_pruebas.md §10](../plan_pruebas.md) |
| Requerimientos de la ERS | once UC (UC‑09 vacante) · 42 RF (RF‑32 vacante) · 10 RNF (ERS vigente al 2026‑09‑23, tras la extensión de U0.1) | [docs/ERS.md](../ERS.md) §2.2, §3.2 y §3.3 |
| Interfaz y API en `main` | diez pantallas en dos secciones (Trabajo e Investigacion) · 18 operaciones sobre 14 rutas (código de `main` en `ceb6b8e`, 2026‑09‑28) · nueve pantallas en `f1dda36` (2026‑09‑23), referencia del capítulo IV | `ui/app.py` (`PAGINAS`) · `api/rutas/` · [docs/api.json](../api.json) (`uv run python scripts/exportar_openapi.py`) |
| Actualización de precios (UC‑02) sobre la línea base | concreto +30,17025 USD/m³ en el PU y +50,082615 USD en el total; los demás renglones sin cambio (verificado en la CI del 2026‑09‑23, corrida [35950215309](https://github.com/EugenioRRijo/tesis-apu-multidominio/actions/runs/35950215309)) | `tests/fixtures/actualizacion_uc02.py` · `uv run pytest tests/integration/test_actualizacion_precios.py` |
| Supuestos de la muestra civil | sobreancho de excavación 0,10 m · espesor de fondo 0,10 m (supuestos declarados el 2026‑08‑29) | [data/samples/civil/README.md](../../data/samples/civil/README.md) |
| Aceptación de RF‑17 | 5 de 5 partidas parafraseadas en el primer puesto (umbral 0,5; criterio ≥ 80 %; corrida de cierre del 2026‑08‑31) | `uv run pytest tests/unit/test_normalizacion.py` · [bitácora I2](../bitacora/2026-08-31-I2-normalizacion.md) |
| Presupuestos multidominio (ARENAZA, real autorizado; los demás, construidos) | ARENAZA 1 109,29 y 5 410,73 USD · `MNT-001` 18 124,09 USD · `SIS-001` 16 093,89 USD (verificado en la CI del 2026‑09‑23, corrida [35950215309](https://github.com/EugenioRRijo/tesis-apu-multidominio/actions/runs/35950215309)) | `uv run pytest tests/integration/test_presupuesto_arenaza.py tests/integration/test_presupuesto_industrial.py tests/integration/test_presupuesto_sistemas.py` · `tests/fixtures/presupuestos_arenaza.py` |
| Total del caso | 1 586,61 USD · curva 99,30 % | [linea_base.md](../linea_base.md) · `data/linea_base/APUS_CLINICA.pdf` |
| Siete inconsistencias del caso didáctico (magnitudes) | encofrado 5,92 vs 4,48 m² (+32 %) · concreto 0,415 vs 0,224 m³ (+85 %) · curva 1 575,50 USD, 11,11 USD sin conciliar · relleno 1,30 vs ≈ 8,6 m³ · depreciación 0,03 vs 1,00 | [linea_base.md §5](../linea_base.md) · `tests/fixtures/apu_linea_base.py` |
| Dimensiones del caso didáctico | 24 m de PVC de 4" · cuatro tanquillas de 0,80 × 0,80 × 0,80 m con paredes de 0,10 m · cinco partidas | [linea_base.md §1](../linea_base.md) · `tests/fixtures/apu_linea_base.py` |
| Parámetros de costo del caso didáctico | FCAS 6,00 (600 %) · bono de alimentación 1,00 USD por obrero y día · administración 15 % · utilidad 10 %, en cascada | `core/contracts/apu.py` (`ParametrosCosto`) · [NORMAS.md §4](../../NORMAS.md) |
| Umbrales de la compuerta G2 (técnica según datos) | más de 200 registros por dominio: XGBoost con bosques aleatorios como contraste · de 50 a 200: razonamiento basado en casos · menos de 50: sistema de reglas con análisis de sensibilidad | [NORMAS.md §8.1](../../NORMAS.md) · `ml/prediction/reglas.py` (`tecnica_para`) |
| Inconsistencia del caso ARENAZA | tubo corrugado 80 m (cómputo) vs 90 m (presupuesto) | [data/telecom/fuentes/README.md](../../data/telecom/fuentes/README.md) · `uv run pytest tests/integration/test_auditoria_arenaza.py` |
| Metas de sprint | 12/12 | `uv run python scripts/meta_i6.py` |
| Conteo G2 | civil 5 · telecom 40 · industrial 4 · sistemas 9 (todos < 50; recuento multidominio M4.1) | [resultados_ml.md](../resultados_ml.md) (`uv run python scripts/generar_resultados_ml.py`) |
| Predicciones del caso | tabla PU base/estimado/rango | [resultados_ml.md](../resultados_ml.md) |
| Indicador 3: reducción del tiempo de elaboración | **pendiente de Med**: mediana de la reducción relativa (mín–máx) sobre la tarea T3, con n, perfil, fecha y commit | [protocolo_indicador3.md](../protocolo_indicador3.md) · bitácora de la fase Med |
| RNF‑04: juicio de expertos sobre el informe | **pendiente de Med**: promedio global (meta ≥ 4,0) y veredicto, con n, perfil, fecha, commit, las huellas del informe (SHA‑256 de la pantalla, `informe_rnf04.md`, y de la forma exportada, `informe_rnf04.xlsx`, la del archivo y la del contenido) y la forma sobre la que se juzgó cada afirmación (protocolo §1). Material regenerado en GC5 sobre `e5a8209`: 14 hallazgos (1 CRITICO, 12 ERROR, 1 ADVERTENCIA), siete reglas evaluadas, huella de la pantalla `1d7ba8d6…9077a840`; si la de Med difiere, se explica antes de medir (protocolo §1) | [protocolo_rnf04.md](../protocolo_rnf04.md) · bitácora de la fase Med |
| RNF‑10: CP‑07 | **pendiente de Med (GU1b)**: veredicto por escenario, tiempo y promedio del bloque B | [guion_prueba_arenia.md](../guion_prueba_arenia.md), CP‑07 · bitácora de la fase Med |

## 6. Tablero de avance

El tablero vive en un solo lugar: [capitulos/README.md](capitulos/README.md) (índice y estado de
los capítulos, con el resumen del proyecto para quien llega de nuevo). Se actualiza al cerrar
cada sesión de redacción, como la bitácora de un sprint.

**Calendario vigente (enmienda del 2026-12-02: entrega en junio de 2027).** La brecha entre los capítulos de
septiembre y la v9, con las tareas de 1 a 3 días, quién revisa y quién decide, está en
[2026-12-02-brecha-capitulos.md](2026-12-02-brecha-capitulos.md). Hitos:

| Hito | Fecha |
|---|---|
| Preparación (estructura, ficha de la v9, esqueleto, rúbrica y referencias) | 2026-12-03 → 2026-12-30 |
| Capítulo I al tutor | 2027-01-15 |
| Capítulo III al tutor | 2027-02-05 |
| Capítulo II al tutor | 2027-02-26 |
| Capítulo IV (la propuesta), a medida que se fusionan A y B; correcciones de I a III | 2027-03-01 → 2027-03-31 |
| Resultados, después de la evaluación de abril; capítulos IV y V al tutor | 2027-04-05 → 2027-05-11 |
| Conclusiones, introducción, correcciones y paso a Word | 2027-05-12 → 2027-06-02 |
| Entrega (fecha supuesta; la real la confirma Eugenio con la escuela) | 2027-06-04 |

R0-03 (la [ficha de la v9](2026-12-03-ficha-v9.md)) y R0-04 (título y orden de los capítulos) se hicieron el 2026-12-03.
Las secciones 1, 3, 4 y 5 de este guion siguen siendo de septiembre de 2026 (ver «Vigencia», al principio).
