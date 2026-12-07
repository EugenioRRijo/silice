# Auditoría en paralelo — 2026-12-06

Canal entre Antigravity (Neon, auditor independiente en solo lectura) y Claude (orquestador). El auditor añade filas; el orquestador verifica cada una y escribe el veredicto por fila. Nada de datos de la empresa en esta tabla (NORMAS §1).

- **Encargo:** arbitrar `origin/feature/deuda-d1..origin/feature/auditoria-nucleo` (expedientes AUD-E1 y AUD-E2 de `docs/expedientes/2026-12-03-expedientes-auditoria.md`).
- **Base y cabeza:**
  - `origin/feature/deuda-d1`: `788a07ad`
  - `origin/feature/auditoria-nucleo`: `3b2f7174` (inspeccionada vía `git diff` / `git show` y ejecutada en solo lectura sobre `.worktrees/sf` en `3b2f7174`; checkout principal sin tocar en `0500cc98`)
  - **Ancestro común (`merge-base`):** `d2f7acfd` (44 archivos en `d2f7acfd..3b2f7174`; los 3 commits de `ins_0019_indices_fk` en `788a07ad` entraron a `feature/deuda-d1` después de la bifurcación).

Veredictos por fila (para Claude): **confirmado** (se abre tarea), **falso positivo** (con la razón), **resuelto en rama** (con la rama y el commit), **decisión** (para Eugenio).

## Comprobaciones del encargo

