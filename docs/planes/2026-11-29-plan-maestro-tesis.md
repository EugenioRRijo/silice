# Plan maestro de la tesis (2026-11-29 → junio de 2027)

**Estado:** APROBADO por Eugenio el 2026-11-29 · **Método:** `ecc:plan` · **Regla:** sin desviaciones (ver §1)

**Enmienda de fechas (2026-12-02, Eugenio):** «la tesis la entrego en junio del otro año, no en octubre». Las etapas se comprimen para entregar en **junio de 2027**; el contenido de cada una no cambia, y se agiliza con agentes en paralelo (como máximo 3 a la vez, `docs/manual_orquestacion.md`). La v9 del anteproyecto (Word, fuera del repositorio) tiene que llevar el mismo cronograma.

| Etapa | Antes | Ahora |
|---|---|---|
| 0. Reestructurar | 2026-11-29 → 2026-12-16 | Igual |
| D-1. Deuda | justo después del 2026-12-16 | 2026-12-17 → 2026-12-31 |
| 1. Diagnóstico | diciembre de 2026 | Igual, en paralelo con D-1 |
| 2. Diseño | enero a marzo de 2027 | Enero de 2027 (las especificaciones A y B y la enmienda del ERS ya están hechas); los capítulos I a III, hasta febrero |
| 3. Construcción | abril a julio de 2027 | Enero a marzo de 2027: A en enero y febrero, B en febrero y marzo; la API del modelo, el último paso, a fines de marzo |
| 4. Evaluación y cierre | agosto a octubre de 2027 | Abril y mayo de 2027: los tres grupos en abril; los capítulos IV y V en mayo |
| Entrega | octubre de 2027 | **Junio de 2027** |

**Enmienda del 2026-12-06 (Eugenio): el código, terminado antes de marzo.** «Me gustaría terminar antes de marzo para
tener un margen de pruebas y control; en ese tiempo yo escribo la tesis con Nicolaz y los expertos. Así lo que quedaría
hacer es arreglar el código desordenado y validar como tal el código para que sea una tesis de mención publicación.»
Prevalece sobre las filas D-1 y 3 de la tabla anterior. El contenido de cada etapa no cambia; cambian las fechas, y se
suma la validación.

