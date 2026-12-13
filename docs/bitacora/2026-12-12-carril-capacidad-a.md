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

## T5 (RF-227): el validador puro y la tabla de monedas

**Uniones previas (2026-12-12).** T5 usa `cifras_en` de T1 y el esquema de T4, que aún no están en `main`. Se unieron
al carril con `git merge --no-ff`, sin conflictos:
- `origin/feature/capacidad-a-t1` (PR #234), en `35343609`;
- `origin/feature/capacidad-a-t4` (PR #236), en `4c1d6b50`.

Al fusionar el carril, los PR #234 y #236 quedan contenidos en él.

| Tarea | Commit | Archivo congelado | Por qué | Diff mínimo |
|---|---|---|---|---|
| T5 (RF-227) | `3f05ad06` | `asistente/validacion.py` | Las cuatro causas nuevas de la §3.6, en el catálogo cerrado `Causa` | +4 líneas (52-55) al final de `Causa`. No cambia `_rechazar_pydantic` ni ninguna capa de «armar» |

Diff literal de T5 en el congelado:

```diff
--- a/asistente/validacion.py
+++ b/asistente/validacion.py
@@ -49,6 +49,10 @@ class Causa(StrEnum):
     NUMERO_AUSENTE_DE_LA_CITA = "numero_ausente_de_la_cita"
     FILA_NO_CONSTRUIBLE = "fila_no_construible"
     NOTAS_CON_MONTOS = "notas_con_montos"
+    PRECIO_NO_POSITIVO = "precio_no_positivo"
+    MONEDA_SIN_CITA = "moneda_sin_cita"
+    MONEDA_CONTRADICE_LA_CITA = "moneda_contradice_la_cita"
+    LINEA_REPETIDA = "linea_repetida"
```

**Lo que el árbitro tiene que comprobar en T5:**
- Ningún camino de «armar con IA» ni del auditor produce las causas nuevas. Solo las produce
  `asistente/cotizaciones/validacion.py`, y el esquema de T4 las nombra en sus errores.
- `validar_llamada` y `_rechazar_pydantic` no cambian. El validador de A traduce aparte los errores del esquema que
  ya traen el nombre de su causa, en `_rechazo_del_esquema`.

**Fuera de los congelados, en T5:**
- `asistente/cotizaciones/validacion.py`, con `validar_lectura`, y `asistente/cotizaciones/monedas.py`, con `MARCAS` y
  `monedas_en`.
- Los guiones de `tests/fixtures/asistente/grabaciones/cotizaciones/`. Dos de ellos van con su texto construido:
  `orden_inyectada.txt` y `miles_con_espacio.txt`.
- Las pruebas `tests/unit/test_asistente_cotizaciones_validacion.py` y
  `tests/unit/test_asistente_cotizaciones_monedas.py`. El ERS las llamaba `test_cotizaciones_validacion.py`; se
  siguió el nombre que eligió T4, `test_asistente_cotizaciones_esquema.py`.
- Las notas fechadas de la §3.6: la defensa de «miles con espacio», la línea recortada y la firma.

### T5, correcciones de seguridad (2026-12-13)

La revisión de seguridad de T5 aprobó con cinco observaciones, H1 a H5. Las cinco se corrigieron con TDD en el
módulo nuevo:
- rojo: `bc4a4e42`;
- verde: `bf4927d2`.

| Tarea | Commit | Archivo congelado | Por qué | Diff mínimo |
|---|---|---|---|---|
| T5, correcciones de seguridad | `bf4927d2` | ninguno | Las correcciones viven en `asistente/cotizaciones/` (`validacion.py`, `monedas.py` y `esquema.py`, que no son del congelado) | `asistente/validacion.py` no cambia después de `3f05ad06` |

Las reglas nuevas están en la nota del 2026-12-13 de la §3.6:
- la cita es un renglón;
- la cita del precio y la de la tasa traen una palabra de contexto;
- se quitan los caracteres `Cf`;
- el apóstrofo es separador de miles;
- el texto propio tiene un tope de 20.000 caracteres;
- se revisan como mucho 16 apariciones de cada cita;
- el motivo tiene un tope de 200 caracteres;
- los guiones y signos menos de Unicode se escriben «-», y una cita no empieza entre el signo y su cifra
  (rojo `44087ecc`, verde `f1e68a87`; tampoco toca el congelado).

## Rojo esperado en la suite del carril

| Tras | Prueba en rojo | Mensaje | Se arregla con |
|---|---|---|---|
| T3 | `tests/unit/test_experimento_congelado_vigente.py::test_los_archivos_del_auditor_siguen_como_se_congelaron` | `assert ['auditor cambio desde el congelado'] == []` | El re-congelado con acta al final del carril |

Suite completa tras T3 (`uv run pytest -W error -n auto --dist loadfile`, 2026-12-12): `2 failed, 16393 passed in
1655.50s`. La segunda falla, `tests/integration/test_arranque_real.py::test_arranca_en_el_bucle_local_y_se_detiene`
(«Uvicorn no respondió en 150 s»), fue de carga en paralelo: sola pasa (`1 passed in 31.99s`) y `import api.main`
funciona. No es del carril.
