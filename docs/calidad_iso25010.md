# Evaluación de calidad del producto (ISO/IEC 25010)

> **Actualización del 2026-12-18 (carril de las capacidades A y B).** Las secciones 1 a 8 y 10 siguen describiendo
> `main` en `77918efe`, como el 2026-12-09. Lo que cambia con el carril (las capacidades A y B y el lote de mypy de
> `asistente/`) está en la [§12](#12-actualización-del-2026-12-18-capacidades-a-y-b), evaluado sobre la rama
> `feature/mypy-asistente` en `baef0ff4`. Las filas del resumen (§9) que cambian llevan la fecha, y la §11 está al día.

> **Versión del 2026-12-09.** Reemplaza la versión de la sesión F.2 (2026-08-31, actualizada en la fase C4 el
> 2026-09-28 y tocada por última vez el 2026-10-19). Aquella describía el programa con Streamlit y el Visor 3D; la
> versión anterior queda en el historial de git de este archivo.

Evaluación de Sílice contra el modelo de calidad de producto de ISO/IEC 25010, con los requisitos no funcionales (RNF)
de [ERS.md §3.3](ERS.md#33-requisitos-no-funcionales-isoiec-25010) y sus enmiendas. Se evalúa `main` en `77918efe`
(fusión del PR #225, 2026-12-09): la API FastAPI (`api/`) y la interfaz React (`frontend-desktop/`) servidas por un solo
proceso Uvicorn (`api.main:app`), según [ESTADO.md §1](ESTADO.md).

**Qué cuenta como evidencia.** Cada afirmación cita una prueba (`archivo::prueba`), una guardia o un trinquete
(`archivo:línea`), una cifra medida con su comando o un PR. Las cifras «medidas hoy» se tomaron el 2026-12-09 en el
equipo de desarrollo (Windows 11, AMD64 de 16 núcleos, Python 3.13.13) sobre `77918efe`. Las cifras de la CI son de la
corrida 48387878150 del repositorio `silice` (`main` en `560ea806`, fusión del
PR #223, el mismo día) y de la corrida del instalador
48406423279 (rama del lote 13B, PR #225). Las corridas se citan por su número: se abren en la pestaña Actions de `{owner}/{repo}`.

**Por qué este informe sí registra cifras.** La versión F.2 remitía la suite y la cobertura a
[plan_pruebas.md §10](plan_pruebas.md), que sigue registrando la corrida de la compuerta GC6 (2026-09-29). Hasta que
§10 se ponga al día, las cifras de hoy van aquí con su fecha y su comando (§11).

**Estados que usa el informe:** *evaluada con evidencia* (hay prueba, guardia o medición de hoy para lo que la
característica pide); *evaluada en parte* (hay evidencia, pero queda una brecha declarada); *se evalúa en abril con
personas* (la meta exige personas y se mide en la Etapa 4 del
[plan maestro](planes/2026-11-29-plan-maestro-tesis.md), línea 14: «Abril y mayo de 2027: los tres grupos en abril»);
*no aplica*.

## Norma y versión

La tesis usa el modelo de producto de **ISO/IEC 25010:2011**, de ocho características: la tabla de
[ERS.md §3.3](ERS.md) (líneas 1252 a 1275) organiza los RNF en Adecuación funcional, Fiabilidad, Eficiencia de
desempeño, Usabilidad, Mantenibilidad, Portabilidad, Seguridad y Compatibilidad, y este informe conserva esas ocho.
La edición la nombra la especificación de la 1.0.0
([2026-10-11-silice-s5-producto-instalador-design.md:239](especificaciones/2026-10-11-silice-s5-producto-instalador-design.md)):
«Se usan los nombres de la edición de 2011». La entrada de la norma en [referencias.md](tesis/referencias.md)
(línea 758) sigue «pendiente», con sus datos bibliográficos por verificar.

**Nota sobre la revisión de 2023 (por confirmar).** El repositorio no contiene el texto de ISO/IEC 25010:2023; lo que
sigue es de memoria y hay que confirmarlo contra la norma antes de citarlo en la tesis. La revisión pasa a nueve
características: agrega **Seguridad física** (*Safety*), renombra **Usabilidad** como **Capacidad de interacción**
(*Interaction capability*) y **Portabilidad** como **Flexibilidad** (*Flexibility*), y deja las otras seis con su nombre.
Correspondencia con este informe:

| 2011 (este informe) | 2023 (por confirmar) | Cambio que afecta a Sílice (por confirmar) |
|---|---|---|
| Adecuación funcional | Adecuación funcional | ninguno |
| Eficiencia de desempeño | Eficiencia de desempeño | ninguno |
| Compatibilidad | Compatibilidad | ninguno |
| Usabilidad | Capacidad de interacción | «estética» y «accesibilidad» se reorganizan (compromiso del usuario, inclusividad, asistencia al usuario) y se agrega la autodescripción |
| Fiabilidad | Fiabilidad | «madurez» pasa a «ausencia de fallos» (*faultlessness*) |
| Seguridad | Seguridad | se agrega la resistencia (*resistance*) |
| Mantenibilidad | Mantenibilidad | ninguno |
| Portabilidad | Flexibilidad | se agrega la escalabilidad |
| — | Seguridad física | característica nueva (restricción operativa, identificación de riesgos, falla segura, aviso de peligro, integración segura) |

Sílice no controla equipos ni procesos físicos, así que Seguridad física quedaría como *no aplica* o, a lo sumo, con
evidencia indirecta (la IA nunca escribe un número final; los avisos de las reglas no bloquean a la persona). Esa
lectura también está **por confirmar**.

## 1. Adecuación funcional

**RNF:** RNF-01 (exactitud del presupuesto frente a la línea base corregida, [ERS.md:1256](ERS.md)).

**Corrección funcional (RNF-01).** El presupuesto de la línea base se reproduce con desviación 0,00 %: los cinco
precios unitarios dentro de ± 0,01 y los totales exactos en `Decimal`, muy dentro de la clase 3 de AACE que pide la
meta. Evidencia: `tests/unit/test_costing.py::test_precio_unitario_reproduce_la_linea_base` (línea 32) y
`tests/unit/test_budget.py::test_presupuesto_reproduce_1586_61`. La prueba de aceptación de la tesis sigue en
**7 de 7 inconsistencias detectadas** (indicador 1): `tests/integration/test_auditoria_7_de_7.py::test_detecta_las_siete_inconsistencias`
(línea 25). Las reglas que las detectan están selladas por la etiqueta `reglas-congeladas-2026-12-07`
(`tests/unit/test_sellos_de_reglas.py`, [ESTADO.md §2](ESTADO.md)). La mutación de `core/costing/` y
`core/verification/` (§5) mide además que esas pruebas detectan cambios en el cálculo: 209 de 212 mutantes.

**Pertinencia funcional.** El informe de auditoría se genera siempre, sin pedirlo (principio 7 de
[NORMAS.md §2](../NORMAS.md)): `elaborar()` (`core/budget/presupuesto.py:124`) no tiene un modo sin auditoría, y lo
comprueba `tests/unit/test_budget.py::test_elaborar_siempre_devuelve_informe` (línea 328).

**Completitud funcional.** El estado de cada RF vive en [plan_pruebas.md §8](plan_pruebas.md) (fuente única, INV-032).
Hoy:
- **17 de 221 RF no tienen fila de prueba** (`RF_SIN_PRUEBA`, `tests/unit/test_arquitectura.py:2219`): RF-226 a RF-242,
  la cadena con IA (capacidades A y B), propuesta y sin construir. La guardia
  `tests/unit/test_arquitectura.py::test_todo_rf_tiene_fila_en_el_plan_de_pruebas` impide que aparezca otro RF sin fila.
  Bajó de 87 a 31 con el PR #185, a 18 con el #216 y a 17 con el #219.
- **RF-16** sigue parcial: la persistencia de la partida creada desde una propuesta no existe
  ([plan_pruebas.md:208-209](plan_pruebas.md)). Además, la prueba de su precarga en pantalla se retiró con Streamlit (`plan_pruebas.md:177`).
- **RF-20** (diferencial de UC-04) sigue no implementado y declarado en limitaciones (`plan_pruebas.md`, fila RF-20).
- La página de escenarios de UC-08 ya no es de Streamlit: es `frontend-desktop/src/paginas/escenarios/index.tsx`.

**Veredicto: evaluada en parte.** La corrección y la pertinencia cumplen; la completitud tiene tres brechas declaradas
(RF-16, RF-20 y los 17 RF de la cadena con IA, que se construyen de enero a marzo de 2027 según el plan maestro).

## 2. Fiabilidad

**RNF:** RNF-02 (reproducibilidad, [ERS.md:1257](ERS.md)) y RNF-14 (reproducible y sin conexión,
[ERS.md:1269](ERS.md)).

**Madurez.** La suite corre en verde con `-W error` (ninguna advertencia tolerada) en Linux y en Windows en cada PR, y
la CI falla si hay alguna prueba omitida (`.github/workflows/ci.yml:163-171`, `scripts/verificar_omitidas.py`). En la
corrida 48387878150: **16.351 pruebas pasadas y 0 omitidas** en Ubuntu, en 827,75 s. El tamaño de la suite medido hoy
está en §5.

**Reproducibilidad (RNF-02).** Un presupuesto se reconstruye con los precios vigentes a su fecha y da el mismo
resultado: `tests/integration/test_persistencia.py::test_precios_se_reconstruyen_a_fecha` (línea 61) y
`tests/integration/test_actualizacion_precios.py::test_el_presupuesto_anterior_sigue_reconstruyendose_a_su_fecha`
(línea 459). Todo lo estocástico fija semilla.

**Sin conexión (RNF-14).** Toda la suite corre bajo una guardia de red única que solo admite 127.0.0.1, ::1 y `localhost`
(`tests/conftest.py:29` y `:219`); la comprueban `tests/unit/test_guardia_red.py::test_una_conexion_fuera_del_equipo_falla_con_un_error_claro`
(línea 33) y `::test_un_intento_tragado_queda_registrado_y_falla_la_sesion` (línea 55). La CI la corre con
`HF_HUB_OFFLINE=1` (`.github/workflows/ci.yml:108`).

**Tolerancia a fallos.** Una regla que no puede evaluarse da un hallazgo INFO sin interrumpir a las demás (RF-23):
`tests/unit/test_verification.py::test_r1_reporta_la_regla_que_no_puede_evaluar` (línea 411) y
`::test_r5_reporta_un_balance_que_no_puede_evaluar` (línea 472). Una lista de precios malformada se rechaza antes de
valorar: `tests/integration/test_actualizacion_precios.py::test_leer_lista_precios_rechaza_lo_que_no_es_un_numero_no_negativo`
(línea 185). Un rendimiento atípico advierte sin impedir el registro (RF-27):
`tests/unit/test_anomalias.py::test_rendimiento_desviado_es_atipico_pero_el_veredicto_no_prohibe` (línea 117).

**Capacidad de recuperación.** El administrador crea y descarga respaldos:
`tests/unit/test_api_admin.py::test_crear_un_respaldo_y_descargarlo` (línea 395). La prueba de humo del instalador
(corrida 48406423279, paso 7) actualiza con Sílice en marcha y bases viejas sin migrar: deja un juego de migración,
y las dos bases quedan en `head` y cuadran con su ficha. Las migraciones bajan y vuelven a subir
(`tests/integration/test_migraciones.py`, RNF-20, §5).

**Disponibilidad.** No hay meta de disponibilidad en la ERS: Sílice es un programa local. Lo único medido es que el
servidor arranca y responde a la salud (§6).

**Veredicto: evaluada con evidencia.**

## 3. Eficiencia de desempeño

**RNF:** RNF-03 (recálculo masivo, [ERS.md:1258](ERS.md)), RNF-11 (la hoja, [ERS.md:1266](ERS.md)) y RNF-15 (el control
de obra, [ERS.md:1270](ERS.md)). Los tres se juzgan en el equipo de desarrollo.

**Comportamiento temporal, medido hoy:**

| RNF | Comando | Resultado del 2026-12-09 | Umbral | Antes |
|---|---|---|---|---|
| RNF-03 | `uv run python scripts/medir_rnf03.py` (100 partidas, 41 insumos con precio nuevo) | tres corridas: 2,65; 2,16 y 2,57 s | < 5 s | 1,17 s (2026-08-31) |
| RNF-11 | `uv run python scripts/medir_rnf11.py` (hoja de 500 puntos) | mediana de cinco tras una de calentamiento: 0,074 s | ≤ 2 s | 0,125 s (2026-10-05) |
| RNF-15 | `uv run python scripts/medir_rnf15.py` (500 partidas, 52 períodos, 26 valuaciones) | registro 0,685 s; opciones 0,288 s | ≤ 2 s cada uno | sin registro previo en §10 |

Los tres cumplen. El tiempo de RNF-03 es más del doble del de agosto, aunque sigue por debajo de la mitad del umbral;
no se investigó por qué: puede ser la carga del equipo durante la medición o el crecimiento del código (**por
confirmar** con una medición en reposo). La CI vuelve a medir RNF-11 en cada corrida y solo registra la cifra
(`.github/workflows/ci.yml:173-175`); en la corrida 48387878150 dio una mediana de 0,014 s.

**Utilización de recursos.** El instalador básico pesa **107,2 MB de 150 MB** (corrida del instalador 48406423279, paso
«Tamaño contra RNF-19», que falla si se pasa). El `dist` de la interfaz tiene un tope de 15.000.000 bytes
(`frontend-desktop/scripts/verificar_dist.mjs:7`), que el trabajo `interfaz` de la CI comprueba
(`.github/workflows/ci.yml:251`).

**Capacidad.** Los escenarios de RNF-11 y RNF-15 fijan el tamaño probado (500 puntos; 500 partidas con 26
valuaciones). No hay meta de usuarios simultáneos.

**Veredicto: evaluada con evidencia.**

## 4. Usabilidad

**RNF:** RNF-04 (el informe se entiende sin formación, [ERS.md:1259](ERS.md)), RNF-10 (capacidad de aprendizaje,
[ERS.md:1265](ERS.md)), RNF-13 (capacidad de uso de la hoja, [ERS.md:1268](ERS.md)), RNF-17 (revisar un paquete y
registrar una clave, [ERS.md:1275](ERS.md)), RNF-23 (accesibilidad, [ERS.md:1524](ERS.md)), RNF-29 (autocompletado
operable con teclado y lector de pantalla, [ERS.md:1669](ERS.md)) y RNF-30 (la ayuda se entiende,
[ERS.md:1719](ERS.md)).

**Lo que mide la máquina hoy:**
- **Operabilidad y accesibilidad del autocompletado (RNF-29):** pruebas de la interfaz en
  `frontend-desktop/src/comun/CampoConBusqueda.test.tsx` y `CampoConBusquedaEnCelda.test.tsx` (combobox ARIA y teclado).
- **Protección contra errores del usuario:** un código de partida escrito sin elegir ni confirmar no se guarda en
  Componer (RF-168, PR #219: `frontend-desktop/src/paginas/componer/ComponerPartida.test.tsx`). La ayuda tiene una
  prueba por requisito en `frontend-desktop/src/`:
  - RF-185, el «¿Qué es esto?» de cada pantalla: `comun/ayuda/AyudaDeLaPantalla.test.tsx` y `comun/ayuda/catalogo.test.ts`;
  - RF-186 (guías) y RF-187 (glosario): `comun/ayuda/catalogo.test.ts`, y para RF-187 también
    `comun/ayuda/glosarioSinCifrasAjenas.test.ts`;
  - RF-188, «Empiece aquí»: `comun/ayuda/empiezaAqui.test.ts` y `paginas/inicio/VistaGeneral.test.tsx`;
  - RF-189, enlaces con `?tema=` y aviso de cambios sin guardar: `paginas/acerca/Acerca.test.tsx` y
    `comun/ayuda/EnlaceDeAyuda.test.tsx`.
- **Reconocibilidad:** la versión que se medirá con personas está fijada en la marca `medicion-v1`
  ([ESTADO.md §2](ESTADO.md)) y no cambia.

**Lo que no está evaluado y cuándo se evalúa:**
- **RNF-04, RNF-10, RNF-13, RNF-17 y RNF-30** exigen personas. Se miden en **abril de 2027**, en la Etapa 4 del
  [plan maestro](planes/2026-11-29-plan-maestro-tesis.md) (línea 14), con el
  [guion de la prueba con usuarios](tesis/2026-11-23-guion-prueba-con-usuarios.md): tareas cronometradas, la **prueba
  de comprensión** de seis alertas (líneas 144 a 223 del guion) y el cuestionario **SUS** (línea 99), sobre
  `medicion-v1`. Hoy no hay ningún resultado y este informe no anticipa ninguno. Qué instrumento de abril cierra cada
  RNF (por ejemplo, el bloque B que piden RNF-10 y RNF-13 frente al SUS) está **por confirmar**: el guion dice que el SUS
  no figura entre los cuatro instrumentos del anteproyecto v8 (línea 16).
- **RNF-23:** el tamaño del `dist` se comprueba solo (§3); el contraste, el teclado, 1366 × 768 y
  `prefers-reduced-motion` no tienen prueba automática. Es un límite declarado en la propia ERS
  ([ERS.md:1524](ERS.md)) y en [plan_pruebas.md §9](plan_pruebas.md).
- **Estética de la interfaz:** sin métrica en la ERS. La revisión de diseño la hace el revisor de diseño en cada tarea
  que toca `frontend-desktop/`.

**Veredicto: se evalúa en abril con personas.**

## 5. Mantenibilidad

**RNF:** RNF-05 (agregar un dominio no modifica `core/`, [ERS.md:1260](ERS.md)), RNF-06 (cobertura del núcleo ≥ 80 %,
[ERS.md:1261](ERS.md)) y RNF-20 (cero deriva de esquema, [ERS.md:1273](ERS.md)).

**Métricas vigentes:**

| Métrica | Valor de hoy | Cómo se obtuvo | Dónde se vigila |
|---|---|---|---|
| Funciones con complejidad ciclomática mayor que 10 | **40**; ninguna del producto por encima de 20 | `uv run python scripts/trinquete_complejidad.py` → «trinquete de complejidad: OK, 40 funciones por encima de 10» | `scripts/trinquete_complejidad.json`; CI, `.github/workflows/ci.yml:53-54`. Bajó de 118 a 61 con los PR #187, #188 y #190, cerrados en el #191 (2026-12-07), y de 61 a 40 con los #214, #215 y #221 |
| Módulos del producto de más de 1.000 líneas | **0** | `MODULOS_GRANDES` vacío (`tests/unit/test_arquitectura.py:1784`) | `tests/unit/test_arquitectura.py::test_ningun_modulo_pasa_del_tope` (línea 1789); era 9 antes del PR #215, que la bajó a 8; el #220 la bajó a 4 y el #221 a 0 |
| Rutas de la API que entran al núcleo profundo | **0** | `NUCLEO_PROFUNDO_EN_RUTAS` vacío (`tests/unit/test_arquitectura.py:1085`) | `::test_las_rutas_no_entran_al_nucleo_por_dentro` (línea 1167); era 21 antes del PR #218 |
| mypy estricto | **0 errores en 271 archivos** de `aplicacion`, `api` y `seguridad`, con `ignore_errors` en 9 módulos: `api.rutas.libros` y cinco de `aplicacion/hoja/`, sellados, y tres de `aplicacion/composicion/`, congelados | `uv run mypy` → «Success: no issues found in 271 source files» | `[tool.mypy]` de `pyproject.toml:68-72`; CI, `.github/workflows/ci.yml:152-154` |
| Excepciones de mypy | `api.rutas.libros` (sellado); cinco módulos sellados de `aplicacion/hoja/`; tres congelados de `aplicacion/composicion/`; y `openpyxl`, `defusedxml`, `pandas` y `reportlab`, sin tipos | `pyproject.toml:78-127`, cada una con su porqué y su fin | `tests/unit/test_mypy_estricto.py::test_las_excepciones_de_mypy_solo_se_achican` (línea 88) |
| Mutantes detectados en `core/costing/` y `core/verification/` | **98,6 %** (209 de 212) | pasada 2 con la herramienta `mutator`, PR #192; no se volvió a correr hoy. El informe de la herramienta vive fuera del repositorio | [ESTADO.md §5](ESTADO.md); pruebas en `tests/unit/test_*_mutantes.py` |
| RF sin fila de prueba | **17** de 221 | `RF_SIN_PRUEBA` (`tests/unit/test_arquitectura.py:2219`) | §1 |
| Pruebas de Python | **16.357** en 747 archivos (13.653 en `tests/unit/` y 2.704 en `tests/integration/`) | `uv run pytest --collect-only -q`, sumando el recuento por archivo (2 min 23 s) | CI: 16.351 pasadas en la corrida 48387878150, sobre `560ea806`, anterior a los PR #224 y #225 |
| Pruebas de la interfaz | 399 archivos de prueba; unas 5.160 declaraciones `it(`/`test(` | `git ls-files frontend-desktop` filtrando `.test.ts`, `.test.tsx` y `.test.mjs`, y `grep` de las declaraciones (aproximado: no expande los `each`) | CI, `npm test` (`.github/workflows/ci.yml:239`) |
| Cobertura de líneas | global 97 % (52.791 sentencias, 1.741 sin cubrir); `core/` 98 % (6.592 y 103); `adapters/espacio/` 98 % (2.732 y 60); `seguridad/` y `paquete/` 98 % (2.052 y 38) | registro de la corrida 48387878150 | CI, `.github/workflows/ci.yml:189-203` (umbrales 90 % global y 80 % por paquete) |
| Estilo | 0 avisos | `uv run ruff check .` → «All checks passed!» (reglas E, F, W, I, B, UP y N, `pyproject.toml`) | CI, `.github/workflows/ci.yml:48` |

**Modularidad (RNF-05).** Un adaptador solo importa de `core` lo que está en `core.contracts`:
`tests/unit/test_arquitectura.py::test_un_adaptador_solo_importa_contratos_su_paquete_y_sus_terceros` (línea 151). En la
CI, `scripts/guardia_nucleo.py` (`.github/workflows/ci.yml:56-77`) vigila que un commit que toca `core/` no toque a la
vez `adapters/` ni `ml/`. `core/` no cambia sin expediente y su huella la fija `HUELLA_DE_CORE` en
`tests/unit/test_sellos_de_reglas.py` ([ESTADO.md §2](ESTADO.md)). La meta es que `core/` no cambie **al agregar un
dominio**; cambió después por decisiones registradas que no son dominios (la modalidad a destajo, las correcciones de
C1 y C3 y el carril del núcleo del PR #189).

**Analizabilidad.** Complejidad, tamaño de módulos y tipos estrictos, en la tabla. Una excepción conocida al principio
de un solo lugar: el evaluador de expresiones trazables tiene cinco copias, la del núcleo
(`core/verification/expresiones.py`) y una por adaptador (`adapters/{civil,industrial,sistemas,telecom}/evaluador.py`),
aceptadas por decisión registrada (INV-006).

**Modificabilidad.** Agregar un dominio es crear un paquete bajo `adapters/` que subclasifica `AdaptadorDominio`
([manual técnico §4](manual_tecnico.md)). El esquema no deriva (RNF-20):
`tests/integration/test_migraciones.py::test_head_en_vacio_es_igual_a_create_all` (línea 186) y
`::test_la_autogeneracion_contra_head_no_propone_cambios` (línea 194), en Linux y Windows.

**Capacidad de prueba (RNF-06).** Cobertura de `core/` en 98 %, con el umbral de 80 % exigido por la CI
(`.github/workflows/ci.yml:193-195`), y mutación al 98,6 % en el cálculo y las reglas.

**Reusabilidad.** La interfaz falla la CI si pasa de 1 % de código duplicado (`jscpd`, `.github/workflows/ci.yml:245`)
o si tiene código muerto (`knip`, línea 242). En Python no hay umbral de duplicación.

**Lo que falta:** mypy estricto en `core/` (160 errores, con expediente) y en `asistente/`; la complejidad pendiente de
`adapters/espacio/`, que espera al próximo re-congelado ([ESTADO.md §4 y §7](ESTADO.md)).

**Veredicto: evaluada con evidencia.**

## 6. Portabilidad

**RNF:** RNF-07 (instalación sin pasos manuales en Windows y Linux, [ERS.md:1262](ERS.md)) y RNF-19 (instalabilidad,
[ERS.md:1272](ERS.md)).

**Adaptabilidad (RNF-07).** La CI instala con `uv sync --locked --all-extras` (`.github/workflows/ci.yml:147-148`) y corre
la suite entera en Ubuntu y en Windows (repartida en cuatro máquinas), en cada PR (`.github/workflows/ci.yml:116-128`).
En la corrida 48387878150, las cinco máquinas de pruebas terminaron en verde.

**Facilidad de instalación (RNF-19).** El flujo `.github/workflows/instalador.yml` construye el instalador de Windows en
cada PR que toca el instalador, la operación, la interfaz, las migraciones o las dependencias (líneas 16 a 24), y en
cada etiqueta de versión. En la corrida 48406423279 (perfil básico):
- tamaño 107,2 MB de 150 MB (cumple);
- instalación silenciosa en una ruta con espacios y ñ (paso 2);
- la salud respondió 200 en **12,13 s** (umbral 60 s en la CI) y, con la ventana, en 7,6 s;
- la prueba de humo terminó con «Fallos: 0».

En el equipo de desarrollo, la última medición del arranque es la del 2026-10-15: mediana 11,68 s frente a 20 s
([plan_pruebas.md](plan_pruebas.md), «Medición de arranque (RNF-19)»).

**Capacidad de ser reemplazado.** La actualización conserva los datos: en el paso 7 de la misma prueba de humo, las
dos bases quedan en `head` y cuadran con su ficha; en el paso 10, desinstalar quita el programa y deja la carpeta de
datos con sus respaldos.

**Lo que no está evaluado:** el instalador **completo** (tope de 650 MB) no se construyó en esta corrida, solo el
básico, y la instalación a mano en una cuenta estándar de Windows 10 22H2 no tiene registro nuevo. El completo se
construye a pedido (`workflow_dispatch` con el perfil `completo` o `ambos`) o al empujar una etiqueta `v*`
(`.github/workflows/instalador.yml:6-15`); ninguna de las dos mediciones tiene fecha fijada.

**Veredicto: evaluada con evidencia** para el instalador básico y las dos plataformas; el perfil completo, en parte.

## 7. Seguridad

**RNF:** RNF-08 (ejecución local, [ERS.md:1263](ERS.md)), RNF-12 (exportes y subidas, [ERS.md:1267](ERS.md)), RNF-16
(cuentas, secretos y acceso, [ERS.md:1274](ERS.md)), RNF-18 (confidencialidad del asistente, [ERS.md:1271](ERS.md)),
RNF-21 (libros y PDF ajenos, [ERS.md:1431](ERS.md)), RNF-22 (el navegador, [ERS.md:1523](ERS.md)), RNF-25 (reportes de
báscula, [ERS.md:1582](ERS.md)) y RNF-28 (el libro auditado no se conserva, [ERS.md:1622](ERS.md)).

| Control | Implementación | Evidencia |
|---|---|---|
| **Cifrado de claves** (RNF-16) | Argon2id deriva una clave de 32 bytes y AES-GCM cifra el secreto, con un dato asociado que ata el cifrado a la huella pública (`seguridad/secretos.py:127` y `:143`). Sirve para la clave de firma de la empresa y para la clave de IA | `tests/unit/test_secretos.py::test_una_contrasena_erronea_da_invalid_tag` (línea 29), `::test_el_dato_asociado_ata_el_cifrado_a_su_huella` (35), `::test_los_parametros_se_guardan_y_son_los_minimos_del_spec` (46) |
| **Contraseñas de cuenta** (RNF-16) | Argon2 de `argon2-cffi` con sus parámetros por defecto (`seguridad/cuentas.py:64`) | `tests/unit/test_api_sesion_web.py::test_cinco_fallos_bloquean_con_423` (línea 248) y `::test_usuario_inexistente_da_el_mismo_401_que_la_contrasena_mala` (241) |
| **Sesión** | Ficha aleatoria; la base guarda solo su huella (`seguridad/sesiones.py:53`). Vence a los 30 min sin actividad y a las 12 h. Cookie `HttpOnly` y `SameSite=Strict` (`api/sesion_web.py:63`); escribir exige el token anti-CSRF | `tests/unit/test_sesiones.py::test_la_ficha_es_aleatoria_y_la_base_guarda_solo_su_huella` (línea 25), `::test_inactividad_29_59_sigue_y_30_00_expira` (49); `tests/unit/test_api_sesion_web.py::test_entrar_pone_cookie_httponly_samesite_strict_y_devuelve_csrf` (213), `::test_entrar_desde_otro_origen_da_403_sin_cookie` (290); `tests/unit/test_api_acceso_por_ruta.py::test_un_metodo_que_escribe_exige_csrf_con_la_cookie` (553) |
| **Acceso por ruta** | Ninguna ruta queda abierta salvo la salud y la entrada; cada ruta exige el rol de su acción | `tests/unit/test_api_acceso_por_ruta.py::test_ninguna_ruta_queda_abierta_salvo_salud_y_la_entrada` (línea 524), `::test_cada_ruta_exige_el_rol_de_su_accion` (537); `tests/integration/test_api_clave.py::test_cada_ruta_menos_salud_da_401_sin_clave` (131) |
| **Protección de la API** | Cuatro capas en `api/proteccion.py` (líneas 1 a 13 y 284 a 293): la clave o la sesión en cada ruta; `TrustedHostMiddleware` contra el *DNS rebinding*; 403 a quien no llega del bucle local ni de una red privada (`SoloRedesPrivadas`, línea 170); tope de 20 MiB al cuerpo (`LIMITE_CUERPO`, línea 41). Además, un tope de escrituras por ruta (429) | `tests/unit/test_api_proteccion.py::test_una_ip_publica_recibe_403_con_detalle` (línea 112), `::test_sin_direccion_solo_el_bucle_local_es_anfitrion` (103), `::test_el_tope_de_la_api_es_20_mib` (187), `::test_un_content_length_declarado_de_mas_se_rechaza_sin_leer_el_cuerpo` (244); `tests/unit/test_limites.py::test_pasado_el_tope_una_ruta_que_escribe_responde_429_con_retry_after` (82) |
| **Bucle local** (RNF-08) | Uvicorn escucha en `127.0.0.1` (`operacion/lanzador.py:35`) salvo que el administrador encienda la red local, y nunca en `0.0.0.0` | `tests/unit/test_lanzador.py::test_ninguna_configuracion_produce_0_0_0_0` (línea 52), `::test_con_la_red_apagada_es_siempre_el_bucle_local` (67); humo del instalador, paso 8: «nunca en 0.0.0.0» |
| **Entrada hostil de libros** (RNF-21) | `adapters/hoja_empresa/guardia.py` revisa el ZIP antes de abrirlo con openpyxl: 25 MiB, 5.000 entradas, 60 MiB descomprimidos, 30 MiB por pieza, razón de compresión ≤ 200, 200.000 celdas combinadas y el área declarada de cada hoja (líneas 57 a 84); rechaza macros | `tests/unit/test_hoja_empresa_guardia.py::test_macros_dentro_de_un_xlsx_se_rechazan` (línea 101), `::test_razon_de_compresion_por_pieza_en_su_frontera` (119), `::test_celdas_combinadas_en_su_frontera` (149); `tests/unit/test_hoja_empresa_entrada_hostil.py` |
| **Entrada hostil de PDF** (RNF-21) | Tope de 60 páginas (`adapters/hoja_empresa/pdf.py:88`), contadas aunque el PDF mienta | `tests/unit/test_hoja_empresa_pdf.py::test_rnf21_sesenta_paginas_pasan_y_sesenta_y_una_no` (línea 680), `::test_rnf21_las_paginas_se_cuentan_aunque_el_count_mienta` (689) |
| **El libro auditado no se conserva** (RNF-28) | Del libro y del PDF solo quedan el nombre sin ruta y su SHA-256 | `tests/integration/test_migracion_auditoria_libro.py`, `tests/integration/test_historial_auditorias.py` |
| **Exportes sin fórmulas** (RNF-12) | Un texto que empieza como fórmula sale neutralizado | `tests/unit/test_escenarios_csv.py::test_el_csv_neutraliza_dentro_los_nombres_que_empiezan_como_formula` (línea 75); `tests/integration/test_api_ola2_seguridad.py::test_el_csv_neutraliza_los_nombres_que_empiezan_como_formula` (151); las pruebas de `tests/unit/test_excel_m1.py` que cita [plan_pruebas.md §9](plan_pruebas.md) |
| **CSP y cabeceras** (RNF-22) | `default-src 'self'`, `script-src 'self'`, `connect-src 'self'`, `object-src 'none'`, `frame-ancestors 'none'`, más `nosniff` y `no-referrer` (`api/interfaz.py:44-62`). El `dist` no contiene URL a otro anfitrión | `tests/unit/test_api_interfaz.py::test_app_sirve_index_con_csp` (línea 79), `::test_app_no_sale_de_su_carpeta` (113); `npm run licencias` y `npm run dist` en la CI (`.github/workflows/ci.yml:233` y `:251`) |
| **Clave de IA** (RNF-18) | Nunca aparece en la base, en los registros ni en los errores; la pantalla la muestra enmascarada; el anfitrión local se decide por la IP resuelta | `tests/integration/test_clave_ia_nunca_aparece.py::test_la_clave_no_aparece_en_ningun_destino` (línea 112); `tests/unit/test_api_admin_asistente.py::test_la_clave_registrada_se_ve_solo_enmascarada` (222); `tests/unit/test_asistente_ollama.py::test_el_bucle_local_se_decide_por_la_ip_resuelta_y_no_por_el_nombre` (50) |
| **Integridad del paquete** | Firma Ed25519 por empresa (`seguridad/firma.py`); un byte cambiado da «alterado» | `tests/unit/test_paquete_verificar.py::test_un_byte_cambiado_en_el_presupuesto_sin_tocar_el_manifiesto_es_alterado` (línea 150) |
| **Ninguna conexión saliente** (RNF-08) | La suite corre bajo la guardia de red (§2). La humo del instalador muestrea las conexiones del programa instalado | corrida 48406423279, paso 9: «el muestreo no vio conexiones ajenas del python.exe de {app} (0)» |
| **Credenciales versionadas** (RNF-08) | 0 | `git grep` de patrones de claves conocidas (de Anthropic, AWS, GitHub y Google, y bloques `PRIVATE KEY`). Lo que aparece no es una credencial: claves ficticias de prueba en `tests/`, en `frontend-desktop/src/paginas/administracion/Asistente.test.tsx:31` y en planes cerrados de la raíz, y el prefijo `sk-ant-` que el código usa para detectar y ocultar claves (`asistente/clave.py`, `asistente/orquestador.py`, `asistente/privacidad.py` y `operacion/registro.py`) y que nombran algunos documentos de `docs/` |

**Subcaracterísticas.** Confidencialidad: cifrado, clave de IA, bucle local, RNF-28. Integridad: firma del paquete,
CSRF, exportes sin fórmulas, guardia de libros. No repudio: firma Ed25519 por empresa. Responsabilidad: lo hecho con una
clave de API queda a su nombre (`FirmaDeLaClave`, `api/proteccion.py:143`) y hay registro de actividad por persona
(RF-221, `tests/unit/test_aplicacion_actividad.py`). Autenticidad: Argon2, sesiones y bloqueo tras cinco fallos.

**Riesgos residuales declarados:**
- La cookie va con `secure=False` (`api/sesion_web.py:63`): TLS en la red local y la cookie `Secure` son la tarea 26 de
  D-1, sin probar en la ventana ([ESTADO.md §7](ESTADO.md)). En el bucle local no viaja por la red.
- La CSP admite `style-src 'unsafe-inline'` (`api/interfaz.py:48`).
- `pip-audit` y `npm audit` corren en la CI pero no la hacen fallar (`.github/workflows/ci.yml:82-102`); el comentario
  del flujo registra las vulnerabilidades abiertas del 2026-12-03.
- La ventana de escritorio usa WebView2. La bitácora V0 vio conexiones a servicios de Microsoft, y la excepción no está
  declarada en RNF-08 ni en RF-98 ([ESTADO.md §7](ESTADO.md)). En la corrida 48406423279 el muestreo informó 0
  conexiones TCP de WebView2 fuera del equipo. Si las abre o no en un equipo con red está **por confirmar** en la prueba
  V5, a mano.

**Veredicto: evaluada con evidencia**, con los cuatro riesgos residuales declarados arriba.

## 8. Compatibilidad

**RNF:** RNF-09 (entrada IFC 4 de cualquier modelador, [ERS.md:1264](ERS.md)).

**Interoperabilidad.**
- **IFC (RNF-09):** el adaptador civil extrae de `data/samples/tanquilla.ifc` cantidades iguales al cálculo manual (0,224 m³
  de concreto): `tests/unit/test_adapter_civil_ifc.py::test_g1_lo_extraido_coincide_con_el_calculo_manual` (línea 15).
  El modelo lo generó ifcopenshell, no un modelador BIM; la meta pide archivos de al menos dos herramientas.
- **Excel:** el presupuesto sale en un libro con su hoja de auditoría (`tests/unit/test_budget.py::test_exportar_excel_escribe_cuatro_hojas`),
  y los libros de la empresa se leen detrás de la guardia de §7.
- **API documentada:** la CI regenera `docs/api.json` (OpenAPI) y falla si difiere del versionado
  (`.github/workflows/ci.yml:205-210`).

**Coexistencia.** Sílice usa un solo proceso y un solo puerto. La prueba de humo comprueba que al cerrar queda el
puerto libre y ningún `python.exe` vivo (corrida 48406423279, paso 6b), y que una segunda ejecución no abre otra
instancia (RF-183, `tests/unit/test_lanzador.py`).

**Lo que no está evaluado:** los IFC exportados por dos modeladores reales. No tiene fecha; la alternativa declarada
es la entrada tabular.

**Veredicto: evaluada en parte.**

## 9. Resumen

| Característica (2011) | Estado | Evidencia principal |
|---|---|---|
| Adecuación funcional | evaluada en parte | 7 de 7 (`tests/integration/test_auditoria_7_de_7.py:25`), desviación 0,00 % (`tests/unit/test_costing.py:32`); brechas: RF-16 parcial y RF-20 no implementado. **2026-12-18, en la rama (§12.1):** RF-226 a RF-242 construidos y con fila de prueba; `RF_SIN_PRUEBA` vacía (`tests/unit/test_arquitectura.py:2216`); deja de valer la brecha de los 17 RF de la cadena con IA |
| Fiabilidad | evaluada con evidencia | 16.351 pruebas pasadas y 0 omitidas en la CI; guardia de red (`tests/conftest.py:219`); reconstrucción a fecha (`tests/integration/test_persistencia.py:61`). **2026-12-18, en la rama (§12.2):** RNF-31 (A funciona sin IA); sexto re-congelado del experimento, aprobado por el árbitro |
| Eficiencia de desempeño | evaluada con evidencia | medido hoy: RNF-03 de 2,16 a 2,65 s (< 5 s), RNF-11 0,074 s y RNF-15 0,685 y 0,288 s (≤ 2 s); instalador básico 107,2 MB de 150 MB. **2026-12-18, en la rama (§12.3):** los topes de costo, fichas y tiempo de RNF-32 y RNF-34, probados con el proveedor guionado; el gasto real se mide en la corrida |
| Usabilidad | se evalúa en abril con personas | SUS y prueba de comprensión sobre `medicion-v1`, abril de 2027 (plan maestro, línea 14); hoy solo hay pruebas automáticas de RNF-29 y de la ayuda. **2026-12-18 (§12.4):** RNF-37 también se mide con personas, con el criterio G1 a G5 aún sin firmar |
| Mantenibilidad | evaluada con evidencia; **en la rama, en parte (2026-12-18)** | complejidad 40, módulos grandes 0, rutas al núcleo profundo 0, mypy estricto sin errores en 271 archivos, mutación 98,6 % (PR #192), cobertura de `core/` 98 %. **2026-12-18, en la rama (§12.5):** mypy estricto sin errores en 331 archivos, con `asistente/` entero salvo 11 módulos congelados; módulos grandes 0; el trinquete de complejidad **falla** (dos funciones nuevas con 11) |
| Portabilidad | evaluada con evidencia (perfil básico); el completo, en parte | suite en Ubuntu y Windows en cada PR; humo del instalador con «Fallos: 0» y salud en 12,13 s |
| Seguridad | evaluada con evidencia, con riesgos residuales | `tests/unit/test_api_proteccion.py`, `tests/unit/test_api_acceso_por_ruta.py:524`, `tests/unit/test_secretos.py`, `tests/unit/test_hoja_empresa_guardia.py`, `tests/integration/test_clave_ia_nunca_aparece.py:112`. **2026-12-18, en la rama (§12.6):** D2 = «No» (`asistente/cotizaciones/envio.py:70`); la guarda que rehace lo enviado (`tests/unit/test_t10_revision_de_seguridad.py`); RNF-33 y RNF-35; un riesgo residual más (C2) |
| Compatibilidad | evaluada en parte | IFC exacto contra un modelo programático (`tests/unit/test_adapter_civil_ifc.py:15`); faltan los IFC de dos modeladores. **2026-12-18, en la rama (§12.7):** las rutas de A y B en `docs/api.json`; Gemini como tercera implementación del puerto `ProveedorIA` |
| Seguridad física (solo en la revisión de 2023) | no aplica: la edición 2011 que usa la tesis no la tiene; en la de 2023 sería «no aplica» o evidencia indirecta (por confirmar) | ver «Norma y versión» |

Cuatro características están evaluadas con evidencia: fiabilidad, eficiencia de desempeño, mantenibilidad y
seguridad. Portabilidad lo está para el instalador básico. Dos quedan en parte, por brechas declaradas: la adecuación
funcional y la compatibilidad. La usabilidad espera a las personas de abril de 2027. Ninguna brecha queda sin
declarar: cada una tiene su causa y su fecha, o dice que no la tiene.

En la rama del 2026-12-18 (§12) cambia un estado: la mantenibilidad pasa a *evaluada en parte* mientras el trinquete
de complejidad falle. La adecuación funcional sigue en parte, pero solo por RF-16 y RF-20.

## 10. Lo corregido respecto de la versión F.2

- **Streamlit:** la «UI multipágina» de §4 y la página «Escenarios de sensibilidad» de §1 eran de Streamlit, retirado
  el 2026-10-21. Hoy la interfaz es React (`frontend-desktop/`), y la prueba de la precarga de RF-16 se retiró con
  Streamlit.
- **Visor 3D y three.js:** §7 los nombraba. El visor se retiró el 2026-10-19 y no queda ninguna mención.
- **Perfil de seguridad «sin autenticación»:** era falso desde Sílice 0.8.0. Hoy hay cuentas con Argon2, sesiones,
  roles por ruta, CSRF y claves de API (§7).
- **RNF-19 «por medir»:** ahora lo mide la CI del instalador (107,2 MB; salud en 12,13 s).
- **RNF-03 «1,17 s»:** medido hoy entre 2,16 y 2,65 s; sigue cumpliendo.
- **RNF-11 «0,125 s»:** medido hoy en 0,074 s.
- **Cifras remitidas a plan_pruebas §10:** esa sección registra la corrida de GC6 (2026-09-29, 1.167 casos); hoy son
  16.357 pruebas colectadas.
- **Enlaces a corridas de CI del repositorio anterior:** el repositorio se renombró a `silice`; las corridas se citan
  ahora solo por su número.
- **«Med» como fecha de la usabilidad:** la medición con personas está en abril de 2027 (Etapa 4 del plan maestro).
- **RNF sin tratar:** la versión F.2 solo cubría RNF-01 a RNF-10 y RNF-19. Se agregan RNF-11, RNF-12, RNF-13, RNF-14,
  RNF-15, RNF-16, RNF-17, RNF-18, RNF-20, RNF-21, RNF-22, RNF-23, RNF-25, RNF-28, RNF-29 y RNF-30. RNF-31 a RNF-37 son de
  la cadena con IA, sin construir, y se evalúan al construirse.
- **Métricas de mantenibilidad nuevas:** complejidad, módulos grandes, rutas al núcleo profundo, mypy, mutación,
  cobertura por paquete y RF sin prueba (§5).

## 11. Por confirmar y fuera de este informe

**Por confirmar:**
- La nota sobre ISO/IEC 25010:2023 entera (nombres, subcaracterísticas y su traducción), contra el texto de la norma.
- La edición de la norma en [referencias.md](tesis/referencias.md) (línea 758), con sus datos bibliográficos.
- Por qué RNF-03 tarda hoy más del doble que en agosto: repetir la medición con el equipo en reposo.
- Qué instrumento de abril de 2027 cierra cada RNF de usabilidad (bloque B de RNF-10 y RNF-13 frente al SUS).
- Si WebView2 abre conexiones fuera del equipo en un equipo con red (prueba V5).
- *(2026-12-18)* La corrida real con Gemini: el peldaño 1 (tres casos ficticios; guion listo el 2026-12-17) y el
  peldaño 3, la corrida oficial (2027-01-09 a 2027-01-23). Es medición de la tesis, no adecuación del software (§12.1).
- *(2026-12-18)* RNF-37: el criterio G1 a G5 de la §7.3 del protocolo, hoy en blanco, hasta que lo firmen el tutor y
  Eugenio ([ERS.md:1998](ERS.md)).
- *(2026-12-18)* La suite completa y la CI de la rama: este informe solo corrió pruebas puntuales (§12). Según
  [ESTADO.md §3](ESTADO.md), en el carril fallan dos pruebas de arranque de servidor real bajo carga y pasan solas.
- *(2026-12-18)* El trinquete de complejidad en `baef0ff4`: hay que bajar las dos funciones nuevas a 10 o menos,
  porque la línea base solo baja (`scripts/trinquete_complejidad.py`, docstring) (§12.5).

**Desactualizado en otros documentos** (se anota aquí; este cambio no los toca):
- [plan_pruebas.md §8](plan_pruebas.md): el resumen dice «de los 42 RF, 40 en verde», pero RF-36 a RF-43 figuran como
  «retirada con Streamlit» y la fila de RF-16 cita una prueba retirada.
- [plan_pruebas.md §9](plan_pruebas.md): RNF-14, RNF-15 y RNF-18 siguen como «pendiente» o «planeado», y RNF-19 y
  RNF-22 como «por medir», aunque hoy tienen guardia, script o medición.
- [plan_pruebas.md §10](plan_pruebas.md): registra la corrida de GC6 del 2026-09-29.
- [ERS.md:1271](ERS.md), RNF-18 (c): nombra `st.session_state`, de Streamlit.
- `scripts/medir_rnf11.py`: su docstring dice que `scripts/_salida_rnf11.json` está ignorado por git, pero el archivo
  está versionado y cada medición local lo reescribe.
- *(2026-12-18, en la rama)* [ESTADO.md §5](ESTADO.md): la fila de `RF_SIN_PRUEBA` dice 17, y la de mypy no nombra
  `asistente/`. [ESTADO.md §4 y §7](ESTADO.md): «`core/` (160 errores)» y `asistente/` como pendiente; hoy
  `uv run mypy core` da 154 errores en 25 archivos y `asistente/` ya está dentro (§12.5).
- *(2026-12-18)* [ERS.md:1865](ERS.md): la enmienda de la cadena con IA sigue diciendo «Estado: propuesto (…) Nada de
  esta enmienda está construido», aunque la misma enmienda dice que al 2026-12-17 existen sus pruebas.
- *(2026-12-18)* [ERS.md §3.3](ERS.md): la tabla por característica llega a RNF-20, y la enmienda del 2026-12-02 no
  asigna característica a RNF-31 a RNF-37. La asignación de la §12 es de este informe.
- *(2026-12-18)* [plan_pruebas.md:892](plan_pruebas.md) (RNF-34) dice que el adaptador de Gemini usa en B el tope de
  salida de A, 4.096. Hoy, una petición con varias herramientas lleva el máximo de la revisión
  (`SALIDA_CON_FUNCIONES`, `asistente/proveedores/gemini.py:129` y `:264`). Hay que revisar la fila.

## 12. Actualización del 2026-12-18: capacidades A y B

**Qué se evalúa.** La rama `feature/mypy-asistente` en `baef0ff4`, sin fusionar en `main`. Contiene el carril de las
capacidades A (lectura de cotizaciones) y B (revisión del sentido de los APU), `feature/capacidad-a-carril` en
`df860ad0` (el sexto re-congelado es `a05412f8`), más el lote de mypy de `asistente/` (`6ef36060`, `f4867433` y
`baef0ff4`). Las especificaciones son las de
[A](especificaciones/2026-12-02-capacidad-a-design.md) y [B](especificaciones/2026-12-02-capacidad-b-design.md), y la
historia de su construcción está en la [bitácora del carril](bitacora/2026-12-12-carril-capacidad-a.md).

**Qué se corrió hoy** (mismo equipo que el 2026-12-09, Python 3.13.13). No se corrió la suite completa.
- `PYTHONIOENCODING=utf-8 uv run pytest -q -p no:cacheprovider -W error -n auto --dist loadfile` sobre las pruebas de A,
  B, el peldaño 1, el adaptador de Gemini, las claves, mypy y los sellos, y tres pruebas de `test_arquitectura.py`:
  **1.522 pasadas**, ninguna omitida ni fallida, código de salida 0.
- Lo mismo, sin paralelo, sobre `test_t10_revision_de_seguridad.py`, `test_destinos.py`,
  `test_experimento_congelado_vigente.py` y `test_asistente_orquestador.py`: **46 pasadas**, código 0.
- `npx vitest run --maxWorkers=3` sobre `LeerCotizacion.test.tsx` y `ListaSentido.test.tsx`: **142 pasadas**.
- `uv run mypy`, `uv run ruff check .` y `uv run python scripts/trinquete_complejidad.py`: resultados en §12.5.

**Característica de RNF-31 a RNF-37.** La tabla de [ERS.md §3.3](ERS.md) no los incluye (§11). Este informe los
asigna así: RNF-31 a Fiabilidad; RNF-32 y RNF-34 a Eficiencia de desempeño; RNF-33 y RNF-35 a Seguridad; RNF-36 a
Adecuación funcional; RNF-37 a Usabilidad. RNF-37 mide en rigor la calidad en uso, el otro modelo de la norma. La
evidencia de RNF-31 a RNF-36 tiene su fila en [plan_pruebas.md §9](plan_pruebas.md) (líneas 889 a 894).

### 12.1 Adecuación funcional

**Completitud.** RF-226 a RF-233 y RF-236 a RF-242 están construidos. RF-234 y RF-235 quedan reservados sin usar.
- Cada uno tiene su fila de prueba en [plan_pruebas.md §8.0m](plan_pruebas.md) (línea 512).
- `RF_SIN_PRUEBA` está vacía: `RF_SIN_PRUEBA: frozenset[str] = frozenset()` (`tests/unit/test_arquitectura.py:2216`).
  La vigilan `::test_todo_rf_tiene_fila_en_el_plan_de_pruebas` (línea 2219) y `::…_sin_sobrantes` (línea 2224), que
  pasan hoy.
- Con la misma expresión de la guardia: **221 RF en el ERS, 0 sin fila**.

La brecha «17 RF de la cadena con IA sin construir» (§1 y §9) deja de valer en la rama. Quedan RF-16 y RF-20.

**Corrección.**
- La IA no escribe una cifra sin cita. En A, cada guion hostil da su causa exacta:
  `tests/unit/test_asistente_cotizaciones_validacion.py::test_cada_guion_hostil_da_su_causa` (línea 129).
- En B, RNF-36: una cifra de la evidencia que no está en las celdas citadas da `cifra_no_citada`:
  `tests/unit/test_asistente_sentido_validacion.py::test_la_tabla_de_hostilidad` (línea 335). El rendimiento viaja con
  coma decimal: `tests/unit/test_asistente_sentido_privacidad.py::test_el_rendimiento_va_con_coma_decimal_y_solo_lo_citado_pasa`
  (línea 82).

**Pertinencia.** Los avisos de B no cambian la auditoría (RF-238):
`tests/unit/test_api_libros_sentido.py::test_la_auditoria_es_la_misma_antes_y_despues_de_revisar_el_sentido`
(línea 424). En A, cada línea se decide sola, sin «Aceptar todas» (RF-229):
`frontend-desktop/src/paginas/mercado/LeerCotizacion.test.tsx:1068`.

**Lo que falta no es del software.** Falta la corrida real con Gemini: el peldaño 1, con tres casos ficticios, y el
peldaño 3, la corrida oficial, del 2027-01-09 al 2027-01-23
([acta del sexto re-congelado](bitacora/2026-12-17-recongelado-capacidades-a-y-b.md), línea 73). Es medición de la
tesis. Lo que la hace reproducible sí está probado sin red, con grabaciones: RF-232
(`tests/unit/test_extractor_ia.py`) y RF-233 (`tests/unit/test_medicion_sentido_t10.py`).

**Veredicto en la rama: evaluada en parte**, solo por RF-16 y RF-20.

### 12.2 Fiabilidad

**Tolerancia a fallos (RNF-31).** Sin IA, el estudio de mercado sigue entero:
- la lectura responde 503 con su categoría:
  `tests/unit/test_api_cotizaciones.py::test_sin_ia_la_lectura_responde_503_con_la_categoria` (línea 346) y
  `::test_si_el_proveedor_falla_responde_503_con_su_categoria_y_queda_fallida` (línea 590);
- la pantalla dice por qué y deja teclear: `frontend-desktop/src/paginas/mercado/LeerCotizacion.test.tsx:189`;
- en B, sin IA el apartado da solo el motivo (RF-241): `frontend-desktop/src/visor/ListaSentido.test.tsx:137`.

Diferencia declarada en [plan_pruebas.md:889](plan_pruebas.md): el ERS nombra la categoría `sin_clave` y el producto
da `no_autorizado`, porque con D2 = «No» la nube se niega antes de mirar la clave.

**Madurez del experimento.** Sexto re-congelado del 2026-12-17
([acta](bitacora/2026-12-17-recongelado-capacidades-a-y-b.md)):
- nueve archivos de `archivos_del_auditor` cambiaron, todos por A y B; el banco y el protocolo conservan su huella;
- `medicion_controlada(protocolo)` da el mismo JSON byte a byte antes y después (línea 65);
- el árbitro dio «APROBADO CON OBSERVACIONES, nada bloqueante» (línea 98);
- `tests/unit/test_experimento_congelado_vigente.py` pasa hoy.

La deuda que el acta deja (`MotivoFin` con dos motivos de A sin mensaje) está en [ESTADO.md §7](ESTADO.md).

**Veredicto en la rama: evaluada con evidencia**, con la suite completa por confirmar (§11).

### 12.3 Eficiencia de desempeño

**Utilización de recursos (RNF-32 y RNF-34).** Los topes de costo, fichas, tiempo y tamaño se prueban con el
proveedor guionado, cada uno en su frontera:
- A: `tests/unit/test_asistente_cotizaciones_servicio.py::test_el_tope_de_tiempo_se_alcanza_a_los_90_segundos`
  (línea 465), `::test_el_tope_de_costo_por_lectura_con_solo_la_salida` (498) y `::test_el_tope_mensual_de_5_usd` (539);
- el gasto del mes suma los casos y la instalación:
  `tests/unit/test_asistente_gasto.py::test_suma_el_gasto_de_dos_casos_y_de_la_instalacion` (línea 96);
- B: `tests/unit/test_asistente_sentido_revisor.py::test_el_tope_de_turnos_es_2` (línea 340),
  `::test_el_tope_de_costo_no_pide_un_turno_que_lo_pasaria` (356) y
  `::test_el_tope_de_avisos_descarta_y_cuenta_los_que_sobran` (396); con más de 300 partidas, 422:
  `tests/unit/test_api_libros_sentido.py::test_con_mas_partidas_que_el_tope_es_422_con_el_numero` (línea 345).

Lo que cuesta y tarda una llamada real se mide en la corrida (§12.1). Los topes de B son provisionales: se recalibran
con el diagnóstico de la Etapa 1 ([ERS.md:1990](ERS.md)).

**Veredicto en la rama: evaluada con evidencia** para los topes; el gasto real, en la corrida.

### 12.4 Usabilidad

**RNF-37.** El aporte de la IA en eficiencia, esfuerzo (NASA-TLX) y errores se juzga solo con el criterio G1 a G5 de la
§7.3 del [protocolo](tesis/2026-11-29-protocolo-evaluacion-ia.md), que hoy está en blanco. Se mide con personas, en la
Parte II del protocolo; mientras la §7.3 no esté firmada, el RNF queda pendiente ([ERS.md:1998](ERS.md)).

Las pantallas nuevas («Leer cotización» y «Revisión de sentido») tuvieron revisión de diseño
([bitácora del carril](bitacora/2026-12-12-carril-capacidad-a.md), líneas 901, 1687 y 1874). Eso no es medición con
personas.

**Veredicto: sin cambio**, se evalúa con personas.

### 12.5 Mantenibilidad

| Métrica | Valor en `baef0ff4` | Cómo se obtuvo | Dónde se vigila |
|---|---|---|---|
| mypy estricto | **0 errores en 331 archivos** (eran 271): entran `asistente/` entero, `scripts/medicion_ia/peldano_1.py` y `scripts/destinos.py` | `uv run mypy` → «Success: no issues found in 331 source files» | `files` de `[tool.mypy]`, `pyproject.toml:75-85` |
| Excepciones de mypy en `asistente/` | **11 módulos** congelados por el experimento, con errores: siete de `asistente/experimento/` (`metricas`, además, sellado), `orquestador`, `validacion` y los proveedores `ollama_local` y `claude`. Se quitan al descongelar, después de la corrida oficial | `pyproject.toml:122-142`, con su porqué y su fin | lista cerrada `EXCEPCIONES_PERMITIDAS` de `tests/unit/test_mypy_estricto.py:36`; `::test_las_excepciones_de_mypy_solo_se_achican` (línea 115) |
| mypy de `core/` | **154 errores en 25 archivos**; sigue fuera, y entrar exige expediente | `uv run mypy core` → «Found 154 errors in 25 files (checked 64 source files)» | — |
| Funciones con complejidad mayor que 10 | **42**: las 40 de la línea base y dos nuevas con 11, `asistente/cotizaciones/guarda_de_casos.py::revision_rehecha` (línea 90) y `scripts/medicion_ia/peldano_1.py::_detalle_de_google` (línea 324). **El trinquete falla** | `uv run python scripts/trinquete_complejidad.py` → «FALLA, 2 violaciones (umbral 10)», código 1 | `scripts/trinquete_complejidad.json` (40 entradas); CI, `.github/workflows/ci.yml:54` |
| Módulos del producto de más de 1.000 líneas | **0** | `MODULOS_GRANDES` vacío (`tests/unit/test_arquitectura.py:1784`); `::test_ningun_modulo_pasa_del_tope` pasa hoy | `tests/unit/test_arquitectura.py` |
| Rutas de la API que entran al núcleo profundo | **0** | `NUCLEO_PROFUNDO_EN_RUTAS` vacío (`tests/unit/test_arquitectura.py:1085`) | `tests/unit/test_arquitectura.py` |
| RF sin fila de prueba | **0** de 221 | §12.1 | `tests/unit/test_arquitectura.py:2216` |
| Estilo | 0 avisos | `uv run ruff check .` → «All checks passed!» | CI |

**Lo que falta:** bajar `revision_rehecha` y `_detalle_de_google` a 10 o menos, para que la CI pase el trinquete;
mypy en `core/`, con expediente; y quitar las 11 excepciones de `asistente/` al descongelar el experimento.

**Veredicto en la rama: evaluada en parte** mientras el trinquete falle.

### 12.6 Seguridad

**Nada de la empresa sale a la nube (D2 = «No»).** Eugenio lo decidió el 2026-12-12: «No, hasta tener facturación».
- D2 vive en un solo lugar: `D2_VIGENTE: Final[D2] = D2.NO` (`asistente/cotizaciones/envio.py:70`). Lo vigilan
  `tests/unit/test_asistente_cotizaciones_envio.py::test_d2_de_fabrica_es_no` (línea 64) y
  `::test_con_el_valor_de_fabrica_ni_el_texto_sale_a_la_nube` (línea 144).
- Con D2 = «No», Administración no ofrece Gemini para el producto (`asistente/administracion.py:47`), la lectura de A no
  está autorizada (`tests/unit/test_asistente_cotizaciones_disponibilidad.py:59`) y la revisora de B no lleva el
  proveedor de nube (`tests/unit/test_t10_revision_de_seguridad.py:416`).
- Gemini solo recibe casos construidos del banco: un caso de fuera no se envía
  (`tests/unit/test_peldano_1.py::test_un_caso_fuera_del_banco_de_desarrollo_no_se_envia`, línea 299).

**La guarda rehace lo enviado.** `asistente/cotizaciones/guarda_de_casos.py` no compara lo que trae quien llama:
rehace el envío desde el caso construido, con su huella comprobada, y envía solo lo rehecho (`lectura_rehecha`, línea
67; `revision_rehecha`, línea 90). Cada ataque de la revisión es una prueba de
`tests/unit/test_t10_revision_de_seguridad.py`. Por ejemplo:
- `::test_g1_a1_un_sentido_cambiado_por_debajo_no_envia_lo_cambiado` (línea 174);
- `::test_g2_a3_un_cuerpo_con_igualdad_trucada_no_sale` (236);
- `::test_g7_c1b_un_caso_con_los_bytes_y_la_huella_de_otro_libro_no_sale` (438).

**Confidencialidad del envío (RNF-33 y RNF-35).**
- Un texto con un secreto no se envía: `tests/unit/test_asistente_cotizaciones_envio.py::test_un_secreto_no_se_envia`
  (línea 99).
- El nombre de la empresa no llega al proveedor: `::test_el_nombre_sembrado_de_la_empresa_no_llega_al_proveedor` (68).
- De la vista de B solo queda su huella: `tests/unit/test_asistente_sentido_revisor.py::test_la_vista_enviada_no_se_guarda_solo_su_huella`
  (línea 409).
- El texto de un turno se corta a 500 caracteres: `::test_el_texto_de_un_turno_de_501_caracteres_queda_en_500` (404).

**Claves.**
- Una sola tabla de formatos de clave, `seguridad/formatos_de_clave.py` (`tapar`, línea 112). La usan
  `asistente/clave.py`, `asistente/privacidad.py`, `asistente/cotizaciones/envio.py`,
  `asistente/proveedores/gemini.py`, `operacion/registro.py` y el peldaño 1.
- Ningún otro módulo compila su propio formato:
  `tests/unit/test_formatos_de_clave.py::test_ningun_otro_modulo_de_produccion_compila_su_propio_formato_de_clave`
  (línea 74). Lo ya tapado no se vuelve a tapar: `::test_tapar_no_vuelve_a_tapar_lo_ya_tapado` (109).
- La clave de Google del peldaño 1 se guarda en el Administrador de credenciales de Windows, y en ningún otro almacén
  (`almacen_del_equipo`, `scripts/medicion_ia/peldano_1.py:213`):
  `tests/unit/test_peldano_1.py::test_p7b_en_windows_solo_se_guarda_en_el_administrador_de_credenciales` (línea 683).
- La clave no sale en una corrida completa: `::test_la_clave_no_sale_en_una_corrida_completa` (476).

**Revisiones de seguridad.** La [bitácora del carril](bitacora/2026-12-12-carril-capacidad-a.md) registra nueve
apartados de seguridad, cada uno con sus correcciones en rojo y verde:
- T5, T6 y T12 de A (líneas 101, 207 y 1133);
- tres pasadas sobre B (líneas 1477, 1516 y 1687);
- el peldaño 1 (línea 1761);
- dos pasadas sobre T10 de B (líneas 1874 y 1925).

Las del peldaño 1 y de T10 dieron «APROBADA CON OBSERVACIONES».

**Riesgo residual aceptado (C2).** Quien escribe en la carpeta de la corrida puede forjar las tres líneas que abren el
turno 2. Ya está dentro del equipo, con escritura local, y no se agrega HMAC
([bitácora del carril](bitacora/2026-12-12-carril-capacidad-a.md), línea 1901). La barrera es contra el descuido, no
contra código hostil en el equipo. Se suma a los cuatro riesgos de la §7.

**Veredicto en la rama: evaluada con evidencia**, con cinco riesgos residuales declarados.

### 12.7 Compatibilidad y portabilidad

**Interoperabilidad.**
- Las rutas nuevas, `/v1/cotizaciones/…` y `/v1/libros/sentido/…`, están en `docs/api.json`, que la CI regenera y
  compara (§8).
- Gemini entra como tercera implementación del puerto `ProveedorIA` ([ERS.md:2028](ERS.md)), probada con peticiones
  armadas sin red (`tests/unit/test_proveedor_gemini.py`).

**Portabilidad.** El peldaño 1 exige el Administrador de credenciales en Windows y no lo exige fuera de Windows
(`tests/unit/test_peldano_1.py:699`). Es una herramienta de medición, no del producto.

**Veredicto: sin cambio** en las dos.
