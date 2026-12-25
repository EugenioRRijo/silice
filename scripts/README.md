# Scripts

Cada archivo `.py` de esta carpeta tiene su fila aquí, salvo `__init__.py`, que es el paquete y se
documenta en su propio docstring. Lo vigila `tests/unit/test_scripts_documentados.py` (INV‑051).
Se ejecutan desde la raíz del repositorio con `uv run python scripts/<nombre>.py`, salvo los que
piden algo más: `--with pymupdf` (`extraer_maprex.py`, `extraer_arenaza.py`) o el extra `civil`
(`generar_tanquilla_ifc.py`, `uv sync --extra civil`). El detalle de sus opciones está en el
docstring de cada uno.

## Siembra de bases SQLite

`--db <ruta>` elige otra base y `--reiniciar` borra el esquema antes de recrearlo. Sobre la ruta
por defecto, `--reiniciar` exige además `--confirmar` (INV‑050), también si esa ruta se
escribe con `--db`; con `--db` hacia otra ruta basta `--reiniciar`.

| Script | Qué hace | Sesión o dominio |
|---|---|---|
| `seed.py` | carga la línea base (`tests/fixtures/apu_linea_base.py`) en `data/apu.db` para reproducir el presupuesto completo; define `RUTA_POR_DEFECTO`, la ruta de trabajo que importan los demás | I0.4 · civil |
| `seed_demo.py` | en una sola orden: línea base, las tres partidas `DEMO-*` del caso didáctico de Sílice y el presupuesto `DEMO-001` guardado con su informe | P4.2 · prototipo |
| `seed_industrial.py` | catálogo de mantenimiento industrial en `data/apu_industrial.db` y su presupuesto `MNT-001` | M2.2 · industrial |
| `seed_sistemas.py` | catálogo de sistemas (puntos de función) en `data/apu_sistemas.db` y su presupuesto `SIS-001` | M3.2 · sistemas |
| `seed_telecom.py` | catálogo telecom (ARENAZA) en `data/apu_telecom.db` y la reproducción de sus dos presupuestos | M1.2 · telecom |
| `seed_of001.py` | la oficina OF‑001 con su espacio y la versión `001` en `data/prueba_sf.db`, la base propia de CP‑08 a CP‑11 del guion; se niega a escribir en `data/apu.db` y exige `--reiniciar` si el archivo existe | SF · integración |

## Datos derivados de las fuentes

| Script | Qué hace | Sesión o dominio |
|---|---|---|
| `extraer_maprex.py` | extrae de los tres listados MaPreX de julio de 2026 las referencias de precios por dominio en `data/precios/maprex_2026-07/` (necesita `--with pymupdf`) | M0.2 · todos |
| `lista_maprex_usd.py` | deriva, de las cuatro referencias MaPreX por dominio, la lista de precios en el formato canónico de UC‑02 (`tipo,insumo,unidad,precio`) | UC‑02 · todos |
| `lista_maprex_bs.py` | deriva la lista MaPreX en Bs (`precio`, `fecha`, `fuente`, `referencia`) copiando `precio_bs` tal cual, referencia de R11 (S1 §6.2) | S1 · todos |
| `extraer_arenaza.py` | genera y verifica contra los PDF los dos CSV de presupuestos ARENAZA en `data/telecom/fuentes/` (necesita `--with pymupdf`) | M1.1 · telecom |
| `derivar_listas_telecom.py` | deriva las dos listas de precios canónicas de UC‑02 del dominio telecom (ARENAZA y MaPreX) | M1.3 · telecom |
| `generar_tanquilla_ifc.py` | genera `data/samples/tanquilla.ifc`, el modelo IFC de muestra de la compuerta G1 (necesita el extra `civil`) | I3.1 · civil |
| `dibujar_of001_dxf.py` | dibuja `tests/fixtures/planos/of001.dxf` entidad por entidad con `ezdxf` desde las tablas de las memorias de cálculo de OF‑001 (nunca desde la hoja manual); necesita el extra `planos` | RF‑50 · SF5 |

## Simulación y medición

