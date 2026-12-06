# Estado histórico: lo que decía `docs/ESTADO.md` hasta el 2026-12-06

**Fecha:** 2026-12-06 · **Origen:** `docs/ESTADO.md` de `feature/etapa2-especificaciones` en e7cc9d35 (fecha de la
página: 2026-12-03) · **Estado vigente:** [ESTADO.md](../ESTADO.md)

Este archivo guarda, **tal cual**, el texto que salió de `ESTADO.md` cuando se reordenó el 2026-12-06: las dos notas
del encabezado y las secciones 1 a 5 completas. La sección 6 sigue en `ESTADO.md` sin cambios. Dice lo que se sabía
cada día; **no** es el estado actual. Si contradice a `ESTADO.md`, manda `ESTADO.md`.

- **Ningún dato se perdió.** El texto de abajo es el mismo, línea por línea. Solo cambió la ruta de los enlaces, para
  que sigan funcionando desde `docs/bitacora/`.
- **Los números de sección y de punto se conservan**, porque otros documentos los citan: el
  [registro de decisiones](registro-de-decisiones.md) («ESTADO §4, punto 3», y los puntos 1, 4, 5, 11, 13, 14 y 15),
  el `CHANGELOG.md` y dos pruebas («§5.3»), otras dos pruebas («§5.6» y «§4.10 b)») y las bitácoras de noviembre.

## Lo que se comprobó el 2026-12-06 y ya no es así

Contra git, GitHub y los archivos del repositorio. El texto de abajo no se corrigió: la versión al día está en
[ESTADO.md](../ESTADO.md).

| Dónde (abajo) | Decía | Lo comprobado el 2026-12-06 |
|---|---|---|
| §1, último punto | «`main` queda en `e9d3603b`» | `main` está en `3ea5e986`: el PR #162 (esta página al día) entró el 2026-11-26 |
| §2 | Solo el PR #100 abierto | Abiertos: #163, #164 y #100; más tres ramas sin PR y dos solo en el equipo (ESTADO §2) |
| §2 | #100: «No fusionar sin el aval del tutor» | Eugenio comunicó el aval el 2026-12-06 («el tutor avala toda decisión»). En GitHub el PR está en conflicto con `main` y su CI del 2026-11-04 falló en Ubuntu y Windows |
| §4, 2026-12-03 (D-1) | «En curso: la tarea 25» | Unida en `feature/deuda-d1` el 2026-12-06 (d2f7acfd; [bitácora](2026-12-06-d1-membresia.md)) |
| §4, 2026-12-03 (auditoría del tutor) | Pendiente: «cotejar con el PDF las R marcadas “por confirmar”» | Hecho el 2026-12-03, según la [bitácora de la auditoría](2026-12-03-auditoria-del-tutor.md) («Lo que queda para Eugenio», punto 2) |
| §4, punto 6 | «Quedan 8 árboles» | Quedan 2 (`.worktrees/sf` y `.worktrees/tanda`): el paso 0 de D-1 retiró los demás el 2026-12-02, como dice el mismo §4 en su entrada de esa fecha |
| §4, punto 12 | «Faltan revisar y fusionar los PR de `feature/depuracion-unida` y `docs/sincronizar-agentes`» | Fusionados: #111 y #110 |
| §4, punto 15 | El hook `block-libros-al-repo` «dispara en falso con `sed` y `grep`» | La regla de hoy (`.claude/hookify.bloquear-libros-al-repo.local.md`, solo en el equipo) solo mira `git add` y `git commit -a` |
| §5, punto 6 | «Notas del árbitro (ronda 2)»: el plan por meses se ve como por días, los días por período se piden a mano, la salida del 422 de más de 10.000 días no se sigue y AH11 perdió su nombre accesible | Resueltas en la ola 2 ([re-congelado y plan](2026-11-13-ola2-recongelado-y-plan.md) §5 a §7; [front](2026-11-13-ola2-front.md), AH11), como dice el mismo §3 |
| Varios | «Espera el aval del tutor» (expedientes de `core/`, ola 5, lo que se cotejaba con él) | Aval comunicado por Eugenio el 2026-12-06. Lo que toca reglas selladas o `aplicacion/hoja.py` sigue esperando a `medicion-v1` |

---

## Las dos notas del encabezado

> **Congelamiento del consejo (2026-11-23):** tras #138 a #141 no entran funciones nuevas; se valida con personas y se
> mide la auditoría sin circularidad ([plan](../planes/2026-11-23-plan-auditoria-no-circular.md)). #142 y #143 fueron lo
> último (fusionados el 2026-11-24). Los huecos de reglas que halló la medición se cierran antes de la etiqueta del
> congelamiento (Fase 2; §4).

