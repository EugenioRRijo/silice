# Carril NUC-E2: `core/` en mypy estricto

**Abierto:** 2026-12-23 · **Rama:** `feature/nucleo-mypy`, desde `6706b862` · **Expediente:**
[NUC-E2](../expedientes/2026-12-18-expediente-mypy-nucleo.md), aprobado por Eugenio el 2026-12-18 con el aval
general del tutor del 2026-12-06 · **Regla de hookify del núcleo:** apagada para este carril por Eugenio; la vuelve a
encender el orquestador al cerrarlo.

## Resultado

- `uv run mypy core`: de **154 errores en 25 archivos** a **0 en 64 archivos**.
- `core` es la primera entrada de `[tool.mypy] files` y está en `MYPY_ESTRICTO_MINIMO`
  (`tests/unit/test_mypy_estricto.py`), sin excepciones nuevas. `uv run mypy` (la lista entera): **sin errores en 395
  archivos**.
- Sin `type: ignore` ni `cast` nuevos. Ningún archivo de `SELLOS` ni de `archivos_del_auditor` cambió (los 11
  congelados de `core/` no tenían errores).
- **Fallos reales: ninguno.** Cada `None` que mypy señaló es imposible por una clave foránea no nula o por el código
  que lo rodea (análisis abajo).
- La medición controlada da el mismo JSON byte a byte. La mutación: §«Mutación».

## Errores por archivo

| Archivo | Antes | Después |
|---|---:|---:|
| `core/budget/reajuste.py` | 41 | 0 |
| `core/budget/valuaciones.py` | 14 | 0 |
| `core/budget/valor_ganado.py` | 14 | 0 |
| `core/budget/comparacion.py` | 11 | 0 |
| `core/verification/precios.py` | 9 | 0 |
| `core/catalog/moneda.py` | 9 | 0 |
| `core/budget/equilibrio.py` | 9 | 0 |
| `core/budget/recuperacion.py` | 6 | 0 |
| `core/budget/canonico.py` | 6 | 0 |
| `core/catalog/empresa.py` | 4 | 0 |
| `core/budget/edicion.py` | 4 | 0 |
| `core/budget/decision.py` | 4 | 0 |
| `core/catalog/sesion.py` | 3 | 0 |
| `core/budget/instantanea.py` | 3 | 0 |
| `core/budget/escenarios.py` | 3 | 0 |
| `core/catalog/origen.py` | 2 | 0 |
| `core/budget/persistencia.py` | 2 | 0 |
| `core/budget/cotizacion.py` | 2 | 0 |
| `core/budget/actualizacion.py` | 2 | 0 |
| `core/catalog/repositorio.py` | 1 | 0 |
| `core/catalog/rendimientos.py` | 1 | 0 |
| `core/catalog/indices.py` | 1 | 0 |
| `core/budget/puente.py` | 1 | 0 |
| `core/budget/importacion.py` | 1 | 0 |
| `core/budget/control.py` | 1 | 0 |
| **Total** | **154** | **0** |

Por tipo: 53 de funciones sin anotar (`no-untyped-def` 20, `no-untyped-call` 33), 29 `union-attr`, 35 de tipos que no
casan (`arg-type` 27, `assignment` 5, `return-value`, `list-item` e `index` 1 cada uno), 15 `attr-defined` (10) y
`operator` (5), y 22 de genéricos (`type-arg` 6, `no-any-return` 6, `var-annotated` 5, `type-var` 5).

## La forma elegida para `session.get` sobre una clave foránea: `session.get_one`

`Session.get_one` (SQLAlchemy 2.0.22 o posterior; el candado trae 2.0.52) llama a `Session.get` con los mismos
argumentos y lanza `sqlalchemy.exc.NoResultFound` si no hay fila. Con fila, la consulta, el mapa de identidad y el
objeto devuelto son los mismos. Se usa en los cinco sitios donde el `id` sale de una clave foránea **no nula**
(`Mapped[int]`):

| Sitio | Clave foránea |
|---|---|
| `core/catalog/empresa.py` (`_heredados`) | `ListaEmpresa.lista_base_id` → `lista_precios` (sin cascada: con las claves activas no se puede borrar la base) |
| `core/budget/valuaciones.py` (`instantanea_control`) | `LineaBaseControl.presupuesto_id` → `presupuesto` |
| `core/budget/valuaciones.py` (`ejecutado_por_periodo`) | la misma |
| `core/budget/reajuste.py` (`_clausula_de`) | `EstudioReajuste.clausula_id` → `clausula_reajuste` (`ON DELETE CASCADE`) |
| `core/budget/reajuste.py` (`cargar_estudio`) | `EstudioReajuste.presupuesto_id` → `presupuesto` (`ON DELETE CASCADE`) |