| Script | Qué hace | Sesión o dominio |
|---|---|---|
| `simular_lista.py` | lista de precios determinista (por semilla) a partir de la vigente del catálogo, para pruebas de UC‑02 | UC‑02 |
| `simular_corpus.py` | corpus simulado y determinista de composiciones APU | P4.3 · prototipo |
| `generar_hoja_prueba.py` | generador determinista de puntos (`generar_items`) y composiciones simples para medir la hoja | RNF‑11 · SF0 |
| `medir_rnf11.py` | mide RNF‑11: la hoja del proyecto con 500 puntos del generador, en `aplicacion.hoja`, sin interfaz, desde aplicar una edición hasta tener presupuesto, informe y punto de equilibrio sin persistir (una corrida de calentamiento y la mediana de cinco); **solo registra** la cifra en `scripts/_salida_rnf11.json`, de donde la lee la meta S9 | RNF‑11 · SF3 |
| `medir_rnf15.py` | mide RNF‑15: registrar una valuación y calcular el control, y calcular las opciones de recuperación, sobre la obra de 500 partidas, 52 períodos y 26 valuaciones del generador (mediana de 5 corridas, límite de 2 s en cada trabajo); solo registra en `scripts/_salida_rnf15.json` | RNF‑15 · Sílice 0.7.0 |
| `medir_arranque.py` | mide RNF‑19: del acceso directo a la salud 200 de `/_stcore/health` (una corrida de calentamiento y la mediana de cinco, umbral de 20 s) con datos temporales y un puerto libre; solo registra en `scripts/_salida_arranque.json` | RNF‑19 · Sílice 1.0.0 |
| `medir_rnf03.py` | mide RNF‑03: el tiempo del recálculo masivo de UC‑02 con N partidas en SQLite local | RNF‑03 |
| `generar_obra_control.py` | obra determinista de control (partidas, plan, línea base y valuaciones por período) para medir RNF‑15 (500 partidas, 52 períodos, 26 valuaciones) | RNF‑15 · Sílice 0.7.0 |
| `probar_precios_maprex.py` | prueba los casos didácticos con precios de referencia publicados (MaPreX de julio de 2026 y tabulador CIV): cobertura del listado MaPreX en USD, revaloración del presupuesto 001 civil y de TC‑001/TC‑002, comprobación de MNT‑001 y SIS‑001; siempre en un directorio temporal, sin `--db` (con el extra `ml`, que instala `uv sync --all-extras`, marca los precios atípicos; sin él corre igual y lo declara) | C6 · todos |
| `probar_precios_maprex_derivacion.py` | la derivación de la lista civil desde `referencia_civil.csv` y el contraste de equipos de la prueba MaPreX, con sus constantes de vigencia y motivos; no siembra ninguna base; `probar_precios_maprex.py` la reexporta (partida el 2026-12-09, lote 11 de validación) | C6 · todos |
| `probar_precios_maprex_informe.py` | el informe en markdown de la prueba MaPreX (cobertura, derivación, insumos, comparativo, hallazgos, atípicos, equipos, revaloración y salvedades); solo da formato; `probar_precios_maprex.py` lo reexporta (partido el 2026-12-09, lote 11 de validación) | C6 · todos |
| `recorrido_ux_playwright.py` | recorre con Playwright todas las rutas de la interfaz a dos anchos y como cada rol, sobre una carpeta de datos temporal con la demostración ficticia: captura, un solo h1, desplazamiento horizontal, errores de consola y de red y el flujo de subir y auditar un presupuesto; solo registra en la carpeta de salida (necesita `--with playwright`; se ajusta al marco nuevo en F7) | UX · migración del front |
| `recorrido_carga.py` | la capa medida del recorrido: detector de controles sin nombre accesible y, con `--medir-carga`, los controles a la vista por pantalla y si el h1 y el botón principal entran en la primera vista a 1366 × 768; escribe `carga_<rol>.md` para una persona, no bloquea la CI | UX · norma de interfaz |
| `recorrido_marco.py` | la capa del recorrido que conoce el marco del front: lee `rutas.ts`, `espacios.ts`, `secciones.ts` y `herramientas.ts`, arma el mapa del marco, la ruta canónica de cada pantalla y el camino para llegar a ella como una persona; `recorrido_ux_playwright.py` la reexporta (partida el 2026-11-27) | UX · recorrido funcional |
| `recorrido_navegador.py` | la capa del recorrido que maneja el navegador y el servidor: constantes, servidor local con su base sembrada, Chromium, axe, la entrada con una cuenta, los scripts JS de medida y de la API y la escucha de consola y red; `recorrido_ux_playwright.py` la reexporta (partida el 2026-12-09, lote 11 de validación) | UX · recorrido funcional |
| `recorrido_medicion.py` | la capa del recorrido que mide: la pantalla cargada, la oferta del marco, los umbrales de las barras por lugar y el visor de la hoja; `recorrido_ux_playwright.py` la reexporta (partida el 2026-12-09, lote 11 de validación) | UX · recorrido funcional |
| `recorrido_funcional.py` | la capa del recorrido que actúa: el flujo de la empresa de hoy y el modo funcional (BS-F) con sus pasos y esperas leídos de `recorrido_funcional.toml`; `recorrido_ux_playwright.py` la reexporta (partida el 2026-12-09, lote 11 de validación) | UX · recorrido funcional |
| `verificar_version.py` | compara la etiqueta de git (`v` + SemVer) con la versión de `pyproject.toml` normalizada a PEP 440 y puede imprimir la versión en SemVer o la del parche siguiente (`--imprimir`) | RF‑99 · S5 |
| `sensibilidad_umbrales.py` | barre en ±50 % los umbrales viales marcados `SUPUESTO_DECLARADO` (`aplicacion/sensibilidad_umbrales.py`) sobre `data/samples/vial/via_ficticia.csv` con desvíos ficticios e imprime la tabla Markdown con coma decimal | plan no circular · Fase 1 |
| `tasa_no_interpretable.py` | recorre una carpeta de `.xlsx` fuera del repositorio, audita cada libro con `procesar_libro` y reporta las tasas de auditados, rechazados por la guardia y no interpretables con motivos normalizados (sin nombres ni montos) | plan no circular · Fase 1 |

