# Acta del re-sellado del núcleo (2026-12-24): `core/` en mypy estricto (NUC-E2)

**Fecha:** 2026-12-24 · **Rama:** `feature/nucleo-mypy` (`.worktrees/sf`), sobre `cfc58675` · **Autoriza:** Eugenio,
2026-12-18, con la decisión del expediente
([2026-12-18-expediente-mypy-nucleo.md](../expedientes/2026-12-18-expediente-mypy-nucleo.md), `6706b862`), con el aval
del tutor para el carril del núcleo. El 2026-12-23 Eugenio autorizó apagar la regla de hookify que bloquea `core/`
mientras durara el carril («te autorizo apagarla») · **Procedimiento:** el del re-congelado único
([2026-12-07-recongelado-unico.md](2026-12-07-recongelado-unico.md)): el acta y el cambio de los sellos en un commit,
la revisión de un árbitro y, al final, la etiqueta nueva que pone el orquestador.

## Qué se sella

Solo la huella de `core/` en `tests/unit/test_sellos_de_reglas.py`. La etiqueta pasa de
`reglas-congeladas-2026-12-07` a `reglas-congeladas-2026-12-24`.

| Sello | Antes | Ahora |
|---|---|---|
| `ETIQUETA` | `reglas-congeladas-2026-12-07` | `reglas-congeladas-2026-12-24` |
| `HUELLA_DE_CORE` (64 módulos) | `2c98ed4fcf6ecf582b34808d8d4cdb230bdaf2a6a11cf5834a6d855aadf70a4e` | `8e8b23747a27766c476417795e4a8122357b4bdaa3f503f82d059f10823330b2` |
| `MODULOS_DE_CORE` | 64 | 64 |

**Lo que no cambia:**
- Las huellas de los 40 archivos de `SELLOS`: reglas, umbrales, `aplicacion/causas_raiz.py`, el plan no circular, la
  taxonomía, `api/rutas/libros.py` y la Hoja. Ninguno está en `git diff --name-only c74508d5 cfc58675`.
- `SELLOS_ETIQUETA` de `tests/unit/test_manifiesto_corrida.py`, del que solo cambia el comentario que nombra la
  etiqueta.
- El congelado del experimento (`asistente/experimento/congelado.json`) y sus 72 `archivos_del_auditor`: ninguno está
  en el diff y `test_experimento_congelado_vigente` sigue en verde.
- `medicion-v1` y las etiquetas `reglas-congeladas-2026-11-24` y `reglas-congeladas-2026-12-07`: no se mueven ni se
  borran.

La huella la calculó el constructor con `_huella_de_core` y la repitió aparte el orquestador sobre el árbol de
`cfc58675`: los mismos 64 módulos, `8e8b2374…330b2`.

## Por qué cambió `core/`

El carril NUC-E2 llevó `core/` a mypy estricto. Al abrirse había 154 errores en 25 archivos; al cerrar, mypy da
«Success: no issues found in 395 source files» y «no issues found in 64 source files» en `core/`. No se añadió
ningún `type: ignore` ni ningún `cast`.

Commits del carril, de `c74508d5` a `cfc58675`:
- `6706b862`: el expediente, aprobado por Eugenio.
- `f7cc74e8`, `66301db9` y `0664e023`: `core/catalog` y `core/budget`.
- `4515648b` y `c18e5163`: `core/verification/precios.py` con su prueba de caracterización.
- `5fc6ad10`: `core` entra en `[tool.mypy] files` y en `MYPY_ESTRICTO_MINIMO`.
- `c0cbc26b`: la bitácora.
- `f01086e5` a `cfc58675`: las correcciones de las dos revisiones. El `assert` de `decision.py` sube antes del trabajo,
  el alias `TuplaDeLinea`, `sqlalchemy>=2.0.22`, ocho pruebas nuevas que matan mutantes vivos y la bitácora.

El detalle está en la bitácora del carril,
[2026-12-23-nuc-e2-mypy-nucleo.md](2026-12-23-nuc-e2-mypy-nucleo.md).

## La conducta no cambió

- **Medición controlada:** `scripts/evaluar_asistente.py mutaciones` da `E1 0/24, E2 24/24, E3 0/24, E4 24/24, E5
  0/24, E6 0/24, E7 24/24, E8 2/2`, SHA-256 `0b27a444fa4faf35927ef698e2de2c3315434bc1416256c80e2eed0c35d4270b`,
  igual byte a byte a `docs/resultados_asistente_controlado.json` en la copia de trabajo de Windows, con fin de línea
  CRLF. El blob del repositorio va con LF (506 bytes) y su SHA-256 es `1427ee6877d8423d60c0d7aa6b4a96c9320c55d8e25571fa8a5c09e18db361e3`;
  sin los CR, la salida da ese mismo SHA, y como JSON son iguales. **El SHA `0b27…` depende de la plataforma** (es el de
  la salida escrita en Windows). Se midió en `5fc6ad10` y en `cfc58675`; el revisor de arquitectura lo repitió en una
  copia y el árbitro, en `5cc159a3`.
  - **Límite.** La revisión de pruebas mostró que esta medición no ejecuta ninguna de las 79 sentencias tocadas. Su
    SHA idéntico prueba que nada de lo que la medición usa cambió, no que estas líneas sean equivalentes.
- **La equivalencia de las líneas tocadas** descansa en:
  - la suite: los 149 archivos de prueba que importan los módulos cambiados ejecutan todas las sentencias tocadas,
    salvo `core/budget/instantanea.py:577`/`:580`, un cambio de nombre que vigila mypy;
  - la comparación de `_con_delta` vieja contra nueva en 20.000 casos aleatorios, con el mismo resultado en todos,
    incluido el `ValueError` de `zip`;
  - mutación: `mutator` dio 40 de 40 en `core/verification/precios.py`. La cifra global queda en 212 de 215 (98,6 %).