Por qué no falta nunca la fila: `crear_motor` activa `PRAGMA foreign_keys=ON` en toda conexión SQLite
(`core/catalog/sesion.py`), y las migraciones, que corren sin claves activas, terminan con `foreign_key_check`
(`operacion/base_datos.py`, `aplicar_revisiones`). El `estudio_id` que da quien llama a `cargar_estudio` ya se
comprueba antes con su `ValueError`.

Por qué `get_one` y no un `if fila is None: raise …`: dice la intención en el nombre, no añade una rama que ninguna
prueba honesta puede recorrer (haría falta romper una clave foránea) y no deja mutantes vivos en esa rama. Antes, en
el caso imposible, saltaba un `AttributeError` sobre `None`; ahora salta `NoResultFound`.

## Otras invariantes que mypy no ve

Fuera de `session.get`, se eligió en cada caso la forma que no añade ramas ni silencia al verificador:

- **`assert … is not None` con su porqué al lado** (en el mismo renglón en `decision.py`, en el comentario de
  arriba en `instantanea.py`), la práctica que el núcleo ya tenía (`core/catalog/rendimientos.py:146`,
  `core/budget/cadena.py:393`), en dos sitios:
  - `core/budget/instantanea.py` (`_a_composicion`): la depreciación de una línea de equipo de la instantánea.
    Su único escritor, `_escribir_composicion`, la copia de un `LineaEquipo`, que la exige. Sin el `assert`, un
    `None` lo habría rechazado igual `LineaEquipo.__post_init__` con `TypeError`.
  - `core/budget/decision.py` (`aplicar_decision`): el término de una opción que aplica. El único constructor de una
    opción que aplica, `recuperacion._cerrar`, devuelve `_no_aplica` si el término es `None`.
- **Índice directo** en `core/budget/comparacion.py` (`diferencia_entre_versiones`): el código sale de la unión de las
  dos versiones; si no está en la anterior, está en la nueva (`dos[codigo]`).
- **Una bandera en vez de un centinela `None`** en `core/budget/reajuste.py` (`calcular_estudio`): `indice_faltante`
  reemplaza a `base = None`; el diccionario `base` queda siempre tipado.
- **Filtrar y contar** en `Clausula.__post_init__` (`core/budget/reajuste.py`): `pesos` son los pesos no nulos; si
  hay menos que componentes, el mismo `ValueError` con el mismo mensaje.

## Análisis de los 29 `union-attr`

Ninguno es un fallo que pueda ocurrir.

| Sitio (línea de antes) | Cuántos | Por qué no ocurre | Arreglo |
|---|---:|---|---|
| `core/budget/reajuste.py:702-718` | 14 | `fila` de `session.get(ClausulaReajuste, estudio.clausula_id)`: clave foránea no nula | `get_one` |
| `core/budget/reajuste.py:797` (y el `arg-type` de 778) | 1 | `version` de `session.get(Presupuesto, estudio.presupuesto_id)`: clave foránea no nula | `get_one` |
| `core/budget/valuaciones.py:486, 490, 492, 514` (y los `arg-type` de 488, 491 y 517) | 4 | `session.get(Presupuesto, fila.presupuesto_id)` de la línea base: clave foránea no nula | `get_one` |
| `core/budget/valuaciones.py:615` (y el `arg-type` de 617) | 1 | lo mismo en `ejecutado_por_periodo` | `get_one` |
| `core/catalog/empresa.py:275` (y el `arg-type` de 277) | 1 | `session.get(ListaPrecios, fila.lista_base_id)`: clave foránea no nula | `get_one` |
| `core/catalog/moneda.py:124-126` | 3 | `convertida = tasa is not None and …` implica `tasa` no nula; mypy no sigue esa bandera | `conversion = tasa if las monedas difieren else None`, y se pregunta por `conversion` |
| `core/budget/comparacion.py:129-131` | 3 | si `antes` es `None`, el código está en `dos` | `vigente = dos[codigo]` |
| `core/budget/comparacion.py:153` | 1 | al menos uno de los dos lados existe | `vigente` en cada rama (la misma fila que daba `despues or antes`) |
| `core/budget/instantanea.py:576` (y el `arg-type` de 575) | 1 | la variable `lineas` se reutilizaba con otro tipo: en esa rama son `models.ComposicionAPU`, cuyo `insumo` es `Mapped[Insumo]`, no nulo (`core/models/entidades.py:120`) | otra variable, `del_catalogo` |

