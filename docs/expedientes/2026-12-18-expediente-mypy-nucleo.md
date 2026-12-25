# Expediente NUC-E2: `core/` en mypy estricto (meta del plan maestro)

**Fecha:** 2026-12-18 · **Estado:** aprobado el 2026-12-18; carril abierto el 2026-12-23 · **Origen:** meta «Archivos con mypy
estricto: todo `core/`, `aplicacion/`, `api/`, `seguridad/` y `asistente/`» del
[plan maestro](../planes/2026-11-29-plan-maestro-tesis.md) (adoptada el 2026-12-06), adelantada a antes del sello del
2027-01-08 por la enmienda del 2026-12-12 · **Método:** el de NUC-E1 y AUD-E1 a AUD-E6
([expedientes de la auditoría](2026-12-03-expedientes-auditoria.md)).

## Regla que lo motiva

`core/` es el único paquete del producto que queda fuera de mypy estricto: `aplicacion/`, `api/`, `seguridad/` y
`asistente/` ya están dentro, con sus excepciones selladas y congeladas en una lista cerrada
(`tests/unit/test_mypy_estricto.py`). `uv run mypy core` da hoy **154 errores en 25 archivos**:

| Tipo de error | Cuántos | Qué significa |
|---|---|---|
| `no-untyped-call`, `no-untyped-def` | 53 | Funciones sin anotar: solo anotaciones |
| `union-attr` | 29 | Se usa un valor que puede ser `None` sin comprobarlo: **posible fallo real** |
| `arg-type`, `assignment`, `return-value`, `list-item`, `index` | 35 | Tipos que no casan: cada uno se revisa |
| `attr-defined`, `operator` | 15 | Atributo u operación que mypy no ve: **posible fallo real** o falta de anotación |
| `type-arg`, `var-annotated`, `type-var`, `no-any-return` | 22 | Genéricos y anotaciones que faltan |

Los 25 archivos son libres: ninguno está en `SELLOS` (`tests/unit/test_sellos_de_reglas.py`) ni en
`archivos_del_auditor` del experimento. El que más tiene es `core/budget/reajuste.py` (41).

## Por qué es genérico

Anotar tipos no depende de ninguna especialidad ni dominio.

## Cambio

- `core` entra en `[tool.mypy] files` y en `MYPY_ESTRICTO_MINIMO`, sin excepciones nuevas.
- Cada error se corrige con la anotación que falta. Si un `union-attr`, `attr-defined` u `operator` es un **fallo
  real** (un `None` que puede llegar), se trata como defecto aparte: primero su prueba en rojo, en su propio commit, y
  después el arreglo. Cada uno se anota en la bitácora del carril.
- Sin `type: ignore` ni `cast`, salvo que no haya otra forma, y entonces con su porqué en el mismo renglón.

## Qué no cambia

- El cálculo y los resultados de ningún presupuesto: lo comprueban la suite completa, la mutación de `core/costing/` y
  `core/verification/` (pasada 3, que debe seguir en 80 % o más; hoy 98,6 %) y la medición controlada del experimento
  (el mismo JSON byte a byte antes y después).
- Los contratos de `core/contracts/` (NORMAS §5), las reglas selladas y el congelado del experimento: ningún archivo
  sellado ni congelado tiene errores en `core/`.
- No hay migración.

## Prueba que lo demuestra (en rojo antes)

`tests/unit/test_mypy_estricto.py` con `"core"` en `MYPY_ESTRICTO_MINIMO` falla hasta que `core` esté en
`[tool.mypy] files` y `uv run mypy` pase.

## Impacto y costo si es erróneo

- **Impacto:** el núcleo queda vigilado como el resto del producto; los `None` sin comprobar salen a la luz antes del
  sello del 2027-01-08 y de la corrida.
- **Si una anotación es errónea:** mypy no cambia la ejecución; el riesgo es solo un tipo mal declarado, que la
  siguiente edición detecta.
- **Si un arreglo de un fallo real cambia un resultado:** lo detectan la suite y la mutación, y se revierte ese commit.

## Carril y plazo

Un carril de núcleo, `feature/nucleo-mypy` desde el carril de A y B. Toca solo `core/`, `pyproject.toml`, `tests/` y
`docs/`. Al empezar se apaga la regla `.claude/hookify.bloquear-core-sin-expediente.local.md`, y se enciende otra vez
al cerrarlo, como en el carril de la auditoría. Revisores independientes: arquitectura y pruebas. Plazo: antes del
2027-01-08.

## Decisión

**Aprobado.** Eugenio, el 2026-12-18: «Sí, hazlo antes del sello». Vale con el aval general del tutor del 2026-12-06
(«el tutor avala toda decisión»).

El carril se abre el 2026-12-23 en `feature/nucleo-mypy` (desde `feature/mypy-asistente`, que trae este expediente).
Lo hecho y lo hallado queda en la bitácora del carril,
[2026-12-23-nuc-e2-mypy-nucleo](../bitacora/2026-12-23-nuc-e2-mypy-nucleo.md).