| Cuándo | Claude (con agentes, como máximo 3 a la vez) | Eugenio |
|---|---|---|
| Hasta el 2026-12-16 | Cerrar D-1 y el carril del núcleo (AUD-E1, E2, E4, E3 y E6, con el aval del tutor comunicado por Eugenio el 2026-12-06: «el tutor avala toda decisión»), todo en ramas | Fusionar #163 y #164; poner la marca `medicion-v1` |
| 2026-12-17 → 2026-12-31 | Lo sellado y congelado (tarea 5, `a_decimal`, AUD-E5 que parte `aplicacion/hoja.py`) con **un solo** re-congelado con acta; empezar A y B en paralelo | Fusionar D-1 y el carril del núcleo |
| Enero de 2027 | A y B completas, con sus pantallas (el front se reabre al fusionar #163: «Al fusionar #163»); el orden del código del producto | Escribir la tesis con Nicolaz y los expertos |
| 2027-02-01 → 2027-02-15 | La API al final, como siempre: piloto y corrida oficial (tope de 20 USD) | Escribir |
| 2027-02-16 → 2027-02-28 | La validación (tabla siguiente) y la marca `v2.0-tesis`: **el código queda terminado** | Escribir |
| Marzo de 2027 | Margen de pruebas y control: solo arreglos | Revisar el programa terminado |
| Abril a junio de 2027 | Etapa 4 sin cambios: evaluación, capítulos IV y V, entrega | |

**Enmienda del 2026-12-12 (Eugenio): todo terminado el 31 de enero de 2027.** «Quisiera que para finales de enero
terminar lo que estaba en marzo», y después: «empecemos con lo nuevo». Prevalece sobre las filas de la tabla anterior
desde el 2026-12-17. El contenido de cada etapa no cambia; febrero y marzo quedan de margen y para escribir.

| Cuándo | Claude | Eugenio | Nicolaz y el tutor |
|---|---|---|---|
| 2026-12-12 → 2026-12-16 | Cerrar lo que está en curso; empezar la T1 de A | Fusionar lo pendiente | Nicolaz empieza los dos catálogos |
| 2026-12-17 → 2026-12-31 | El re-congelado con acta; A de T1 a T11 y el adaptador de Gemini con el cliente de mentira; B de T0 a T5; **la validación (metas de abajo) en paralelo** | | El tutor firma la §7 del protocolo (antes del 2026-12-19); Nicolaz cierra los catálogos (2026-12-19) y arma los bancos |
| 2027-01-01 → 2027-01-07 | **Peldaño 1** del [diseño de la corrida](../especificaciones/2026-12-02-corrida-api-design.md): llamadas reales, gratis y con casos ficticios; se congelan las instrucciones; B se termina | | Nicolaz entrega los bancos (2027-01-06) y las huellas (2027-01-07) |
| **2027-01-08** | El sello: el código medido queda congelado | Sella los bancos | — |
| 2027-01-09 → 2027-01-23 | **La corrida oficial**: A (180 peticiones) y después B (42 turnos), repartida en días | | — |
| 2027-01-24 → 2027-01-31 | Medición, la marca `v2.0-tesis` y solo arreglos fuera de lo medido | Revisa | — |

**Por qué cambia el orden de la validación.** La tabla del 2026-12-06 la ponía después de la corrida. Comprimida, eso
cambiaría el código ya medido. Por eso las metas de código ordenado se cumplen antes del 2027-01-08, y desde ese día
el código que se mide no cambia (protocolo, §0, paso 3).

**La API solo en la capa gratuita.** El proyecto de Google no tiene facturación (2026-12-12), así que el plan B pagado
del diseño de la corrida (§3) no está disponible. Los límites de `gemini-4-hydrogen` en la capa gratuita, vistos en AI
Studio ese día: 5 peticiones por minuto, 250.000 fichas de entrada por minuto y **20 peticiones por día**. Unas 222
peticiones (más los reintentos) dan de 13 a 15 días de corrida. Se vuelven a comprobar en el peldaño 1.

**El banco B de evaluación: 7 libros base sanos.** Nicolaz siembra a mano sobre 7 libros construidos sin errores (9
partidas cada uno, 63 en total, con una semilla distinta de la del banco de desarrollo y sin la variante hermana de
ese banco). Los genera Claude con el mismo generador de libros del banco de desarrollo; los errores y la clave son
solo de Nicolaz. Se declara como amenaza a la validez (protocolo, §9, «Sesgo del banco de desarrollo»): las partidas
sanas son de los mismos 9 oficios con los que se afinan las instrucciones.

**Si el 2027-01-08 no hay bancos sellados:** A se mide primero, cuando lleguen, y **B pasa a exploratoria** (§6: «B
pasa a exploratoria solo si el tiempo no alcanza»). Cada día de retraso del sello corre un día el final de la corrida.

**Un solo re-congelado para la capacidad A (Eugenio, 2026-12-12: «Uno solo al final»).** T3, T5, T6 y T7 tocan
archivos congelados del experimento (`asistente/propuestas.py`, `validacion.py`, `proveedores/base.py`,
`orquestador.py`, `tarifas.py`, `privacidad.py` y `precios_ia.json`; lista `archivos_del_auditor` de
`asistente/experimento/protocolo.json`). Se construyen en un carril propio y, antes del peldaño 1 (hacia el
2027-01-05), se hace **un** re-congelado con acta, como el del 2026-12-07, después de que un árbitro independiente
confirme que lo que decide el auditor no cambia. Lo que no toca congelados (T1, T2, T4 y T8 a T11) sigue por su
cuenta. La fila «el re-congelado con acta» de la tabla de arriba es este.

**Lo que queda igual:** la Parte II (los tres grupos con personas) sigue en abril de 2027, y la entrega en junio. Lo
que se adelanta es la Parte I del protocolo (los bancos), que su §0 ponía en la Fase 4.

**Metas de código ordenado y validado (adoptadas por Eugenio el 2026-12-06: «Adoptarlas»).** Se miden sobre el
producto (no sobre `scripts/` ni `tests/`, salvo donde se dice) y cada una se vigila con un trinquete en la CI que solo
baja:

| Qué se mide | Al 2026-12-09 (`main`; la cifra del 2026-12-06 entre paréntesis) | Meta al 2027-02-28 |
|---|---|---|
| Requisitos sin fila en la trazabilidad del plan de pruebas (`RF_SIN_PRUEBA`) | 17 (97 el 2026-12-06; PR #185, #216 y #219) | 0 |
| Funciones con complejidad ciclomática mayor que 10 (`scripts/trinquete_complejidad.json`, repositorio entero) | 40 (118 el 2026-12-06; PR #187, #188, #190, #214, #215 y #221); ninguna del producto por encima de 20. **Cumplida** | 40 o menos, y ninguna del producto por encima de 20 |
| Módulos del producto de más de 1.000 líneas (`MODULOS_GRANDES`) | 0 (9 el 2026-12-08: 4 del producto y 5 de `scripts/`; 12 el 2026-12-06; PR #220 y #221) | 0 |
| Rutas que llegan al núcleo profundo (`NUCLEO_PROFUNDO_EN_RUTAS`) | 0 (21 hasta el PR #218) | 0 |
| Archivos con mypy estricto (`[tool.mypy] files`) | 3 entradas: `aplicacion/cifras.py`, `api/errores.py` y el paquete `seguridad/` (2 el 2026-12-06; PR #186). El lote 12 (en curso, sin PR) añade `api/` | todo `core/`, `aplicacion/`, `api/`, `seguridad/` y `asistente/` |
| Mutantes detectados en el cálculo y las reglas (`core/costing/`, `core/verification/`) | 98,6 % (209 de 212; pasada 2, 2026-12-08, PR #192) | 80 % o más |
| Hallazgos de la auditoría del tutor (H01 a H22) | en curso | todos cerrados o declarados con su razón |
| Informe de calidad según ISO/IEC 25010 | existe en `docs/calidad_iso25010.md` desde 2026-08-31 (commit `7a206207`); falta comprobar que cubra cada característica | uno, con la evidencia de cada característica |

**Orden, con `ub-mode` («haz primero lo que ayuda a todas las fases»):** lo sellado se ordena justo después de
`medicion-v1` y antes de construir A y B, para que haya un solo re-congelado y la corrida oficial de febrero mida sobre
el código ya ordenado. La IA nunca escribe un número final, y la API sigue siendo el último paso.

**Nombre de la marca (2026-12-06):** la marca del código terminado se llama `v2.0-tesis` y no `v1.0-tesis`, porque esa
etiqueta ya existe: es la del 2026-10-15 («release: version 1.0 para la tesis», sobre `v1.0.0`), y una etiqueta
publicada no se mueve.

**Fuentes:**
- el diseño [docs/especificaciones/2026-11-29-cadena-ia-design.md](../especificaciones/2026-11-29-cadena-ia-design.md);
- los consejos del 2026-11-29 (lugar de la IA y calidad de la tesis);
- la evaluación de tutor del anteproyecto v8 (nota 3 de 5: lo que debilita la tesis es una IA medida con opinión y un problema que no sostiene el título).

## 1. Regla para no desviarse

- Hay **una sola línea de trabajo** hasta defender, alineada con las 4 fases del anteproyecto: diagnóstico (nov-dic 2026), diseño (ene 2027), construcción (ene-mar 2027) y evaluación (abr-may 2027), con entrega en junio de 2027 (enmienda de fechas del 2026-12-02).
- Toda idea nueva va a la **lista cerrada «después de defender»** (§8).
- El plan solo cambia por decisión de Eugenio, anotada en `docs/ESTADO.md` §4 con su fecha.
- La tesis se demuestra con **dos IA medidas, A y B** (D1), cada una contra su regla. C1 es exploratoria; C4 y C5 son trabajo futuro.

## 2. Decisiones que bloquean (primera semana)

> **D1 DECIDIDA el 2026-11-29 por Eugenio: A y B.** Son dos IA, medidas por separado y en orden: **A = C3** (cotizaciones frente a MaPreX) primero, y **B = C2** (sentido) después. Si el tiempo no alcanza, B pasa a exploratoria y A no. La orquestación está en [2026-11-29-orquestacion-etapa0.md](2026-11-29-orquestacion-etapa0.md). Gemini no está disponible hasta ~2026-12-02.

| # | Decisión | Quién | Tope | Destraba |
|---|---|---|---|---|
| D1 | La IA central: **C3** (leer cotizaciones y contrastarlas con MaPreX; el v8 ya mide «al menos cuatro horas por presupuesto») o **C2** (revisión de sentido) | Eugenio y Nicolaz | 2026-12-03 | La v9, el protocolo y el banco |
| D2 | Si D1 = C3: ¿la cotización del proveedor puede ir a la nube, o solo con un modelo local? | Eugenio | 2026-12-03 | El proveedor y la lista blanca |
| D3 | El tope de gasto de API (T20). Hasta entonces, la capa gratuita de AI Studio **solo con casos construidos** | Eugenio | **Decidido el 2026-12-02**: 5 USD al mes por instalación y 20 USD de tope de la corrida (RNF-32; [diseño de la corrida](../especificaciones/2026-12-02-corrida-api-design.md)) | Correr los bancos |
| D4 | La carta de la empresa: el número de presupuestos viales de 3 años, si conserva costos finales, y el permiso para publicar resultados agregados | Eugenio, con la empresa | 2026-12-13 → **en pausa** (2026-12-03: Eugenio pausó los escritos formales; ver ESTADO §4) | El título (viales u obras civiles; **fijado por Eugenio el 2026-12-03**) y el P50/P80 |
| D5 | El compromiso escrito del experto externo, con nombre y fecha | Eugenio | 2026-12-13 → **en pausa** (2026-12-03; hace falta antes de la Etapa 4) | La verdad de referencia y el kappa |
| D6 | El reparto con Nicolaz. Propuesta: él hace el diagnóstico, el catálogo de errores y la siembra a ciegas; Eugenio, el sistema, la IA y el protocolo | Los dos | 2026-12-06 | Quién hace cada tarea |
| D7 | El tutor aprueba la v9 y el protocolo | Prof. Cepeda | Antes de 2027-01 | Todo lo de 2027 |

## 3. Etapa 0: reestructurar (2026-11-29 → 2026-12-16, sin tocar el producto)

| # | Entregable | Skill | Depende de | Estado |
|---|---|---|---|---|
| 0.1 | **v9 del anteproyecto**, como Word con cambios controlados sobre el v8 (detalle abajo) | `docx` y `ecc:scientific-thinking-scholar-evaluation` | D1 | pendiente |
| 0.2 | Corregir el diseño de la cadena: la IA central va primero, C4 pasa a trabajo futuro y se reutiliza el registro de propuestas que ya existe | `ecc:product-capability` | — | hecho el 2026-11-29 |
| 0.3 | **El protocolo de evaluación**: tres grupos (Excel, Sílice sin IA y Sílice con IA), tareas, cronómetro, NASA-TLX y SUS, siembra a ciegas, criterio de éxito y de fracaso en blanco para el tutor, y el plan si la IA pierde | `ecc:eval-harness` | D1 | hecho el 2026-12-01 (b45d5bbb), aprobado por los revisores de hechos y de requisitos |
| 0.4 | **El banco construido** de la IA central y su **alternativa por reglas**, como script local con pruebas (el patrón de `scripts/medir_inyeccion.py`: los resultados se guardan fuera del repositorio) | `ecc:tdd-workflow` | D1 | A: hecho el 2026-12-01 (07ccb413), aprobado por el revisor de pruebas; B: en curso (E0-04) |
| 0.5 | Las instrucciones de la IA central, probadas en AI Studio con el banco construido | — | D1, D3 | **movida al final** el 2026-12-02 por decisión de Eugenio («dejemos pendiente esa api, ese será el último paso que hagamos»), para no gastar en la API de Gemini antes de tiempo: primero se construye y se prueba todo el arnés con el proveedor guionado, y la API real entra solo al final, por lotes y con tope (D3): una prueba gratuita y un piloto de centavos con el banco de desarrollo y una sola corrida oficial (aprobado por Eugenio el 2026-12-02: «Los tres pasos finales con la API no esperan a D2. apruebo»). Se hace como T12 de la especificación A y T10 de la especificación B, con Gemini 4 Hydrogen en `low` y el [diseño de la corrida](../especificaciones/2026-12-02-corrida-api-design.md) (2026-12-02) |
| 0.6 | Los borradores de la carta a la empresa y del compromiso del experto (los envía Eugenio). La carta pregunta también D2 | — | — | hecho el 2026-11-29, en la carpeta «Decisiones Silice» del escritorio (fuera del repositorio); **el envío queda en pausa** desde el 2026-12-03 por decisión de Eugenio (ESTADO §4) |
| 0.7 | Las decisiones de arquitectura de la cadena (ADR 13 a 18) | `ecc:architecture-decision-records` | — | aceptadas por Eugenio y escritas en `docs/arquitectura.md` el 2026-12-01 (72dc5382) |
| — | **No tocar** la medición temprana del 2026-12-16 | — | — | — |

**Qué cambia en la v9 (0.1):**
- La interrogante central y los objetivos incluyen la IA.
- El objetivo 4 se mide en tres grupos y con NASA-TLX.
- Se quita la valoración del asistente por opinión de los economistas.
- El P50/P80 y el costo final pasan a exploratorio.
- Sale la lectura de modelos de edificaciones.
- El aporte reclamado deja de ser «la Arquitectura Limpia, un enfoque poco explorado».
- Se agrega literatura de errores en hojas de cálculo (Panko, EuSpRIG) y el contraste con la IA del antecedente de Picón y Hernández (2026).
- Se agrega al planteamiento el problema de los errores en los presupuestos, que el diagnóstico medirá. **Enmienda del
  2026-12-02 (Eugenio aprobó la recomendación del guion del diagnóstico):** el diagnóstico registra los **tipos** de
  error, sin frecuencias; contarlos exige auditar libros, que es otra medición (C3 de la brecha de los capítulos).
- Si cambia el título, hay que rehacer la carta del tutor.

## 4. Etapa 1: diagnóstico (diciembre de 2026, Fase 1 del v8)

- Cronometrar en la empresa el contraste de cotizaciones y la preparación de reajustes (la línea base).
- Contar los presupuestos y los costos finales disponibles.
- Nicolaz arma el catálogo de tipos de error antes de leer las reglas de auditoría.
- Con D4 se fija el título.

## 5. Etapa 2: diseño (enero de 2027, Fase 2)

- La especificación detallada de la IA central (`ecc:product-capability`).
- Ajustar los ADR 13 a 18 (aceptados el 2026-12-01) si la especificación detallada lo pide; el ADR 15 depende de D2.
- Calibrar los umbrales de las reglas con los economistas y someterlos al experto.
- La enmienda de la ERS (los RF y RNF de la IA central).
- La redacción de los capítulos I a III.

## 5 bis. Tarea de deuda D-1 (2026-12-17 → 2026-12-31; aprobada por Eugenio el 2026-12-01)

Sale de la auditoría de código limpio (ub-mode + ECC) del 2026-11-29. Cada arreglo va con TDD y ub-mode: prueba en rojo primero, y después el cambio mínimo.
- **A1. Un solo lector de cifras.** `aplicacion/composicion.py:92` (`decimal_desde_texto`, que usa `Decimal(texto)` con punto) pasa a la regla única `aplicacion/cifras.py:67` (`cifra_escrita`). Antes hay que comprobar qué manda hoy el front. Es condición para la IA A.
- **A2. Un error del programa no se presenta como culpa del archivo.** `api/rutas/hoja_libro.py:161` usa la misma frontera que `api/rutas/libros.py:524` (`_rechazo`): 422 para lo que es del usuario, 500 con la traza en el registro para lo demás.
- **A4 y A5 y los atajos C (adoptados el 2026-12-01: Eugenio toma siempre las recomendaciones de ub-mode y de ECC):**
  - un único traductor de errores a HTTP en la frontera de la API;
  - los lectores de respuesta en `frontend-desktop/src/api/` para las rutas que use la IA (ADR 18);
  - un tope de complejidad C901 en modo trinquete y mypy en la CI, empezando por los módulos nuevos;
  - una regla de ESLint contra `Number()` sobre montos.
- **A6. Una sola huella LF:** `aplicacion/manifiesto_corrida.py:57` y `scripts/medicion_ia/__init__.py` (`huella_lf`) hacen lo mismo; al descongelar `aplicacion/` queda una sola, pública, y la otra la importa (hallazgo del constructor de E0-04, 2026-12-02).
- **A3. El primer arranque no falla en silencio.** `operacion/lanzador.py:304`: si no hay cuentas y no se pudo emitir el código de instalación, se avisa en la consola y se registra con traza.

## 6. Etapa 3: construcción (enero a marzo de 2027, Fase 3)

**Orden, con TDD (`ecc:tdd-workflow`) y la suite completa al cerrar cada tarea:**
1. Ampliar `TipoPropuesta` y el registro `ia_*` con un tipo para A y otro para B (ADR 14), con una marca que el protocolo pueda comprobar en `ia_sesiones` e `ia_llamadas`.
2. El proveedor de Gemini en `asistente/proveedores/` (ADR 15).
3. La IA central de punta a punta: la propuesta, la cita, la aceptación y la entrada al módulo determinista.
4. Su pantalla, con `disenar-desde-la-tarea` e `interfaz-silice`.
5. El registro de costo por libro (`ecc:cost-aware-llm-pipeline`).

**Orden según D1:** primero A, después B. B pasa a exploratoria solo si el tiempo no alcanza, **no** si A pierde: que una capacidad pierda frente a su regla es un hallazgo y se informa (corregido el 2026-12-01; antes decía «la segunda capacidad solo entra si la central ya ganó»). Cada rama pasa por `ecc:code-review`, los revisores `silice-rev-*` y el árbitro; el PR lo fusiona Eugenio.

## 7. Etapa 4: evaluación y cierre (abril y mayo de 2027, Fase 4; entrega en junio de 2027)

- Los tres grupos con los economistas, el kappa con el experto y la estadística descriptiva.
- Los capítulos IV y V, revisados con `ecc:scientific-thinking-scholar-evaluation`.
- Ensayos de la defensa.

## 8. Lista cerrada «después de defender»

- SaaS multiempresa (PostgreSQL por esquema y C1 para sumar clientes).
- Armar desde el pliego y los códigos COVENIN automáticos.
- Conformidad entre la oferta y el pliego.
- Sustitución de materiales por escasez.
- Vigía de decretos en Gaceta.
- C4 (con un catálogo de series más amplio) y C5.
- Catálogo compartido entre constructoras (descartado por ahora).
- Tipos de TypeScript generados desde `docs/api.json` (ver ADR 18).
- **Del diagnóstico del «prompt maestro» (2026-12-01; se usó solo para comparar):**
  - impedir que borrar un proyecto arrastre el registro forense (`ON DELETE CASCADE` en `registro_cambio` y `eslabon_version`);
  - el estado del hallazgo (abierto, justificado, corregido o descartado);
  - choques What-If por categoría (asfalto, agregados, transporte e inflación);
  - un visor forense unificado;
  - nombres de severidad traducidos al presentar;
  - sub-APU con el patrón de la mezcla publicada como insumo.
  - **No se toman:** Supabase o la nube, el trigger en la base, las fórmulas del prompt (rompen la línea base: 533,70 contra 8,60), la paleta azul marino, las notificaciones en tiempo real y el recálculo en cascada silencioso.

## 9. Riesgos

| Riesgo | Probabilidad | Qué hacer |
|---|---|---|
| La empresa entrega pocos datos viales | Alta | D4 en diciembre; con menos de 4 o 5, «obras civiles» |
| No se consigue el experto externo | Alta | D5; si no, que siembre el autor que no escribió las reglas, declarado como límite |
| Se amplía el alcance otra vez | Alta | La lista cerrada (§8) |
| El tutor rechaza la v9 | Media | Llevarle cambios controlados, no un documento nuevo |
| La IA central pierde frente a las reglas | Media | Medir en dos ejes (acierto, y tiempo y esfuerzo), pactado antes con el tutor; perder es un hallazgo |
| La privacidad en C3 | Media | D2; si no se permite, un modelo local o C2 |
| El costo de la API | Baja | Capa gratuita con casos construidos; Gemini 4 Hydrogen en `low` por lotes; la escalera del gasto y los topes del [diseño de la corrida](../especificaciones/2026-12-02-corrida-api-design.md) (2026-12-02) |