## Los sospechosos de otro tipo

| Sitio (línea de antes) | Error | Análisis | Arreglo |
|---|---|---|---|
| `core/budget/canonico.py:110` | `operator` ×3 | el exponente es texto (`'n'`, `'N'`, `'F'`) solo si el valor no es finito, y `not valor.is_finite()` cortaba antes | `isinstance(exponente, int)`, que es lo mismo que `is_finite()` para un `Decimal` |
| `core/budget/valor_ganado.py:683-684` | `assignment`, `arg-type` | el nombre `base` era un diccionario en la salida temprana y un día en el cierre | `dia_base` |
| `core/budget/escenarios.py:200-203` | `assignment` ×2, `attr-defined` | la variable `linea` servía para los tres tipos de línea | `material`, `equipo`, `obrero` |
| `core/budget/persistencia.py:390, 394` | `operator` ×2 | resta de `Counter[tuple[str, str]]` y `Counter[tuple[str, ...]]`: el tipo de `Counter` es invariante, la resta funciona | `guardados: Counter[tuple[str, ...]]` |
| `core/budget/edicion.py:31`, `actualizacion.py:43`, `cotizacion.py:26` | `attr-defined` ×6 | `_buscar` y `_parametros_de` se importaban de `persistencia`, que los importa de `_modelo` | se importan de `core.budget._modelo`, donde se definen |
| `core/verification/precios.py:99-106` | `type-var`, `attr-defined`, `arg-type` | `[*materiales, *equipos, *mano_obra]` se infiere `list[object]`; el índice `i >= nm + ne` elegía bien la mano de obra | cada grupo con su tramo de `insumos` y su tipo (abajo) |
| `core/budget/comparacion.py:219-244` | `type-arg`, `attr-defined`, `type-var`, `arg-type` | el mismo patrón en `_revalorada` | un solo bucle calcula el precio de cada línea; cada grupo se rearma con su tipo (abajo) |
| `core/budget/importacion.py:346` | `type-arg` | `dict[str, dict[str, list]]`: listas mezcladas por clave de texto | un diccionario tipado por grupo; `_linea` devuelve la línea, y su tipo dice en qué grupo va |
| `core/budget/decision.py:125` | `arg-type` | `opcion.termino` es `int \| None`; una opción que aplica siempre lo trae | `assert` con su porqué |
| `core/budget/instantanea.py:118` | `arg-type` | la depreciación de un equipo de la instantánea nunca es nula | `assert` con su porqué |
| `core/budget/valuaciones.py:772, 773, 813` | `arg-type` ×3 | `_fecha` solo devuelve `None` con `opcional=True` | dos `@overload` de `_fecha` |
| `core/catalog/repositorio.py:303` | `arg-type` | `not (unidad or "").strip()` ya excluía `None` | `unidad is None or not unidad.strip()` |
| `core/catalog/rendimientos.py:216` | `arg-type` | `sum(list[Decimal])` se tipa `Decimal \| Literal[0]`; la lista nunca está vacía ahí | `sum(valores, Decimal(0))`, el mismo valor |
| `core/catalog/empresa.py:221` | `list-item` | `(indice.get(clave) or [None])[0]` | `existentes[0] if existentes else catalogo.dar_de_alta_insumo(...)` |
| `core/budget/canonico.py:491` | `arg-type` | `LineaManoObra` convierte la modalidad en `__post_init__` | el valor por omisión pasa de `"jornal"` a `ModalidadManoObra.JORNAL`: la misma modalidad al final |
| `core/budget/puente.py:75` | `return-value` | `_declarar` anunciaba una lista y devolvía la tupla de `ejecutado_por_periodo`; solo se recorre | se corrige la anotación |
| `core/budget/control.py:213` | `assignment` | `sin_tasa` se infería `tuple[()]` | anotaciones |
| `core/budget/reajuste.py:123` | `type-var` | suma de `Decimal \| None` tras el `any(... is None)` | filtrar y contar (arriba) |
| `core/budget/reajuste.py:327-336` | `var-annotated`, `assignment`, `index` | el centinela `base = None` | la bandera `indice_faltante` (arriba) |
| `core/budget/edicion.py:285` | `arg-type` | `codigos.get(None, "")` da `""`; la versión de origen es anulable | `codigos: dict[int \| None, str]` |
| `core/catalog/origen.py:333`, `moneda.py:104`, `canonico.py:134`, `empresa.py:305` | `var-annotated`, `arg-type` | `dict(...)` sobre `Row` | `Result.tuples()`, que en ejecución devuelve el mismo objeto |