## Artefactos reproducibles

La CI los regenera y los compara con `git diff --exit-code`.

| Script | Qué hace | Sesión o dominio |
|---|---|---|
| `exportar_openapi.py` | exporta el esquema OpenAPI de la aplicación FastAPI a `docs/api.json` | F.1 · api |
| `generar_resultados_ml.py` | genera `docs/resultados_ml.md`: compuerta G2 y métricas del módulo predictivo (RF‑28) | I6.3 y M4.1 · ml |

## Caso TI-001 e informes en PDF

Caso construido de redes de computación (laptops HP, cableado Cat 6, canalización EMT y servidor en
rack), con datos en `tests/fixtures/caso_ti001.py` y cantidades en
`data/samples/telecom/topologia_ti001.csv`. Los dos generadores de PDF necesitan el extra `informes`
(`uv run --extra informes python scripts/<nombre>.py --salida <ruta>.pdf`).

| Script | Qué hace | Sesión o dominio |
|---|---|---|
| `analisis_ti001.py` | recálculo independiente del PU, pruebas de control con errores sembrados, sensibilidad y punto de equilibrio del caso; sin argumentos imprime el resumen | caso TI-001 · telecom |
| `informe_ti001.py` | PDF del caso: APU, presupuesto, plan, curva, punto de equilibrio, auditoría del presupuesto y del programa (extra `informes`) | caso TI-001 · telecom |
| `informe_ti001_graficas.py` | las gráficas, la paleta y el formato de cifras (coma decimal) del informe del caso TI-001; `informe_ti001.py` las pide con los datos de cada sección (partida el 2026-12-08, ronda 3 de validación) | caso TI-001 · telecom |
| `auditoria_ti001.py` | datos de la auditoría técnica del programa del 30/09/2026 que muestra la sección 2 del informe (instantánea fechada) | caso TI-001 · todos |
| `glosario_presupuestos.py` | PDF con el glosario de siglas, las fuentes de cada dato y la guía para presupuestar una red (extra `informes`) | caso TI-001 · telecom |

## Libros de la empresa (Sílice 1.5)

Los libros reales son confidenciales y no entran al repositorio (`docs/auditoria/` y
`data/confidencial/` están ignorados; la meta D4 de `meta_datos.py` lo vigila). Estos scripts se
corren **a mano**, en el equipo que tiene los libros; ninguno corre en la CI.