> **Reestructuración del front antes de medir (2026-11-25, decisión de Eugenio):** se aplica la Propuesta B en sus
> fases B0, B1, B4 y B2 ([propuesta](../planes/2026-11-25-propuesta-ux-ui.md),
> [acta](2026-11-25-acta-reestructuracion-front.md)). Fecha tope: 2026-12-16, con la etiqueta `medicion-v1`;
> la prueba con personas se hace sobre esa versión y nada cambia entre sesiones. `core/`, los archivos sellados por
> `reglas-congeladas-2026-11-24` y `aplicacion/hoja.py` no cambian. Para todo lo demás sigue el congelamiento.
> **B0 está en `main`** (#161). **Cara nueva aprobada el 2026-11-26:** vista «HM» con la paleta «Papel y resaltador»,
> en claro y oscuro (especificación en la rama `feature/front-b1`, donde sigue B1:
> `docs/especificaciones/2026-11-26-cara-papel-y-resaltador/`); Eugenio eligió el mismo día los botones «contorno de papel» y la
> barra lateral «riel de iconos» (220 px abierta, 56 px reducida a iconos).

## 1. Qué hay en `main`

`main` = **el programa completo** (PR #98, 2026-11-02) y, desde el 2026-11-04:
- **Rediseño F4** (PR #101, `fa47009d`): la obra por secciones y el Presupuesto en seis pestañas.
- **Tarea 16c, manual de usuario F4 y diseños F5** (PR #103, `7dcdc5c9`): el ligante en la receta de la planta, el
  manual nuevo y los diseños del presupuesto vial y de la ventana de escritorio (solo diseño).
- **Pulido F5, tandas 1 y 2** (PR #104, `febf6673`).
- **Contexto para agentes y puente con Antigravity** (PR #102, `076793b8`): `AGENTS.md`, esta página y las skills.
- **Pruebas R6 y R7 sin reloj** (PR #105, `693b74dd`) y **rediseño F6, espacios enrutados** (PR #106), fusionados el
  2026-11-13 por Claude con la autorización de Eugenio («hazlas tú, todo el pendiente, te doy permiso»).
- **Autocompletado, tanda del 12/11 y desperdicio en la Hoja** (PR #108, `ab867653`, 2026-11-13): lleva el PR #107
  (que queda fusionado), la tanda de detalles, F7, F8, F5 vial y ventana (V0 a V4), los topes del lector, la tanda del
  2026-11-12 y la prueba de punta a punta con sus correcciones (§3 y §4, punto 11).
- **Depuración y desenredo** (PR #110 a #122, fusionados el 2026-11-18 por Claude con la autorización de Eugenio:
  «te doy permiso de lo que queda pendiente de fusionar y ratificar»): la depuración unida, las olas 1 a 4 del
  [plan de desenredo](../planes/2026-11-17-plan-desenredo.md), los anexos A.1 a A.9, C9, P7 y A.6. Cada PR se llevó a
  `main` antes de fusionarlo; el árbol de `main` (`e3419e40`) es idéntico al probado en la punta (13.169 pruebas de
  Python, el front, lint, ruff, metas y guardia en verde; CI verde en Ubuntu y Windows).
- **Arreglos de la prueba en vivo** (PR #123 a #127, fusionados el 2026-11-19 por Claude con la autorización de
  Eugenio: «te autorizo a fusionar #123 a #127»): el marco (#123), Producción (#124), el presupuesto (#125), Control y
  la demo (#126) y la documentación (#127: ratificación DS-1 a DS-58, acta DS-59 a DS-66 y la
  [bitácora de la prueba en vivo](2026-11-18-prueba-en-vivo.md)). La suite de la unión de los cuatro dio
  13.333 pruebas de Python y 4.621 del front en verde (tras corregir dos pruebas viejas); CI verde en Ubuntu y Windows
  en cada PR. `main` queda en `7c6a3d6e`.
- **Estado y tanda técnica del 2026-11-19** (PR #128 a #132, fusionados por Claude con la autorización de Eugenio:
  «fusiona el #128 y sigue con lo que puedes hacer sin mí» y «cuando terminen abre los PR y fusionalos»): esta página
  (#128), la deuda de presentación DS-52 y DS-57 (#129), el pulido de la prueba en vivo (#130), anular el último conteo
  físico (#131) y las escrituras de la instalación con `BEGIN IMMEDIATE` por ruta, con el acta DS-67 a DS-76 (#132).
  CI verde en Ubuntu y Windows en cada PR. `main` queda en `e085ad64`.
- **Ola del 2026-11-19** (PR #133 a #135, fusionados por Claude con la misma autorización: «sigue con lo siguiente
  cuando terminen»): el PDF de hallazgos en el Visor (#133; el botón se llama «Descargar PDF» por pedido de
  Eugenio), Riesgo en la obra de la demo (#134) y la carga de las series viales en Índices del BCV, con la unión de la
  ola y el acta DS-77 a DS-89 (#135).
- **«Descargar PDF» y sprint 1120b** (PR #136 y #137, fusionados por Eugenio): el mapa de series de Riesgo guardado
  por versión, quién guardó el desperdicio y la depuración de la auditoría de Neon del 2026-11-20. `main` queda en
  `df91d176`.
- **Congelamiento y pruebas en paralelo (2026-11-24):** #145 cierra tres huecos de reglas (L1 BUSCARV de otra
  fila, L4 componente en cero, L5 celda con error de cálculo) y #146 corre la suite en paralelo (`pytest-xdist`) con
  Windows repartido en 4 máquinas de la CI: Windows bajó de 68–91 min a 15–19 min por trozo y Ubuntu de 35–51 a 16; en
  el equipo de desarrollo, de 2 h 4 min a 25 min. Etiqueta `reglas-congeladas-2026-11-24` sobre `723fb7ed`.
  El mismo día: #147 (línea base humana, prueba de comprensión de las alertas, consentimiento informado y
  taxonomías publicadas verificadas), #148 (sin `monkeypatch.undo()`, con guardia) y #149 (comando en paralelo en
  AGENTS.md y ESTADO al día).
  Del 2026-11-25: #150 (insumos críticos y frescura de precios, herramienta local), #151 (limpieza de worktrees,
  Rajalingham verificada y mantenibilidad medida con crapper y dryer en la Tabla 4.1) y #152 (guía para el tercero de
  la taxonomía, con prueba del contrato con el inyector).
  También del 2026-11-25, fusionado como **#155** (`d9814a7d`, CI en verde):
  - **Pruebas de mutación:** `mutator` se corrió en Docker Desktop, que Eugenio instaló porque el Modo de programador
    no estaba disponible. Pruebas nuevas, sin cambiar el código congelado: `reglas_calculo.py` 100 %,
    `reglas_contexto.py` 98,5 % y `reglas.py` 98,0 % (Tabla 4.1).
  - **Herramientas de medición:** Argon (Gemini) auditó el código de la Fase 3 y lo dio por no listo. Dos constructores
    corrigieron, entre otras cosas: el conteo, que no descontaba los hallazgos previos del libro; el intervalo de
    Wilson; el criterio de fracaso; y las huellas del manifiesto, que salían con CRLF.
  - **Actas de Eugenio** ([acta](2026-11-25-cifra-oficial-de-deteccion.md)): la cifra oficial es la de
    todas las fallas a la vez, y cuenta como detectada solo la falla que el evaluador confirma.
  - **Sondeo de precios en línea** ([bitácora](2026-11-25-sondeo-precios-en-linea.md)): la capa en línea
    queda para después de la defensa.
  - **Kappa, SUS y textos** ([acta](2026-11-25-acta-kappa-sus-y-textos.md)):
    - el kappa experto–Sílice del criterio de fracaso se calcula por partida, con `scripts/medir_partidas.py` y la
      revisión ciega del experto (`medir_auditoria_libro.py revision`);
    - los hallazgos que el libro ya tenía se descuentan con una sola regla (`scripts/hallazgos_previos.py`), por
      celda solo en las reglas que agrupan por hoja;
    - el SUS lo responden 5 personas: los 3 economistas y 2 personas nuevas;
    - los textos con tuteo y los decimales con punto a la vista se corrigieron antes de la prueba.

    Neon auditó ese trabajo en tres rondas: rechazó la primera y aprobó con observaciones las dos siguientes. Los
    comandos del día están en el [guion de la medición](../tesis/2026-11-25-guion-dia-de-medicion.md).
  - **Front:** cinco auditorías de solo lectura (ub-mode y la guía *modern-web-guidance* de Google) dejaron unos 170
    hallazgos y un [plan para después de medir](../planes/2026-11-25-plan-front-tras-medir.md). Los dos posibles
    defectos que había que revisar en el navegador (los filtros de Control al cambiar de pestaña y el envío en
    Actualización mientras carga la vista previa) eran reales y se corrigieron en #159.
- **Ola 1121 y entrega del consejo** (PR #138 a #141): la depuración de Neon (#138) y el rediseño con su claridad
  (#139), fusionados por Eugenio; la carga cognitiva con el rótulo congelado de la Hoja (#140, opción A de Eugenio) y
  la herramienta de medición de la auditoría, el respaldo local, el guion de la demo del plan B, el ensayo de la
  defensa y el esqueleto del capítulo de resultados (#141), fusionados el 2026-11-24 por Claude con la autorización
  de Eugenio («tu puedes cerrar 140 te doy permiso y lo demas tambien»). El mismo día entraron #142 (la pantalla de
  auditoría agrupa los hallazgos por causa raíz y pone aparte R2 y R7) y #143 (Fase 1 del plan no circular: oráculo
  LibreOffice, manifiesto, inyector, trasplante de valores, medición una falla por vez, metamórficas, sensibilidad de
  umbrales, tasa de no interpretables y traza por causa). `main` queda en `2d757e2c`.
- **Del 2026-11-25 al 26** (PR #157 a #161, fusionados por Claude con CI verde, autorización vigente de Eugenio):
  los auxiliares de SQLite fuera del repositorio (#157); el [acta](2026-11-25-acta-reestructuracion-front.md)
  y la [propuesta de UX/UI](../planes/2026-11-25-propuesta-ux-ui.md) de la reestructuración (#158); Control conserva el
  corte al cambiar de pestaña y Actualización espera la vista previa antes de enviar (#159); los criterios de éxito
  fijados antes de medir, el plan B con fecha 2026-12-10, el piloto y la comprobación de la instalación en el
  [guion de la prueba con usuarios](../tesis/2026-11-23-guion-prueba-con-usuarios.md) (#160); y la **fase B0** de la
  reestructuración (#161): cliente de la API con un solo manejo de la sesión vencida, diálogo nativo, anunciador para
  lectores de pantalla, foco y título al navegar, monto exacto en un globo y campo de cifra con coma decimal, con tres
  auditorías de Opus. `main` queda en `e9d3603b`.

Se probaron en vivo en Chromium con la siembra ficticia antes de fusionar. Contiene también la API FastAPI (`api/`) y
la interfaz React (`frontend-desktop/`) en un solo proceso Uvicorn (Streamlit y el Visor 3D se retiraron el 2026-10-21,
enmienda de [arquitectura.md](../arquitectura.md)), los módulos Auditoría, Presupuestos y obras, y Producción, y el
instalador con huella SHA-256 firmada.

## 2. PR y ramas abiertas

| PR o rama | Qué trae | Estado |
|---|---|---|
| #100 `feature/nucleo-alias-ton-litro` | Alias «ton»→t y «lt»/«litro»→l en el núcleo (expediente NUC-E1) | **No fusionar** sin el aval del tutor |

Los `.worktrees/` son copias de ramas de trabajo y **no** describen el programa actual. F6 vive en `.worktrees/s2m3`, el
autocompletado en el checkout principal y la tanda en `.worktrees/tanda`; cada tarea de la tanda tuvo su árbol
`.worktrees/td-*` (autorización de Eugenio del 2026-11-06), que se quita al cerrar la fase.

## 3. Trabajo en curso

**Rediseño F6, espacios enrutados** (PR #106; [plan](../planes/PLAN_REDISENO_F6.md),
[seguimiento](2026-11-04-f6-construccion.md)). La app abre en la **Vista general**; barra lateral plana; cada
obra con su barra de secciones; la Cuenta reúne preferencias, cuentas, empresa, carpetas, sistema y ayuda. Árbitro final
de Claude xhigh: aprobado con condiciones, ya corregidas. Decisiones de Eugenio del 2026-11-05: «Presupuesto | Componer»,
cabecera compacta del Presupuesto, quien revisa ve y abre las obras de todas las carpetas (`abrir_carpeta`), y la
demostración nunca se mezcla con las carpetas de la empresa (fuera de ella no se lista).

**Autocompletado guiado** (PR #107; [plan](../planes/PLAN_AUTOCOMPLETADO.md)): AC1–AC4 hechos (Componer con el precio de la
lista con que arma la carpeta, Control, Reajuste, Escenarios, Simulador, unidades, moneda, proveedor y versión de
comprobación); RF-167, RF-168 y RNF-29 en el ERS.

**Tanda de detalles D1–D17** ([plan](../planes/PLAN_TANDA_DETALLES.md),
[arbitraje](arbitrajes/tanda-detalles-claude-xhigh.md)). Construida el 2026-11-06 en cinco líneas en paralelo.
La ronda 1 del árbitro xhigh la devolvió con 2 MAYOR (D10 rompía la flecha izquierda de las pestañas; D16 seguía
mezclando la partida con Esc) y 13 MENOR; los dos MAYOR y los MENOR están corregidos con prueba en rojo primero (el 12 es
historia de commits y no se reescribe). La ronda 2 la **aprobó**, y la ronda 3, breve, sobre sus correcciones, también; sus MENOR (un presentador común y
robusto para las tres tablas de cambios, la cabecera de Componer al elegir otra partida, textos) y un defecto anterior a
la tanda (D17) están corregidos. `aplicacion/hoja.py`, archivo congelado del experimento de la tesis, cambió solo en
mensajes: el experimento se re-congeló con acta y autorización de Eugenio
([2026-11-06-recongelado-experimento.md](2026-11-06-recongelado-experimento.md)).

**F7, F8 y F5 en paralelo** (2026-11-06, decisión de Eugenio: una fase por árbol, sin árbitro por fase y un solo
árbitro al final). F7 Ayuda: «¿Qué es esto?» en cada pantalla, guías, glosario y «Empieza aquí» (RF-185 a RF-189). F8:
redirecciones viejas retiradas, guion del recorrido rehecho, pasada en navegador ([bitácora](2026-11-06-f8-cierre.md)),
front de 14,45 MB a 10,02 MB y «esta carpeta» en los mensajes. F5 vial: tareas 1 a 6 de su diseño (RF-170 a RF-178),
y, desde el 2026-11-13, el desperdicio también en la Hoja (§5.4). F5 ventana: V0 a V3 (RF-180 a RF-184;
[V0](2026-11-06-ventana-v0.md)); V4 (humo en la CI) **hecha el 2026-11-12** (§3.3 a §3.5 de esa bitácora) y V5
(prueba en el equipo de Eugenio y en el de la empresa, con el diálogo «Guardar como») pendiente. **Las decisiones de F5 son provisionales**: recomendaciones del orquestador a las preguntas de sus
diseños, anotadas en cada especificación, que Eugenio debe ratificar; la de guardar el perfil de la ventana en la
carpeta de datos la decidió Eugenio el 2026-11-07.

**Árbitro único** ([veredicto](arbitrajes/fases-f5-f7-f8-claude-xhigh.md),
[revisión](arbitrajes/fases-f5-f7-f8-claude-xhigh-r2.md)): devolvió con 4 MAYOR (un xlsx hostil agotaba la
memoria, perfiles locales inalcanzables, la ventana borraba la letra y el zoom, manuales de la ventana falsos) y, en la
revisión, con 2 (el xlsx hostil por celdas reales lejanas y pruebas omitidas en la CI de Linux). La revisión final
([r3](arbitrajes/fases-f5-f7-f8-claude-xhigh-r3.md)) aprobó todo salvo un MAYOR de minutos (una prueba nueva
violaba INV-052), corregido después junto con sus cuatro MENOR; todo con prueba en rojo primero; la pasada en navegador de la rama integrada (864 mediciones) no dejó defectos abiertos. El aviso de solo
lectura sale con tildes por `aplicacion/hoja_guardado.py`, la ruta del producto; el texto sin tildes de `hoja.py`
(congelado) no lo alcanza ningún llamador. Las pruebas intermitentes con la máquina cargada (`Retomar`,
`AutocompletadoDeInsumos` y `Edicion`) se corrigieron el 2026-11-12
([bitácora](2026-11-12-pruebas-intermitentes.md)).

**Ola 2** (2026-11-13/14, `feature/ola2`; Eugenio ausente: «hazlas tú, todo el pendiente»). Cuatro líneas en paralelo,
una por árbol, cada decisión simulada ([árbitro](arbitrajes/ola2-claude-xhigh.md)):
- **Re-congelado y plan** ([bitácora](2026-11-13-ola2-recongelado-y-plan.md),
  [acta](2026-11-13-recongelado-experimento-2.md); RF-196 a RF-199): lo que §5.6 dejaba para el próximo
  re-congelado de `aplicacion/hoja.py`, el plan por semanas y meses en su pestaña, los días por período de Control desde
  el plan y las valuaciones por renglón. La medición del experimento da la misma huella antes y después.
- **Front** ([bitácora](2026-11-13-ola2-front.md); RF-200 y RF-201): la cantidad 0,001 entera en la pestaña
  APU, el precio redondeado en reposo y exacto al editar, `suministro` en el cliente, AH11 con nombre accesible, las
  pruebas intermitentes por causa raíz y los parámetros del precio editables en Componer (solo para el cálculo).
- **Libro por frentes** ([bitácora](2026-11-13-ola2-libro-por-frentes.md); RF-205 a RF-212): varias hojas
  de presupuesto, segunda fila de impuesto, AH12, la hoja elegida aparte del perfil, el perfil local desde Cuenta ›
  Empresa (con defensa contra expresiones que se cuelgan), **llevar el libro auditado a la Hoja** y **el presupuesto
  por frente**. Probado en local con el libro real (solo en el equipo): todos los renglones entran con su frente.
- **PDF e índices** ([bitácora](2026-11-13-ola2-pdf-e-indices.md); RF-213 y RF-214): «Descargar PDF» del
  presupuesto y sus APU (agrupado por frente cuando hay frentes) y un índice del BCV expresado en USD para el reajuste.
Incidente de datos (línea 2, [bitácora §8](2026-11-13-ola2-front.md)): cuatro parámetros del presupuesto de la empresa (que vive solo en el equipo)
llegaron a commits locales y a una consulta a Gemini, sin nombres ni procedencia; la historia se reescribió antes de
subir nada.

## 4. Lo que espera a Eugenio

**2026-12-03: Ola 1 de D-1 CERRADA en ramas, sin fusionar** ([bitácora](2026-12-03-d1-ola1-cierre.md)).
- Los tres carriles (errores, cifras y front) tienen la CI en verde y están unidos en `feature/deuda-d1` (apilada sobre
  `feature/front-b1`; nada entra a `main` antes de `medicion-v1`).
- Se respetaron las protecciones, por decisión de Eugenio:
  - «Respetar el sello»: `api/rutas/libros.py` vuelve a su huella y su `_rechazo` queda como excepción declarada en
    `api/errores.py`. Por eso la tarea 5 espera a después de la medición.
  - «Re-congelar con acta»: cuarto re-congelado por las tareas 2 y 20 (el acta,
    `docs/bitacora/2026-12-03-recongelado-experimento-4.md`, vive en `feature/deuda-d1` hasta que se fusione).
- **Ola 2 CERRADA el mismo día** ([bitácora](2026-12-03-d1-ola2-cierre.md)).
  - La frontera de errores (tareas 8, 9, 10 y 27) y la calidad (16, 24 y 17 parcial) quedaron unidas en `feature/deuda-d1`.
  - Las tres CI están en verde, y la supervisión de ECC no encontró nada bloqueante.
- **2026-12-06: líneas de seguridad (tareas 21 y 22) y de datos (tarea 23) UNIDAS en `feature/deuda-d1`** (e51d496e;
  [bitácora](2026-12-06-d1-seguridad-y-datos.md)).
  - Una revisión adversarial sostuvo 4 hallazgos menores. Se arreglaron en su causa, y ECC aprobó cada rama.
  - La suite unida dio 14.781 pruebas en verde, y la CI (run 47612707096) también está en verde.
- **En curso:** la tarea 25 (membresía por caso). Su especificación quedó enmendada el 2026-12-06 tras la revisión
  adversarial (§14) y el ERS la recoge (RF-243 y RF-244); falta construirla.
- **Decisiones de Eugenio (2026-12-03), con la recomendación:**
  - `a_decimal` (`asistente/herramientas.py`, congelado) espera al próximo re-congelado, el de después de `medicion-v1`.
  - Las copias del punto de miles en `adapters/` y las cuatro de `_parsear_especificaciones` llevan una «prueba de
    paridad» (`tests/unit/test_paridad_adaptadores.py`, en `feature/deuda-d1-calidad`): ni `core/` ni la regla de
    arquitectura cambian.
- **Decisiones de Eugenio (2026-12-05), tarea 25 (membresía por caso, R7 y H11), con la recomendación:** la identidad va
  dentro de cada `.db`; un caso sin miembros sigue abierto y el primer miembro lo cierra (reemplaza «todo usuario que
  existía es miembro de todo caso que existía»); el administrador y quien revisa ven todo, y la membresía solo restringe
  a quien arma; las claves de API se rigen por su alcance. [Especificación](../especificaciones/2026-12-05-membresia-por-caso-design.md).

**2026-12-03: auditoría técnica del tutor** (H01 a H22, R1 a R15; [bitácora](2026-12-03-auditoria-del-tutor.md)).
Resumen del tutor: las pruebas y el código, bien; la base de datos, lo más débil; el límite de solicitudes solo en el login, mal.
- **Decisiones de Eugenio:** «por fases». **Ahora**, solo lo que no cambia el programa: R8 y la CI de R13, en `feature/auditoria-tutor-ci`.
  **Desde el 2026-12-17, con D-1:** R6, R5, R12, R11, R7, R4 y R10 ([tareas 21 a 27](../planes/2026-12-02-plan-deuda-d1.md)).
  **Con expediente:** H02, H03, H06, H07, H13 y H15. **Aparte:** las copias v2 del SQL y del documento al tutor.
  **El front:** «no hagas nada aún» (el e2e de H21, sin fecha). **Después de defender:** R14 y R15.
- **Pendiente para Eugenio:** llevar al tutor los [expedientes AUD-E1 a AUD-E6](../expedientes/2026-12-03-expedientes-auditoria.md)
  y traer su firma; cotejar con el PDF las R marcadas «por confirmar»; decidir si H20 y la parte de H21 sin navegador entran en alguna fase.

**2026-12-03: los escritos formales quedan en pausa (decisión de Eugenio).** «cancela los escritos de cartas y documentos, eso no es obligatorio ahora, ese punto es el unico que modificaremos, pero dejaremos una documentacion escrita».
- **Qué se pausa:** la carta a la empresa (entregable 0.6; D4), el mensaje al experto externo (D5) y los demás
  escritos formales hacia afuera. No es obligatorio hacerlos ahora y no tienen fecha. Los borradores siguen, sin
  borrar, en la carpeta «Decisiones Silice», fuera del repositorio. Es el único cambio del plan.
- **Lo que rige mientras tanto:**
  - D2 sigue sin respuesta: la cotización no sale del equipo, como hoy, y B no se ofrece con un proveedor de nube
    (RF-240). La corrida con la API no cambia, porque usa solo casos construidos (aprobado el 2026-12-02).
  - D4: el título ya lo fijó Eugenio (2026-12-03). El número de presupuestos y de costos finales se cuenta en el
    diagnóstico, y el P50/P80 y el costo final siguen como exploratorios.
  - D5: sin el compromiso del experto no hay fecha para la verdad de referencia ni para el kappa. Hace falta antes
    de la Etapa 4 (abril de 2027).
  - Diagnóstico: el permiso de la empresa para observar y cronometrar lo gestiona Eugenio directamente; el
    consentimiento de cada economista sigue como dice el guion.

**2026-12-03: título vigente y ficha de la v9.**
- **Título (Eugenio, 2026-12-03):** «Sistema de auditoría de los presupuestos de obras viales y de anticipación del
  aumento de sus costos en una empresa productora de asfalto y agregados del estado Miranda». Es la forma nominal
  del objetivo general de la v9. Queda puesto en la carta v2.
- **[Ficha de la v9](../tesis/2026-12-03-ficha-v9.md) (R0-03):** las interrogantes, los objetivos, el método y el
  cronograma, sin el nombre de la empresa. **Para Eugenio, en el Word de la v9:**
  - la portada todavía dice «DESARROLLAR UN SISTEMA PARA AUDITAR…»;
  - el Cuadro 1 sigue con la Fase 3 de abril a julio y la Fase 4 de agosto a octubre, y con «doce (12) meses».

**2026-12-02 (noche): líneas de trabajo, tesis y decisiones de Eugenio.**
- **Tres líneas en un solo repositorio** ([manual de orquestación](../manual_orquestacion.md) §5, regla 13): un árbol
  por carril, el checkout principal más dos árboles de `.worktrees/`, dentro de NORMAS §3. La CI por área pasó a
  «después de defender» (ub-mode: el repositorio es público y el ahorro era de unos 3 minutos).
- **Paso 0 de D-1, HECHO el 2026-12-02** (Eugenio: «Sí, apégate a la propuesta» y «Moverlos a un respaldo local»):
  se retiraron s2m3, s2mb-maprex, s2mc, s4 y s43 sin `--force`; su trabajo único quedó en las ramas locales
  `archivo/s2mb-maprex`, `archivo/s2mc-tablero-control` y `archivo/front-b1-portada-2026-11-29` (sin subir); los datos
  locales ignorados de s4 y s43 se movieron sin abrirlos a `C:/Users/euger/Silice-respaldos/2026-12-02`, fuera del
  repositorio y de OneDrive. Quedan `sf` y `tanda`, limpias, para las líneas de D-1.
- **Tesis** ([brecha de los capítulos](../tesis/2026-12-02-brecha-capitulos.md)), decisiones de Eugenio:
  - DR1: seis capítulos, con el desarrollo aparte de los resultados;
  - DR2: marcadores en el repositorio y las cifras reales en un archivo local;
  - DR4: «este proyecto se usó herramientas para la construcción de la tesis, no que se redactó por la IA»; la tesis declara las herramientas usadas para construir el sistema y Eugenio escribe la prosa;
  - DR6: una sección breve de componentes heredados y el detalle en anexo;
  - DR7: Eugenio lo habla con Nicolaz (tope 2026-12-06, con D6; domingo; el último día hábil es el viernes 2026-12-04).
- **La carta a la empresa:** la copia v2, fuera del repositorio, propone «solo el texto» como respuesta recomendada a
  D2, pide el permiso para observar y cronometrar en diciembre (Eugenio lo aprobó el 2026-12-02), lleva la evaluación
  en abril y mayo de 2027 y pide respuesta antes del viernes 11 de diciembre. Sale a más tardar el jueves 10.
- **Diagnóstico (Etapa 1):** el [guion](../tesis/2026-12-02-guion-diagnostico-etapa1.md) está listo; el capítulo I
  hablará de los tipos de error, sin frecuencias (aprobado por Eugenio el 2026-12-02).

**2026-12-02: enmienda de fechas.** Eugenio: «la tesis la entrego en junio del otro año, no en octubre». Entrega en
**junio de 2027**: D-1 del 2026-12-17 al 31; Etapa 2 en enero; Etapa 3 de enero a marzo (la API, a fines de marzo);
Etapa 4 en abril y mayo (tabla al inicio del [plan maestro](../planes/2026-11-29-plan-maestro-tesis.md)). La v9 del
anteproyecto (Word, fuera del repositorio) tiene que llevar el mismo cronograma.

**2026-12-02: olas 3 a 5 de la Etapa 2 HECHAS** en `feature/etapa2-especificaciones`, apilada sobre
`feature/cadena-ia` (PR #164). Están subidas y no tienen PR propio:
- **Especificaciones:**
  - [de la capacidad A](../especificaciones/2026-12-02-capacidad-a-design.md), las cotizaciones;
  - [de la capacidad B](../especificaciones/2026-12-02-capacidad-b-design.md), el sentido de los APU;
  - las dos **APROBADAS por Eugenio el 2026-12-02**; el revisor de arquitectura dio su visto bueno en la ronda 3 y el de hechos, en la 2;
  - una sola regla para leer cifras (`cifra_citada` y `cifras_en`) y un solo tope mensual (`asistente/gasto.py`).
- **El [plan de la deuda D-1](../planes/2026-12-02-plan-deuda-d1.md):** 20 tareas (las 8, 9 y 10 comparten un encabezado), para después del 2026-12-16.
- **La enmienda del ERS del 2026-12-02:** UC-31 y UC-32, RF-226 a RF-233 y RF-236 a RF-242, y RNF-31 a RNF-37. El
  2026-12-02 Eugenio adoptó todas las recomendaciones («acepto todas las recomendaciones»):
  - un solo interruptor; RP9-3 ratificado y ampliado a `aplicacion/cotizaciones.py`; UC-07 no cambia (el contraste
    con MaPreX se mide como hoy; se informa al tutor);
  - P6: «1,250.00» se lee en el texto citado y «7.5» no; lo que escribe el modelo sigue en la forma de la casa;
  - D3: 5 USD al mes por instalación y 20 USD como tope de la corrida oficial de A y B juntas;
  - las demás preguntas de A y B, con la recomendación de cada especificación;
  - **siguen abiertas:** D2 y el permiso de B, que decide la empresa por la carta (Eugenio propone «solo el
    texto»), y P7 de A, que solo importa si D2 es «no».
- **Decisión de Eugenio del 2026-12-02:** «dejemos pendiente esa api, ese será el último paso que hagamos». El gasto
  que le preocupa es el de la API de Gemini (Google AI Studio).
  - El arnés que somete a la IA se construye y se prueba entero con el proveedor guionado, con pruebas de hostilidad.
  - La API real entra solo al final (T12 de A y T10 de B): una prueba gratuita y la corrida oficial en la capa
    gratuita (0 USD); solo si no alcanza, un piloto y la corrida pagados por lotes, con el tope de 20 USD (D3)
    ([diseño de la corrida](../especificaciones/2026-12-02-corrida-api-design.md); **aprobado por Eugenio el 2026-12-02**).
  - Por eso el entregable 0.5 del plan maestro pasa al final.
  - **Modelo (2026-12-02):** Google AI Studio queda aprobado como el último paso, con Gemini 4 Hydrogen en
    razonamiento `low`, por la API por lotes (elegido por Eugenio sobre Flash-Lite, que es más barato). La ola 6 dejó el
    [diseño de la corrida](../especificaciones/2026-12-02-corrida-api-design.md): escalera de gasto (0 USD hasta el piloto), nunca pagar dos veces, reintentos
    estrechos y tres topes. Costo: 0 USD por el camino principal (la corrida oficial en la capa gratuita, posible
    porque usa solo los bancos ficticios); en el plan B, pagado por lotes, unos 3,4 USD con el piloto, contra el tope
    de 20 USD que Eugenio ratificó («apruebo ese tope de 20»).
  - **Ronda 3 de la ola 6, APROBADO (Eugenio, 2026-12-02: «Los tres pasos finales con la API no esperan a D2.
    apruebo»):** los peldaños con casos construidos no esperan a D2; con D2 = «no», la diferencia con el modelo
    local se declara como límite de validez (nota fechada en el protocolo §3.6).

**2026-12-01: ola 1 de la Etapa 0 CERRADA** en `feature/cadena-ia` (subida solo para la CI, sin PR; CI completa en
verde, run 46775642502):
- el protocolo de evaluación de las IA A y B ([protocolo](../tesis/2026-11-29-protocolo-evaluacion-ia.md));
- el banco ficticio de cotizaciones con su línea base por reglas y su medición (`scripts/medicion_ia/`, `scripts/medir_cotizaciones.py`);
- los ADR 13 a 18 aceptados ([arquitectura](../arquitectura.md) §6; el ADR 15 queda condicionado a D2);
- las reglas 4 y 12 del [manual de orquestación](../manual_orquestacion.md): la CI sin PR y ub-mode al escribir y al auditar;
- la tarea de deuda D-1 para después del 2026-12-16;
- la poda de 281 ramas locales ya fusionadas.

Ola 2 (E0-04, el banco de errores de sentido para B) HECHA y aprobada por el árbitro en la ronda 2; la v9 del anteproyecto, terminada fuera del repositorio (se revisa en Word). Las recomendaciones de ub-mode y de ECC se adoptan por defecto (decisión de Eugenio del 2026-12-01).

**2026-11-29: plan maestro de la tesis APROBADO** ([plan](../planes/2026-11-29-plan-maestro-tesis.md),
[diseño de la cadena con IA](../especificaciones/2026-11-29-cadena-ia-design.md), en `feature/cadena-ia`). Lo manda
este plan, sin desviaciones: toda idea nueva va a la lista «después de defender». Decisiones de Eugenio que bloquean,
con su tope:
- D1, la IA central: **DECIDIDA el 2026-11-29: A y B** (A = C3 cotizaciones, primero; B = C2 sentido, después;
  [orquestación](../planes/2026-11-29-orquestacion-etapa0.md));
- D2, la privacidad de las cotizaciones (2026-12-03);
- D3, el tope de gasto de API: **decidido el 2026-12-02** (5 USD al mes por instalación y 20 USD de tope de la corrida, RNF-32);
- D4, la carta de la empresa con el número de presupuestos viales (2026-12-13);
- D5, el compromiso del experto externo (2026-12-13);
- D6, el reparto con Nicolaz (2026-12-06, domingo; el último día hábil es el viernes 2026-12-04);
- D7, el aval del tutor a la v9 y al protocolo (antes de enero de 2027).

0. **Hecho el 2026-11-24:** los huecos de reglas se cerraron (#145) y las reglas quedaron congeladas con la
   etiqueta `reglas-congeladas-2026-11-24`, que guarda la huella SHA-256 de reglas, umbrales, criterio de fracaso y
   taxonomía de plantilla. La taxonomía del tercero se sella al recibirla, antes de medir. Le toca a Eugenio:
   conseguir al tercero, los libros nuevos, al presupuestista de la línea base humana, a quien conduzca la prueba de
   comprensión y 5 personas para el SUS; firmar el [registro de decisiones](registro-de-decisiones.md).
   Para el tercero: entregarle la [guía de la taxonomía](../tesis/2026-11-25-guia-taxonomia-tercero.md); desde el
   2026-11-25 hay una versión en Word, con la plantilla como anexo, en la carpeta «Decisiones Silice» de su escritorio
   (fuera del repositorio). `mutator` corre en Docker Desktop, que Eugenio instaló el 2026-11-25 en lugar del Modo de
   programador. Los enlaces simbólicos que necesita funcionan en el contenedor Linux, así que ya no depende de Eugenio. Los datos que faltan en el consentimiento también son suyos (2026-11-25).
1. **Hecho el 2026-11-13:** #105, #106 y #108 (con #107) fusionados por Claude, con la CI en verde y la autorización
   de Eugenio; `feature/ola2` entró como #109. Diez ramas remotas viejas ya contenidas en `main` siguen en GitHub: el
   control de permisos no dejó borrarlas (lista en el informe del 2026-11-14).
2. Probar la tanda de detalles en el navegador, en especial la columna «Estado» del Presupuesto a 1366 px (D13) y la
   tabla apilada de la Vista general (D14), que jsdom no mide.
3. Decisiones ratificadas en bloque el 2026-11-04
   ([bitacora/2026-10-30-preguntas-para-eugenio.md](2026-10-30-preguntas-para-eugenio.md)); quedan **a cotejar
   con el tutor** las que dependen de una fuente externa (IVSS, ligante, proxy de asfalto, tolerancia de receta,
   pintura, `t·km` y el IVA 16 %). Otra lista con datos de la empresa vive **solo en su equipo**.
4. Las preguntas de los diseños de F5 y las decisiones provisionales de F5 quedaron **ratificadas por delegación** el
   2026-11-13 («hazlas tú, todo el pendiente, te doy permiso»), igual que D-01 a D-36 del Word y las de la ola 2; todas
   siguen siendo reversibles (cada bitácora dice cómo).
5. El asistente de IA (T20): «luego» (2026-11-05), sin gasto por ahora.
6. **Worktrees (2026-11-24):** de 30 quedan 15. Se borraron 15 copias limpias, con autorización de Eugenio («sí,
   borra las seguras y respalda las bases primero»): sus bases, libros y archivos ignorados quedaron respaldados y
   verificados por SHA-256 en `C:\RespaldoSilice\worktrees-2026-11-24` (`MANIFIESTO.txt`), y las 5 ramas que solo vivían
   en el equipo, en `ramas-viejas-migracion.bundle`. Ninguna rama se borró. El 2026-11-25, con el visto bueno de
   Eugenio («para lo demas te acepto las instruccion para que lo hagsa»), se borraron también las 7 copias con archivos
   nuevos (`metasf`, `s2mb-componer`, `s2mi2`, `hist`, `s2madm`, `s2md2`, `demo`), después de comprobar sus 194 archivos
   contra el respaldo por SHA-256. En `s2mi2` seguía corriendo un servidor del 22/11 en el puerto 8670, sin conexiones,
   y se detuvo. Quedan 8 árboles. Esperan decisión de Eugenio:
   - 5 con cambios a medias (`tanda`, `s43`, `s2m3`, `s2mc`, `s2mb-maprex`);
   - `sf` (#100, núcleo), que espera al tutor.
7. Negar en el IDE de Antigravity la lectura de `docs/auditoria` y `data/confidencial` (en su línea de comandos ya está).
8. Revisar unas carpetas vacías que un agente dejó en `C:\c\Users\...`.
10. Topes del lector (2026-11-12): las tres decisiones del árbitro anterior están **resueltas**: (a) y (b) con código
   (`feature/tanda-2026-11-12`) y (c) en local: los libros reales pasan los topes y la réplica, muy lejos del límite. Las cuatro decisiones de
   esa rama se **simularon** y quedan como están
   ([acta](2026-11-12-decisiones-topes-simulacion.md)): las combinadas cuentan; las valuaciones pasan por la
   guardia (el .xlsm se rechaza como en toda subida); se recorren todas las hojas; 20.000 filas por hoja también en las
   listas. Eugenio puede revertir cualquiera. Con Eugenio ausente se simularon y decidieron también
   ([acta §6](2026-11-12-decisiones-topes-simulacion.md); registro completo en el Word «Decisiones arbitradas
   por Claude - Silice.docx» de su Escritorio): (d) la báscula lee del .xlsx `MAX_COLUMNAS + 1` columnas; (e) sin el
   permiso explícito `SILICE_PERMITIR_DEPURACION_VENTANA=1`, que solo pone la humo, algo que pide el puerto de
   depuración abre el navegador en vez de la ventana; (f) el instalador de WebView2 de la CI exige el firmante
   `O=Microsoft Corporation`. Todas son reversibles y esperan su ratificación.
   **Por ratificar con el tutor:** el runtime de WebView2 abre por su cuenta conexiones a servicios de Microsoft
   (medido en la CI y en local, aunque se apaguen SmartScreen, el actualizador de componentes o la red de fondo;
   [bitácora V0 §3.6](2026-11-06-ventana-v0.md)). La humo ahora lo informa sin fallar. RNF-08 y RF-98
   dicen «0 conexiones salientes»: hay que declarar la excepción o sacar la ventana de lo que mide RF-98, como
   ya pasa con el navegador.
9. Tesis: aval del tutor para el PR #100, mediciones con personas (Med) y la respuesta de la Dirección de Investigación.
11. Prueba de punta a punta (2026-11-13, `feature/hoja-desperdicio`): con Eugenio ausente, cada decisión se **simuló**
   con datos ficticios y se eligió la mejor; todas son reversibles (cada bitácora dice cómo) y quedaron **ratificadas por
   delegación** el 2026-11-13.
   - **Vial** ([bitácora](2026-11-13-e2e-vial.md)): D1, un renglón a mano y el mismo derivado de los tramos se
     advierten con VR8 en la auditoría (no se pregunta al llevar ni se reemplaza); D2, el tramo declara `suministro` y
     la demarcación `captafaros`, y llevar sigue siendo todo o nada; D3, VR4 lee la banda de la descripción del APU con
     el patrón ampliado del perfil, y Componer no pide la banda aparte.
   - **Plan y precios** ([bitácora](2026-11-13-e2e-precios.md)): D-2, la primera versión arma el plan por
     días, semanas o meses (la primera unidad que cabe); D-7, una tercera vía para la lista para armar, copiar la de la
     empresa en su moneda; D-8, el archivo se revisa antes y el alta de los insumos nuevos se confirma (los de otra
     unidad nunca); D-11, una fila sin fecha o sin fuente toma las de la lista; §3.1, los precios convertidos se leen
     con dos decimales y la celda guarda el exacto.
   - **Front y textos** ([bitácora](2026-11-13-e2e-front.md)): D1, el perfil del libro se elige de una lista
     del servidor; D2, AH11 avisa cuando casan menos de la mitad de dos o más renglones enlazados (ADVERTENCIA); D3, el
     «Motivo» de Versiones dice el tipo y la fuente; D4, la lista de sugerencias se abre arriba si abajo no cabe.
   - **Con el tutor**: los expedientes de `core/` que dejó la prueba (§5, punto 6).
12. Depuración unida (2026-11-17; Eugenio ausente, cola activa): cinco decisiones **simuladas** y elegidas, todas
   reversibles ([acta](2026-11-17-decisiones-simuladas.md)). DS-3 cambia una conducta: si alguien edita en
   Componer **solo el reparto del desperdicio** y la cantidad queda igual, la edición se rechaza con un mensaje que lo
   explica, en vez de perderse sin aviso al cerrar. Guardar ese reparto sin crear versión queda como mejora en el
   plan de desenredo. Faltan revisar y fusionar los PR de `feature/depuracion-unida` y `docs/sincronizar-agentes`.
13. Redondeo de los libros (2026-11-17, `feature/desenredo-cifras`, tarea 2.3 del plan de desenredo): **RS2-12 pasa
   de redondear al par a redondear al alza** (`ROUND_HALF_UP`). Es la decisión de Eugenio del 2026-11-17 (dos
   decimales al alza al presentar) aplicada a la franja de indicadores de la auditoría de un libro: `actual`, `meta`,
   `delta` y `delta_pct` salen ahora de `api/presentacion.py`. Solo cambia la mitad exacta: un Δ% de 0,125 se ve
   0,13 (antes 0,12) y un total de 1.000,125 se ve 1.000,13 (antes 1.000,12). El cálculo y los exactos de
   `totales_libro` y `totales_silice` no cambian. Para probar en el navegador: la franja de indicadores de un libro.
   La ola 2 cambia también otras salidas (`feature/desenredo-presentacion`, acta DS-14 a DS-19):
   - `/v1/indices/en-usd/ver` pasa al alza (tasa a 4 decimales y valor a 6); se ve en Índices → En USD.
   - `total_texto` de `/v1/entregas/resumen` pasa al alza; la pantalla Entregar no lo muestra.
   - Las cifras de los hallazgos del PDF (`_fmt`) redondean la mitad al alza y no muestran «-0» ni «+0».
   - El aviso de porcentajes distintos (`_pct`) lleva punto de miles desde 1.000 %.
   - En toda la API, un monto que redondea a cero sale «0.00», no «-0.00». Uno de más de unas 26 cifras sale exacto
     en vez de dar 500 (revisión de la ola 2, hallazgo 1, fijado en `tests/unit/test_api_presentacion.py`).

   Para probar en el navegador: la franja de indicadores de un libro y Índices → En USD.
14. Decisiones de Eugenio del 2026-11-18 ([acta](2026-11-17-decisiones-simuladas.md)):
   - **A.6 sí** (PR #121): deja sin efecto la DS-3. Guardar solo el desglose del desperdicio ya no se rechaza: escribe sus
     trazas sin crear versión.
   - **4.4 espera al experimento**: `aplicacion/hoja.py` sigue congelado (RS-9) y se parte en el próximo recongelado,
     junto con L5 y L7.
   - **P7 sí** (PR #120): cambiar de perfil reinicia las hojas marcadas.
   - **C9, descripción + unidad** (PR #119).

   **Ratificadas el 2026-11-18** por Eugenio («te doy permiso de lo que queda pendiente de fusionar y ratificar»):
   todas las decisiones simuladas DS-1 a DS-58 del acta, con la DS-48h (guardar solo el desglose, cuando otra persona
   guardó una versión más nueva, pide confirmar igual que una versión). La DS-3 quedó sustituida por A.6 y la DS-23
   (4.4) espera al experimento. La pila #110 a #122 está fusionada (§1).

   **Por ratificar:** las decisiones del árbitro DS-59 a DS-66 (prueba en vivo: el conteo físico cierra el pasado, ciclos de
   recetas con todas las versiones, valuación futura rechazada, CSV para Excel en español, partida pendiente con aviso en vez
   de 409, `calculo_de_regla` sobre `ast`, pendiente de otra carpeta, sección «Contraseña»), y las de la tanda técnica del
   2026-11-19, DS-67 a DS-76 (escrituras de la instalación con `BEGIN IMMEDIATE` solo en las rutas que deciden, cifras
   exactas sin notación científica, respuestas armadas antes del `commit`, índice de aprobaciones sin retener la carpeta,
   anular el último conteo físico, mezcla de mezclas en orden topológico, gráficos en el orden de su tabla, rótulo del
   desglose y fechas de las tablas), y las de la ola del 2026-11-19, DS-77 a DS-89 (PDF de hallazgos re-auditando el
   libro, sin fila en el historial, en el Visor y con el reloj del servidor; series de la demo corridas hasta el mes
   anterior y con poco asfalto y gasoil; carga de las series viales dentro de Índices, en un paso, una serie por
   archivo, con el módulo Riesgo y fuente y fecha obligatorias). El Word «Decisiones pendientes de Eugenio -
   2026-11-19.docx» de su Escritorio reúne todo lo que espera su respuesta. La P2 de ese Word partía de una premisa
   falsa: el PDF de hallazgos no existía y se construyó entero (acta DS-77).

   **Probado en vivo el 2026-11-18** ([bitácora](2026-11-18-prueba-en-vivo.md)): A.6, C9 y P7 funcionan en el
   navegador. La prueba de todas las ventanas dejó hallazgos que se arreglan en las ramas `feature/vivo-*` (§2) y otros
   que esperan una decisión (bitácora, §4).
15. **Sprint 1120b (2026-11-20; Eugenio presente al arrancar y delegó «según nuestra metodología»)**: las decisiones
   DS-90 a DS-127 del [acta](2026-11-17-decisiones-simuladas.md) quedan **por ratificar**. Cada una se revierte
   con el `git revert` de su verde. DS-75 (la opción A, solo en la lista de Guardar) y DS-117 (robustez de
   `elegir_opcion`, no el defecto de B1) se explican en las «Aclaraciones del orquestador» del acta. Además:
   - **Hook `block-libros-al-repo`:** dispara en falso con `sed` y `grep` de solo lectura. Hay que revisar la regla
     (`.claude/hookify.*.local.md`). Mientras, leer con Read o Grep en vez de rodear el bloqueo.
   - **Commit `534b382f`** (`feature/depurar-logica-1120`): el cuerpo del mensaje tiene una frase cortada («El resumen de
     la fusión pasa a ,»). Reescribir la historia espera decisión de Eugenio.

## 5. Trabajo técnico pendiente (orden recomendado)

> **Lista cerrada hasta la defensa (consejo del 2026-11-24, aprobado por Eugenio):** no se programa nada nuevo
> en auditoría, alertas ni estudio de mercado. Lo que se hace ahora y lo que espera a después de la defensa está en
> [bitacora/2026-11-24-consejo-auditoria-alertas-mercado.md](2026-11-24-consejo-auditoria-alertas-mercado.md).

Plan detallado, con el protocolo de trabajo con Gemini Flash por `agy` (Flash construye el parche, Claude lo aplica con
TDD y lo audita; árbitro de Claude xhigh en cada compuerta): [planes/PLAN_TANDA_DETALLES.md](../planes/PLAN_TANDA_DETALLES.md).

1. **Tanda de detalles**: aprobada (§3); falta la prueba de Eugenio en el navegador. Los mensajes «no existe en este
   caso» ya dicen «esta carpeta» (F8 C5; guardia `tests/unit/test_mensajes_sin_caso.py`).
2. **Autocompletado**: completo (PR #107).
3. **Libros con celdas lejanas: hecho** (2026-11-07, rama `feature/lector-topes`; 2026-11-12, `feature/tanda-2026-11-12`).
   El lector del libro conocido, la réplica del visor (con fórmulas o sin ellas), el lector de un APU por hoja y, antes
   del núcleo, las listas, los presupuestos de terceros, el Excel externo, las valuaciones y los índices del BCV pasan por
   los topes del lector; un libro hostil se rechaza en décimas de segundo con 422. La báscula lee como mucho 61 columnas (§4, punto 10 d).
4. **F7, F8 y F5**: construidas y corregidas tras el árbitro único (§3); faltan la prueba de Eugenio, ratificar las
   decisiones provisionales de F5 y V5 (V4 hecha el 2026-11-12). **Hecho el 2026-11-13** (`feature/hoja-desperdicio`):
   el desperdicio en la Hoja, que se muestra y se edita ([decisión](2026-11-13-desperdicio-en-la-hoja.md), por
   ratificar); las tildes de los dos avisos, con el experimento re-congelado
   ([acta](2026-11-13-recongelado-experimento.md)); la licencia del SDK de WebView2, idéntica byte a byte a la
   del paquete de NuGet 1.0.3856.49, como los DLL que viajan; y la prueba local del libro vial real
   ([bitácora](2026-11-13-libro-vial-real-local.md)), que encontró dos defectos ya corregidos.
5. **Hecho en la ola 2** (§3): de la prueba del libro vial real, bitácora §3: un perfil con varias hojas de presupuesto (una por
   frente), sumar una segunda fila de impuesto, avisar de una hoja que no sigue el prefijo del perfil, y poner un perfil
   local desde la interfaz. Las pruebas intermitentes del front con la máquina cargada `App.bienvenida` y
   `CostosDelPeriodo` (pasan solas). Las tildes que quedan en `aplicacion/hoja.py` (líneas del 422 de guardar) van en el
   próximo re-congelado.
6. **Lo que dejó la prueba de punta a punta** (2026-11-13; §4 y §5 de cada bitácora):
   - **Expedientes de `core/` propuestos, no aplicados** (necesitan el aval del tutor): `crear_lista_desde_archivo`
     (`core/catalog/precios.py`) pierde la fila de un equipo o una mano de obra que trae unidad, porque casa por la
     unidad de la fila y el catálogo los guarda sin ella, y no guarda la fecha ni la fuente de cada fila
     ([precios §5](2026-11-13-e2e-precios.md)); `_num` de `core/verification/reglas.py` escribe R1 con punto
     decimal, y R6 y otros mensajes del núcleo van sin tildes ([front §4](2026-11-13-e2e-front.md)).
   - **Hecho en la ola 2** (re-congelado del 2026-11-13, [acta](2026-11-13-recongelado-experimento-2.md)). Era, para el próximo re-congelado de `aplicacion/hoja.py`: que `_estado_de_precio` mire la fuente declarada de
     cada precio (D-17, que no se pudo arreglar desde la vista) y `con_plan_por_rendimientos` use `plan_que_cabe`;
     «+ Administración» con tilde; y que `estado_de_items` no reparta por partida un hallazgo que ya cita su renglón.
   - **Hecho en la ola 2** (todo lo que era «Sin hacer»): la cantidad de 0,001 que se lee «0,00» en la pestaña APU (no se localizó: hace falta la celda
     exacta); la celda del precio redondeada en reposo y exacta al editarla (`TablaInsumos`); el selector de partida
     de las valuaciones de Control, que ofrece un solo renglón por código; elegir la hoja del presupuesto aparte del
     perfil; `suministro` en `frontend-desktop/src/api/vial.ts` (hoy no hace falta).
   - **Notas del árbitro (ronda 2), para Eugenio**: un plan armado por meses («Mes n») se muestra en la pestaña del
     plan como si fuera por días y Control pide a mano los días por período (5 por omisión; un mes son 20); y la salida
     del 422 de más de 10.000 días («cree el plan y asigne más cuadrillas») no se puede seguir desde la pantalla, que
     pide el plan antes que las cuadrillas. VR4 lee la banda con el `patron_banda` del perfil del libro de la
     instalación: un perfil local mal escrito apaga la lectura y deja un INFO. El verde `2b436af1` relajó, sin
     declararlo, el nombre accesible del aviso AH11 a su texto.
   - **Funciones que faltaban, hechas en la ola 2** (§3): llevar a la Hoja el libro auditado, el presupuesto por frente,
     el PDF, los índices del BCV en USD y los parámetros editables en Componer.
7. **Lo que dejó la ola 2** (bitácoras de cada línea, §4; [árbitro](arbitrajes/ola2-claude-xhigh.md)):
   expedientes de `core/` propuestos, no aplicados (aval del tutor): `Catalogo.cargar_composicion` y la colección de
   precios de la lista en la misma sesión (línea 3, hoy esquivado en `aplicacion/libro_a_la_hoja.py`), y el saldo por
   renglón de las valuaciones (`origen_id` en `LineaValuacion` y `PartidaBase`, línea 1 §8). Mejora anotada: la
   defensa de `patron_banda` sigue siendo una heurística (lo peor que acepta es cúbico).
8. **Lo que dejaron los anexos, A.6 y A.9** (2026-11-18, actas DS-52, DS-57 y DS-48):
   - **Hecho el 2026-11-19** (tanda técnica, acta DS-67 a DS-76): DS-52 (los `Decimal` de `api/rutas/` pasan por
     `exacto`), DS-57 (las rutas arman su respuesta antes del `commit`; aprobaciones escribe su índice después, sin
     retener la carpeta), el botón «Guardar el desglose…» de la franja y de Versiones, el rótulo «AF-LLAVE, material
     n.º 1» y el manual. **Hecho en el sprint 1120b** (2026-11-20, `feature/desperdicio-responsable`): DS-48g, quién guardó el desglose
     (migración `caso_0024_desperdicio_responsable`), y DS-75 en su opción A, el insumo en el rótulo, solo en la lista de
     Guardar (DS-97). Queda como mejora: «Versiones» y «Revisar» siguen sin el insumo. El acta de 2026-11-19 había elegido
     la opción B para DS-75: por ratificar.
   - **4.4, L5 y L7:** entran en el próximo recongelado del experimento.
   - **Ola 5:** salir de los ciclos, con `Catalogo.rendimiento_vigente` en `core/`. Espera el aval del tutor.
9. **Ola del 2026-11-19** (acta DS-77 a DS-89): **hecho** el botón «Descargar PDF» del Visor, con una línea que dice qué
   baja (manual §12.2; Eugenio lo conservó y pidió ese nombre), la carga de las series viales en Índices del BCV (manual §9.4) con el enlace desde Riesgo, y la obra de la
   demostración con asfalto y gasoil, cuyas series se siembran corridas hasta el mes anterior (manual §10.6). **Hecho en el sprint 1120b**
   (2026-11-20, `feature/riesgo-mapa-guardado`, DS-90 a DS-94): el caso guarda por versión la serie que mueve cada insumo
   (migración `caso_0023_riesgo_mapa`). Queda como mejora, si Eugenio quiere ver más movimiento en Riesgo, una obra aparte para él (hoy la reserva de la demo es pequeña, unos 74 USD, para no
   desequilibrar Control).

### Declarado fuera de alcance (sprint 1120b, 2026-11-20)

- Tildes en `adapters/espacio/planos/`: el módulo entero va sin tildes.
- ~~JPEG del aviso de imágenes (B5)~~: resuelto en la ola 1121 (L3, `e5df9a3b`).
- Carrera estrecha entre `GET /insumos` y un guardado en vuelo de Riesgo.
- `aplicacion/revision.py` llega a 992 líneas tras la ola 1121 (L1); el tope de la guardia es 1000 y conviene partirlo
  antes del siguiente cambio.
- El patrón de DS-58 (A5) quedó copiado en `aplicacion/elaboracion.py`, `aplicacion/hoja_vial.py` y
  `aplicacion/libro_a_la_hoja.py` (nota 5 del árbitro): un ayudante común es una mejora opcional.
- Sin cambio de código por decisión: DS-100 (C4, cerrar el diálogo de anular conteo) y DS-109 (A13, prueba de guarda).
- Sin cambio por ser falso positivo: A10, B9 y C7 de la auditoría del 2026-11-20.