El resto son anotaciones sin más: `_contexto` en cinco módulos (`AbstractContextManager[Context]`), los oyentes de
eventos de `core/catalog/sesion.py` (`DBAPIConnection`, `ConnectionPoolEntry`, `Connection`), `_consulta` de
`core/catalog/indices.py`, la función anidada `resultado` de `equilibrio`, las funciones públicas de `reajuste`
(con `_pesos_declarados`, que reemplaza el mismo diccionario escrito dos veces), `celdas` de `decision`, `plan` de
`guardar_edicion`, `detalle` y `supuestos` de `Decision` (`dict[str, object]`) y `lineas` de `registrar_valuacion`
(`tuple[Any, ...]`, el contrato de hoy: los argumentos posicionales de `LineaValuacion`).

## Lo que cambia de forma, no de conducta

Cinco arreglos tocan algo más que anotaciones. En los cinco la salida es la misma para toda entrada válida:

1. **`core/verification/precios.py`, `_con_delta`.** Antes, una lista mezclada y el índice elegían `precio` o
   `sueldo`. Ahora cada grupo toma su tramo de `p.insumos` (`[:nm]`, `[nm : nm + ne]`, `[nm + ne :]`) y se rearma con
   su tipo. Un desalineado da el mismo `ValueError` de `zip`: si faltan insumos, el primer tramo corto lo detecta; si
   sobran, lo detecta el último. Se suman al mismo campo de las mismas líneas.
2. **`core/budget/comparacion.py`, `_revalorada`.** Un solo bucle con un solo `zip(..., strict=True)` calcula el
   precio de cada línea y anota las que no tienen pareja, en el mismo orden. Cada grupo se rearma con su tipo: los
   materiales y los equipos con `precio` y la mano de obra con `sueldo`. Antes lo elegía `hasattr(linea, "sueldo")`,
   y solo `LineaManoObra` tiene ese campo.
3. **`core/budget/importacion.py`.** Tres diccionarios tipados en vez de uno con listas mezcladas por clave. Se
   reparte por el tipo de la línea, que `_linea` producía junto con la clave.
4. **`core/budget/reajuste.py`.** `indice_faltante` en lugar de `base = None`, y filtrar y contar en
   `Clausula.__post_init__`.
5. **`core/catalog/moneda.py`, `core/catalog/empresa.py`, `core/catalog/repositorio.py`,
   `core/budget/canonico.py` y la rama nueva de `comparacion`.** Expresiones equivalentes que mypy puede seguir
   (tablas de arriba).

Solo cambia la excepción en los caminos imposibles: `NoResultFound` en vez de `AttributeError` (`get_one`),
`AssertionError` en vez de `TypeError` (los dos `assert`) y `KeyError` en vez de `AttributeError` (`dos[codigo]`).

## Medición controlada

`uv run --no-sync python scripts/evaluar_asistente.py mutaciones --salida <archivo temporal>`, antes de tocar nada y
al final: el mismo JSON byte a byte, SHA-256
`0b27a444fa4faf35927ef698e2de2c3315434bc1416256c80e2eed0c35d4270b` (E1 0/24, E2 24/24, E3 0/24, E4 24/24, E5 0/24,
E6 0/24, E7 24/24, E8 2/2), la huella de referencia medida sobre `c74508d5`.

## Mutación

Medida en Docker Desktop durante el carril; lo registran los commits `4515648b` y `c18e5163`, y no se repitió al
cerrar. `mutator` da **40 de 40** en `core/verification/precios.py` con `test_precios_mutantes`,
`test_reglas_precios`, `test_nombres_reglas`, `test_precios_empresa` y `test_huella_hallazgo`. Antes del cambio daba
37 de 37 con los mismos cinco archivos de prueba.

De `core/costing/` y `core/verification/`, el carril solo cambia `core/verification/precios.py`
(`git diff --name-only 6706b862..HEAD -- core/costing core/verification`). Los demás archivos de la tabla y sus
pruebas no cambian. La pasada 3 se corrió solo sobre `precios.py`; el porcentaje global (98,6 %, 209 de 212, pasada 2,
`docs/ESTADO.md` §5) no se recalculó.

## Hallazgos de proceso

