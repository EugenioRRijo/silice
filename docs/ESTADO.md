# Estado técnico del proyecto

**Actualizado:** 2026-12-08 · lo mantiene el orquestador (Claude) al fusionar un PR o cerrar una fase.

Los pendientes de Eugenio, el calendario de la tesis y las decisiones con personas viven fuera del repositorio, en el documento de Drive de Eugenio. Este archivo solo tiene el estado técnico.

Esta página es la fuente única del estado técnico actual. Los planes y la [bitácora](bitacora/) cuentan cómo se llegó aquí; si dicen otra cosa, manda esta página. Las cifras de pruebas y de requisitos no se repiten aquí: viven en su fuente ([metodologia.md §5](metodologia.md)). Lo que esta página decía hasta el 2026-12-06 está en el [estado histórico](bitacora/2026-12-06-estado-historico.md); lo que quitó la versión del 2026-12-08 queda en el historial de git de este archivo. Las referencias «ESTADO §N» de
bitácoras, CHANGELOG y comentarios de pruebas anteriores al 2026-12-08 usan la numeración vieja: búsquelas en el estado
histórico.

## 1. Qué hay en `main`

`origin/main` está en `9e981256` (2026-12-08, fusión del PR #168). Es **el programa completo**:
- la API FastAPI (`api/`) y la interfaz React (`frontend-desktop/`), en un solo proceso Uvicorn;
- los módulos Auditoría, Presupuestos y obras, y Producción;
- el instalador con huella SHA-256 firmada.

Streamlit y el Visor 3D se retiraron el 2026-10-21 (enmienda de [arquitectura.md](arquitectura.md)).

Fusionado desde el 2026-12-06, de más reciente a más antiguo:

| PR | Qué trae | Unión |
|---|---|---|
| #168 y #174 | Dependabot menores: setup-uv 10.4.2 y charset-normalizer 3.5.3 | `9e981256`, `22c717e0` |
| #192 | Pasada 2 de mutación en `core/costing/` y `core/verification/`: de 75,6 % a 98,6 % (§5) | `04f16aa9` |
| #191 | Cierre del 2026-12-07: esta página al día y trinquete de complejidad de 118 a 61 | `65ff2c62` |
| #190, #188, #187 | Validación, ronda 3: complejidad, lotes 3, 2 y 1 | `1f37845e`, `92a91c96`, `898fe91f` |
| #189 | Lo sellado, el carril del núcleo (AUD-E1 a AUD-E6, rebanada 1 de E6) y el re-congelado único | `f8230f70` |
| #185, #186 | Validación, ronda 2: trazabilidad de RF (RF sin prueba de 87 a 31) y mypy estricto en `seguridad/` | `e14903ff`, `f879df1f` |
| #182, #183 | Prueba intermitente de Actividad; deuda D-1 | `7ff77175`, `1075e179` |
| #163, #164, #165, #166 | Front «Papel y resaltador»; Etapa 0 de la cadena con IA; especificaciones A y B; R8 y R13 de CI | `fc3fd7c6`, `073b8202`, `3e41b178`, `5197bb16` |

Lo que quedó de D-1 y del carril del núcleo, y lo que falta, está en §7.

## 2. Sellos y etiquetas

| Qué | Dónde | Estado |
|---|---|---|
| Etiqueta `reglas-congeladas-2026-12-07` | `e384f2b4`, publicada en GitHub | **Vigente.** Sella los archivos de reglas. Los fija `tests/unit/test_sellos_de_reglas.py` (`ETIQUETA` y `SELLOS`). Acta: [re-congelado único](bitacora/2026-12-07-recongelado-unico.md) |
| `HUELLA_DE_CORE` | `tests/unit/test_sellos_de_reglas.py` | Huella de `core/` que comprueba la prueba del sello. Cambiar `core/` exige expediente |
| Etiqueta `reglas-congeladas-2026-11-24` | `723fb7ed` | Anterior. Reemplazada por la de 2026-12-07; no se borra |
| Marca `medicion-v1` | etiqueta anotada sobre `073b8202`, publicada en GitHub | Versión que se mide con personas. No cambia |
| Experimento congelado | `asistente/experimento/congelado.json` | Cuarto re-congelado el 2026-12-03 ([acta](bitacora/2026-12-03-recongelado-experimento-4.md)) |
| Etiqueta `v1.0-tesis` | `5aa3da20`, sobre `v1.0.0` | Existente (2026-10-15). No se mueve |
| Etiqueta `v2.0-tesis` | — | **No existe.** Se pone al cerrar el código terminado |

## 3. PR y ramas abiertas

Comprobado el 2026-12-08 con `gh pr list --state open`. Quedan 12 PR abiertos.

| PR | Qué trae | Estado |
|---|---|---|
| #100 `feature/nucleo-alias-ton-litro` (`dd70dfa1`) | Alias «ton» → `t` y «lt»/«litro» → `l` en `core/contracts/unidades.py` (expediente NUC-E1, [bitácora](bitacora/2026-10-sf-expedientes.md)) | En conflicto con `main`; su CI del 2026-11-04 falló. Cambia `core/` y la huella del experimento: hay que ponerlo al día con su expediente antes de fusionar |

Dependabot (11 abiertos):
- **#177** (setuptools 84.2.1): en rebase.
- **#178** (react y @types/react): pospuesto por un fallo de la interfaz en la CI.
- **#175** (huggingface-hub 2.5.0) y **#179** (sentence-transformers 6.3.0): esperan una decisión, porque cambian la similitud de partidas.
- **Mayores, pospuestas** hasta después de la defensa: #167 (actions/upload-artifact 7.0.2), #169 (actions/setup-node 7.2.0), #170 (filelock 4.3.2), #171 (typescript 7.0.2), #172 (jscpd 5.4.3), #173 (jsdom 31.0.1) y #176 (react-router 8.5.3).

Las menores entran en un lote con revisión, con la CI en verde. Las mayores no entran en el cierre del código.

`.worktrees/` y `.claude/worktrees/` son copias de ramas viejas; no describen el programa actual ([AGENTS.md](../AGENTS.md)).

## 4. Trabajo técnico en curso

- **Mutación:** pasadas 1 y 2 en `core/costing/` y `core/verification/` cerradas en #192 (§5).
- **Validación, ronda 3 de complejidad:** lotes 4 a 7 (módulos grandes y rutas que llegan al núcleo profundo).
- **Trazabilidad:** 31 requisitos sin fila en el plan de pruebas.
- **Capacidades A (cotizaciones) y B (sentido de los APU):** especificaciones aprobadas en `docs/especificaciones/` ([A](especificaciones/2026-12-02-capacidad-a-design.md), [B](especificaciones/2026-12-02-capacidad-b-design.md)). Sin construir.
- **Front:** reabierto solo para las pantallas de A y B y la de miembros. El resto del plan del front está en §7.
- **Corrida con la API real:** es el último paso. Diseño y tope de gasto en [corrida-api-design](especificaciones/2026-12-02-corrida-api-design.md).
- **Hallazgos H01 a H22** de la auditoría técnica ([bitácora](bitacora/2026-12-03-auditoria-del-tutor.md)): H20 y H21 siguen sin decidir si entran en alguna fase.
- **Pruebas de navegador (e2e):** sin fecha.

## 5. Trinquetes y metas técnicas

| Meta | Hoy (2026-12-08) | Objetivo | Dónde se vigila |
|---|---|---|---|
| Requisitos sin fila de trazabilidad (`RF_SIN_PRUEBA`) | 31 (eran 87 antes de #185) | 0 | `tests/unit/test_arquitectura.py:2219` |
| Funciones con complejidad ciclomática mayor que 10 | 61 en `main` | 40 o menos; ninguna del producto por encima de 20 | `scripts/trinquete_complejidad.json` |
| Módulos del producto de más de 1.000 líneas (`MODULOS_GRANDES`) | 9 (4 del producto y 5 de `scripts/`) | 0 | `tests/unit/test_arquitectura.py:1782` |
| Rutas que llegan al núcleo profundo (`NUCLEO_PROFUNDO_EN_RUTAS`) | 21 | 0 | `tests/unit/test_arquitectura.py:1083` |
| mypy estricto (`[tool.mypy] files`) | 3 entradas: `aplicacion/cifras.py`, `api/errores.py` y `seguridad` | `core/`, `aplicacion/`, `api/`, `seguridad/` y `asistente/` | `pyproject.toml` |
| Mutantes detectados en `core/costing/` y `core/verification/` | 98,6 % (209 de 212) | 80 % o más. **Cumplida** | §5, abajo |
| Informe de calidad ISO/IEC 25010 | `docs/calidad_iso25010.md`, con las ocho características como secciones | Cada característica comprobada | — |

**Mutación (pasada 2, #192).** Herramienta `mutator`. Las pruebas están en `tests/unit/test_*_mutantes.py`. El puntaje es detectados / (detectados + sobrevivientes).

| Archivo | Pasada 1 (antes de #192) | Pasada 2 (#192) |
|---|---|---|
| `motor` | 15/15 | 15/15 |
| `directivas` | 1/1 | 1/1 |
| `expresiones` | 11/12 | 12/12 |
| `informe` | 12/13 | 13/13 |
| `precios` | 18/26 | 37/37 |
| `reglas` | 36/46 | 44/46 |
| `texto` | 15/37 | 36/37 |
| `valuaciones` | 44/51 | 51/51 |
| **Total** | **152/201 (75,6 %)** | **209/212 (98,6 %)** |

- El denominador de `precios` pasa de 26 a 37. La causa esperada es que las pruebas nuevas ejecutan líneas de `core/verification/precios.py` que antes no corrían, porque la herramienta solo genera mutantes en líneas ejecutadas; no se contó mutante por mutante. Por eso las dos pasadas no comparten denominador.
- Hay 3 sobrevivientes equivalentes, revisados a mano, que no cambian ningún resultado: `core/verification/reglas.py:456`, `core/verification/reglas.py:714` y `core/verification/texto.py:224` (este último solo para decimales ≥ 0). El denominador no descuenta equivalentes, así que la cifra es una cota inferior ([esqueleto de resultados](tesis/2026-11-23-esqueleto-capitulo-resultados.md), Tabla 5.1).
- El informe de mutación y sus registros viven fuera del repositorio, en la carpeta local de Eugenio. El repositorio solo guarda las pruebas.

## 6. Reglas de trabajo de los agentes

- **`core/` no cambia sin expediente** ([AGENTS.md](../AGENTS.md)). `scripts/guardia_nucleo.py` lo vigila en la CI. La regla de hookify `.claude/hookify.bloquear-core-sin-expediente.local.md` está encendida.
- **Guardia del núcleo** (`scripts/meta_alpha.py`, `_ramas_adaptador`): cuenta como incorporación de un dominio solo la creación de `adapters/<X>/` o `ml/<X>/`. Su límite está en el docstring: un dominio troceado en PR sucesivos lo cubre la revisión humana.
- **Archivos sellados** por `reglas-congeladas-2026-12-07` no cambian. Lo comprueba `tests/unit/test_sellos_de_reglas.py`. Cambiarlos exige acta y un re-congelado único. `medicion-v1` no cambia.
- **TDD:** prueba en rojo antes del código. Suite completa al cerrar una fase:
  - `uv run pytest -W error -q -n auto --dist loadfile`
  - `uv run ruff check .`
  - `uv run python scripts/meta_datos.py`
  - `cd frontend-desktop; npm run lint; npx vitest run --maxWorkers=3`
- **Los datos reales no van al repositorio** (NORMAS §1). Las pruebas usan casos construidos.
- **Coma decimal y punto de miles** en toda entrada y salida numérica.
- **Fusión:** Claude abre cada PR y lo fusiona en `main` solo con la CI en verde, avisando a Eugenio antes de cada fusión. El trabajo nuevo vive en ramas `feature/*`, con su PR.
- **Antigravity** trabaja en solo lectura por defecto (`.claude/agents/silice-antigravity.md`, `scripts/mcp_antigravity.py`, `.mcp.json`). Sus permisos viven fuera del repositorio.

## 7. Deuda técnica conocida y lo siguiente técnico

**Deuda conocida**
- **Reloj único.** El programa toma la hora de Caracas con `date.today()` o `datetime.now()` del equipo en 18 líneas de producto (`api/rutas/hoja.py:274`, `api/rutas/hoja_llevar.py:122`, `api/rutas/vial.py:240`, `api/rutas/presupuestos.py:528`, `api/rutas/precios_empresa.py:369`, `aplicacion/precios_empresa.py:190`, `aplicacion/control_corte.py:25`, `aplicacion/listas_para_armar.py:144`, `aplicacion/vial.py:656`, `produccion/inventario.py:64` y `:330`, `operacion/primer_arranque.py:93` y `:106`, `operacion/eventos_perdidos.py:162`, `operacion/lanzador.py:369`, `operacion/respaldo.py:207` y `:368`, `fusion/proceso.py:593`). Un equipo fuera de UTC−4 da otro día solo en las horas que su desfase cruza la medianoche de Caracas. Quedan 3 líneas en `core/catalog/repositorio.py:107`, `:133` y `:143`, que necesitan expediente (AUD-E2 y H07).
- **AUD-E4, huella de hallazgos** (`aplicacion/huella_hallazgo.py`, en `main` desde #189). Tiene colisiones conocidas: dos insumos de R11 o R12 usados por las mismas partidas, un insumo con varios R12 en la misma versión, insumos sin partidas, y el aviso de tolerancia de `BalanceVolumetrico`. Las dos primeras están fijadas por `tests/integration/test_huella_hallazgo.py`; la del aviso no. Corregirlo toca `core/verification/`, así que hace falta un expediente nuevo antes de construir P2.
- **AUD-E6, rebanada 2** (PRAGMA de SQLite): unos 192 archivos cambiarían de import. Queda después de la rebanada 3 (repositorios).
- **Mensajes del núcleo:** `_num` de `core/verification/reglas.py` escribe R1 con punto decimal, y R6 y otros mensajes van sin tildes. Están en reglas selladas: esperan a un re-congelado con expediente.
- **D-1 pendiente:** la tarea 26 (TLS en la red local y cookie `Secure`) hay que probarla en la ventana real del programa. La tarea 17 está en parte: `scripts/medicion_ia` sigue fuera de `[tool.mypy] files`.
- **Ventana de escritorio:** RNF-08 y RF-98 dicen «0 conexiones salientes», pero WebView2 abre conexiones a servicios de Microsoft ([bitácora V0](bitacora/2026-11-06-ventana-v0.md)). Falta declarar la excepción en el ERS o sacar la ventana de lo que mide RF-98. La prueba de la ventana (V5) va en el equipo de Eugenio y en el de la empresa.
- **`aplicacion/revision.py`:** 999 líneas (comprobado el 2026-12-08). La guardia tiene tope en 1.000; conviene partirlo antes del siguiente cambio.
- **Front, después de medir:** el [plan del front tras medir](planes/2026-11-25-plan-front-tras-medir.md) (unos 170 hallazgos de cinco auditorías) y lo que la rama del front dejó para después: B1-11; B1-12, solo si editar una celda con 500 filas tarda más de 200 ms; el plazo «Responder antes del» en las notificaciones; el código por correo (SMTP, C9b); una familia propia para cada insumo; y los gráficos de Riesgo, Mercado histórico y Producción en oscuro.
- **Fuera de alcance declarado** (sprint 1120b): tildes en `adapters/espacio/planos/`; carrera estrecha entre `GET /insumos` y un guardado en vuelo de Riesgo; el patrón de DS-58 copiado en `aplicacion/elaboracion.py`, `aplicacion/hoja_vial.py` y `aplicacion/libro_a_la_hoja.py` (un ayudante común es mejora opcional).

**Expedientes de `core/` pendientes**, en orden:
- `crear_lista_desde_archivo` (`core/catalog/precios.py`) pierde la fila de un equipo o de una mano de obra que trae unidad, y no guarda la fecha ni la fuente de cada fila ([precios §5](bitacora/2026-11-13-e2e-precios.md)).
- `Catalogo.cargar_composicion` y la colección de precios de la lista en la misma sesión, esquivado hoy en `aplicacion/libro_a_la_hoja.py` ([libro por frentes](bitacora/2026-11-13-ola2-libro-por-frentes.md)).
- El saldo por renglón de las valuaciones: `origen_id` en `LineaValuacion` y `PartidaBase` ([re-congelado y plan §8](bitacora/2026-11-13-ola2-recongelado-y-plan.md)).
- La ola 5 del desenredo: salir de los ciclos con `Catalogo.rendimiento_vigente`.
- Los de arriba que tocan reglas selladas (`_num` y los mensajes del núcleo) esperan a un re-congelado.

**Lo siguiente técnico**
1. Ronda 3 de complejidad, lotes 4 a 7: de 61 a 40 o menos.
2. Llevar los 31 requisitos sin prueba a 0.
3. Construir las capacidades A y B, con sus pantallas.
4. Corrida con la API real, al final, con el tope de gasto de su diseño.
5. Expedientes de `core/` de la lista de arriba.
6. Etiqueta `v2.0-tesis` al cerrar el código terminado.
7. Dependabot: #177 en rebase; el lote de menores con revisión; las mayores después.

## 8. Auditorías en paralelo

Cuando otro agente (por ejemplo, Antigravity) audita a la vez, sus hallazgos van a `bitacora/auditoria-agy-AAAA-MM-DD.md`, y el orquestador escribe al lado el veredicto (confirmado, falso positivo o ya resuelto en una rama). Lista abierta: [auditoria-agy-2026-11-04](bitacora/auditoria-agy-2026-11-04.md), [auditoria-agy-2026-11-20](bitacora/auditoria-agy-2026-11-20.md) (Neon sobre el diff `5f910132..main`) y [auditoria-agy-2026-11-21](bitacora/auditoria-agy-2026-11-21.md) (la ola 1121, con veredicto por fila).

En la otra dirección, el orquestador le encarga trabajo a Antigravity con el subagente `silice-antigravity`, que llama a `agy -p "…" --sandbox </dev/null`, siempre en solo lectura, o directamente con el servidor MCP `antigravity` (`scripts/mcp_antigravity.py`, registrado en `.mcp.json`; herramientas `encargar_a_antigravity` y `arbitrar_rama`). Los permisos de `agy` viven fuera del repositorio.