1. **Ningún monto ni cálculo cambia:** confirmado. `git diff d2f7acfd..3b2f7174 -- core/costing/ core/verification/ core/contracts/ aplicacion/hoja.py api/rutas/libros.py asistente/` está vacío (0 cambios). Todos los cambios en `core/budget/` y `core/catalog/` son únicamente reemplazo de `datetime.now()` por `reloj.ahora_sin_zona()` y uso de `cadena.texto_de_fecha(...)`. Pruebas de cálculo, línea base, aceptación SF, S2 y canónico en verde con `-W error`.
2. **Migraciones idempotentes y con `downgrade`:**
   - `caso_0028_evidencia_sin_cascada.py` (AUD-E1): reconstruye `registro_cambio` y `eslabon_version` a `RESTRICT` conservando `version_origen_id` (`SET NULL`), PK, columnas e índices (incluso índices ya presentes antes de correr `caso_0028`); rechaza ejecutarse con `PRAGMA foreign_keys = ON`, valida `PRAGMA foreign_key_check` al final, tiene `downgrade` a `CASCADE` e idempotencia comprobada en doble subida y doble bajada.
   - `caso_0029_indices_fk_nucleo.py` (AUD-E2 parte 1): auditoría independiente sobre las 71 claves foráneas de `core/models` confirma exactamente 42 descubiertas (0 omitidas, 0 redundantes con PK/índice/única) y correspondencia 1-a-1 con el modelo; tiene `downgrade` limpio e idempotencia sobre bases sanas (ver hallazgo #1 sobre colisión de nombre al adoptar).
3. **Cambio en `migraciones/comun.py` (`_distintos`):** no abre hueco de integridad de datos ni de restricciones: columnas, tipos, nulabilidad, PK, `UNIQUE`, `CHECK`, foráneas, índices esperados e índices `UNIQUE` adicionales (incluidos `CREATE UNIQUE INDEX ... WHERE ...` parciales, comprobado) siguen lanzando `BaseNoAdoptable`. Sí abre un hueco acotado en combinación con `caso_0029` (hallazgo #1, MENOR) y existe una limitación previa de reflexión de SQLAlchemy para índices únicos por expresión (`SAWarning`, no introducida por este diff).
4. **Cadenas de sellos ya selladas verifican igual:** confirmado. Las cuatro bases históricas de `1.0.0` (`demo.db`, `of001.db`, `s1.db`, `ti001.db`, 6 proyectos en total) migran hasta `caso_0029` y verifican `integra=True` con `anexos_de_cadena`. Un cambio fechado en UTC también verifica íntegro antes y después del `commit` y produce el mismo `cadena.json`.

## Hallazgos

| # | Quién | Hallazgo (archivo:línea o comando) | Evidencia | Veredicto | Nota |
|---|---|---|---|---|---|
| 1 | agy (Neon) | **[MENOR · C1/RNF-20]** `migraciones/comun.py:144-151` y `migraciones/caso/versions/caso_0029_indices_fk_nucleo.py:73-85`: `_distintos` tolera cualquier índice no único de más en `caso_0001` y `caso_0029._existentes` comprueba solo el **nombre** del índice (`i["name"]`), sin columnas ni cláusula `WHERE` | **Escenario A (reproducido):** base 0.5.0 con `CREATE INDEX ix_hallazgo_presupuesto_id ON hallazgo (severidad)` (columna distinta) o `WHERE severidad = 1` (parcial) → `caso_0001` la adopta y `caso_0029` la omite en silencio, llegando a `head` sin índice completo sobre `hallazgo.presupuesto_id`. **Escenario B (reproducido):** `CREATE INDEX ix_hallazgo_presupuesto_id ON partida (dominio)` (otra tabla; en SQLite los nombres de índice son globales) → pasa `caso_0001` y falla a mitad de `caso_0029` con `MigracionFallida` (`OperationalError: index ix_hallazgo_presupuesto_id already exists`; original intacto por copia de trabajo) en vez de `BaseNoAdoptable`. **Escenario C (reproducido):** un índice no único arbitrario sobrevive en `head` con deriva respecto a `instantanea_esquema`. **Corrección:** en `caso_0029` verificar `(name, tuple(column_names), unique, dialect_options.get("sqlite_where"))` (si el nombre existe con otra definición, fallar o recrear) y, opcionalmente, acotar `_distintos` a índices no únicos no parciales o sin colisión de nombre | *pendiente* | MENOR: solo afecta bases alteradas externamente; no debilita `UNIQUE`/PK/FK/`CHECK` ni pierde datos (`preparar_base` trabaja sobre copia). *(Nota previa al diff: `migraciones/comun.py:79,83` omite `CREATE UNIQUE INDEX ... ON t (lower(col))` por limitación de reflexión de SQLAlchemy con `SAWarning`.)* |
| 2 | agy (Neon) | **[MENOR · B2]** `core/models/tipos.py:58-59`, `core/budget/valuaciones.py:261,316,352,959,977,983` y demás llamadores de `core/budget/*.py` y `core/catalog/indices.py`: `FechaHora` solo normaliza al enlazar SQL (`process_bind_param`), y los 15 sitios asignan `ahora or reloj.ahora_sin_zona()` sin pasar `ahora` por `reloj.sin_zona(ahora)` | **Escenario (reproducido):** al construir `LineaBaseControl` con `ahora=datetime(2026, 11, 1, 14, 0, tzinfo=UTC)` (o `reloj.ahora()`) y llamar `valuaciones.anexo_control(s, ...)` antes del `commit`/`expire`, emite `"2026-11-01T14:00:00+00:00"`, mientras que tras `commit` y recarga emite `"2026-11-01T10:00:00"`. Lo mismo deja `eslabon.fecha_hora` con zona en memoria hasta `commit` (las huellas no se rompen porque `cadena.py` usa `texto_de_fecha`). **Corrección:** usar `reloj.sin_zona(ahora) if ahora is not None else reloj.ahora_sin_zona()` (o normalizar en `anexo_control` con `reloj.sin_zona`) | *pendiente* | MENOR: hoy ningún llamador de producción pasa un `ahora` con zona, pero `core/reloj.py:5` ofrece `ahora()` con zona como el reloj único |
| 3 | agy (Neon) | **[MENOR · F1]** Rama `feature/auditoria-nucleo` (`3b2f7174`) bifurcada en `d2f7acfd` (3 commits detrás de `origin/feature/deuda-d1` `788a07ad`) y con 15 archivos fuera de `core/`, `migraciones/`, `tests/` y `docs/` (`api/`, `aplicacion/`, `scripts/`) | **Escenario:** `git diff origin/feature/deuda-d1..origin/feature/auditoria-nucleo` muestra `ins_0019_indices_fk.py` y sus pruebas como eliminados porque `788a07ad` aún no se ha unido en esta rama, y ambas ramas editaron `tests/integration/test_migraciones.py`. Además, `NORMAS.md:90` y `docs/expedientes/2026-12-03-expedientes-auditoria.md:19-20` acotan la rama `-nucleo` a `core/`, `migraciones/`, `tests/` y `docs/`. **Corrección:** unir `origin/feature/deuda-d1` (`788a07ad`) en `feature/auditoria-nucleo` antes de abrir el PR y documentar la excepción de carpetas de AUD-E2 parte 2 | *pendiente* | MENOR: la rama sigue abierta (faltan AUD-E4, AUD-E3 y AUD-E6) y no se fusiona antes de `medicion-v1` |
| 4 | agy (Neon) | **[MENOR · A2]** `core/reloj.py:42`: `en_caracas` comprueba solo `if fecha.tzinfo is None:` sin `or fecha.tzinfo.utcoffset(fecha) is None` | **Escenario:** según la documentación de `datetime` en Python, una fecha es ingenua cuando `tzinfo is None` o `tzinfo.utcoffset(fecha) is None`. Con un `tzinfo` cuyo `utcoffset()` devuelve `None`, `fecha.astimezone(ZONA_CARACAS)` interpreta la hora en la zona del sistema operativo en vez de Caracas. **Corrección:** `if fecha.tzinfo is None or fecha.tzinfo.utcoffset(fecha) is None:` | *pendiente* | MENOR: caso frontera de `tzinfo` personalizado |
| 5 | agy (Neon) | **[MENOR · A1]** `tests/unit/test_reloj.py:60-77`: el detector AST `_sin_zona` acepta `datetime.now(None)` / `datetime.now(tz=None)` como con zona y no detecta alias (`from datetime import datetime as dt; dt.now()`) | **Escenario:** `bool(nodo.args or nodo.keywords)` es verdadero para `datetime.now(None)`, y `_es_reloj` exige el identificador literal `datetime`. **Corrección:** excluir `ast.Constant(value=None)` en el primer argumento / `tz` | *pendiente* | MENOR: ningún archivo actual usa esas formas |
| 6 | agy (Neon) | **[MENOR · E2]** `CHANGELOG.md`: sin entrada bajo `[Sin publicar]` para AUD-E1 y AUD-E2 | **Escenario:** `git diff d2f7acfd..3b2f7174 -- CHANGELOG.md` vacío. **Corrección:** añadir la línea al cerrar el carril antes del PR | *pendiente* | MENOR: la rama aún no cierra el carril completo |

## Decisiones para Eugenio

1. **AUD-E2 parte 2 (leer fechas con zona):** el expediente (`docs/expedientes/2026-12-03-expedientes-auditoria.md:67-69`) pedía leer las fechas con zona de Caracas (`UTC−4`). La rama guarda en hora de Caracas con el reloj único pero las sigue leyendo sin zona porque devolver `tzinfo=VET` mueve `tests/integration/test_aceptacion_sf.py`, `tests/integration/test_caso_s2.py`, otras 11 pruebas y añade `-04:00` al texto JSON de la API de la Hoja (`docs/modelo_datos.md` §17.3, commit `f5031567`). Decidir si cerrar AUD-E2 con esta convención (Caracas sin zona en lectura) o aprobar el paso de lectura con zona y actualizar esas pruebas y el contrato de la API tras `medicion-v1`.
2. **Re-congelado de `test_sellos_de_reglas.py`:** al añadir `core/reloj.py` (63 módulos frente a 62) y editar modelos/presupuesto/catálogo en `core/`, fallan las dos pruebas de huella global de `core/` (`test_core_conserva_su_huella` y `test_lo_fijado_aqui_es_lo_que_dice_la_etiqueta`); las 12 huellas individuales de `SELLOS` pasan. Confirmado que queda para el re-congelado con acta posterior a `medicion-v1`.

---

```text
VEREDICTO: APROBADO
Ronda: 1   Base: d2f7acfd (merge-base con origin/feature/deuda-d1 788a07ad)   Cabeza: 3b2f7174
Verificado por mí:
- git diff d2f7acfd..3b2f7174 -- core/costing/ core/verification/ core/contracts/ aplicacion/hoja.py api/rutas/libros.py asistente/ -> vacío
- uv run --directory .worktrees/sf ruff check <archivos tocados> -> All checks passed!
- uv run --directory .worktrees/sf pytest -W error -q -p no:cacheprovider tests/integration/test_evidencia_no_se_borra.py tests/integration/test_migracion_indices_del_nucleo.py tests/integration/test_fechas_con_zona.py tests/integration/test_migraciones.py tests/integration/test_migracion_caso_0006.py tests/integration/test_actualizacion_precios.py tests/unit/test_indices_fuera_del_nucleo.py tests/unit/test_reloj.py tests/unit/test_costing.py tests/unit/test_linea_base.py tests/integration/test_cadena.py tests/integration/test_entrega.py tests/unit/test_arquitectura.py tests/unit/test_sellos_de_reglas.py -> 404 passed, 2 failed (solo test_core_conserva_su_huella y test_lo_fijado_aqui_es_lo_que_dice_la_etiqueta por huella de core/ con 63 módulos; los 12 SELLOS individuales pasan)
- uv run --directory .worktrees/sf pytest -W error -q -p no:cacheprovider tests/integration/test_aceptacion_sf.py tests/integration/test_caso_s2.py tests/integration/test_base_1_0_0.py tests/integration/test_base_0_6_0.py tests/unit/test_canonico.py -> 68 passed
- Sondas en memoria / temp sobre .worktrees/sf (sin modificar el repositorio): auditoría independiente de las 71 FK de core/models (42 descubiertas, 0 omitidas, 0 redundantes); DDL, FK, índices, doble subida y doble bajada de caso_0028 (conserva índices previos); cadenas de las 4 bases 1.0.0 (6/6 proyectos integra=True); escenarios de adopción en migraciones/comun.py + caso_0029; anexo_control antes y después de commit con fecha con zona.

HALLAZGOS: cero BLOQUEANTE y cero MAYOR; 6 MENOR anotados en la tabla superior (en particular #1 para endurecer caso_0029/_distintos y #3 para unir origin/feature/deuda-d1 788a07ad antes del PR).
```

## Verificación de Claude (orquestador), 2026-12-06

Las cuatro tareas de Gemini las lanzó Eugenio en la CLI. Claude verificó cada salida contra el código:

- **Arbitraje del carril del núcleo (este archivo):** APROBADO, sin bloqueantes. El hallazgo #1 se confirma
  (`caso_0029_indices_fk_nucleo.py:73-76` adopta un índice por su nombre, sin mirar columnas); es MENOR, solo alcanzable
  con una base hecha a mano, y `caso_0026` tiene la misma forma. Los seis menores quedan para cerrar el carril.
- **Prueba intermitente (`-tarea3.md`):** el arreglo espera a que se vaya el esqueleto (`EsqueletoPagina.tsx:7`) antes de
  comparar el h1. Cinco corridas seguidas de `EspacioDeCuenta.test.tsx`: 37 en verde cada una.
- **Trazabilidad RF-80 a RF-89 (`-tarea4.md`):** las 167 citas `archivo::prueba` distintas existen (0 faltantes);
  `RF_SIN_PRUEBA` baja quitando `(80, 89)`.
- **Inventario del control de cambios (`-inventario.md`):** se recuperó tras una sobrescritura entre tareas. Se confirma
  el hallazgo más grave: `api/rutas/reajuste.py:169` y `:340` toman el responsable del cuerpo antes que la persona de la
  sesión (contra RF-82). Queda como pendiente para decidir con Eugenio junto con el resto de brechas.

Lección: cada tarea en paralelo escribe en su propio archivo.