- **`core/` entero está sellado por huella.** `tests/unit/test_sellos_de_reglas.py::test_core_conserva_su_huella`
  compara `HUELLA_DE_CORE` (los 64 módulos de `core/` en `reglas-congeladas-2026-12-07`). Cualquier cambio de `core/`
  la pone en rojo, y actualizarla sin mover la etiqueta pone en rojo `test_lo_fijado_aqui_es_lo_que_dice_la_etiqueta`
  (la etiqueta está en el clon y la CI la trae con `fetch-depth: 0`). El expediente no lo previó. El carril **no la
  toca**: es un re-congelado, con acta y etiqueta del orquestador, como en el carril de la capacidad A. Huella del
  árbol del carril: 64 módulos,
  `61e47fad1eef28a4df364632cc62829254e0377d3e83786be6111e94f5957fb3`.
- **La `valuaciones` de la tabla de mutación es `core/verification/valuaciones.py`** (`tests/unit/test_valuaciones_mutantes.py`),
  no `core/budget/valuaciones.py`. Este carril no la toca. De la tabla solo cambia `core/verification/precios.py`.
- **`NUCLEO_CON_INFRAESTRUCTURA`** (`tests/unit/test_arquitectura.py`, AUD-E6): `equilibrio`, `valor_ganado`,
  `recuperacion`, `comparacion`, `escenarios` y `verification/precios` no importan SQLAlchemy ni openpyxl. Los
  arreglos lo respetan: los tipos de SQLAlchemy solo entran en `sesion`, `indices` y los módulos que ya lo importaban.
- **Cinco copias de `_contexto`** (`valor_ganado`, `recuperacion`, `reajuste`, `catalog/moneda`,
  `verification/precios`), todas `localcontext(prec=28, rounding=ROUND_HALF_EVEN)`. Se anotan sin unirlas: unirlas
  es otro cambio, fuera de este expediente.
- **`mutator` en Windows** pide el Modo de programador (`OSError: [WinError 1314] El cliente no dispone de un
  privilegio requerido` al crear los enlaces simbólicos de los trabajadores). Se corrió en Docker Desktop, como la
  pasada 2.

## Comprobaciones al cerrar

2026-12-24, en `.worktrees/sf`, sobre `5fc6ad10` (el commit que suma `core` a `[tool.mypy] files` y a
`MYPY_ESTRICTO_MINIMO`). Salidas literales:

| Comprobación | Orden | Salida |
|---|---|---|
| mypy, configuración entera | `uv run --no-sync python -m mypy` | `Success: no issues found in 395 source files` |
| mypy, solo el núcleo | `uv run --no-sync python -m mypy core` | `Success: no issues found in 64 source files` |
| Estilo | `uv run --no-sync ruff check .` | `All checks passed!` |
| Guardia del núcleo, base de un PR a `main` | `uv run --no-sync python scripts/guardia_nucleo.py --base origin/main` | `guardia del nucleo: OK: 2 commits evaluados; 0 ramas de adaptador con git diff core/ vacio` (salida 0) |
| Guardia del núcleo, base del carril | `uv run --no-sync python scripts/guardia_nucleo.py --base 6706b862` | `guardia del nucleo: PENDIENTE: sin commits que toquen adapters/ o ml/ desde la base` (salida 0) |
| Medición controlada | `uv run --no-sync python scripts/evaluar_asistente.py mutaciones --salida <archivo temporal>` | `(detectados/n efectivo): E1 0/24, E2 24/24, E3 0/24, E4 24/24, E5 0/24, E6 0/24, E7 24/24, E8 2/2`; SHA-256 `0b27a444fa4faf35927ef698e2de2c3315434bc1416256c80e2eed0c35d4270b`, igual byte a byte (`cmp`) a `docs/resultados_asistente_controlado.json` |
| Naturaleza de los datos | `uv run --no-sync python scripts/meta_datos.py` | `RESULTADO: 4/4 metas OK` |
| Suite completa | `uv run --no-sync pytest -W error -q -n auto --dist loadfile -p no:cacheprovider` | 18.763 pruebas: 18.761 en verde y 2 en rojo (abajo); salida 1 |

- **La guardia del núcleo no lee expedientes.** Falla si un commit toca `core/` junto a `adapters/` o `ml/`, o si una
  rama que incorpora un dominio cambia `core/` (`scripts/guardia_nucleo.py`, docstring). Por eso no marca el cambio
  de `core/` de este carril; lo que sí lo marca es la huella de `core/` (abajo).
- **La suite no imprime su línea final de cuentas.** `addopts` ya trae `-q` (`pyproject.toml:191`) y el `-q` de la
  orden lo vuelve `-qq`, que la omite. Las cuentas salen de los signos de progreso: 18.761 `.` y 2 `F`, sin `s`, `x`
  ni `E`.
