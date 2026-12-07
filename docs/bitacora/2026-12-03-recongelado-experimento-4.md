# Acta del cuarto re-congelado del experimento (2026-12-03)

**Fecha:** 2026-12-03 · **Rama:** `feature/deuda-d1-cifras` (`.worktrees/tanda`, desde `23accdfb` de `feature/front-b1`)
· **Autoriza:** Eugenio, 2026-12-03, ante la pregunta «aplicacion/composicion.py y asistente/validacion.py están en el
congelado del experimento del asistente (RS-9). Las tareas 2 y 20 de D-1 los cambian para leer las cifras con una sola
regla (incluye «1,250.00» como 1250). ¿Qué hacemos?», eligió «Re-congelar con acta (Recomendado)» · **Procedimiento:**
el de las actas anteriores ([2026-11-22-recongelado-experimento-3.md](2026-11-22-recongelado-experimento-3.md) y las que
cita): un solo re-congelado al final, con el árbol limpio y en un commit aparte.

## Por qué

La CI de la rama (run 47174671975) falló en
`tests/unit/test_experimento_congelado_vigente.py::test_los_archivos_del_auditor_siguen_como_se_congelaron` con «auditor
cambio desde el congelado». De las rutas de `archivos_del_auditor` (`asistente/experimento/protocolo.json`) cambiaron dos,
por la deuda D-1 ([plan](../planes/2026-12-02-plan-deuda-d1.md), tareas 2 y 20):

| Archivo | Commit | Qué cambia |
|---|---|---|
| `aplicacion/composicion.py` | `9b29d82f` (prueba en rojo `1bd8b7a8`) | `decimal_desde_texto` delega en la regla única de `aplicacion/cifras.py`: ya no acepta exponentes («1e3»), guiones bajos («1_000»), signo «+» ni dígitos que no sean 0-9 |
| `asistente/validacion.py` | `28a276c5` (prueba en rojo `17756865`) | Las cifras citadas se leen con `cifra_citada` (ADR 16): «1,250.00» es 1250 (decisión P6 b de Eugenio, 2026-12-02) y «0.123» deja de leerse como 123 |

Las huellas `banco` y `protocolo` siguen iguales; solo cambia `auditor`. No cambian `core/` ni `asistente/experimento/`
(`git diff --stat 23accdfb HEAD -- core/ asistente/experimento/` vacío). Cambia **solo** `asistente/experimento/congelado.json`.

## El experimento no tuvo ninguna corrida de evaluación

El congelado existe para que nadie ajuste reglas viendo resultados (`asistente/experimento/congelado.py`, docstring). La
corrida de evaluación del asistente (T20) sigue «luego» y sin gasto (`docs/ESTADO.md`, punto 5); en la bitácora solo
consta la consulta de preguntas ([2026-10-31-preguntas-t20-consulta.md](2026-10-31-preguntas-t20-consulta.md)). No hay
resultados que estos cambios pudieran favorecer.

## Huellas

| Huella | Congelado anterior (commit declarado `660101ea`) | Re-congelado (2026-12-03, cuarto) |
|---|---|---|
| `banco` | `29446b12…a3a0b2` | igual |
| `protocolo` | `e769c507…075bb6` | igual |
| `auditor` | `1fbef8fb…1108bc` | `b9dee821…7b8680` |

El commit declarado en el nuevo `congelado.json` es el de esta acta.

## Cómo se hace y cómo se revierte

`congelar(<commit de esta acta>)` de `asistente/experimento/congelado.py`, con el árbol limpio y en un commit aparte:
`chore(experimento): cuarto re-congelado con acta (2026-12-03)`. Revertir: revertir el commit del congelado y los
commits `9b29d82f` y `28a276c5`.

## Comprobación

Antes de re-congelar, las pruebas de las tareas 2 y 20 están en verde (`test_composicion.py`, `test_asistente_validacion.py`,
`test_aplicacion_cifras.py` y todos los `test_asistente*.py`: 535 aprobadas, según el informe de la línea de cifras), y
la única prueba en rojo por el congelado es la que esta acta resuelve. Después del re-congelado esa prueba pasa (commit
siguiente).
