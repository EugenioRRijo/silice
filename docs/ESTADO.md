# Estado técnico del proyecto

**Actualizado:** 2026-12-25 · lo mantiene el orquestador (Claude) al fusionar un PR o cerrar una fase.

Los pendientes de Eugenio, el calendario de la tesis y las decisiones con personas viven fuera del repositorio, en el documento de Drive de Eugenio. Este archivo solo tiene el estado técnico.

Esta página es la fuente única del estado técnico actual. Los planes y la [bitácora](bitacora/) cuentan cómo se llegó aquí; si dicen otra cosa, manda esta página. Las cifras de pruebas y de requisitos no se repiten aquí: viven en su fuente ([metodologia.md §5](metodologia.md)). Lo que esta página decía hasta el 2026-12-06 está en el [estado histórico](bitacora/2026-12-06-estado-historico.md); lo que quitó la versión del 2026-12-08 queda en el historial de git de este archivo.

Las referencias «ESTADO §N» de bitácoras, CHANGELOG y comentarios de pruebas anteriores al 2026-12-08 usan la numeración vieja: búsquelas en el estado histórico.

## 1. Qué hay en `main`

`origin/main` trae lo de la tabla, hasta el PR #264 (2026-12-25). Es **el programa completo**:
- la API FastAPI (`api/`) y la interfaz React (`frontend-desktop/`), en un solo proceso Uvicorn;
- los módulos Auditoría, Presupuestos y obras, y Producción;
- las capacidades con IA A (lectura de cotizaciones) y B (revisión de sentido), construidas y a la espera de su corrida oficial (§4);
- el instalador con huella SHA-256 firmada.

Streamlit se retiró el 2026-10-21 y el Visor 3D el 2026-10-19 ([arquitectura.md](arquitectura.md)).

Fusionado desde el 2026-12-06, de más reciente a más antiguo:

| PR | Qué trae | Unión |
|---|---|---|
| #264 | Recibir los bancos de evaluación sin ver su contenido (`scripts/medicion_ia/recibir_bancos.py`, [bitácora](bitacora/2026-12-25-recibir-bancos.md)), y lo que descubrió el [ensayo en miniatura](bitacora/2026-12-25-ensayo-en-miniatura.md): la medición trata un PDF como lo trata Sílice, y «Nº» y «N°» son el mismo signo | la que trae esta página |
| #263 | La ventana de Sílice espera 60 s a que cargue la interfaz ([bitácora](bitacora/2026-12-24-ventana-60-s.md)) | `85ff94f1` |
| #233 | Enmienda del 2026-12-12 al [plan maestro](planes/2026-11-29-plan-maestro-tesis.md), con las fechas del sello y de la corrida oficial (§4) | `f1801728` |
| #231 | Pulido del borde numérico y del front (lote 17: N1, N2, N3, F1 y F3) | `13f65a3b` |
| #262 | `core/` en mypy estricto (NUC-E2), sin cambio de conducta, y el re-sellado del núcleo (§2) | `ebc5634f` |
| #261 | La cadena de la medición con IA, en una sola unión. Trae las capacidades A y B con el sexto re-congelado (#247, que contiene #232 y #234 a #236), `asistente/` en mypy estricto (#250), el peldaño 3 (#251), Gemini Helium (#252), B en el peldaño 1 (#253), las métricas de A (#254), la cota por imagen y por página (#256), las bombas de PDF D1 y D2 (#257), el séptimo re-congelado (#258), la espera de 300 s (#260) y los arreglos de las revisiones, con la repetición diaria de las fallas ([bitácora](bitacora/2026-12-24-revisiones-cadena.md)) | `b0f6186b` |
| #259 | Ficha del subagente que corre la medición en PowerShell (`silice-corrida-ia`) | `08502bb8` |
| #255 | El respaldo encuentra la memoria de Claude por la ruta del repositorio, no por la de OneDrive | `135c3fd1` |
| #249 | El recorrido guiado empieza por el Inicio, y Reajuste ya no llena «Responsable» | `6255888e` |
| #248 | El repositorio vive en `C:\dev\TESIS`, fuera de OneDrive | `e9caf716` |
| #246 | La prueba de `NuevaObra` deja de caducar con la fecha | `0c54cc2a` |
| #230 | CodeQL sin bloquear, y la decisión de los hallazgos H08, H12, H20 y H21 | `01a19b3f` |
| #228 | Reloj único (H07): el día del producto es el de Caracas, no el del equipo | `503395ed` |
| #229 | Pruebas sin pausas de reloj (H21) | `ba73851e` |
| #227 | Estado de los hallazgos H01 a H22 de la auditoría técnica | `75e54b51` |
| #226 | Informe ISO/IEC 25010 al día | `2642bec3` |
| #225, #224, #223 | Validación, lotes 13B, 13A y 12: `aplicacion/` y `api/` en mypy estricto | `77918efe`, `b9d41a5a`, `560ea806` |
| #222 | Cierre de la ronda 3 de validación; línea base del trinquete de complejidad en 40 | `7ee01a3b` |
| #221 | Validación, lote 10: los cuatro módulos grandes del producto se parten (`MODULOS_GRANDES` de 4 a 0); la complejidad baja de 41 a 40 | `a2f82669` |
| #220 | Validación, lote 11: los cuatro scripts grandes bajan de 1.000 líneas (`MODULOS_GRANDES` de 8 a 4) | `128e3a1f` |
| #218 | Validación, lote 8: ninguna ruta de la API entra al núcleo por dentro (`NUCLEO_PROFUNDO_EN_RUTAS` de 21 a 0), con cinco casos de uso nuevos en `aplicacion/`. `CatalogoIncompleto` tiene una sola puerta, `aplicacion/errores_del_nucleo.py` (no `aplicacion/errores.py`, que está congelado) | `68423361` |
| #219 | RF-168 en Componer: la cabecera de una partida elegida se bloquea y un código sin confirmar no se guarda. Cierra D-3 de P-18 (`RF_SIN_PRUEBA` de 18 a 17) | `f88656c0` |
| #217 | Validación, lote 7: prueba automática para 21 cláusulas del ERS que no la tenían. Ninguna falló | `2312b4eb` |
| #216 | Validación, lote 6: trazabilidad (`RF_SIN_PRUEBA` de 31 a 18), con §8.0l «Números reservados sin requisito» y el hallazgo RF-168 | `285f8f8b` |
| #215 | Validación, lote 5: complejidad de fixtures, guardias y scripts (de 53 a 41; `MODULOS_GRANDES` de 9 a 8) | `59ad9d48` |
| #214 | Validación, lote 4: complejidad del lanzador, respaldo, protección, ventana y PDF (de 61 a 53). Se revirtieron los refactors de `adapters/espacio/{geometria,modelo,reglas}.py`, que están en `archivos_del_auditor` del congelado del experimento | `7fdf6f3d` |
| #213 | Retiro de los restos del prototipo portable (RS5-12, decidida el 2026-12-08): `requirements.txt`, `INICIAR_PROTOTIPO.bat` y `scripts/crear_paquete_portable.ps1`; los vigila `tests/unit/test_arquitectura_retiro.py` | `3c0448ac` |
| #206, #207, #209, #208, #197 | Dependabot menores: knip 5.88.1, uvicorn 0.55.0, jsdom 30.1.3, @carbon/charts-react 1.27.27 y typescript-eslint 8.74.0 | `695bd9ee`, `a7aa4865`, `87f9b13f`, `9d09c666`, `fa4b915f` |
| #204 | Esta página solo con lo técnico; plan maestro, tabla 5.1 y tarjeta de comprensión al día | `30cb6dbd` |
| #203, #196 | Dependabot ignora también GPU, el SDK de IA y la paleta hasta la defensa; @carbon/charts 1.27.27 | `c26a7033`, `b9f3fb1e` |
| #193 | Dependabot sin versiones mayores ni `sentence-transformers` ni `huggingface-hub` hasta la defensa (`.github/dependabot.yml`, bloques `ignore`) | `55412806` |
| #177 | Dependabot: setuptools 84.2.1 | `6c0a3594` |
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
| Etiqueta `reglas-congeladas-2026-12-24` | `685aba2b`, publicada en GitHub | **Vigente.** Sella los archivos de reglas y `core/`. La fija `tests/unit/test_sellos_de_reglas.py` (`ETIQUETA` y `SELLOS`). Respecto de la anterior solo cambió la huella de `core/`. Acta: [re-sellado del núcleo](bitacora/2026-12-24-resellado-nucleo-nuc-e2.md) |
| `HUELLA_DE_CORE` | `tests/unit/test_sellos_de_reglas.py:156` | `8e8b2374…330b2`, de los 64 módulos de `core/`. Cambiar `core/` exige expediente y otro re-sellado |
| Etiqueta `reglas-congeladas-2026-12-07` | `e384f2b4`, publicada en GitHub | Anterior ([re-congelado único](bitacora/2026-12-07-recongelado-unico.md)); no se borra |
| Etiqueta `reglas-congeladas-2026-11-24` | `723fb7ed`, publicada en GitHub | Anterior; no se borra |
| Marca `medicion-v1` | etiqueta anotada, objeto `f4905816`, sobre `073b8202`, publicada en GitHub | Versión que se mide con personas. No cambia |
| Experimento congelado | `asistente/experimento/congelado.json` | Séptimo re-congelado, del 2026-12-23: Gemini Helium y la cota por imagen y por página ([acta](bitacora/2026-12-23-recongelado-helium-y-f9.md), con árbitro). El sexto es del 2026-12-17 ([acta](bitacora/2026-12-17-recongelado-capacidades-a-y-b.md)) |
| `aplicacion/hoja.py` | Ya no existe: quedó partido en `aplicacion/hoja/` (#189, tarea 4.4) | Ver el [acta del re-congelado](bitacora/2026-12-07-recongelado-unico.md) |
| Etiqueta `v1.0-tesis` | `5aa3da20`, sobre `v1.0.0` | Existente (2026-10-15). No se mueve |
| Etiqueta `v2.0-tesis` | — | **No existe.** Se pone al cerrar el código terminado |

## 3. PR y ramas

Comprobado el 2026-12-25 (hora de Caracas), con `gh pr list --state open`. Dependabot abre PR nuevos cada semana: para
el estado al día, vuelva a correr ese comando.

| PR | Qué trae | Estado |
|---|---|---|
| #237 a #245 (Dependabot) | Versiones menores de ezdxf, alembic, typescript-eslint, fastapi, uvicorn, sass, ifctester, univer y plugin-react | Esperan al fin de la corrida oficial, en un solo lote. En la CI, #240 (fastapi) y #243 (ifctester) fallan en «pruebas», y #244 (univer), en «construir y probar (basico)» y en «interfaz». Las alertas de seguridad abiertas están en la [bitácora](bitacora/2026-12-24-hallazgos-abiertos.md) |
| #178 (react 19.3.1 y @types/react) | Actualiza React y sus tipos en `frontend-desktop/` | Pospuesto: falla la interfaz en la CI tras el rebase |
| #100 `feature/nucleo-alias-ton-litro` (`dd70dfa1`) | Alias «ton» → `t` y «lt»/«litro» → `l` en `core/contracts/unidades.py` (expediente NUC-E1, [bitácora](bitacora/2026-10-sf-expedientes.md)) | En conflicto con `main`; su CI del 2026-11-04 falló. Cambia `core/`: necesita su expediente al día y otro re-sellado |

**Dependabot.** Hasta la defensa no propone versiones mayores, ni `sentence-transformers`, `huggingface-hub`, las bibliotecas de
GPU, el SDK de IA o la paleta (`.github/dependabot.yml`, bloques `ignore`; #193 y #203).

`.worktrees/` y `.claude/worktrees/` son copias de ramas de trabajo; no describen el programa actual ([AGENTS.md](../AGENTS.md)).

### Ramas

| Rama | Qué trae | Estado técnico |
|---|---|---|
| `archivo/b1-11-intento` (`f13ad7f1`) | El intento de B1-11 de Gemini, que no quedó en verde (tarea T11 del plan de cierre del front) | No está contenida en `main` ni en `feature/deuda-d1`. No se fusiona; su trabajo no está en otra rama |

**Worktrees:**
- `.worktrees/sf` y `.worktrees/tanda`: los dos árboles donde trabajan los agentes. Su rama cambia con cada tarea; la dice `git worktree list`.
- Los datos de los worktrees retirados el 2026-12-02 están fuera del repositorio, en una carpeta local.

**Ramas contenidas en `main`.** Su trabajo está en `main` y se pueden borrar sin perder nada. La lista del día sale de
`git branch -a --merged origin/main`.

## 4. Trabajo técnico en curso

- **Medición con IA.** Es el último paso técnico y usa la capa gratuita de Gemini. Con D2 = «No» (2026-12-12) nada de la empresa sale a la nube: Gemini solo recibe casos construidos. Diseño en [corrida-api-design](especificaciones/2026-12-02-corrida-api-design.md) y reglas en el [protocolo](tesis/2026-11-29-protocolo-evaluacion-ia.md).
  - **Modelo:** Gemini Helium (`gemini-helium`, [bitácora](bitacora/2026-12-21-modelo-helium.md)). La clave gratuita deja enviar 20 peticiones por día.
  - **Peldaño 1:** hecho el 2026-12-23 ([bitácora](bitacora/2026-12-23-peldano-1d.md)). El contrato de A y el de B quedaron confirmados con tres cotizaciones y un libro construidos. El segundo turno de B se probó contra Google el 2026-12-25 ([bitácora](bitacora/2026-12-25-peldano-1e.md)).
  - **Los bancos de evaluación:** se reciben con `scripts/medicion_ia/recibir_bancos.py`, que dice lo que no cuadra sin mostrar ningún caso ([bitácora](bitacora/2026-12-25-recibir-bancos.md)).
  - **Ensayo en miniatura:** el 2026-12-25, con casos inventados y Google de verdad ([bitácora](bitacora/2026-12-25-ensayo-en-miniatura.md)). Falta repetirlo con el código corregido, con un PDF escaneado y con fotos grandes y reducidas.
  - **Peldaño 3, la corrida oficial:** construida. Va del 9 al 23 de enero de 2027, con una orden por día ([guía](guias/peldano-3.md)).
  - **El sello es el 2027-01-08.** Desde ese día la carpeta de la corrida solo acepta el mismo commit y sin cambios: el árbol desde el que se corre no se toca hasta terminar.
  - **Fallas de Google** (§3.6 del protocolo, enmienda del 2026-12-24): lo que el producto habría cortado a los 90 s cuenta como fallida y no se repite. Una falla rápida se repite una vez por día hasta el final de la ventana; lo que no responda cuenta como fallida y se informa aparte ([bitácora](bitacora/2026-12-24-repeticion-diaria-y-pillow.md)).
- **Lo que espera al fin de la corrida oficial (2027-01-23)**, porque está congelado o sellado:
  - la complejidad de `adapters/espacio/`;
  - los 20 módulos que mypy todavía ignora: 11 de `asistente/`, 5 de `aplicacion/hoja/`, 3 de `aplicacion/composicion/` y `api/rutas/libros.py`;
  - las tildes de los mensajes, `_num` de `core/` y la copia de `destinos.py`.
- **Hallazgos abiertos del 2026-12-24** ([bitácora](bitacora/2026-12-24-hallazgos-abiertos.md)). Ninguno afecta la corrida:
  - un PDF pequeño puede gastar mucho tiempo y memoria al leerse. Se recomienda leerlo en un proceso aparte, con topes, después de la corrida y antes de cerrar el código;
  - la guardia de los libros cree el tamaño que declara cada pieza del `.xlsx`: uno hecho con mala intención puede agotar la memoria al abrirse. Se recomienda corregirlo después de la corrida;
  - quedan alertas de seguridad en dependencias de la capa de similitud y de la interfaz. La de Pillow tiene una excepción aprobada por Eugenio que **vence el 2027-01-31** ([bitácora](bitacora/2026-12-24-repeticion-diaria-y-pillow.md), §2): desde el 1 de febrero el instalador vuelve a fallar si no se actualizó.
- **Front:** las pantallas de A y B están construidas. El resto del plan del front está en §7.
- **Hallazgos H01 a H22** de la auditoría técnica: su estado está en la [bitácora del cierre](bitacora/2026-12-09-cierre-hallazgos-tutor.md). Ninguno queda vigente sin razón: H08 pasa a después de defender, H20 queda declarado por diseño, CodeQL (H12) está activo sin bloquear y H21 quitó las pausas de reloj (#229).
- **Pruebas de navegador (e2e):** sin fecha.

## 5. Trinquetes y metas técnicas

| Meta | Hoy (2026-12-25) | Objetivo | Dónde se vigila |
|---|---|---|---|
| Requisitos sin fila de trazabilidad (`RF_SIN_PRUEBA`) | 0. **Cumplida** (eran 87 antes de #185) | 0 | `tests/unit/test_arquitectura.py:2220` |
| Funciones con complejidad ciclomática mayor que 10 | 40, y ninguna del producto por encima de 20. **Cumplida** | 40 o menos; ninguna del producto por encima de 20 | `scripts/trinquete_complejidad.json` |
| Módulos de más de 1.000 líneas fuera de `core/` (`MODULOS_GRANDES`) | 0. **Cumplida** | 0 | `tests/unit/test_arquitectura.py:1788` |
| Rutas que llegan al núcleo profundo (`NUCLEO_PROFUNDO_EN_RUTAS`) | 0. **Cumplida** | 0 | `tests/unit/test_arquitectura.py:1089` |
| mypy estricto (`[tool.mypy] files`) | `core/`, `aplicacion/`, `api/`, `seguridad/`, `asistente/` y, de `scripts/`, ocho guiones de `medicion_ia/`, su paquete `entrega/` y `destinos.py`: 412 archivos sin errores. **Cumplida**, con 20 módulos sellados o congelados en una lista cerrada (§4) | `core/`, `aplicacion/`, `api/`, `seguridad/` y `asistente/` | `pyproject.toml` y `tests/unit/test_mypy_estricto.py` |
| Mutantes detectados en `core/costing/` y `core/verification/` | 98,6 % (212 de 215) | 80 % o más. **Cumplida** | §5, abajo |
| Informe de calidad ISO/IEC 25010 | `docs/calidad_iso25010.md`, con las ocho características como secciones | Cada característica comprobada | — |

**Mutación (pasada 2, #192, y pasada 3 de `precios`, #262).** Herramienta `mutator`. Las pruebas están en `tests/unit/test_*_mutantes.py`. El puntaje es detectados / (detectados + sobrevivientes).

| Archivo | Pasada 1 (antes de #192) | Pasada 2 (#192) | Con la pasada 3 (#262) |
|---|---|---|---|
| `motor` | 15/15 | 15/15 | 15/15 |
| `directivas` | 1/1 | 1/1 | 1/1 |
| `expresiones` | 11/12 | 12/12 | 12/12 |
| `informe` | 12/13 | 13/13 | 13/13 |
| `precios` | 18/26 | 37/37 | 40/40 |
| `reglas` | 36/46 | 44/46 | 44/46 |
| `texto` | 15/37 | 36/37 | 36/37 |
| `valuaciones` | 44/51 | 51/51 | 51/51 |
| **Total** | **152/201 (75,6 %)** | **209/212 (98,6 %)** | **212/215 (98,6 %)** |

- La pasada 3 se corrió solo sobre `core/verification/precios.py`, el único de estos archivos que cambió NUC-E2 ([bitácora](bitacora/2026-12-23-nuc-e2-mypy-nucleo.md)). El [esqueleto de resultados](tesis/2026-11-23-esqueleto-capitulo-resultados.md) cita la pasada 2.

- El denominador de `precios` pasa de 26 a 37. La causa esperada es que las pruebas nuevas ejecutan líneas de `core/verification/precios.py` que antes no corrían, porque la herramienta solo genera mutantes en líneas ejecutadas; no se contó mutante por mutante. Por eso las dos pasadas no comparten denominador.
- Hay 3 sobrevivientes equivalentes, revisados a mano, que no cambian ningún resultado: `core/verification/reglas.py:456`, `core/verification/reglas.py:714` y `core/verification/texto.py:224` (este último solo para decimales ≥ 0). El denominador no descuenta equivalentes, así que la cifra es una cota inferior ([esqueleto de resultados](tesis/2026-11-23-esqueleto-capitulo-resultados.md), Tabla 5.1).
- El informe de mutación y sus registros viven fuera del repositorio, en una carpeta local. El repositorio solo guarda las pruebas.

## 6. Reglas de trabajo de los agentes

- **`core/` no cambia sin expediente** ([AGENTS.md](../AGENTS.md)). `scripts/guardia_nucleo.py` lo vigila en la CI. La regla de hookify `.claude/hookify.bloquear-core-sin-expediente.local.md` está encendida, y también sus copias de `.worktrees/sf` y `.worktrees/tanda`.
- **Guardia del núcleo** (`scripts/meta_alpha.py`, `_ramas_adaptador`): cuenta como incorporación de un dominio solo la creación de `adapters/<X>/` o `ml/<X>/`. `NORMAS.md:168` nombra solo `adapters/<dominio>/` como alta de dominio; la guardia cuenta también `ml/<X>/`, según su docstring. Ese límite está en el docstring: un dominio troceado en PR sucesivos lo cubre la revisión humana.
- **Archivos sellados** por `reglas-congeladas-2026-12-24` no cambian. Lo comprueba `tests/unit/test_sellos_de_reglas.py`. Cambiarlos exige acta y un re-congelado único. `medicion-v1` no cambia.
- **Archivos congelados del experimento:** los 72 de `archivos_del_auditor` (`asistente/experimento/protocolo.json`). Cada commit se cruza con esa lista; cambiarlos exige acta, árbitro y otro re-congelado.
- **TDD:** prueba en rojo antes del código. Suite completa al cerrar una fase:
  - `uv run pytest -W error -q -n auto --dist loadfile`
  - `uv run ruff check .`
  - `uv run python scripts/meta_datos.py`
  - `cd frontend-desktop; npm run lint; npx vitest run --maxWorkers=3`
- **Los datos reales no van al repositorio** (NORMAS §1). Las pruebas usan casos construidos.
- **Coma decimal y punto de miles** en toda entrada y salida numérica.
- **Fusión:** Claude abre cada PR y lo fusiona en `main` solo con la CI en verde, con aviso previo a cada fusión ([AGENTS.md](../AGENTS.md)). El trabajo nuevo vive en ramas `feature/*`, con su PR.
- **Antigravity** trabaja en solo lectura por defecto (`.claude/agents/silice-antigravity.md`, `scripts/mcp_antigravity.py`, `.mcp.json`). Sus permisos viven fuera del repositorio.

## 7. Deuda técnica conocida y lo siguiente técnico

**Deuda conocida**
- **Divergencia con Excel en el COUNTIF de la réplica.** `COUNTIF(rango,"<>")` cuenta también las celdas vacías, y Excel no. Está fijada en `tests/unit/test_hoja_empresa_criterio_caracterizacion.py:72` (`('"<>"', 9)`) y no está corregida.
- **`MotivoFin` de «armar» con dos motivos de A** (`asistente/orquestador.py`, congelado): no tienen entrada en `MENSAJES`. «Armar» no los produce y lo vigila `tests/unit/test_asistente_orquestador.py`; se ordena después de la corrida oficial (observación 4 del árbitro del sexto re-congelado).
- **Complejidad pendiente en `adapters/espacio/`.** #214 revirtió los refactors de `geometria.py`, `modelo.py` y `reglas.py` porque están en `archivos_del_auditor` del congelado del experimento. Quedan en `scripts/trinquete_complejidad.json` (`_segmentos_de_fuente` 17, `_hallazgos_r8` 16, `_exigir_referencias` 12, `_hallazgos_r9` 11) hasta el próximo re-congelado.
- **RF-168, código sin confirmar.** Un código que existe en el catálogo pero que la búsqueda aún no devolvió se confirma como partida nueva. Si su cabecera difiere de la registrada, el servidor responde 422 al guardar. Ver la [bitácora de la ronda 3](bitacora/2026-12-09-validacion-ronda-3-trazabilidad.md).
- **Reloj único** (H07; lote 15, #228). Desde el lote 15, el día del producto fuera de `core/` sale del reloj de Caracas: `reloj.ahora().date()` en `aplicacion/`, `fusion/`, `start.py` y los scripts que alimentan al producto, y `api.sesion_web.ahora().date()` en las rutas, que no importan `core.reloj` (`test_las_rutas_no_entran_al_nucleo_por_dentro`). Un equipo fuera de UTC−4 ya no da otro día en las horas en que su desfase cruza la medianoche de Caracas. `tests/unit/test_reloj.py` vigila `date.today()` y `datetime.now()` sin zona, y sus listas `PENDIENTES` y `PENDIENTES_DEL_NUCLEO` solo se achican. Queda:
  - `core/catalog/repositorio.py:107`, `:133` y `:143` (`date.today()`): requieren expediente de `core/` (AUD-E2, H07).
  - `operacion/primer_arranque.py:93` y `:106`, `operacion/eventos_perdidos.py:162`, `operacion/lanzador.py:521`, `operacion/respaldo.py:207` y `:446` (`datetime.now()`): `operacion -> core` no está en la matriz de dependencias. Necesitan una decisión: abrir esa arista o pasar la hora desde quien llama.
  - `produccion/inventario.py:64` y `:330`: RT-7, `produccion/` no importa `core`. La API ya le pasa el día de Caracas al registrar un conteo (`hoy`). El `registrado` de las entradas, los despachos, los conteos y la báscula sigue tomando la hora del equipo.
  - `instalador/auditar.py:150` y `:155`: `instalador -> core` no está en la matriz. Corre en la CI al empaquetar, no en el producto.
  - Scripts declarados: `scripts/medir_arranque.py:127` (medición local), `scripts/medir_auditoria_libro.py:699` (sellado en `SELLOS`) y `scripts/respaldo_local.py:205` (autónomo, sin el paquete del proyecto).
- **AUD-E4, huella de hallazgos** (`aplicacion/huella_hallazgo.py`, en `main` desde #189). Tiene colisiones conocidas: dos insumos de R11 o R12 usados por las mismas partidas, un insumo con varios R12 en la misma versión, insumos sin partidas, y el aviso de tolerancia de `BalanceVolumetrico`. Las dos primeras están fijadas por `tests/integration/test_huella_hallazgo.py`; la del aviso no. Corregirlo toca `core/verification/`, así que hace falta un expediente nuevo antes de construir P2.
- **AUD-E6, rebanada 2** (PRAGMA de SQLite): unos 192 archivos cambiarían de import. Queda después de la rebanada 3 (repositorios).
- **Mensajes del núcleo:** `_num` de `core/verification/reglas.py` escribe R1 con punto decimal, y R6 y otros mensajes van sin tildes. Están en reglas selladas: esperan a un re-congelado con expediente.
- **Obtener el motor con la carpeta borrada.** Si la carpeta de la empresa se borra con el servidor encendido, `obtener_motor` (`api/dependencias.py:146`) llama a `preparar_base` (`operacion/base_datos.py:501`), que la prepara en su sitio; la cartera la omite unos segundos (riesgo bajo; T6 del cierre del front). El arreglo de raíz es crearla en un temporal y renombrarla, en `operacion/base_datos.py`.
- **Tildes para el próximo re-congelado.** La nota que las anotaba no consta en el acta del re-congelado ni en #189: hay que revisar las tildes de `aplicacion/hoja/` antes del siguiente re-congelado. La referencia antigua a la línea 422 de `aplicacion/hoja.py` ya no vale, porque el archivo se partió (#189).
- **Auditoría técnica, copias y R14 y R15:** preparar las copias v2 del SQL propuesto y del documento al tutor (H01, H04 y H05) es una tarea técnica pendiente. R14 y R15 van después de defender.
- **D-1 pendiente:** la tarea 26 (TLS en la red local y cookie `Secure`) hay que probarla en la ventana real del programa. De la tarea 17 quedan fuera de `[tool.mypy] files` nueve guiones de `scripts/medicion_ia/` (los dos bancos, las dos líneas base, el diario, el extractor, la revisión de sentido, las grabaciones y el manifiesto).
- **Ventana de escritorio:** RNF-08 y RF-98 dicen «0 conexiones salientes», pero WebView2 abre conexiones a servicios de Microsoft ([bitácora V0](bitacora/2026-11-06-ventana-v0.md)). RF-98 mide la ventana, y la excepción no está declarada en el ERS. La prueba de la ventana (V5) se hace a mano en un equipo real, fuera de la CI.
- **Módulos cerca del tope de 1.000 líneas** (contados el 2026-12-25): `scripts/informe_ti001.py` (995), `api/rutas/libros.py` (994, sellado), `asistente/proveedores/gemini.py` (991) y `scripts/medicion_ia/peldano_3.py` (969). Conviene partirlos antes de su siguiente cambio.
- **Una lectura no llega a 60 líneas.** El esquema admite 60 (`asistente/cotizaciones/esquema.py:66`), pero la respuesta tiene un tope de 4.096 fichas (`TOPES`, en `asistente/cotizaciones/servicio.py`) y en ellas caben entre 14 y 17 líneas, según lo que el modelo gaste en pensar. No afecta a la corrida: el banco lleva de 2 a 6 líneas por cotización.
- **Duplicación en `core/`, para el próximo expediente:** el rearmado por grupos está en `verification/precios._con_delta` y en `budget/comparacion._revalorada`, y hay cinco copias de `_contexto` ([bitácora](bitacora/2026-12-23-nuc-e2-mypy-nucleo.md)).
- **Pruebas que fallan a veces con el equipo muy cargado** y pasan solas: `test_api_hoja_guardado`, `test_api_hoja_versiones`, `test_arranque_real`, `test_limites` y `test_misma_entrada_mismos_bytes`.
- **Front, después de medir:** el [plan del front tras medir](planes/2026-11-25-plan-front-tras-medir.md) (unos 170 hallazgos de cinco auditorías) y lo que la rama del front dejó para después: B1-11; B1-12, solo si editar una celda con 500 filas tarda más de 200 ms; el plazo «Responder antes del» en las notificaciones; el código por correo (SMTP, C9b); una familia propia para cada insumo; y los gráficos de Riesgo, Mercado histórico y Producción en oscuro.
- **Mejoras anotadas, sin fecha:**
  - «Versiones» y «Revisar» siguen sin el insumo en el rótulo del desglose (DS-75).
  - Una obra aparte para ver más movimiento en Riesgo: la reserva de la demo es pequeña, unos 74 USD, para no desequilibrar Control.
  - `patron_banda` es una heurística: lo peor que acepta es cúbico.
- **Fuera de alcance declarado** (sprint 1120b y auditoría del 2026-11-20):
  - tildes en `adapters/espacio/planos/`: el módulo entero va sin tildes;
  - carrera estrecha entre `GET /insumos` y un guardado en vuelo de Riesgo;
  - el patrón de DS-58 copiado en `aplicacion/elaboracion.py`, `aplicacion/hoja_vial.py` y `aplicacion/libro_a_la_hoja.py` (un ayudante común es mejora opcional);
  - sin cambio de código por decisión: DS-100 (C4, cerrar el diálogo de anular conteo) y DS-109 (A13, prueba de guarda);
  - sin cambio por ser falso positivo: A10, B9 y C7 de la auditoría del 2026-11-20.

**Expedientes de `core/` pendientes**, en orden:
- `crear_lista_desde_archivo` (`core/catalog/precios.py`) pierde la fila de un equipo o de una mano de obra que trae unidad, y no guarda la fecha ni la fuente de cada fila ([precios §5](bitacora/2026-11-13-e2e-precios.md)).
- `Catalogo.cargar_composicion` y la colección de precios de la lista en la misma sesión, esquivado hoy en `aplicacion/libro_a_la_hoja.py` ([libro por frentes](bitacora/2026-11-13-ola2-libro-por-frentes.md)).
- El saldo por renglón de las valuaciones: `origen_id` en `LineaValuacion` y `PartidaBase` ([re-congelado y plan §8](bitacora/2026-11-13-ola2-recongelado-y-plan.md)).
- La ola 5 del [desenredo](planes/2026-11-17-plan-desenredo.md): salir de los ciclos. Pide un `Catalogo.rendimiento_vigente` público en `core/catalog/`, que todavía no existe; hoy el criterio está en `aplicacion/elaboracion.py:287` (`es_rendimiento_vigente`).
- Los de arriba que tocan reglas selladas (`_num` y los mensajes del núcleo) esperan a un re-congelado.

**Lo siguiente técnico**
1. Sellar la corrida oficial el 2027-01-08 y correrla del 9 al 23 de enero.
2. Al terminar la corrida, la orden `medir`, que calcula las cifras de A y de B ([guía](guias/peldano-3.md)).
3. Leer los PDF en un proceso aparte, con topes de memoria y de tiempo (§4).
4. Un re-congelado con lo que espera desde §4: complejidad de `adapters/espacio/`, los 20 módulos sin mypy y las tildes.
5. Los menores de Dependabot (#237 a #245), en un lote.
6. Expedientes de `core/` de la lista de arriba, y #100 (`NUC-E1`) con el suyo antes de fusionar.
7. Etiqueta `v2.0-tesis` al cerrar el código terminado.
8. Después de defender: las versiones mayores y lo que ignora `.github/dependabot.yml`, y #178.

## 8. Auditorías en paralelo

Cuando otro agente (por ejemplo, Antigravity) audita a la vez, sus hallazgos van a `bitacora/auditoria-agy-AAAA-MM-DD.md`, y el orquestador escribe al lado el veredicto (confirmado, falso positivo o ya resuelto en una rama). Lista abierta: [auditoria-agy-2026-11-04](bitacora/auditoria-agy-2026-11-04.md), [auditoria-agy-2026-11-20](bitacora/auditoria-agy-2026-11-20.md) (Neon sobre el diff `5f910132..main`) y [auditoria-agy-2026-11-21](bitacora/auditoria-agy-2026-11-21.md) (la ola 1121, con veredicto por fila).

En la otra dirección, el orquestador le encarga trabajo a Antigravity con el subagente `silice-antigravity`, que llama a `agy -p "…" --sandbox </dev/null`, siempre en solo lectura, o directamente con el servidor MCP `antigravity` (`scripts/mcp_antigravity.py`, registrado en `.mcp.json`; herramientas `encargar_a_antigravity` y `arbitrar_rama`). Los permisos de `agy` viven fuera del repositorio.