- **Pruebas en rojo:**
  1. `tests/unit/test_sellos_de_reglas.py::test_core_conserva_su_huella`, la esperada:
     `AssertionError: assert (64, '61e47fa...1e94f5957fb3') == (64, '2c98ed4...855aadf70a4e')`. Este carril no toca
     `HUELLA_DE_CORE` ni la etiqueta: el re-sellado es del orquestador, con acta y árbitro.
  2. `tests/integration/test_arranque_real.py::test_arranca_en_el_bucle_local_y_se_detiene`, una de las inestables
     conocidas: `FileNotFoundError` sobre `estado\servidor.json` en `tests/integration/test_arranque_real.py:84` (la
     salud ya respondía y el archivo de estado aún no existía). Mientras corría la suite, otro árbol corría la suya
     con `-n 4`. Sola,
     `uv run --no-sync pytest -W error -p no:cacheprovider "tests/integration/test_arranque_real.py::test_arranca_en_el_bucle_local_y_se_detiene"`
     da `1 passed in 35.21s`.
- **Huella nueva de `core/`**, con `_huella_de_core` (`tests/unit/test_sellos_de_reglas.py:161`) sobre el árbol:
  64 módulos, `61e47fad1eef28a4df364632cc62829254e0377d3e83786be6111e94f5957fb3`, la misma de los hallazgos de
  proceso. No se escribió en el repositorio.
- **Sellos y congelado.** Ninguno de los 40 archivos de `SELLOS` cambió desde `6706b862`: se cruzaron sus claves con
  `git diff --name-only 6706b862..HEAD`. `archivos_del_auditor`: `test_experimento_congelado_vigente` en verde dentro
  de la suite.
- **Sin `type: ignore` ni `cast`** en las líneas añadidas a `core/` (`git diff 6706b862..HEAD -- core`); los `assert`
  añadidos son los dos de «Otras invariantes que mypy no ve».
- **Queda para el orquestador:** re-sellar `HUELLA_DE_CORE` con acta, árbitro y etiqueta; volver a encender la regla
  de hookify del núcleo, y los revisores independientes de arquitectura y pruebas que pide el expediente.

## Revisiones independientes (2026-12-24)

Dos revisiones independientes, en solo lectura, sobre `c0cbc26b`: la de arquitectura y la de pruebas que pide el
expediente. **Las dos dieron APROBADO CON OBSERVACIONES.** Las observaciones se corrigieron en esta rama, de
`f01086e5` a `1fa0e3ee`. Las líneas citadas son de `c0cbc26b`.

### Observaciones de código

| | Observación | Lo hecho | Commit |
|---|---|---|---|
| A1 | `core/budget/decision.py:125`: el `assert opcion.termino is not None` estaba después de `cargar_elaboracion`, `auditar` y `_cargar_externos` | Sube junto a `if not opcion.aplica` (`:105`): el estado imposible falla antes de leer la base. Con datos válidos nada cambia | `f01086e5` |
| A2 | `core/budget/valuaciones.py:274` y `:289`: `tuple[Any, ...]` dejaba abierta la firma pública de `registrar_valuacion` | Alias `TuplaDeLinea` con los campos posicionales de `LineaValuacion` (`core/verification/valuaciones.py:60`): `(str, Decimal)`, con `date \| None` y con `str`. Cierra con mypy estricto sin `cast` ni `type: ignore`. Un guion aparte con `("A", 1.5)` y `("A", Decimal(1), "mal")` da dos errores de mypy | `f660fa42` |
| A3 | `pyproject.toml:10`: `sqlalchemy>=2.0` admite versiones sin `Session.get_one` | `sqlalchemy>=2.0.22`, la primera con `get_one`. El especificador de `uv.lock` se cambió a mano; `uv lock --check` da `Resolved 157 packages` | `62a877b3` |

### Huecos de prueba

Líneas que el carril reescribió y que ninguna prueba vigilaba (los huecos ya existían antes del carril). Cada prueba
nueva mata su mutante: se aplicó a mano, la prueba cayó (salida 1) y, revertido, volvió a pasar (salida 0). Las
pruebas parten de las que el revisor escribió y verificó en una copia; los oráculos se revisaron a mano.