| Script | Qué hace | Sesión o dominio |
|---|---|---|
| `anonimizar_libro.py` | copia anonimizada de un libro real `.xlsx`: descubre en la PORTADA cliente, contratista, ubicación, firmas y RIF y los sustituye en celdas, fórmulas, comentarios, encabezados, validaciones y propiedades; trabaja sobre el ZIP/XML y conserva los valores guardados; sustituye las imágenes (logos) por un PNG neutro y quita hipervínculos, vínculos externos (con su ruta de red), listas literales de validación y vínculos externos; relee la salida y la borra si sobrevive algún dato | 1.5 · V‑D3 |
| `anonimizar_base.py` | las constantes, los patrones, los escapes de XML y el `Dato` descubierto que comparten el anonimizador y su verificación; no lee ni escribe libros; `anonimizar_libro.py` los reexporta (partida el 2026-12-09, lote 11 de validación) | 1.5 · V‑D3 |
| `anonimizar_verificacion.py` | la verificación del anonimizador: relee la SALIDA (XML crudo y binarios) y cuenta lo que sobrevive de cada dato, de lo que se quita y de las relaciones rotas; `anonimizar_libro.py` la reexporta (partida el 2026-12-09, lote 11 de validación) | 1.5 · V‑D3 |
| `fusion_verificar.py` | aceptación de la 1.5 sobre los libros reales locales: hallazgos esperados por libro (causas raíz H1‑H18), P.U. y totales de Sílice, libro devuelto reabierto con openpyxl y L10 de los PDF simples; metas `OK`/`FALLA` sin nombres reales en la salida | 1.5 · spec §7 |
| `fusion_verificar_formulas.py` | las ramas que una fórmula de Excel puede devolver (IF, IFERROR, IFNA, CHOOSE, IFS y SWITCH), sin evaluar nada; la usa `fusion_verificar.py` (partida el 2026-12-08, ronda 3 de validación) | 1.5 · spec §7 |
| `fusion_verificar_base.py` | la base de `fusion_verificar.py`: tolerancias, valores documentados de las causas raíz, totales de cada libro, identificación de libros y PDF, expectativas, ayudantes de hallazgos y oráculos que leen el libro recibido con openpyxl; no evalúa ninguna meta; `fusion_verificar.py` la reexporta (partida el 2026-12-09, lote 11 de validación) | 1.5 · spec §7 |
| `fusion_verificar_comprobaciones.py` | las comprobaciones de fondo de `fusion_verificar.py`: la evaluación de un libro y las metas L, F y C contra lo documentado; `fusion_verificar.py` la reexporta (partida el 2026-12-09, lote 11 de validación) | 1.5 · spec §7 |
| `fusion_verificar_devolucion.py` | las comprobaciones de la devolución de `fusion_verificar.py`: reabre, sin referencias rotas ni INDIRECT ni vínculos, valores guardados y nombres de totales conservados y conjunto de hallazgos esperado; `fusion_verificar.py` la reexporta (partida el 2026-12-09, lote 11 de validación) | 1.5 · spec §7 |

## Guardias de la CI

| Script | Qué hace | Sesión o dominio |
|---|---|---|
| `guardia_nucleo.py` | la hipótesis central sobre `<base>..HEAD`: falla si un commit toca `core/` junto a `adapters/` o `ml/`, o si una rama fusionada que incorpora un dominio cambia `core/` | CI |
| `verificar_omitidas.py` | falla si el JUnit de pytest trae alguna prueba omitida | CI |
| `trinquete_complejidad.py` | mide la complejidad C901 con ruff (umbral 10) y falla si aparece una función nueva por encima o una existente empeora frente a `trinquete_complejidad.json`; `--actualizar` reescribe la base solo para bajar | CI · D-1, tarea 16 |
| `descargar_modelo.py` | descarga una vez el modelo de similitud a la caché de Hugging Face; la suite corre sin red (`HF_HUB_OFFLINE=1`) y la CI lo corre antes de pytest | CI · RV‑17 |

## Metas de sprint

