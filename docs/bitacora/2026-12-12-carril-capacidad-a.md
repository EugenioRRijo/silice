# Carril de la capacidad A: lo congelado que cambia cada tarea (seguimiento para el acta final)

**Abierto:** 2026-12-12 · **Rama:** `feature/capacidad-a-carril`, desde `origin/main` en `01a19b3f` ·
**Autoriza:** Eugenio, 2026-12-12, opción (A), «Uno solo al final». T3, T5, T6 y T7 de la
[especificación de A](../especificaciones/2026-12-02-capacidad-a-design.md) tocan archivos de `archivos_del_auditor`
(`asistente/experimento/protocolo.json`). Se construyen en este carril, que se une a `main` **de una sola vez**, con **un
solo** re-congelado con acta al final (hacia el 2027-01-05). Está anotado en el plan maestro (PR #233).

**Para qué sirve este archivo.** El árbitro y el acta del re-congelado lo leen para saber qué archivo congelado cambió
cada tarea, por qué y con qué diff. En el carril **no se re-congela**: `asistente/experimento/congelado.json` y
`tests/unit/test_sellos_de_reglas.py` no se tocan. Hasta el acta, la suite del carril tiene en rojo **solo** las
pruebas que comparan huellas del congelado (lista exacta en cada fila).

**Cruce con lo sellado.** Ninguna tarea del carril puede tocar un archivo de `SELLOS`
(`tests/unit/test_sellos_de_reglas.py`). Si una lo necesita, se detiene y se consulta. Tampoco se toca `core/`.

## Tabla de cambios en archivos congelados

| Tarea | Commit | Archivo congelado | Por qué | Diff mínimo |
|---|---|---|---|---|
| T3 (RF-231) | `78ac4e12` | `asistente/propuestas.py` | El tipo nuevo de la observación de precio (especificación de A, §3.4). No entra en `TABLA_DE` ni en `aplicar` | +1 línea (36): `OBSERVACION_PRECIO = "observacion_precio"` al final de `TipoPropuesta` |
| T3 (RF-231) | `78ac4e12` | `asistente/orquestador.py` | `RegistroIA.iniciar` exige `capacidad` como argumento con nombre (RF-231), y el orquestador es «armar con IA» | 1 línea cambiada (57): `from asistente.registro import CapacidadIA, RegistroIA`; +1 línea (474): `capacidad=CapacidadIA.ARMAR,` en la llamada a `registro.iniciar` |

Diff literal de T3 en los congelados:

```diff
--- a/asistente/propuestas.py
+++ b/asistente/propuestas.py
@@ -33,6 +33,7 @@ class TipoPropuesta(StrEnum):
     RECORRIDO = "recorrido"
     PARTIDA = "partida"
     SIN_PARTIDA = "sin_partida"
+    OBSERVACION_PRECIO = "observacion_precio"
--- a/asistente/orquestador.py
+++ b/asistente/orquestador.py
@@ -54,7 +54,7 @@
-from asistente.registro import RegistroIA
+from asistente.registro import CapacidadIA, RegistroIA
@@ -471,6 +471,7 @@ def ejecutar(
         registro.iniciar(
+            capacidad=CapacidadIA.ARMAR,
             proyecto=servicios.proyecto,
```

**Lo que el árbitro tiene que comprobar en T3:**
- Ningún camino del auditor lee `TipoPropuesta.OBSERVACION_PRECIO`.
- `asistente/experimento/ejecucion.py:85` (`TipoPropuesta(d["tipo"])`) solo lee los tipos del banco, que no la usan.
- El orquestador sigue escribiendo la misma sesión, ahora con `capacidad="armar"`, que es además el valor por omisión
  de la base. Lo prueba `tests/unit/test_asistente_orquestador.py::test_el_mismo_guion_dos_veces_deja_el_mismo_registro_en_el_mismo_orden`.

**Fuera de los congelados, en T3:**
- `asistente/registro.py`: `CapacidadIA`, la columna `ia_sesiones.capacidad` y el argumento obligatorio de `iniciar`.
- La migración `migraciones/caso/versions/caso_0030_ia_capacidad.py`. La especificación la llamaba
  `caso_0025_ia_capacidad`; la nota del 2026-12-12 en su §3.4 da el nombre real.
- Las pruebas.

## Rojo esperado en la suite del carril

| Tras | Prueba en rojo | Mensaje | Se arregla con |
|---|---|---|---|
| T3 | `tests/unit/test_experimento_congelado_vigente.py::test_los_archivos_del_auditor_siguen_como_se_congelaron` | `assert ['auditor cambio desde el congelado'] == []` | El re-congelado con acta al final del carril |

Suite completa tras T3 (`uv run pytest -W error -n auto --dist loadfile`, 2026-12-12): `2 failed, 16393 passed in
1655.50s`. La segunda falla, `tests/integration/test_arranque_real.py::test_arranca_en_el_bucle_local_y_se_detiene`
(«Uvicorn no respondió en 150 s»), fue de carga en paralelo: sola pasa (`1 passed in 31.99s`) y `import api.main`
funciona. No es del carril.