| | Línea | Mutante que ahora muere | Prueba | Commit |
|---|---|---|---|---|
| T1 | `core/catalog/moneda.py:122` y `:126` | `conversion = None`; `tasa=o.tasa` | `test_conversion_version.py::test_la_conversion_registra_su_tasa_en_el_origen_de_cada_precio`: cada `PrecioOrigen` nuevo tiene `(860.18, 2026-10-01, "importacion:1")` | `ee15c36f` |
| T2 | `core/budget/comparacion.py:252` | el equipo sin revalorar (`e`) | `test_comparacion.py::test_revalorar_cambia_el_precio_de_un_equipo`: MAT-001 14,00, MO-001 10,25 y EQU-001 81,00 dan un PU de 41,998000 (1 x 10 x 0,10 / 8 = 0,125; x 1,15 x 1,10 = 0,158125; más 41,839875) | `91fcfcc0` |
| T3 | `core/budget/reajuste.py:123` | `!=` por `>` | `test_reajuste.py::test_la_estructura_declarada_exige_el_peso_de_cada_componente`: pesos 0,7, 0,3 y `None` dan `ValueError` «exige el peso» | `6207470c` |
| T4 | `core/budget/escenarios.py:203` | `sueldo` por `cantidad` | `test_escenarios.py::test_un_sueldo_igual_al_vigente_no_cuenta_como_insumo_variado`: con el sueldo vigente, `insumos_variados == 0` | `c0c98143` |
| T5 | `core/catalog/repositorio.py:300` | sin `or not unidad.strip()` | `test_alta_desconocidos.py::test_un_material_con_la_unidad_en_blanco_se_da_de_alta_sin_unidad`: unidad `"   "` da `insumo.unidad is None` | `bd2b1d05` |
| T6 | `core/budget/comparacion.py:145` | `vigente = antes` | `test_comparacion.py::test_la_descripcion_de_una_partida_que_sigue_es_la_de_la_version_nueva` | `91fcfcc0` |
| T7 | `core/budget/canonico.py:494` | sin el valor por defecto; `DESTAJO` por defecto | `test_canonico.py::test_una_mano_de_obra_sin_modalidad_se_lee_como_jornal`: sin `modalidad`, MIN-001 se lee igual a `RELLENO` | `ab5752c1` |
| T8 | `core/verification/precios.py:106` y `:110` | `[::-1]` en el tramo de equipos y en el de mano de obra | `test_precios_mutantes.py::test_r12_cada_equipo_y_cada_obrero_toma_su_insumo_en_orden`: impactos R12 `[6.325, 177.1]` | `1fa0e3ee` |

Cuenta a mano de T8 (partida de cantidad 1, rendimiento 1; administración y utilidad en cascada, 1,15 x 1,10 =
1,265; factor de costos asociados al salario 6): el insumo 20 es el equipo de 1 x 100 con depreciación 0,5, así que
1 x 10 x 0,5 / 1 = 5 y 5 x 1,265 = 6,325. El insumo 30 son los 2 obreros a 20, así que 2 x 10 x (1 + 6) / 1 = 140 y
140 x 1,265 = 177,1. Con el tramo invertido la erosión caería en el equipo de 3 (18,975) y en los 5 obreros (442,75).

### Lo que dijeron las revisiones sobre la equivalencia

- **La medición controlada no prueba estas líneas.** No ejecuta ninguna de las 79 sentencias que el carril tocó, así
  que su SHA-256 idéntico no dice nada de su equivalencia. La equivalencia descansa en la suite: los 149 archivos de
  prueba que importan los módulos cambiados las ejecutan todas, salvo `core/budget/instantanea.py:577` y `:580`, un
  cambio de nombre de variable que vigila mypy.
- **`_con_delta`, la vieja contra la nueva:** 20.000 casos aleatorios, la misma salida en todos.
- **Dos caminos inalcanzables cambian la respuesta HTTP.** `NoResultFound` (de `get_one`) es un `SQLAlchemyError` y
  `manejar_error_de_base` (`api/errores.py:131`) lo responde con 503 en lugar del 500 del `AttributeError` de antes.
  El `KeyError` de `comparacion.py:127` (`dos[codigo]`) da 404. Ninguno de los dos se alcanza con una base íntegra.
- **Se aceptan** las cinco reestructuraciones que el expediente no nombraba (`_con_delta`, `_revalorada`,
  `importacion._leer_composiciones` y `_linea`, `reajuste.calcular_estudio` y `Clausula`), `get_one` y `.tuples()`.

### Mutación recalculada

Con la pasada 3 de `core/verification/precios.py` (de 37 de 37 a 40 de 40) la cifra global de `core/costing/` y
`core/verification/` pasa de 209 de 212 a **212 de 215, 98,6 %**.