Cada una audita las metas de su sprint (`OK`/`FALLA`/`PENDIENTE`); una fase se cruza con
`--hasta <fase>` donde el script lo admite (NORMAS.md §3).

| Script | Qué hace | Sesión o dominio |
|---|---|---|
| `meta_alpha.py` | corre la suite, ruff y el historial de git para reportar las 12 metas del sprint alpha | sprint alpha |
| `meta_i6.py` | las 12 metas del sprint I6 (Sesiones I6.2 e I6.3) | sprint I6 |
| `meta_multidominio.py` | las 12 metas del sprint multidominio (fases M0 a M4) | sprint multidominio |
| `meta_prototipo.py` | las 12 metas del prototipo AREN.IA (hoy Sílice), en seis fases (P0 a P5) | sprint prototipo |
| `meta_sf.py` | las 10 metas del sprint final, en seis fases (SF0 a SF5) | sprint final |
| `meta_asistente.py` | las 12 metas del plan del asistente de presupuestos (UC‑09) | plan del asistente |
| `meta_redaccion.py` | los 12 chequeos de la redacción de la tesis (R1 a R12) | sprint R1 |
| `meta_datos.py` | cuatro chequeos (D1 a D4): la documentación del repositorio no presenta sus datos como reales, y ningún libro real‑confidencial ni hoja de cálculo o PDF fuera de la lista blanca está versionado (D4) | limpieza de datos · Sílice 1.5 |
| `meta_silice.py` | meta única de Sílice: siete comprobaciones comunes (ERS por presencia, cero omitidas, prueba antes que código, contratos y regresión intactos desde v0.5.0, cifras de tiempo, guardia de red) más las de cada parte en `meta_silice_<parte>.py` | 0.6.0 a 1.0.0 |
| `meta_silice_s1.py` | parte S1 de la meta única: once requisitos de S1 por presencia en la ERS, prueba antes que código de SL‑E1 a SL‑E3 y del adaptador BCV, memorias a mano (S1‑MEM), `FUENTE.md` del BCV (S1‑FUENTE) y base de prueba 0.6.0 con su ficha (S1‑BASE‑060) | 0.6.0 |
| `meta_silice_s5.py` | parte S5 de la meta única: RF‑96 y RNF‑20, prueba antes que código de S5‑1 y base de prueba de v0.5.0 con su ficha (S5‑M3) | 0.6.0 |
| `meta_silice_s2.py` | parte S2 de la meta única (0.7.0): los diez requisitos de S2 por presencia en la ERS, memoria OB‑S2 (S2‑MEM), reglas R13 y R14 en la ERS (S2‑REGLAS), expedientes SL‑E4 a SL‑E6 (S2‑EXPEDIENTES), memorias de S1 intactas desde v0.6.0 (S2‑REG‑S1) y base de prueba 0.7.0 con su ficha (S2‑BASE‑070) | 0.7.0 |
| `meta_silice_s3.py` | parte S3 de la meta: UC‑21 a UC‑23, RF‑80 a RF‑89 y RF‑100, protocolos con huella, OF‑001 limpio (S3‑M1 a S3‑M5) | 0.8.0 |
| `huellas_protocolos_s3.py` | escribe `docs/protocolos_s3.json`: el SHA‑256 de los dos protocolos de S3 y su lista | 0.8.0 |
| `meta_silice_s4.py` | parte S4 de la meta única: UC‑09, RF‑32, RF‑90 a RF‑95 y RNF‑18 por presencia en la ERS, RNF‑08 con la excepción del asistente, banco de tareas con su huella, guardia de arquitectura y núcleo intacto del asistente, y congelado y resultados del experimento | 0.9.0 |
| `meta_silice_s5b.py` | parte S5 de la 1.0.0: ERS final, versión única, flujo del instalador, tamaños, arranque, pip-audit, clave y etiquetas | 1.0.0 |
| `escribir_banco_asistente.py` | escribe las 16 fichas del banco de tareas del asistente (memoria de cálculo a mano) en `tests/fixtures/asistente/tareas`; no se vuelve a correr tras el congelado | 0.9.0 |
| `explorar_ia.py` | prueba exploratoria de S4.0: `keyring` y el modelo local de Ollama (`keyring` \| `ollama --modelo <nombre>`); no llama a ninguna API de pago | 0.9.0 |
| `_experimento.py` | lo común de los scripts del experimento del asistente: contexto (banco, composiciones, catálogo) y proveedor real con la clave del almacén de credenciales; no se ejecuta solo | 0.9.0 |
| `prueba_real_asistente.py` | prueba manual del asistente con la API real: **gasta dinero** y exige `--acepto-costo`, que autoriza una persona; solo tareas de desarrollo; no la corre la CI ni el plan | 0.9.0 |
| `evaluar_asistente.py` | corre el protocolo del experimento del asistente (OE-H2) y **genera** `docs/resultados_asistente.md`, que nunca se edita a mano: `informe` (desde las corridas guardadas, sin costo), `mutaciones` (medición controlada del auditor, determinista, sin IA; exige el protocolo congelado e informa el n efectivo por tipo) y `corrida` (API real: **gasta dinero**, exige `--acepto-costo` y `--tope-usd`; el piloto escribe aparte en `docs/piloto_asistente_corridas.json`, la evaluación exige el congelado; se guarda tras cada corrida y se reanuda; no la corre la CI) | 0.9.0 |

