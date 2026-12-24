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
  idéntico byte a byte a `docs/resultados_asistente_controlado.json`. Se midió en `5fc6ad10` y en `cfc58675`, y el
  revisor de arquitectura lo repitió en una copia.
  - **Límite.** La revisión de pruebas mostró que esta medición no ejecuta ninguna de las 79 sentencias tocadas. Su
    SHA idéntico prueba que nada de lo que la medición usa cambió, no que estas líneas sean equivalentes.
- **La equivalencia de las líneas tocadas** descansa en:
  - la suite: los 149 archivos de prueba que importan los módulos cambiados ejecutan todas las sentencias tocadas,
    salvo `core/budget/instantanea.py:577`/`:580`, un cambio de nombre que vigila mypy;
  - la comparación de `_con_delta` vieja contra nueva en 20.000 casos aleatorios, con el mismo resultado en todos,
    incluido el `ValueError` de `zip`;
  - mutación: `mutator` dio 40 de 40 en `core/verification/precios.py`. La cifra global queda en 212 de 215 (98,6 %).
- **Suite completa en `cfc58675`:** 18.768 en verde y 3 en rojo.
  - El rojo esperado es `test_core_conserva_su_huella`, que este acta resuelve.
  - Los otros dos dependen del reloj y del disco, y pasan solos (`6 passed`; sus archivos enteros, `83 passed`):
    - `test_api_hoja_versiones.py::test_dos_peticiones_a_la_vez_…[cotizar]`;
    - `test_limites.py::test_una_pagina_ajena_no_deja_en_429_…`.
- **Cambios de forma aceptados.** En dos caminos inalcanzables cambia la respuesta HTTP:
  - `NoResultFound` de `get_one` da 503 por `manejar_error_de_base` en lugar de 500;
  - el `KeyError` de `comparacion.py:127` da 404.

  Con las claves foráneas activas, o por construcción, no ocurren.
- **Reestructuraciones** que el expediente no nombraba, aceptadas en este acta:
  - `_con_delta`, `_revalorada`, `importacion._leer_composiciones` y `_linea`, y `reajuste.calcular_estudio` y
    `Clausula`;
  - el paso a `Session.get_one` y `.tuples()`.

## Revisiones independientes

| Revisión | Veredicto | Hallazgos y qué se hizo |
|---|---|---|
| Arquitectura (`c74508d5..c0cbc26b`) | APROBADO CON OBSERVACIONES | M1, este re-sellado. m1, `sqlalchemy>=2.0.22`. m3 y m5, en este acta y en la bitácora. m4, el `assert` sube. m7, alias `TuplaDeLinea`. m6, deuda para después del sello. m2, `ESTADO.md` al fusionar |
| Pruebas (`c74508d5..c0cbc26b`) | APROBADO CON OBSERVACIONES | Media 1, el límite de la medición controlada (arriba). Media 2 y Baja 3, ocho pruebas (T1-T8) que matan sus mutantes. Baja 4, `sqlalchemy>=2.0.22`. Baja 5, sin cambio |

## Deuda que queda para después del sello

- El rearmado por grupo repetido en `_con_delta` y `_revalorada`.
- Las cinco copias de `_contexto`.
- Modelar `Opcion` de modo que `aplica=True` implique `termino: int`.

## Después del árbitro

1. El orquestador pone la etiqueta anotada `reglas-congeladas-2026-12-24` en el commit de este acta y la publica.
   Con la etiqueta en el clon, `test_lo_fijado_aqui_es_lo_que_dice_la_etiqueta` compara lo fijado con ella.
2. La regla de hookify `bloquear-core-sin-expediente` vuelve a `enabled: true`.
3. `docs/ESTADO.md` se pone al día al fusionar.

## Veredicto del árbitro

PENDIENTE.