### Deuda para después del sello

- El rearmado por grupos está duplicado en `verification/precios._con_delta` y `budget/comparacion._revalorada`.
- Las cinco copias de `_contexto` (§«Hallazgos de proceso»).

### Huella de `core/` tras las correcciones

Con `_huella_de_core` (`tests/unit/test_sellos_de_reglas.py:161`) sobre el árbol en `1fa0e3ee`: 64 módulos,
`8e8b23747a27766c476417795e4a8122357b4bdaa3f503f82d059f10823330b2`. Reemplaza a la de «Comprobaciones al cerrar»
(`61e47fad…`): A1 y A2 cambian `core/`. No se escribió en el repositorio; el re-sellado es del orquestador.

### Comprobaciones al cerrar las correcciones

2026-12-24, en `.worktrees/sf`, sobre `8a496bdf`. Salidas literales:

| Comprobación | Orden | Salida |
|---|---|---|
| mypy, configuración entera | `uv run --no-sync python -m mypy` | `Success: no issues found in 395 source files` |
| mypy, solo el núcleo | `uv run --no-sync python -m mypy core` | `Success: no issues found in 64 source files` |
| Estilo | `uv run --no-sync ruff check .` | `All checks passed!` |
| Candado | `uv lock --check` | `Resolved 157 packages in 73ms` |
| Medición controlada | `uv run --no-sync python scripts/evaluar_asistente.py mutaciones --salida <archivo temporal>` | `(detectados/n efectivo): E1 0/24, E2 24/24, E3 0/24, E4 24/24, E5 0/24, E6 0/24, E7 24/24, E8 2/2`; SHA-256 `0b27a444fa4faf35927ef698e2de2c3315434bc1416256c80e2eed0c35d4270b`, igual byte a byte (`cmp`) a `docs/resultados_asistente_controlado.json` |
| Suite completa | `uv run --no-sync pytest -W error -n auto --dist loadfile -p no:cacheprovider` | `3 failed, 18768 passed in 4380.69s (1:13:00)`; salida 1 |

- **Pruebas en rojo:**
  1. `tests/unit/test_sellos_de_reglas.py::test_core_conserva_su_huella`, la esperada:
     `assert (64, '8e8b237...9f10823330b2') == (64, '2c98ed4...855aadf70a4e')`.
  2. `tests/unit/test_api_hoja_versiones.py::test_dos_peticiones_a_la_vez_obtienen_codigos_distintos_y_la_cadena_queda_sana[cotizar]`:
     `assert [200, 503] == [200, 200]` (la segunda petición no pudo escribir el caso a tiempo).
  3. `tests/unit/test_limites.py::test_una_pagina_ajena_no_deja_en_429_la_entrada_de_la_persona[https://ajena.example]`:
     `assert 422 == 429` (el cupo cuenta por ventana de tiempo).

  Las dos últimas dependen del reloj y del disco, y ninguna toca lo que cambió: la suite tardó 73 minutos, con el equipo
  cargado. Solas, `uv run --no-sync pytest -W error -p no:cacheprovider` sobre las dos pruebas (todas sus variantes)
  da `6 passed in 53.20s`, y sobre los dos archivos enteros, `83 passed in 268.95s (0:04:28)`. Las inestables conocidas
  (`test_arranque_real`, `test_misma_entrada_mismos_bytes`, `test_api_hoja_guardado`) pasaron dentro de la suite.
- **Sellos y congelado.** Ninguno de los 40 archivos de `SELLOS` ni de los 72 `archivos_del_auditor` está en
  `git diff --name-only c0cbc26b..HEAD`.
- **Queda para el orquestador:** re-sellar `HUELLA_DE_CORE` (`8e8b2374…`) con acta, árbitro y etiqueta, y volver a
  encender la regla de hookify del núcleo.

## Adenda del 2026-12-24 (árbitro del re-sellado)

«El mismo JSON byte a byte», en las líneas 18 y 173 y en las comprobaciones, vale contra la copia de trabajo de Windows
de `docs/resultados_asistente_controlado.json`, que va con fin de línea CRLF. No vale contra el blob del repositorio,
que va con LF: su SHA-256 es `1427ee6877d8423d60c0d7aa6b4a96c9320c55d8e25571fa8a5c09e18db361e3`. Sin los CR, la salida
da ese SHA, y como JSON son iguales. El SHA `0b27a444…` depende de la plataforma. Acta:
[2026-12-24-resellado-nucleo-nuc-e2.md](2026-12-24-resellado-nucleo-nuc-e2.md).