- **Suite completa en `8a496bdf`:** 18.768 en verde y 3 en rojo. De `8a496bdf` a `cfc58675` solo cambia la bitácora del carril.
  - El rojo esperado es `test_core_conserva_su_huella`, que este acta resuelve.
  - Los otros dos dependen del reloj y del disco, y pasan solos (`6 passed`; sus archivos enteros, `83 passed`):
    - `test_api_hoja_versiones.py::test_dos_peticiones_a_la_vez_…[cotizar]`;
    - `test_limites.py::test_una_pagina_ajena_no_deja_en_429_…`.
- **Cambios de forma aceptados.** En dos caminos inalcanzables cambia la respuesta HTTP:
  - `NoResultFound` de `get_one` da 503 por `manejar_error_de_base` en lugar de 500;
  - el `KeyError` de `comparacion.py:127` da 404.

  Con las claves foráneas activas, o por construcción, no ocurren.
- **Cambia el tipo de error en dos estados imposibles.** Son los dos `assert` nuevos.
  - `core/budget/instantanea.py:118`, la depreciación de un equipo. Con `depreciacion=None`, antes salía el `TypeError` de
    `_exigir_decimal` (`core/contracts/apu.py:13-16`) y ahora sale `AssertionError`. Con `python -O` vuelve el
    `TypeError`.
  - `core/budget/decision.py`, el término de una opción que aplica.
  - El único escritor de esas líneas exige el dato, así que con datos válidos ninguno se dispara.
- **Reestructuraciones** que el expediente no nombraba, aceptadas en este acta:
  - `_con_delta`, `_revalorada`, `importacion._leer_composiciones` y `_linea`, y `reajuste.calcular_estudio` y
    `Clausula`;
  - el paso a `Session.get_one` y `.tuples()`;
  - la edición a mano del especificador de `sqlalchemy` en `uv.lock` (`>=2.0.22`, con `uv lock --check` en verde).
    Es un archivo que el expediente no nombraba («toca solo `core/`, `pyproject.toml`, `tests/` y `docs/`»).

## Revisiones independientes

| Revisión | Veredicto | Hallazgos y qué se hizo |
|---|---|---|
| Arquitectura (`c74508d5..c0cbc26b`) | APROBADO CON OBSERVACIONES | El re-sellado: este acta. `sqlalchemy>=2.0.22`: A3 de la bitácora. El `assert` de `decision.py` antes del trabajo: A1. Firma de `registrar_valuacion`: A2 (`TuplaDeLinea`). Respuestas HTTP y reestructuraciones: en este acta y en la bitácora. Duplicaciones: la deuda de abajo. `ESTADO.md`: al fusionar |
| Pruebas (`c74508d5..c0cbc26b`) | APROBADO CON OBSERVACIONES | El límite de la medición controlada: arriba. Ocho mutantes vivos y el orden de `_con_delta`: T1-T8 de la bitácora, que matan cada uno su mutante. `sqlalchemy>=2.0.22`: A3. El rojo que no quedó en el historial: sin cambio |

Las etiquetas A1-A3 y T1-T8 son las de la bitácora del carril; los informes de revisión se citan por su contenido.

## Deuda que queda para después del sello

- El rearmado por grupo repetido en `_con_delta` y `_revalorada`.
- Las cinco copias de `_contexto`.
- Modelar `Opcion` de modo que `aplica=True` implique `termino: int`. La propuso la revisión de arquitectura; este acta
  la agrega a las dos de la bitácora del carril.

## Después del árbitro

1. El orquestador pone la etiqueta anotada `reglas-congeladas-2026-12-24` en el commit de este acta y la publica.
   Con la etiqueta en el clon, `test_lo_fijado_aqui_es_lo_que_dice_la_etiqueta` compara lo fijado con ella.
2. La regla de hookify `bloquear-core-sin-expediente` vuelve a `enabled: true`.
3. `docs/ESTADO.md` se pone al día al fusionar.

## Veredicto del árbitro

**APROBADO CON OBSERVACIONES** (2026-12-24, árbitro independiente sobre `5cc159a3`, en una copia).

Se comprobaron:
- la huella de `core/`: 64 módulos, `8e8b2374…330b2`;
- que solo cambian `ETIQUETA`, `HUELLA_DE_CORE`, el docstring y un comentario;
- que ni los 40 `SELLOS` ni los 72 `archivos_del_auditor` están en el diff, y que `congelado.verificar()` da `[]`;
- el diff de `core/`, línea a línea y por muestreo, con su argumento de equivalencia;
- la medición controlada: SHA `0b27…`, con los mismos valores;
- 228 pruebas dirigidas con `-W error` en verde;
- mypy: 0 errores en `core` y en los 395 archivos; los 154 errores en `c74508d5`;
- los commits citados;
- con la etiqueta puesta en este commit, `test_lo_fijado_aqui_es_lo_que_dice_la_etiqueta` pasa. El árbitro lo simuló y
  usó `c74508d5` como control negativo, que falla.

Lo que no repitió: la suite completa, la mutación y los recuentos de 79 sentencias, 149 archivos y 20.000 casos.

Correcciones al acta, aplicadas en el commit siguiente:
- C1: «idéntico byte a byte» era falso contra el blob LF; queda dicho con su fin de línea y la dependencia de
  plataforma.
- C2: el commit de la suite.
- C3: las etiquetas de las revisiones.
- C4: la tercera deuda.
- C5: el `assert` de `instantanea.py:118`.
- C6: `uv.lock`.

La bitácora del carril lleva la misma corrección de C1. La etiqueta va al commit que lleva estas correcciones.