## Bases de prueba y migraciones (Sílice, desde la 0.6.0)

| Script | Qué hace | Sesión o dominio |
|---|---|---|
| `generar_base_prueba.py` | genera, **con el código de una etiqueta**, las bases de prueba `demo.db`, `of001.db` y `ti001.db` de esa versión y su `ficha.json` (filas por tabla, total literal y huella del informe) en `tests/fixtures/bases/v<X_Y_Z>/`; se niega a reescribirlas | S5‑1 · RV‑3 |
| `congelar_esquema.py` | escribe una revisión base de Alembic con el DDL literal (`sqlite_master`) de una base de prueba, en orden de creación; se niega a pisar una revisión existente (la revisión base queda congelada) | S5‑1 · RF‑96 |
| `generar_ids_silice.py` | escribe (o con `--comprobar`, verifica) `data/ids/silice_instalaciones.ids`, los requisitos IDS del IFC (necesita el extra `ifc`) | S3-5 · RF-89 |
| `sembrar_errores_planos.py` | siembra errores conocidos en el DXF de OF-001 y en el IFC de oficina (catálogo de S3) | S3-5 · RF-89 |
| `medir_deteccion_planos.py` | mide la tasa de detección y las falsas alarmas de la auditoría de planos sobre esos errores | S3-5 · RF-89 |
| `medir_auditoria_libro.py` | herramienta LOCAL de la medición del TEG (anteproyecto v8, §8): `clave` escribe la clave de la siembra, `exportar` audita un libro con `procesar_libro` y saca los hallazgos agrupados por causa raíz a una planilla para marcar (Verdadero/Falso y «Se le escaparon»), `revision` escribe la planilla de la revisión ciega por partida del experto, `calcular` da precisión, detección de lo sembrado sin los hallazgos previos (`--libro` y `--libro-base`), exhaustividad aproximada, el kappa experto–Sílice por partida (`--revision-experto`, decide el criterio de fracaso) y el kappa entre evaluadores; no escribe dentro del repositorio ni pisa una planilla | plan del consejo · TEG · actas del 2026-11-25 |
| `destinos.py` | la regla única de dónde escriben las mediciones: `destino_fuera_del_repo` dice si una carpeta cae fuera del repositorio, de su checkout principal y de toda carpeta con `.git` (no mira si existe); la usa el peldaño 1 de la medición de IA; es la regla de `_destino_seguro` de `medir_auditoria_libro.py` (sellado), que pasará a importarla en el próximo re-congelado | revisión de seguridad del peldaño 1 (2026-12-17) |
| `medir_partidas.py` | lo usa `medir_auditoria_libro.py`: lee la revisión ciega del experto (una fila por partida, identificada por su fila del PRESUPUESTO; .xlsx o CSV) y coteja su SHA-256, ubica cada hallazgo en las partidas de sus celdas (renglón del PRESUPUESTO o APU unido, también compartido) y calcula el kappa exacto experto–Sílice sobre todas las partidas | acta del 2026-11-25 |
| `hallazgos_previos.py` | el descuento de los hallazgos que el libro base ya tenía (entero en la mayoría de las reglas, por celda en las que agrupan por hoja o sección: L5, L7 y el L1 de AUX; sin celdas, por la descripción): la misma función para la cifra oficial de `medir_inyeccion.py` y para `medir_auditoria_libro.py calcular --clave` | actas del 2026-11-25 |
| `oraculo_libro.py` | herramienta LOCAL de la Fase 1: recalcula un libro `.xlsx` con LibreOffice sin interfaz (`aplicacion/oraculo_hoja.py`), escribe fuera del repositorio un JSON con el manifiesto de corrida y las discrepancias (sin descripciones de la empresa) e imprime el resumen con coma decimal; no escribe dentro del repositorio | plan del consejo · TEG |
| `libro_ficticio_con_errores.py` | escribe fuera del repositorio un libro ficticio con 12 errores sembrados (8 reglas) y su clave, para mostrar la auditoría y ensayar la medición sin un libro real | plan del consejo · TEG |
| `inyector_fallas.py` | inyecta fallas genéricas de hoja de cálculo en un `.xlsx` a partir de una taxonomía TOML y una semilla determinista, y escribe fuera del repositorio el libro inyectado y su clave en el formato de `medir_auditoria_libro.py` | plan del consejo · TEG |
| `medir_cotizaciones.py` | herramienta LOCAL de la Etapa 0 (E0-03): valida el banco ficticio de cotizaciones (`scripts/medicion_ia/banco_cotizaciones.py`), corre un extractor (hoy solo «reglas», sin IA), mide la exactitud por campo con su intervalo de Wilson y escribe el JSON fuera del repositorio con coma decimal | plan maestro de la tesis, Etapa 0 · TEG |
| `medir_sentido.py` | herramienta LOCAL de la Etapa 0 (E0-04): valida el banco ficticio de errores de sentido (`scripts/medicion_ia/banco_sentido.py`), corre un revisor (hoy solo «palabras_clave», sin IA), mide la detección por tipo, los falsos avisos y el kappa por partida con su intervalo de Wilson y escribe el JSON fuera del repositorio con coma decimal; banco de desarrollo, cifra optimista | plan maestro de la tesis, Etapa 0 · TEG |
| `medir_inyeccion.py` | herramienta LOCAL de la Fase 1: encadena `inyectar`, `RecalculadorLibreOffice`, `trasplantar` (`aplicacion/trasplante_valores.py`), `procesar_libro`, `causas_de_hallazgos` y `deteccion`; escribe fuera del repositorio un JSON con el manifiesto y los resultados por inyección e imprime la tasa de detección con coma decimal | plan del consejo · TEG |
| `insumos_criticos.py` | herramienta LOCAL: calcula el peso aproximado por insumo, clasifica en ABC (80 % / 95 % por confirmar) y mide la frescura de precios de un libro `.xlsx`; escribe el JSON fuera del repositorio e imprime el resumen en cp1252 solo con códigos y coma decimal | plan del consejo · 2026-11-24 |
| `respaldo_local.py` | respaldo fuera de OneDrive de lo que no se recupera desde GitHub (bundle de todas las ramas, trabajo sin commit de cada árbol, ignorados no regenerables, memoria y skills propias) con manifiesto SHA‑256; `verificar` lo comprueba; se niega a escribir en OneDrive o en el repositorio | plan del consejo |
| `restablecer_administrador.py` | emite un código de instalación nuevo (20 caracteres, 100 bits, un solo uso) y cierra las sesiones de los administradores; exige el equipo | S3-3 · RF-80 |

## Agentes externos (2026-11-04)

| Script | Qué hace | Sesión o dominio |
|---|---|---|
| `mcp_antigravity.py` | servidor MCP que le da a Claude Code dos herramientas para encargarle trabajo de **solo lectura** a Antigravity (`encargar_a_antigravity`, `arbitrar_rama`) sobre `agy -p --sandbox` con stdin cerrado; lo arranca `.mcp.json` con `uv run --no-project --with "mcp>=1.2,<2"` (el paquete `mcp` no es dependencia del producto) | contexto de agentes · F6 |
