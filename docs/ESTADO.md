# Estado técnico del proyecto

**Actualizado:** 2026-12-21 · lo mantiene el orquestador (Claude) al fusionar un PR o cerrar una fase.

Los pendientes de Eugenio, el calendario de la tesis y las decisiones con personas viven fuera del repositorio, en el documento de Drive de Eugenio. Este archivo solo tiene el estado técnico.

Esta página es la fuente única del estado técnico actual. Los planes y la [bitácora](bitacora/) cuentan cómo se llegó aquí; si dicen otra cosa, manda esta página. Las cifras de pruebas y de requisitos no se repiten aquí: viven en su fuente ([metodologia.md §5](metodologia.md)). Lo que esta página decía hasta el 2026-12-06 está en el [estado histórico](bitacora/2026-12-06-estado-historico.md); lo que quitó la versión del 2026-12-08 queda en el historial de git de este archivo.

Las referencias «ESTADO §N» de bitácoras, CHANGELOG y comentarios de pruebas anteriores al 2026-12-08 usan la numeración vieja: búsquelas en el estado histórico.

## 1. Qué hay en `main`

`origin/main` está en `a2f82669` (2026-12-09, fusión del PR #221). Es **el programa completo**:
- la API FastAPI (`api/`) y la interfaz React (`frontend-desktop/`), en un solo proceso Uvicorn;
- los módulos Auditoría, Presupuestos y obras, y Producción;
- el instalador con huella SHA-256 firmada.

Streamlit se retiró el 2026-10-21 y el Visor 3D el 2026-10-19 ([arquitectura.md](arquitectura.md)).

Fusionado desde el 2026-12-06, de más reciente a más antiguo:

| PR | Qué trae | Unión |
|---|---|---|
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
| Etiqueta `reglas-congeladas-2026-12-07` | `e384f2b4`, publicada en GitHub | **Vigente.** Sella los archivos de reglas. Los fija `tests/unit/test_sellos_de_reglas.py` (`ETIQUETA` y `SELLOS`). Acta: [re-congelado único](bitacora/2026-12-07-recongelado-unico.md) |
| `HUELLA_DE_CORE` | `tests/unit/test_sellos_de_reglas.py` | Huella de `core/` que comprueba la prueba del sello. Cambiar `core/` exige expediente |
| Etiqueta `reglas-congeladas-2026-11-24` | `723fb7ed` | Anterior. Reemplazada por la de 2026-12-07; no se borra |
| Marca `medicion-v1` | etiqueta anotada, objeto `f4905816`, sobre `073b8202`, publicada en GitHub | Versión que se mide con personas. No cambia |
| Experimento congelado | `asistente/experimento/congelado.json` | En `main`: quinto re-congelado del 2026-12-07 ([acta](bitacora/2026-12-07-recongelado-unico.md)). En el carril de A y B: sexto re-congelado del 2026-12-17 ([acta](bitacora/2026-12-17-recongelado-capacidades-a-y-b.md), árbitro aprobado) |
| `aplicacion/hoja.py` | Ya no existe: quedó partido en `aplicacion/hoja/` (#189, tarea 4.4) | Ver el [acta del re-congelado](bitacora/2026-12-07-recongelado-unico.md) |
| Etiqueta `v1.0-tesis` | `5aa3da20`, sobre `v1.0.0` | Existente (2026-10-15). No se mueve |
| Etiqueta `v2.0-tesis` | — | **No existe.** Se pone al cerrar el código terminado |

## 3. PR y ramas

Comprobado el 2026-12-17 a las 14:58 (hora de Caracas), con `gh pr list --state open` (Dependabot abre PR nuevos cada
semana: para el estado al día, vuelva a correr ese comando). Abiertos, además de los de Dependabot (#237 a #245): #231 a #236 y #100 (abajo).
El 2026-12-09 estaban abiertos #178 y #100. #213 se fusionó el 2026-12-08, y #205, #210, #211
y #212, que solo cambiaban `requirements.txt`, se cerraron sin fusionar. Los lotes de mypy se fusionaron: 12 (#223, `api/`), 13A (#224) y 13B (`aplicacion/`).

| PR | Qué trae | Estado |
|---|---|---|
| #231 `feature/pulido-borde-numerico` (`f709df62`) | Lote 17: pulido del borde numérico y del front (N1, N2, N3, F1, F3) | CI en verde; espera la fusión |
| #232 `feature/pulido-antes-de-gemini` (`ea93c105`) | Lote 16: pulido de seguridad antes de Gemini (A1, A2, A4, A6, A9) | CI en verde; va antes que el carril de las capacidades, que lo contiene |
| #233 `docs/cronograma-enero` (`524f7521`) | Enmienda del plan del 2026-12-12: todo terminado el 31 de enero | CI en verde; espera la fusión |
| #234, #235 y #236 (`feature/capacidad-a-t1`, `-t2`, `-t4`) | T1, T2 y T4 de la capacidad A, cada una con su PR | CI en verde (#236 por `workflow_dispatch`); también están en el carril de abajo |
| #178 (react 19.3.1 y @types/react) | Actualiza React y los tipos de React en `frontend-desktop/` | Pospuesto: falla la interfaz en la CI tras el rebase |
| #100 `feature/nucleo-alias-ton-litro` (`dd70dfa1`) | Alias «ton» → `t` y «lt»/«litro» → `l` en `core/contracts/unidades.py` (expediente NUC-E1, [bitácora](bitacora/2026-10-sf-expedientes.md)) | En conflicto con `main`; su CI del 2026-11-04 falló. Cambia `core/` y la huella del experimento: hay que ponerlo al día con su expediente antes de fusionar |

**Dependabot, 2026-12-08:**
- Fusionados: #168, #174 y #177 (menores), y #193 (la configuración que deja fuera las mayores y el motor de similitud hasta la defensa).
- Cerrados sin fusionar: #167, #169, #170, #171, #172, #173, #175, #176 y #179. Las mayores se retoman después de defender. #175 (huggingface-hub) y #179 (sentence-transformers) tocan la similitud de partidas.
- Abiertos por Dependabot justo después de #193 y cerrados el mismo día: #194 (@carbon/styles) y #195 (@carbon/colors), que cambian la interfaz que se medirá con personas; #198 (httpx2, solo pruebas, reescribe `uv.lock` con `revision = 5`); #199 (triton) y #201 (nvidia-cublas), de GPU y solo Linux, que Dependabot cambiaba en `requirements.txt` sin `uv.lock`; #200 (narwhals); y #202 (anthropic, el SDK del proveedor de IA del asistente). #203 los añade a la regla hasta la defensa.
- Por la tarde: fusionados #197, #208, #209, #207 y #206, cada uno puesto al día con `main` y con su CI en verde antes de fusionar (#206 se rehízo con `@dependabot recreate` porque chocaba en `package-lock.json`). #205 (cuda-bindings), #210 (streamlit), #211 (numpy) y #212 (annotated-doc) solo tocaban `requirements.txt`, que ya no existe: se cierran sin fusionar.

`.worktrees/` y `.claude/worktrees/` son copias de ramas de trabajo; no describen el programa actual ([AGENTS.md](../AGENTS.md)).

### Ramas

| Rama | Qué trae | Estado técnico |
|---|---|---|
| `feature/capacidad-a-carril` (`a05412f8`; `.worktrees/sf` sigue en `carril-integra`, `3c9dd8b7`, para el peldaño 1) | Las capacidades A (T1 a T12) y B (T0 a T10, sin la corrida real), con tres revisiones de seguridad y una de diseño; los mensajes sin «IA»; el ERS con los nombres reales de las pruebas; el guion del peldaño 1 ([guía](guias/peldano-1.md)) | Sexto re-congelado hecho el 2026-12-17 ([acta](bitacora/2026-12-17-recongelado-capacidades-a-y-b.md)). Suite completa en verde, salvo dos pruebas de arranque de servidor real que fallan bajo carga y pasan solas. PR en borrador; contiene #232 y #234 a #236. Detalle en la [bitácora del carril](bitacora/2026-12-12-carril-capacidad-a.md) |
| `feature/capacidad-b-t10` y `feature/capacidad-b-t10-g7` | T10 de B sin red: «Ver qué se enviaría» (RF-240), el turno 2 con Gemini y la guarda que rehace lo enviado desde el caso construido (dos pasadas de seguridad y una de diseño) | Contenidas en el carril |
| `archivo/b1-11-intento` (`f13ad7f1`) | El intento de B1-11 de Gemini, que no quedó en verde (tarea T11 del plan de cierre del front) | No está contenida en `main` ni en `feature/deuda-d1`. No se fusiona; su trabajo no está en otra rama |
| `feature/deuda-d1` (`9e1f4b9e`; solo local, contiene la unión `788a07ad`) | D-1 unida, con los índices de `instalacion.db` | Contenida en `main` (#183, `1075e179`) |
| `feature/auditoria-nucleo` | El carril del núcleo; estuvo en `.worktrees/sf` | Contenida en `main` (#189, `f8230f70`). Hoy no es la rama de ningún worktree |
| `feature/etapa2-especificaciones` (solo local) | Especificaciones A y B, el plan de D-1, las enmiendas del ERS y los expedientes de la auditoría técnica | Contenida en `main` (#165, `3e41b178`) |
| `feature/auditoria-tutor-ci` (`dc9e4ab5`; solo local) | R8 (Actions fijadas por SHA y vigilancia de dependencias) y la CI de R13 | Contenida en `main` (#166, `5197bb16`) |

**Worktrees:**
- `.worktrees/sf`: hoy en `carril-integra`, la copia local de `feature/capacidad-a-carril`.
- `.worktrees/tanda`: hoy en `feature/capacidad-b-t10`.
- Los datos de los worktrees retirados el 2026-12-02 están fuera del repositorio, en una carpeta local.

**Ramas contenidas en `main`** (su trabajo está en `main`; se pueden borrar sin perder nada):
- **En `main` (10):** `docs/plan-f6`, `feature/f6-t7-cartera`, `feature/integracion-fases`, `feature/lector-topes`, `feature/manual-f4`, `feature/tanda-2026-11-12`, `feature/tanda-detalles`, `feature/ventana-v4`, `feature/vial-16c` y `fix/ventana-arbitro`.
- **En `feature/deuda-d1` y en `main` (8):** `feature/deuda-d1-calidad`, `feature/deuda-d1-cifras`, `feature/deuda-d1-datos`, `feature/deuda-d1-errores`, `feature/deuda-d1-front`, `feature/deuda-d1-frontera`, `feature/deuda-d1-membresia` y `feature/deuda-d1-seguridad`.
- **En `main` con su PR (4):** `feature/deuda-d1` (#183), `feature/auditoria-nucleo` (#189), `feature/etapa2-especificaciones` (#165) y `feature/auditoria-tutor-ci` (#166).

## 4. Trabajo técnico en curso

- **Mutación:** pasadas 1 y 2 en `core/costing/` y `core/verification/` cerradas en #192 (§5).
- **Validación, ronda 3:** los lotes 4 a 11 están fusionados (#214 a #221). Quedan:
  - **Lote 12** (#223): `api/` entero en mypy estricto; solo queda fuera `api.rutas.libros`, sellado (y `openpyxl`, sin tipos). La guardia `tests/unit/test_mypy_estricto.py` compara todos los overrides con una lista cerrada que solo se achica.
  - **Lotes 13A (#224) y 13B:** `aplicacion/` entero en mypy estricto (271 archivos con `api/` y `seguridad/`). Excepciones vigiladas por `tests/unit/test_mypy_estricto.py`: los sellados de `aplicacion/hoja/` (`trabajo`, `espacio`, `versiones`, `elaborar`, `plan`) y los congelados de `aplicacion/composicion/` (`ayudas`, `tablas`, `guardado`) hasta el re-congelado; y `openpyxl`, `reportlab`, `defusedxml` y `pandas`, sin tipos, hasta añadir sus paquetes de tipos al grupo `dev`.
  - **mypy estricto pendiente:** `core/`: 154 errores en 25 archivos, con el expediente NUC-E2 (`docs/expedientes/2026-12-18-expediente-mypy-nucleo.md`), que Eugenio aprobó para antes del sello. `asistente/` ya entró entero (PR #250), con 11 congelados en una lista cerrada.
  - **Complejidad fuera de `adapters/espacio/`:** lo que falta, por encima de 10, está en `operacion/lanzador.py`, y `adapters/espacio/` espera al próximo re-congelado (§7).
- **Trazabilidad:** RF-226 a RF-242 tienen fila en el plan de pruebas en el carril; `RF_SIN_PRUEBA` queda vacía.
- **Capacidades A (cotizaciones) y B (sentido de los APU):** especificaciones aprobadas en `docs/especificaciones/` ([A](especificaciones/2026-12-02-capacidad-a-design.md), [B](especificaciones/2026-12-02-capacidad-b-design.md)). Construidas en el carril `feature/capacidad-a-carril` (§3): A y B enteras en código; falta solo la corrida real (peldaños 1 a 3), que corre Eugenio con su clave. Con D2 = «No» (2026-12-12) nada de la empresa sale a la nube: Gemini solo recibe casos construidos. Tocan nueve archivos de `archivos_del_auditor`, que entraron en el sexto re-congelado del 2026-12-17. Si el peldaño 1 obliga a tocar uno congelado (la tarifa de Gemini, la lista blanca de B o la cota del puerto), hace falta otra acta antes del peldaño 3.
- **Front:** reabierto solo para las pantallas de A y B y la de miembros. El resto del plan del front está en §7.
- **Corrida con la API real:** es el último paso, en la capa gratuita de Gemini. Diseño en [corrida-api-design](especificaciones/2026-12-02-corrida-api-design.md). Al 2026-12-21:
  - **Modelo: Gemini Helium (`gemini-helium`)**, decidido por Eugenio el 2026-12-21 (PR #252; [bitácora](bitacora/2026-12-21-modelo-helium.md)). Sucede a Hydrogen, que respondió 503 a las 6 peticiones del primer intento del peldaño 1. Toca `asistente/precios_ia.json`, que está congelado: `test_experimento_congelado_vigente` queda en rojo hasta el **séptimo re-congelado**.
  - **Séptimo re-congelado:** una sola acta, con su árbitro, antes del sello del 2027-01-08. Lleva Helium, F9 (la cota cuenta los adjuntos en base64 y niega las PNG de más de ~34 KB; se pasa a la cuenta por imagen y por página que publica Google) y lo que obligue a cambiar el peldaño 1. F9 se construye después del informe del peldaño 1.
  - **Peldaño 1** ([guía](guias/peldano-1.md)): A (3 cotizaciones) y, desde F11, B (`LIB-01`, como mucho 2 turnos; PR #253, con revisión de seguridad independiente). Lo corre Eugenio desde `.worktrees/sf`.
  - **Peldaño 3**, la corrida oficial del 9 al 23 de enero: la orden está en el PR #251 ([guía](guias/peldano-3.md)). F7(b), decidido sin consulta y anotado en el diseño: una falla técnica cuenta como máximo una vez por clave y por día de 24 horas. Google descuenta del cupo diario también las peticiones fallidas, y el cliente ya las cuenta (`asistente/proveedores/gemini.py:796`).
  - **F12:** las métricas de la §3.5 que faltaban en el JSON de A (PR #254).
  - **Cadena de PR en borrador:** #247 (carril) ← #250 ← #251 ← #252 ← #253 ← #254. Se fusiona en ese orden.
  - **Deudas que esperan al fin de la corrida oficial (2027-01-23):** la complejidad de `adapters/espacio`, mypy de `aplicacion/composicion`, las tildes, `_num` de `core` y la copia de `destinos.py`.
- **Hallazgos H01 a H22** de la auditoría técnica: su estado al 2026-12-09 está en la [bitácora del cierre](bitacora/2026-12-09-cierre-hallazgos-tutor.md). Ninguno queda vigente sin razón: H08 pasa a después de defender, H20 queda declarado por diseño, CodeQL (H12) está activo sin bloquear y H21 quitó las pausas de reloj (#229).
- **Pruebas de navegador (e2e):** sin fecha.

## 5. Trinquetes y metas técnicas

| Meta | Hoy (2026-12-09) | Objetivo | Dónde se vigila |
|---|---|---|---|
| Requisitos sin fila de trazabilidad (`RF_SIN_PRUEBA`) | 17 (eran 31 antes de #216 y 87 antes de #185) | 0 | `tests/unit/test_arquitectura.py:2216` |
| Funciones con complejidad ciclomática mayor que 10 | 40 en `main`. **Cumplida**: 40 o menos y ninguna del producto por encima de 20 (`arrancar` bajó de 29 en #214). Línea base del trinquete actualizada al cerrar la ronda 3 (60 entradas → 40) | 40 o menos; ninguna del producto por encima de 20 | `scripts/trinquete_complejidad.json` |
| Módulos del producto de más de 1.000 líneas (`MODULOS_GRANDES`) | 0: el diccionario está vacío. **Cumplida** (9 antes de #215, que lo bajó a 8; #220 a 4 y #221 a 0) | 0 | `tests/unit/test_arquitectura.py:1784` |
| Rutas que llegan al núcleo profundo (`NUCLEO_PROFUNDO_EN_RUTAS`) | 0. **Cumplida** (eran 21 antes de #218) | 0 | `tests/unit/test_arquitectura.py:1085` |
| mypy estricto (`[tool.mypy] files`) | `aplicacion` (#224 y 13B), `api` (#223) y `seguridad`, con las excepciones selladas, congeladas y de librerías sin tipos de §4 | `core/`, `aplicacion/`, `api/`, `seguridad/` y `asistente/` | `pyproject.toml` |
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
- El informe de mutación y sus registros viven fuera del repositorio, en una carpeta local. El repositorio solo guarda las pruebas.

## 6. Reglas de trabajo de los agentes

- **`core/` no cambia sin expediente** ([AGENTS.md](../AGENTS.md)). `scripts/guardia_nucleo.py` lo vigila en la CI. La regla de hookify `.claude/hookify.bloquear-core-sin-expediente.local.md` está encendida, y también sus copias de `.worktrees/sf` y `.worktrees/tanda`.
- **Guardia del núcleo** (`scripts/meta_alpha.py`, `_ramas_adaptador`): cuenta como incorporación de un dominio solo la creación de `adapters/<X>/` o `ml/<X>/`. `NORMAS.md:168` nombra solo `adapters/<dominio>/` como alta de dominio; la guardia cuenta también `ml/<X>/`, según su docstring. Ese límite está en el docstring: un dominio troceado en PR sucesivos lo cubre la revisión humana.
- **Archivos sellados** por `reglas-congeladas-2026-12-07` no cambian. Lo comprueba `tests/unit/test_sellos_de_reglas.py`. Cambiarlos exige acta y un re-congelado único. `medicion-v1` no cambia.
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
- **Reloj único** (H07; lote 15, rama `feature/reloj-unico`). Desde el lote 15, el día del producto fuera de `core/` sale del reloj de Caracas: `reloj.ahora().date()` en `aplicacion/`, `fusion/`, `start.py` y los scripts que alimentan al producto, y `api.sesion_web.ahora().date()` en las rutas, que no importan `core.reloj` (`test_las_rutas_no_entran_al_nucleo_por_dentro`). Un equipo fuera de UTC−4 ya no da otro día en las horas en que su desfase cruza la medianoche de Caracas. `tests/unit/test_reloj.py` vigila `date.today()` y `datetime.now()` sin zona, y sus listas `PENDIENTES` y `PENDIENTES_DEL_NUCLEO` solo se achican. Queda:
  - `core/catalog/repositorio.py:107`, `:133` y `:143` (`date.today()`): requieren expediente de `core/` (AUD-E2, H07).
  - `operacion/primer_arranque.py:93` y `:106`, `operacion/eventos_perdidos.py:162`, `operacion/lanzador.py:521`, `operacion/respaldo.py:207` y `:446` (`datetime.now()`): `operacion -> core` no está en la matriz de dependencias. Necesitan una decisión: abrir esa arista o pasar la hora desde quien llama.
  - `produccion/inventario.py:64` y `:330`: RT-7, `produccion/` no importa `core`. La API ya le pasa el día de Caracas al registrar un conteo (`hoy`). El `registrado` de las entradas, los despachos, los conteos y la báscula sigue tomando la hora del equipo.
  - `instalador/auditar.py:150` y `:155`: `instalador -> core` no está en la matriz. Corre en la CI al empaquetar, no en el producto.
  - Scripts declarados: `scripts/medir_arranque.py:127` (medición local), `scripts/medir_auditoria_libro.py:699` (sellado en `SELLOS`) y `scripts/respaldo_local.py:205` (autónomo, sin el paquete del proyecto).
- **AUD-E4, huella de hallazgos** (`aplicacion/huella_hallazgo.py`, en `main` desde #189). Tiene colisiones conocidas: dos insumos de R11 o R12 usados por las mismas partidas, un insumo con varios R12 en la misma versión, insumos sin partidas, y el aviso de tolerancia de `BalanceVolumetrico`. Las dos primeras están fijadas por `tests/integration/test_huella_hallazgo.py`; la del aviso no. Corregirlo toca `core/verification/`, así que hace falta un expediente nuevo antes de construir P2.
- **AUD-E6, rebanada 2** (PRAGMA de SQLite): unos 192 archivos cambiarían de import. Queda después de la rebanada 3 (repositorios).
- **Mensajes del núcleo:** `_num` de `core/verification/reglas.py` escribe R1 con punto decimal, y R6 y otros mensajes van sin tildes. Están en reglas selladas: esperan a un re-congelado con expediente.
- **Obtener el motor con la carpeta borrada.** Si la carpeta de la empresa se borra con el servidor encendido, `obtener_motor` (`api/dependencias.py:136`) llama a `preparar_base` (`operacion/base_datos.py:501`), que la prepara en su sitio; la cartera la omite unos segundos (riesgo bajo; T6 del cierre del front). El arreglo de raíz es crearla en un temporal y renombrarla, en `operacion/base_datos.py`.
- **Tildes para el próximo re-congelado.** La nota que las anotaba no consta en el acta del re-congelado ni en #189: hay que revisar las tildes de `aplicacion/hoja/` antes del siguiente re-congelado. La referencia antigua a la línea 422 de `aplicacion/hoja.py` ya no vale, porque el archivo se partió (#189).
- **Auditoría técnica, copias y R14 y R15:** preparar las copias v2 del SQL propuesto y del documento al tutor (H01, H04 y H05) es una tarea técnica pendiente. R14 y R15 van después de defender.
- **D-1 pendiente:** la tarea 26 (TLS en la red local y cookie `Secure`) hay que probarla en la ventana real del programa. La tarea 17 está en parte: `scripts/medicion_ia` sigue fuera de `[tool.mypy] files`.
- **Ventana de escritorio:** RNF-08 y RF-98 dicen «0 conexiones salientes», pero WebView2 abre conexiones a servicios de Microsoft ([bitácora V0](bitacora/2026-11-06-ventana-v0.md)). RF-98 mide la ventana, y la excepción no está declarada en el ERS. La prueba de la ventana (V5) se hace a mano en un equipo real, fuera de la CI.
- **`aplicacion/revision.py`:** 999 líneas (comprobado el 2026-12-09, sin cambios). La guardia tiene tope en 1.000; conviene partirlo antes del siguiente cambio.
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
- La ola 5 del desenredo: salir de los ciclos con `Catalogo.rendimiento_vigente`.
- Los de arriba que tocan reglas selladas (`_num` y los mensajes del núcleo) esperan a un re-congelado.

**Lo siguiente técnico**
1. mypy estricto de `core/` (160 errores, con expediente) y de `asistente/` (junto con las capacidades A y B).
2. Llevar a 0 los 17 requisitos sin prueba (RF-226 a RF-242, al construirse la cadena con IA).
3. H01 a H22 de la auditoría técnica, y el informe ISO/IEC 25010 con la evidencia de cada característica.
4. Construir las capacidades A y B, con sus pantallas.
5. Corrida con la API real, al final, con el tope de gasto de su diseño.
6. Expedientes de `core/` de la lista de arriba, y #100 (`NUC-E1`) con el suyo antes de fusionar. Complejidad de `adapters/espacio/` en el próximo re-congelado.
7. Etiqueta `v2.0-tesis` al cerrar el código terminado.
8. Dependabot: #178 cuando la CI de la interfaz pase; las mayores y lo que ignora `.github/dependabot.yml`, después de defender.

## 8. Auditorías en paralelo

Cuando otro agente (por ejemplo, Antigravity) audita a la vez, sus hallazgos van a `bitacora/auditoria-agy-AAAA-MM-DD.md`, y el orquestador escribe al lado el veredicto (confirmado, falso positivo o ya resuelto en una rama). Lista abierta: [auditoria-agy-2026-11-04](bitacora/auditoria-agy-2026-11-04.md), [auditoria-agy-2026-11-20](bitacora/auditoria-agy-2026-11-20.md) (Neon sobre el diff `5f910132..main`) y [auditoria-agy-2026-11-21](bitacora/auditoria-agy-2026-11-21.md) (la ola 1121, con veredicto por fila).

En la otra dirección, el orquestador le encarga trabajo a Antigravity con el subagente `silice-antigravity`, que llama a `agy -p "…" --sandbox </dev/null`, siempre en solo lectura, o directamente con el servidor MCP `antigravity` (`scripts/mcp_antigravity.py`, registrado en `.mcp.json`; herramientas `encargar_a_antigravity` y `arbitrar_rama`). Los permisos de `agy` viven fuera del repositorio.
