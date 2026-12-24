# 2026-12-09: estado de los hallazgos H01 a H22 de la auditoría del tutor

Rama `docs/cierre-hallazgos-tutor`, sobre `main` en `b9d41a5a` (#224). Solo documentos: no cambia código. Revisa contra
el código de hoy cada hallazgo de la [auditoría técnica del 2026-12-03](2026-12-03-auditoria-del-tutor.md), cuya
columna de estado es de ese día. Responde a la meta del
[plan maestro](../planes/2026-11-29-plan-maestro-tesis.md) (tabla de metas): «todos cerrados o declarados con su razón».

## Resumen

| Estado | Cuántos | Cuáles |
|---|---|---|
| **Cerrado** | 9 | H02, H06, H09, H10, H11, H13, H16, H18, H19 |
| **Cerrado en parte** | 5 | H03, H07, H12, H15, H17 |
| **Declarado** | 6 | H01, H04, H05, H08, H14, H22 |
| **Vigente sin razón** | 2 | H20, H21 |

Además, una parte de un hallazgo cerrado en parte no tiene razón escrita: **CodeQL (H12)**. La meta del plan maestro
no se cumple todavía por H20, H21 y esa parte de H12. Son las decisiones de Eugenio del final.

Los estados significan:
- **Cerrado:** el código de hoy lo resuelve, con una prueba que lo vigila y un PR fusionado.
- **Cerrado en parte:** una parte está cerrada y lo que queda tiene su razón escrita, salvo donde se diga.
- **Declarado:** sigue igual por una razón escrita y fechada.
- **Vigente sin razón:** no está cerrado y nada lo declara.

## Cómo se comprobó

- Las citas `archivo:línea` son del árbol de `b9d41a5a`.
- Para saber qué PR trajo cada arreglo se usó `git merge-base --is-ancestor <commit> <unión>`. #183 (deuda D-1) se unió
  en `1075e179`, #189 (carril del núcleo) en `f8230f70` y #166 (R8 y R13 de CI) en `5197bb16`.
- **Las pruebas citadas pasan hoy.** Se corrieron juntas, dos veces, con este comando exacto:

  ```
  uv run pytest -W error -n 4 --dist loadfile -p no:cacheprovider --junitxml=<scratchpad>/guardias.xml \
    tests/unit/test_decimal_exacto_dialectos.py tests/integration/test_evidencia_no_se_borra.py \
    tests/unit/test_indices_fuera_del_nucleo.py tests/unit/test_indices_fk_instalacion.py \
    tests/integration/test_migracion_indices_del_nucleo.py tests/unit/test_reloj.py \
    tests/unit/test_claves_api_alcance.py tests/unit/test_limites.py tests/unit/test_membresia_caso.py \
    tests/unit/test_ci_instalador.py tests/unit/test_aplicacion_hoja_paquete.py tests/unit/test_libro_puerto.py \
    tests/unit/test_registro_adaptadores.py tests/unit/test_aplicacion_cifras.py \
    tests/unit/test_paridad_adaptadores.py tests/unit/test_aplicacion_tablero.py \
    tests/integration/test_api_paginacion_catalogo.py tests/integration/test_huella_hallazgo.py \
    "tests/unit/test_arquitectura.py::test_el_nucleo_no_importa_mas_infraestructura_que_su_linea_base" \
    "tests/unit/test_arquitectura.py::test_la_linea_base_de_infraestructura_sin_sobrantes"
  ```

  Resultado de la segunda corrida: `421 passed in 93.79s`, salida 0. El JUnit dice `tests="421"`, `failures="0"`,
  `errors="0"` y `skipped="0"`. Por archivo: `test_aplicacion_cifras` 231, `test_membresia_caso` 47,
  `test_aplicacion_tablero` 25, `test_limites` 19, `test_evidencia_no_se_borra` 12, `test_claves_api_alcance` 12,
  `test_api_paginacion_catalogo` 11, `test_registro_adaptadores` 11, `test_huella_hallazgo` 9, `test_reloj` 8,
  `test_paridad_adaptadores` 7, `test_migracion_indices_del_nucleo` 6, `test_libro_puerto` 6,
  `test_decimal_exacto_dialectos` 5, `test_aplicacion_hoja_paquete` 4, `test_ci_instalador` 3,
  `test_arquitectura` 2, `test_indices_fuera_del_nucleo` 2 y `test_indices_fk_instalacion` 1. Una revisión que
  contó 415 con estas pruebas debió de correr otro conjunto; el desglose de arriba permite cotejarlo.
- **Claves foráneas sin índice (H07).** Se contaron con un guion fuera del repositorio, escrito aparte de las pruebas
  del repositorio. El guion lee las `MetaData` de `migraciones/metadatos.py` y, además, crea una base de caso y una de
  instalación con todas las migraciones (`aplicar_revisiones(..., "head")`). En las bases creadas lee
  `PRAGMA foreign_key_list` y `PRAGMA index_list`. Cuenta como índice uno declarado, una clave primaria o una
  restricción única que empiece por la columna. Salida:

  ```
  MODELOS caso: 0 de 71 sin indice []
  MODELOS caso fuera del nucleo: 0 de 4 sin indice []
  MODELOS instalacion: 0 de 11 sin indice []
  BASE MIGRADA CASO: 0 de 75 sin indice []
  BASE MIGRADA INSTALACION: 0 de 11 sin indice []
  ```

- **Reloj sin zona (H07).** Dos búsquedas:
  - `datetime.now()` sin zona, igual en los dos árboles:
    `git grep -nE 'datetime\.(now\(\)|utcnow\(|today\()' <rev> -- '*.py' ':!tests' ':!frontend-desktop'`.
    Da 37 en `05db5118` (el commit de la auditoría) y 8 en `HEAD`. La bitácora del 2026-12-03 decía 34 sin anotar su
    comando, así que esa cifra no se compara con estas.
  - `date.today()`: `grep -rnE "\bdate\.today\(\)" --include=*.py <carpetas>`, quitando comentarios y menciones
    entre comillas invertidas (`grep -vE ":[0-9]+:\s*#|\`date\.today\(\)\`"`). Con las carpetas `adapters`, `api`,
    `aplicacion`, `asistente`, `auditoria`, `fusion`, `instalador`, `migraciones`, `ml`, `operacion`, `paquete`,
    `produccion`, `scripts`, `seguridad` y `start.py` da **19**: `api` 5, `aplicacion` 4, `fusion` 1, `instalador` 2,
    `produccion` 1, `scripts` 5 y `start.py` 1. En `core` da **3**. Se quitó una línea de docstring,
    `fusion/proceso.py:27`.
- **CodeQL (H12).** Se consultó a GitHub con `gh api repos/{owner}/{repo}/code-scanning/default-setup`, que
  devolvió `"state":"not-configured"`. Además, `gh api .../code-scanning/analyses` dio «no analysis found» (404).
- **Pruebas que leen `.md` (H20).** Se contaron con `git grep -nE "\.md[\"'\`)]" <rev> -- 'tests/*.py'`, en
  `05db5118` (el commit de la auditoría) y en `HEAD`. La bitácora del 2026-12-03 no dice cómo contó sus «91 líneas»,
  así que esa cifra no se puede comparar con esta.

## Tabla

| H | Hallazgo (resumen) | Estado hoy | Evidencia | Lo que queda y dónde se decide |
|---|---|---|---|---|
| H01 | En la propuesta SQL P2, el `CHECK` deja pasar `NULL` | **Declarado** | No verificable desde el repositorio: la propuesta SQL y el documento al tutor no están versionados. `git ls-files` no tiene ningún `.sql`, y «propuesta SQL» solo aparece en documentos | Las copias v2 del SQL y del documento al tutor. Decisión de Eugenio del 2026-12-03, «aparte, en otra tarea» ([auditoría](2026-12-03-auditoria-del-tutor.md), «Decisiones»). [ESTADO §7](../ESTADO.md) la anota como tarea pendiente, **sin fecha** |
| H02 | El SQL está en dialecto PostgreSQL y el tipo de los montos no se adapta al motor | **Cerrado** (lo del código) | `DecimalExacto.load_dialect_impl` da `Numeric()` en PostgreSQL y el texto de hoy en SQLite (`core/models/tipos.py:33-36`). `aplicacion/eleccion.py:50-54` elige el `insert` del dialecto de la sesión. Pruebas: `tests/unit/test_decimal_exacto_dialectos.py::test_en_postgresql_el_tipo_es_numeric_sin_precision_fija` y `::test_el_insert_de_eleccion_es_el_del_dialecto_de_la_sesion`. PR #189 (`a2eceed9`, AUD-E3) | Lo que la propuesta SQL tenga escrito en dialecto PostgreSQL va en las copias v2 (H01) |
| H03 | P2 se ata a `hallazgo.id`, que no es estable | **Cerrado en parte** | Cada guardado sigue creando los hallazgos de nuevo (`core/budget/persistencia.py:226-237`). Ahora hay una huella estable, que se calcula al leer, sin tocar el núcleo (forma (a) del expediente): `aplicacion/huella_hallazgo.py:32`. Pruebas: `tests/integration/test_huella_hallazgo.py::test_dos_versiones_sin_tocar_la_partida_dan_las_mismas_huellas` y las dos `test_limitacion_conocida_*`. PR #189 (`69df32d3`, AUD-E4) | **Quedan colisiones conocidas.** Dos insumos de R11 o R12 con las mismas partidas comparten huella. Un insumo con varios R12 en una versión también. Y el aviso de tolerancia de `BalanceVolumetrico` no tiene prueba. Corregirlas toca `core/verification/` y pide un expediente nuevo antes de construir P2 ([ESTADO §7](../ESTADO.md), «AUD-E4»). P2 está en la propuesta SQL (H01) |
| H04 | P3 apunta a `partida` y no a `partida_presupuestada` | **Declarado** | No verificable desde el repositorio (está en la propuesta SQL). El modelo sigue teniendo las dos tablas: `core/models/entidades.py:62` (`partida`) y `:375` (`partida_presupuestada`) | Se corrige en las copias v2. Mismo lugar y misma falta de fecha que H01 |
| H05 | P5 no está normalizada y P1 copia los umbrales | **Declarado** | No verificable desde el repositorio (está en la propuesta SQL) | Se corrige en las copias v2. Mismo lugar y misma falta de fecha que H01 |
| H06 | Las cascadas borran evidencia forense | **Cerrado** | `registro_cambio` restringe hacia el proyecto y la versión resultante (`core/models/entidades.py:558` y `:564`); la versión de origen queda en `SET NULL` (`:561`). `eslabon_version` restringe hacia la versión y el proyecto (`core/models/cadena.py:35` y `:37`). Migración `migraciones/caso/versions/caso_0028_evidencia_sin_cascada.py`. Pruebas: `tests/integration/test_evidencia_no_se_borra.py::test_borrar_el_proyecto_no_se_lleva_la_evidencia` y `::test_la_cadena_verifica_igual_antes_y_despues_de_migrar`. PR #189 (`f7a4180f`, AUD-E1) | — |
| H07 | Claves foráneas sin índice y fechas sin zona | **Cerrado en parte** | **Índices, cerrado.** Quedan 0 de 75 claves sin índice en los casos y 0 de 11 en la instalación (el 2026-12-03 eran 24 de 37 y 46 de 75). Lo hicieron las migraciones `caso_0026_indices_fk`, `caso_0029_indices_fk_nucleo` e `ins_0019_indices_fk`. Pruebas: `tests/unit/test_indices_fuera_del_nucleo.py::test_toda_clave_foranea_del_nucleo_tiene_indice` y `::test_toda_clave_foranea_fuera_del_nucleo_tiene_indice`, y `tests/unit/test_indices_fk_instalacion.py::test_el_modelo_indexa_toda_clave_foranea_de_la_instalacion`. PR #183 (fuera del núcleo) y PR #189 (`8da68753`, AUD-E2 parte 1). **Fechas, en parte.** Hay un reloj único con zona (`core/reloj.py`). `datetime.now()` sin zona bajó de 37 a 8 con el comando de «Cómo se comprobó», y ninguno queda en `core/` ni en `api/`; `api/sesion_web.py:70-72` usa `reloj.ahora_sin_zona()`. Pruebas: `tests/unit/test_reloj.py::test_ningun_archivo_del_nucleo_lee_el_reloj_sin_zona` y `::test_fuera_del_nucleo_solo_los_pendientes_leen_el_reloj_sin_zona`. PR #189 (`fb2a3e5a`, AUD-E2 parte 2) | **Quedan los 8 `datetime.now()` sin zona.** Están en `operacion/eventos_perdidos.py:162`, `operacion/lanzador.py:521`, `operacion/primer_arranque.py:93` y `:106`, `operacion/respaldo.py:207` y `:446`, `produccion/inventario.py:64` y `scripts/respaldo_local.py:205`. Su razón está en `PENDIENTES` (`tests/unit/test_reloj.py:45-52`): esos módulos no pueden importar `core`. **Quedan también `date.today()` del equipo** en 3 líneas del núcleo: `core/catalog/repositorio.py:107`, `:133` y `:143`. Necesitan expediente ([ESTADO §7](../ESTADO.md), «Reloj único»). Fuera del núcleo hay 19 `date.today()` más (`api` 5, `aplicacion` 4, `fusion` 1, `instalador` 2, `produccion` 1, `scripts` 5 y `start.py` 1), la misma deuda. ESTADO la declara sin fecha, pero su lista no las nombra todas (nota 1). **Ojo:** el detector de `test_reloj.py` (`_es_reloj`, `:55-62`) solo ve `datetime.<x>`, no `date.today()`. Por eso esas 3 líneas del núcleo pasan la prueba «ningún archivo del núcleo». Ver la nota 1 |
| H08 | Sin TLS en la red local; la cookie no es `Secure` | **Declarado** | Sigue igual: `secure=False` en `api/sesion_web.py:63` y `:67`, y su docstring lo declara (`:14-15`, RS2-6). En `operacion/`, `api/` y `seguridad/` no hay `ssl_certfile` ni certificado. Tampoco existe `tests/unit/test_tls_red_local.py` | Es la tarea 26 de D-1, **planeada desde el 2026-12-17** y todavía sin construir. Su fecha está en dos lugares: la tabla del 2026-12-03 («17-12 (tarea 26)», [auditoría](2026-12-03-auditoria-del-tutor.md), fila H08) y el plan, que la pone en la ola que empieza ese día (`docs/planes/2026-12-02-plan-deuda-d1.md:757` y `:902`). La [bitácora de seguridad del 2026-12-06](2026-12-06-d1-seguridad-y-datos.md) («Siguen sin cambios») anota que «necesita probarse en la ventana real de pywebview», y ESTADO §7 lo repite. Falta que Eugenio decida si se mantiene el 17-12 o pasa a «después de defender». Ver la nota 2 |
| H09 | La clave de API se salta el rol | **Cerrado** | `exigir_clave` da 403 si el alcance de la clave no permite la acción (`api/proteccion.py:111-112`). `api/sesion_web.py:143-145` la usa con cabecera de clave. `seguridad/claves_api.py:108` (`permite`) y `:113` (`etiqueta`, el nombre en la bitácora). Migración `ins_0017`. Pruebas: `tests/unit/test_claves_api_alcance.py::test_una_clave_de_lectura_no_edita` y `::test_lo_que_hace_una_clave_queda_en_la_bitacora_con_su_etiqueta`. PR #183 (`3ad7dd76`, tarea 22) | — |
| H10 | Límite de intentos solo en el login, y global | **Cerrado** | `FrenoGlobal` ya no existe en el código de producto (grep vacío). La regla única es `seguridad/limites.py:67` (`Limite`), por equipo y ruta. Tiene topes de fallos, de escrituras y de solicitudes de cuenta (`:143-145`). Toda ruta que escribe la toma (`api/main.py:143-144`, `api/limites.py:89-97`). Pruebas: `tests/unit/test_limites.py::test_veinte_fallos_de_acceso_del_equipo_a_no_hacen_esperar_al_equipo_b`, `::test_pasado_el_tope_una_ruta_que_escribe_responde_429_con_retry_after` y `::test_el_tope_de_una_ruta_no_consume_el_de_otra`. PR #183 (`cab749d1`, tarea 21) | Por diseño de la tarea 21, las lecturas no tienen tope (`test_leer_no_consume_el_tope_de_escrituras`). Queda un desfase en los documentos: el ERS todavía dice «freno global» (`docs/ERS.md:904`, `:1194`, `:1496`, `:1514` y RF-217). La bitácora del 2026-12-06 lo deja para la próxima enmienda del ERS |
| H11 | No hay membresía por caso | **Cerrado** (en el servidor) | `puede_entrar_al_caso` (`seguridad/permisos.py:135`) es la regla única. Migraciones `ins_0018_miembro_caso` y `caso_0027`. Rutas `/v1/casos/{caso}/miembros`. Pruebas: `tests/unit/test_membresia_caso.py` (32 pruebas; por ejemplo, `::test_a_elegir_una_ajena_da_404_como_una_que_no_esta`). PR #183 (`d2f7acfd`, tarea 25) | Falta la pantalla para dar y quitar miembros: `grep -rln miembros frontend-desktop/src` sale vacío. ESTADO §4 la tiene como una de las pantallas del front reabierto |
| H12 | Sin Dependabot, `npm audit` ni CodeQL; las Actions van por etiqueta | **Cerrado en parte** | **Cerrado:** Dependabot para `uv`, `npm` y `github-actions` (`.github/dependabot.yml:16`, `:32` y `:44`; ajustes en #193 y #203). Todas las `uses:` de los flujos van por SHA de 40 caracteres (grep sin resultados fuera de ese formato). Prueba: `tests/unit/test_ci_instalador.py::test_las_acciones_de_ci_estan_fijadas_por_sha_con_su_version`. `pip-audit` y `npm audit` corren en cada CI (`.github/workflows/ci.yml:90-102`). PR #166 | **CodeQL no existe.** No hay flujo de CodeQL, y GitHub responde `"state":"not-configured"`. Ningún documento da una razón: **vigente sin razón**. Las dos auditorías **no bloquean** (`continue-on-error: true`, `ci.yml:91` y `:100`). Eso sí está declarado en el comentario de `ci.yml:84-89`: «Quitar `continue-on-error` cuando Eugenio actualice los candados o anote cada ruling» |
| H13 | `aplicacion/hoja.py` es demasiado grande | **Cerrado** | `aplicacion/hoja.py` ya no existe. Ahora es el paquete `aplicacion/hoja/`, y su módulo más grande tiene 500 líneas (`espacio.py`). La cabecera vieja que citaba `ui/hoja.py` se corrigió (`aplicacion/hoja/__init__.py:7-9`). Prueba: `tests/unit/test_aplicacion_hoja_paquete.py::test_la_hoja_es_un_paquete_de_modulos_que_caben_en_el_tope` (tope de 1.000 líneas, `:18`). `MODULOS_GRANDES` está vacío (`tests/unit/test_arquitectura.py:1784`). PR #189 (`f50433c9`, AUD-E5) | — |
| H14 | Estado en la memoria del proceso | **Declarado** | Sigue igual: `_elegidos` (`api/caso_web.py:50-51`), los borradores (`aplicacion/hoja_borradores.py:163`) y ahora también los límites (`seguridad/limites.py:76`) | Es la decisión ADR 9: un proceso y un hilo (`docs/arquitectura.md:1566`). Se retoma con R15 después de defender: decisión de Eugenio del 2026-12-03 ([auditoría](2026-12-03-auditoria-del-tutor.md), «Decisiones») y lista cerrada del [plan maestro §8](../planes/2026-11-29-plan-maestro-tesis.md) («SaaS multiempresa») |
| H15 | `core/` depende de SQLAlchemy y openpyxl | **Cerrado en parte** | Rebanada 1 de AUD-E6: el núcleo describe el libro y un escritor de `aplicacion/` lo guarda. `core/budget/excel.py` dejó de importar openpyxl, y los archivos de `core/` con infraestructura bajaron de 30 a 29. Prueba de trinquete: `tests/unit/test_arquitectura.py::test_el_nucleo_no_importa_mas_infraestructura_que_su_linea_base` y `::test_la_linea_base_de_infraestructura_sin_sobrantes` (`NUCLEO_CON_INFRAESTRUCTURA`, `:2717-2748`). También `tests/unit/test_libro_puerto.py`. PR #189 (`96a52910`) | Siguen importando openpyxl `core/budget/importacion.py`, `core/budget/valuaciones.py` y `core/catalog/precios.py`. Los `PRAGMA` siguen en `core/catalog/sesion.py:73` y `:81-82`. La rebanada 2 (PRAGMA) va «después de la rebanada 3» ([ESTADO §7](../ESTADO.md), «AUD-E6, rebanada 2»). La rebanada 3 (repositorios) se propone para después de defender ([expediente AUD-E6](../expedientes/2026-12-03-expedientes-auditoria.md), `docs/expedientes/2026-12-03-expedientes-auditoria.md:180-181`) |
| H16 | Una cadena de `if` elige el adaptador | **Cerrado** | `_adaptador` consulta el registro único (`api/rutas/computos.py:47-56`), que es `aplicacion/registro_adaptadores.py:77` (`adaptador_para`). Prueba: `tests/unit/test_registro_adaptadores.py::test_todo_dominio_tiene_su_entrada_en_el_registro`. PR #183 (`82ee4524`, tarea 27) | — |
| H17 | Código repetido | **Cerrado en parte** | La escritura de los miles es una sola regla: `entero_con_miles` (`aplicacion/cifras.py:147`). La usan `aplicacion/consulta.py:128` y `aplicacion/plan_rendimientos.py:159`. Prueba: `tests/unit/test_aplicacion_cifras.py::test_escribir_miles_es_una_sola_regla`. PR #183 (`6f8e6eda`, tarea 24) | Siguen 4 copias de `_parsear_especificaciones`: `adapters/civil/tabular.py:49`, `adapters/industrial/adaptador.py:26`, `adapters/sistemas/adaptador.py:44` y `adapters/telecom/adaptador.py:26`. **Están declaradas:** un adaptador no puede importar de otro dominio. La decisión de Eugenio del 2026-12-03 de vigilarlas con una prueba de paridad consta en `docs/bitacora/2026-12-03-d1-ola2-cierre.md:34-35`. La prueba es `tests/unit/test_paridad_adaptadores.py`, que las vigila con `::test_las_cuatro_copias_leen_las_especificaciones_igual` |
| H18 | Consultas N+1 y listas sin paginar | **Cerrado** | El comparativo del tablero ya no consulta versión por versión (`aplicacion/tablero.py:159`). `/partidas` e `/insumos` aceptan `limite` y `desde`, ambos opcionales (`api/rutas/catalogo.py:27` y `:38`, y `aplicacion/catalogo_paginado.py:36` y `:44`). Pruebas: `tests/unit/test_aplicacion_tablero.py::test_el_comparativo_hace_las_mismas_consultas_con_una_o_con_treinta_versiones` y `tests/integration/test_api_paginacion_catalogo.py::test_limite_y_desde_cortan_la_lista_en_el_mismo_orden`. PR #183 (`d0542ee8`, `fffdab9b`, tarea 23) | Sin parámetros, las dos rutas devuelven todo, como antes. Así se decidió para no cambiar el front (plan, «Tarea 23») |
| H19 | La cobertura no mide `aplicacion/`, `produccion/` ni `fusion/` | **Cerrado** | La cobertura mide esas tres carpetas (`.github/workflows/ci.yml:122-123`). Hay un piso global del 90 % (`:191`). Prueba: `tests/unit/test_ci_instalador.py::test_la_cobertura_global_no_baja_del_90_por_ciento_en_linux`. PR #166 (`d2044f6d` en rojo) | — |
| H20 | Pruebas que leen documentos `.md` | **Vigente sin razón** | Creció. Con el mismo comando, en `05db5118` había 421 líneas en 195 archivos de `tests/` que nombran un `.md`; hoy hay 430 líneas en 201 archivos. Las que leen el `.md` en la misma línea son 32, antes y hoy | Ninguna fase lo tiene. La bitácora del 2026-12-03 («Lo que queda para Eugenio», punto 3) y ESTADO §4 («H20 y H21 no están asignados a ninguna fase») lo dejan **a decisión de Eugenio** |
| H21 | Sin e2e en navegador, sin Hypothesis y con `time.sleep` | **Vigente sin razón** (en parte) | Siguen 9 `time.sleep` en `tests/`: `tests/integration/test_arranque_real.py:75` y `:126`, `tests/integration/test_primer_arranque_servidor.py:44`, `tests/unit/test_api_hoja_apu_retomar.py:973`, `tests/unit/test_cuentas.py:220` y `:323`, `tests/unit/test_presupuesto_pdf.py:497`, más 2 dentro del texto de un proceso hijo (`tests/unit/test_aplicacion_casos.py:738` y `tests/unit/test_huecos_rf_ventana_y_lanzador.py:81`). Son 9 llamadas con `grep -rnE "time\.sleep\(|\bsleep\(" --include=*.py tests`. `tests/unit/test_api_sesion_web.py:348` nombra `time.sleep` en un docstring y no se cuenta. Hypothesis no es dependencia: no está en `pyproject.toml`, y `tests/unit/test_canonico_cuantizacion.py:114` lo dice. No hay e2e en navegador (ni `playwright` en `frontend-desktop/package.json` ni en la CI) | **El e2e en navegador está declarado:** «sin fecha», por la decisión del 2026-12-03 («el front: no hagas nada aún»), y ESTADO §4 lo repite. Pero el front se reabrió en parte (ESTADO §4), así que esa razón ya no vale entera. **Hypothesis y los `time.sleep` no tienen razón:** quedan a decisión de Eugenio (bitácora del 2026-12-03, punto 3) |
| H22 | Raíz saturada, `scripts/` plano y `docs/` de 20 MiB | **Declarado** | La raíz bajó a 27 archivos versionados (eran 29 en `05db5118`), pero `scripts/` creció a 98 entradas con una sola subcarpeta (eran 84) y `docs/` a 21,4 MiB versionados (eran 20,3 MiB). Medido con `git ls-tree` | R14 va después de defender: decisión de Eugenio del 2026-12-03 ([auditoría](2026-12-03-auditoria-del-tutor.md), «Decisiones») y ESTADO §7 («R14 y R15 van después de defender»). R14 no está en la lista cerrada del plan maestro §8; solo R15 («SaaS») |

## Notas para quien actualice ESTADO

1. **Reloj único (ESTADO §7).** Varias líneas que cita ESTADO se movieron. Las de hoy son `api/rutas/hoja.py:273`,
   `api/rutas/presupuestos.py:491`, `api/rutas/vial.py:252`, `api/rutas/precios_empresa.py:370`,
   `aplicacion/precios_empresa.py:194`, `operacion/lanzador.py:521` y `operacion/respaldo.py:446`. Hay 8 lecturas
   de `date.today()` fuera de esa lista: `instalador/auditar.py:150` y `:155`, `start.py:193`,
   `scripts/fusion_verificar.py:733`, `scripts/medir_arranque.py:127`, `scripts/medir_auditoria_libro.py:699`, y
   `scripts/prueba_real_asistente.py:160` y `:163`. Salen del recuento de `date.today()` de «Cómo se comprobó».
   La lista de ESTADO tampoco separa los dos tipos de lectura: suma `date.today()` y `datetime.now()`. El detector de
   `tests/unit/test_reloj.py` no ve `date.today()`, así que ninguna prueba vigila esas líneas.
2. **Tarea 26 (H08).** ESTADO §7 dice que «hay que probarla en la ventana real del programa». Esa frase puede hacer
   creer que el código ya existe, pero la tarea no se construyó: no hay certificado, `secure=False` sigue fijo y no
   existe su prueba. Su fecha planeada es la ola del 2026-12-17.
3. **#166 no trajo CodeQL.** Trajo las Actions por SHA, las dos auditorías de dependencias (sin bloquear) y la
   cobertura. Dependabot se configuró en #166 y se ajustó en #193 y #203.

## Decisiones que le tocan a Eugenio

1. **H20, pruebas que leen `.md`.** Decidir si entran en una fase o se declaran con su razón. Muchas vigilan
   documentos a propósito (por ejemplo, `tests/unit/test_contexto_agentes.py`). Una razón posible es separar esas de
   las que prueban el programa leyendo un documento.
2. **H21, Hypothesis y los `time.sleep`.** Decidir si entran en una fase o se declaran. Para el e2e en navegador,
   decidir si sigue «sin fecha» ahora que el front se reabrió en parte.
3. **H12, CodeQL.** Decidir si se activa (con el *default setup* de GitHub o con un flujo en `.github/workflows/`) o se
   declara con su razón. Decidir también cuándo las auditorías de dependencias pasan a bloquear.
4. **H08, tarea 26 (TLS y cookie `Secure`).** Está planeada desde el 2026-12-17 y no está construida. Hay que
   decidir si se mantiene ese 17-12 o pasa a «después de defender».
5. **Fechas que faltan en lo declarado** (tienen razón, pero no fecha):
   - las copias v2 del SQL y del documento al tutor (H01, H04 y H05);
   - los 19 `date.today()` fuera del núcleo y los 3 del núcleo, estos con su expediente (H07).

## Decisiones tomadas el 2026-12-09

Cierran la sección anterior. Las de H20, H21 y H12 son recomendaciones de ub-mode y ECC, adoptadas por la regla de Eugenio
del 2026-12-01 (sus recomendaciones se adoptan salvo lo irreversible, lo que cuesta dinero o contradice el plan); la de
H08 la aprobó Eugenio de forma expresa.

| H | Decisión | Dónde consta |
|---|---|---|
| H08 | **Después de defender.** Sílice corre en un solo equipo, en bucle local (`operacion/lanzador.py`, `LOOPBACK`); TLS solo importa si varios equipos lo usan en red, y las sesiones con personas son en un solo equipo. Se retoma cuando la empresa quiera usarlo en red | Esta tabla; aprobado por Eugenio el 2026-12-09 |
| H12 | **CodeQL activado** para Python y TypeScript (`.github/workflows/codeql.yml`, acciones fijadas por SHA), sin bloquear la fusión: informa en «Code scanning». Las auditorías de dependencias siguen sin bloquear (`ci.yml:84-89`) hasta después de defender | PR que trae esta sección |
| H20 | **Declarado por diseño.** Las pruebas que leen `.md` vigilan que la documentación diga la verdad (trazabilidad del plan de pruebas, ESTADO, contexto de los agentes, manuales): son documentación tratada como contrato, no un defecto. Una prueba nueva que lea un `.md` debe vigilar una afirmación de ese documento, no su forma | Esta tabla |
| H21 | **Las pausas de reloj, quitadas** (#229: sondeo, cerrojo vigilado y la guardia `tests/unit/test_guardia_sin_sleep.py`). **Hypothesis, después de defender**: es una dependencia nueva y la mutación del cálculo ya está en 98,6 %. **El e2e en navegador, en el margen de marzo de 2027**, como prueba de humo de los flujos principales, cuando A y B estén construidas | Esta tabla; #229 |

Con esto, ningún hallazgo queda vigente sin razón.
