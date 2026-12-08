# Estado del proyecto

**Actualizado:** 2026-12-07 (cierre del día) · lo mantiene el orquestador (Claude) al cerrar cada fase o al fusionar un PR.

Esta página es la **única fuente del estado actual**. Los planes de la raíz y de [planes/](planes/) y la
[bitácora](bitacora/) cuentan cómo se llegó aquí; si dicen otra cosa, manda esta página. Las cifras de pruebas y de
requisitos no se repiten aquí: viven en su fuente ([metodologia.md §5](metodologia.md)). Lo que esta página decía hasta
el 2026-12-06, punto por punto, está tal cual en el [estado histórico](bitacora/2026-12-06-estado-historico.md). Allí
está también, en su última sección, lo que la página de `main` contaba de `feature/front-b1` (#163).

## Tablero (2026-12-07)

**Nota del cierre del 2026-12-07.** `origin/main` está en `f8230f70` (#189). Hoy se fusionaron #182 a #190:
- #182 (`7ff77175`, prueba intermitente de Actividad) y #183 (`1075e179`, D-1);
- #184 (`906d51f3`, esta página al día);
- la ronda 2 de validación: #185 (`e14903ff`), trazabilidad de RF, con RF sin prueba de 87 a 31; y #186 (`f879df1f`), mypy estricto en `seguridad/` (29 errores a 0) y el trinquete de su lista;
- la ronda 3, lotes 1 a 3 de complejidad: #187 (`898fe91f`), #188 (`92a91c96`) y #190 (`1f37845e`);
- #189 (`f8230f70`): lo sellado, el carril del núcleo (AUD-E1 a AUD-E6, rebanada 1 de E6) y el re-congelado único. La etiqueta `reglas-congeladas-2026-12-07` está sobre `e384f2b4` y publicada en GitHub. Su acta es [2026-12-07-recongelado-unico](bitacora/2026-12-07-recongelado-unico.md). Los seis scripts que calculan la cifra de detección quedaron sellados.

Pendiente y decisiones del día: el trinquete de complejidad baja de 118 a 61 en la rama `docs/cierre-2026-12-07` (`21760120`), que pasa a `main` con esta página. La guardia del núcleo tiene la decisión de Eugenio «Afinar la guardia» (§4). El hookify de `core/` vuelve a estar encendido. El reloj único del producto queda pendiente (§5, punto 10).

Decisiones de Claude del día, anotadas en §4: la huella de hallazgos de AUD-E4 tiene colisiones conocidas (R11 y R12, y el aviso de tolerancia), fijadas por pruebas, y se corrigen con un expediente nuevo antes de construir P2; la rebanada 2 de AUD-E6 (los PRAGMA, unos 192 archivos) pasa a después de defender con la 3; las actualizaciones mayores de Dependabot (#167, #169 a #173, #175, #176 y #178) esperan a después de defender, y las menores (#168, #174, #177 y #179) entran en un lote con revisión.

**2026-12-06, con la marca ya puesta: Eugenio decidió «Adelantar ya».** Lo que este tablero, el calendario y §5 fechan «del 17 al 31-12» o «después de `medicion-v1`» empieza desde ahora: lo sellado (tarea 5, `a_decimal` y AUD-E5, con un solo re-congelado con acta) y las fusiones de la rama de documentos, la CI del tutor, D-1 y el carril del núcleo, cada una con su CI en verde y con aviso a Eugenio antes de fusionar. La marca la puso Claude por su encargo: «pon la marca tu con recomendaciones de ECC y ub mode». Las sesiones con personas siguen usando `medicion-v1`, que no cambia.

| Bloque | Dónde | Estado | Qué falta | Quién |
|---|---|---|---|---|
| Rediseño del front: cara «Papel y resaltador», Presupuesto nuevo y Auditar un libro | `main`: PR #163, unión `fc3fd7c6` | Fusionado el 2026-12-06; CI de `main` 47661092333 en verde | Nada. El front quedó reabierto (fila «Front») | Claude lo fusionó con la aprobación de Eugenio |
| Cadena con IA, Etapa 0: protocolo, bancos ficticios y medición de A y B | `main`: PR #164, unión `073b8202` | Fusionado el 2026-12-06. Antes se unió `main` en la rama (`23ddeac6`) y su CI 47661291880 salió en verde. CI de `main` sobre `073b8202`: 47663551698, en verde en el intento 2 (el 1 falló solo en una prueba intermitente; fila de abajo) | Nada | Claude lo fusionó con la aprobación de Eugenio |
| Marca `medicion-v1`: la versión que se mide con personas | `main`: etiqueta anotada `f4905816` sobre `073b8202`, publicada en GitHub | Puesta el 2026-12-06. Antes se comprobó que `core/`, `aplicacion/hoja.py` y los 11 archivos sellados no cambiaron desde `reglas-congeladas-2026-11-24` (`git diff` vacío) | Nada. Las sesiones con personas usan esta versión | Claude |
| Pruebas intermitentes de la interfaz | `EspacioDeCuenta.test.tsx` (#180) y `Actividad.test.tsx` (#182) | Arregladas de raíz y fusionadas (#182 el 2026-12-07, `7ff77175`) | Nada | — |
| Etapa 2: especificaciones A y B, y el ERS con RF-243 y RF-244 | `main`: PR #165 | Fusionado el 2026-12-06 | Nada | — |
| Auditoría del tutor, parte de CI (R8 y R13) | `main`: PR #166 | Fusionado el 2026-12-06 | Nada | — |
| Deuda D-1 | `main`: PR #183, unión `1075e179` | Fusionado el 2026-12-07. Antes se unió `main` en la rama (`9e1f4b9e`); revisor independiente de ECC: APROBADO, sin hallazgos; CI en verde | La 17 (en parte) y la 26 (TLS, con la ventana real); la 5 va con lo sellado | Claude |
| Índices de `instalacion.db` (`ins_0019`, resto de la tarea 23) | `main`, con D-1 (#183) | Hecha | Nada | — |
| Carril del núcleo: AUD-E1 a AUD-E4, AUD-E3 y AUD-E6 (rebanada 1, Excel), y el re-congelado único | `main`: #189, unión `f8230f70`, desde `feature/sellado-tras-medicion` | Fusionado el 2026-12-07, junto con lo sellado. Los veredictos de los revisores de ECC (APROBADO CON MENORES) van en la bitácora del carril. Decisiones del 2026-12-07 en §4 | La rebanada 2 de AUD-E6 (PRAGMA) pasa a después de defender, con la 3 | Claude |
| Validación, ronda 2: trazabilidad y mypy | `main`: #185 (`e14903ff`) y #186 (`f879df1f`) | Fusionados el 2026-12-07. RF sin prueba: 31 (eran 87). `seguridad/` en mypy estricto, con 29 errores a 0 | Los 31 RF sin prueba (meta 0, §5) | Claude |
| Validación, ronda 3: complejidad, lotes 1 a 3 | `main`: #187 (`898fe91f`), #188 (`92a91c96`) y #190 (`1f37845e`) | Fusionados el 2026-12-07. Funciones con complejidad mayor que 10: 118 en `main`; 61 en la rama `docs/cierre-2026-12-07` (`21760120`), pendiente de fusionar | Lotes 4 a 7 y lo que esperaba a lo sellado (§5, punto 11); meta de 40 o menos | Claude |
| Reloj único en el producto (hora de Caracas) | `origin/main` (`f8230f70`): 18 líneas de producto y 3 de `core/` (§5, punto 10) | Pendiente. Da otro día solo en un equipo fuera de UTC−4, en las horas que su desfase cruza la medianoche de Caracas (§5, punto 10) | Pasar esas líneas al reloj único del programa; las de `core/` pasan por expediente | Claude |
| NUC-E1: alias «ton» y «litro» en el núcleo | PR #100, `feature/nucleo-alias-ton-litro` | Aval comunicado; en conflicto con `main`; su CI del 2026-11-04 falló. No se fusionó el 2026-12-06: cambia `core/` y la huella del experimento | Ponerlo al día y fusionarlo después de `medicion-v1`, en la tanda del 17 al 31-12 | Claude lo pone al día y lo fusiona, con el visto bueno de Eugenio |
| Lo sellado: tarea 5 de D-1, `a_decimal`, L5, L7 y AUD-E5 | `main`: #189, `f8230f70` | Hecho el 2026-12-07, con un solo re-congelado y su acta. `aplicacion/hoja.py` quedó partido en `aplicacion/hoja/` | Los expedientes que tocan reglas selladas y no entraron en #189: después de `medicion-v1` (§5, punto 2) | Claude |
| Anteproyecto v9 y reparto con Nicolaz | Word, fuera del repositorio | 3 comentarios sin responder; DR7 sin hablar | Responderlos; hablar DR7 | Eugenio |
| Escritos formales: carta a la empresa y mensaje al experto | Carpeta «Decisiones Silice», fuera del repositorio | En pausa por decisión de Eugenio (2026-12-03, §4) | Nada, hasta que Eugenio los retome | Eugenio |
| Código terminado antes de marzo | [Enmienda del plan maestro del 2026-12-06](planes/2026-11-29-plan-maestro-tesis.md) | Decidido por Eugenio el 2026-12-06 | Seguir el calendario de abajo | Claude, el código; Eugenio, la tesis |
| Capacidades A (cotizaciones) y B (sentido de los APU) | Especificaciones en `feature/etapa2-especificaciones` | Aprobadas; sin construir | Empezar del 17 al 31-12; completas, con sus pantallas, en enero; piloto y corrida oficial con la API del 1 al 15-02 (tope 20 USD) | Claude |
| Front (`frontend-desktop/`) | — | Reabierto el 2026-12-06 al fusionar #163 (Eugenio: «Al fusionar #163»), solo para las pantallas de A y B y la de miembros | Lo demás del front sigue para después de medir (§5, punto 7) | Claude |
| Metas de código ordenado y validado (mención publicación) | §5 | Adoptadas por Eugenio el 2026-12-06; cifras medidas el 2026-12-07 (§5) | Llegar a cada meta (§5; el plazo lo fija la enmienda del plan maestro) | Claude |

### Calendario hasta el código terminado (decisión de Eugenio, 2026-12-06)

Eugenio: «me gustaría terminar antes de marzo para tener un margen de pruebas y control, en ese tiempo yo escribo la
tesis con Nicolaz y los expertos». Manda la
[enmienda del plan maestro del 2026-12-06](planes/2026-11-29-plan-maestro-tesis.md).

| Cuándo | El código (Claude) | Eugenio |
|---|---|---|
| Hasta el 16-12 | Cerrar D-1 y el carril del núcleo en ramas | Hecho el 2026-12-06: #163 y #164 fusionados y `medicion-v1` puesta. Hecho el 2026-12-07: D-1 (#183) y el carril del núcleo (#189), en `main` |
| Del 17 al 31-12 | Lo sellado, hecho el 2026-12-07 en #189 con un solo re-congelado y acta; empezar las capacidades A y B en paralelo; abrir y fusionar los PR de después de `medicion-v1` | Dar el visto bueno a cada fusión |
| Enero | A y B completas, con sus pantallas, y el orden del código | Escribir la tesis con Nicolaz y los expertos |
| Del 1 al 15-02 | El piloto y la corrida oficial con la API (tope 20 USD) | Sigue la tesis |
| Del 16 al 28-02 | La validación y la marca `v2.0-tesis`: código terminado | Sigue la tesis |
| Marzo | Margen de pruebas y control: solo arreglos | — |

### Lo que depende de Eugenio, en el orden en que conviene hacerlo

1. **Hablar DR7 con Nicolaz.** El tope era hoy, 2026-12-06 (con D6).
2. **Responder en el Word de la v9 los 3 comentarios:** la fuente de las 4 horas y las 4 reuniones, el día de la
   Gaceta 6.806 y los editores de Hart y Staveland.
3. **Antes de la prueba con personas** (sobre `medicion-v1`, puesta el 2026-12-06), ratificar las tarjetas T8 (§4).
4. **Dar el visto bueno a la fusión del PR #100**, que va puesto al día antes (cambia `core/`). #165, #166, #183 y #189
   ya están en `main`. Claude abre el PR y lo fusiona cuando su CI está en verde.
5. **Enero y febrero:** escribir la tesis con Nicolaz y los expertos.
6. **Opcional:** decir si quiere una ruta para cambiar el alcance de una clave de API. Hoy se revoca la clave y se crea
   otra.

Sin fecha: lo que está en §4. Los escritos formales siguen en pausa por su decisión. La tesis se entrega en
**junio de 2027**.

### Reglas que rigen hoy

- **El plan maestro manda** (2026-11-29, [plan](planes/2026-11-29-plan-maestro-tesis.md)). Toda idea nueva va a la
  lista «después de defender». **Lista cerrada hasta la defensa** (consejo del 2026-11-24,
  [bitácora](bitacora/2026-11-24-consejo-auditoria-alertas-mercado.md)): no se programa nada nuevo en auditoría,
  alertas ni estudio de mercado.
- **Hasta `medicion-v1`** (tope 2026-12-16; [acta](bitacora/2026-11-25-acta-reestructuracion-front.md)): en `main` no
  cambian `core/`, los archivos sellados por la etiqueta `reglas-congeladas-2026-11-24` ni `aplicacion/hoja.py`. La
  etiqueta está sobre `723fb7ed` y guarda la huella SHA-256 de reglas, umbrales, criterio de fracaso y taxonomía de
  plantilla. La prueba con personas se hace sobre esa versión, y nada cambia entre sesiones. Eugenio ratificó
  «Respetar el sello» el 2026-12-06: «Sí, hasta medicion-v1». Por eso el PR #100 no entró con #163 y #164. La marca
  quedó puesta el mismo 2026-12-06 (tablero). Desde el 2026-12-07 el sello es el de `reglas-congeladas-2026-12-07`
  (`e384f2b4`), el único re-congelado, con su acta (`bitacora/2026-12-07-recongelado-unico.md`). `medicion-v1` no
  cambia: las sesiones con personas siguen con ella.
- **Aval del tutor.** El 2026-12-06 Eugenio escribió: «el tutor avala toda decisión». Queda como aval comunicado por
  Eugenio para todo lo que esperaba al tutor: el PR #100 (NUC-E1), los
  [expedientes AUD-E1 a AUD-E6](expedientes/2026-12-03-expedientes-auditoria.md), los expedientes de `core/` de §5 y
  lo que §4 dejaba para cotejar con él. En el repositorio no hay firma ni acta del tutor. El aval no levanta el sello:
  lo que toca reglas selladas o `aplicacion/hoja.py` espera a `medicion-v1`.
- **Hookify.** La regla que bloquea `core/` (`.claude/hookify.bloquear-core-sin-expediente.local.md`) se apagó el
  2026-12-06 con autorización de Eugenio («Apágala tú»). Se encendió de nuevo al cerrar el carril del núcleo (#189,
  2026-12-07): `enabled: true` en el archivo y en las copias de `.worktrees/sf` y `.worktrees/tanda`.
- **Guardia del núcleo** (decisión de Eugenio del 2026-12-07): cuenta como incorporación de un dominio solo la creación
  de `adapters/<X>/` o `ml/<X>/`. Ver §4.
- **Código terminado antes de marzo** (2026-12-06): el calendario de arriba. La marca final se llama **`v2.0-tesis`**:
  `v1.0-tesis` ya existe (2026-10-15, «release: version 1.0 para la tesis», sobre `v1.0.0`) y una etiqueta publicada
  no se mueve ([enmienda del plan maestro](planes/2026-11-29-plan-maestro-tesis.md)).
- **El front está reabierto desde el 2026-12-06**, al fusionar #163 (Eugenio: «Al fusionar #163»), solo para las
  pantallas de A y B y la de miembros. Lo demás del front sigue para después de medir (§5, punto 7).
- **Metas de código ordenado y validado para la mención publicación** (2026-12-06, Eugenio: «Adoptarlas»): §5.
- **La API de Gemini va al final** (2026-12-02): Eugenio dijo «dejemos pendiente esa api, ese será el último paso que
  hagamos» (§4). Con el calendario, el piloto y la corrida oficial van del 1 al 15-02.
- **Quién fusiona** (desde el 2026-12-06): Claude abre cada PR y lo fusiona en `main` con el visto bueno de Eugenio,
  cuando su CI está en verde. Así entraron #163 y #164 (Eugenio: «fusiona las PR necesarias, lo apruebo») y así van las
  fusiones de después de `medicion-v1`. El trabajo nuevo vive en ramas `feature/*`, con su PR.

## 1. Qué hay en `main`

`origin/main` está en `f8230f70` (PR #189, 2026-12-07), con la marca `medicion-v1` (etiqueta anotada `f4905816`) y la
etiqueta `reglas-congeladas-2026-12-07` (`e384f2b4`), y es **el programa completo**:
- la API FastAPI (`api/`) y la interfaz React (`frontend-desktop/`), en un solo proceso Uvicorn;
- los módulos Auditoría, Presupuestos y obras, y Producción;
- el instalador con huella SHA-256 firmada.

Streamlit y el Visor 3D se retiraron el 2026-10-21 (enmienda de [arquitectura.md](arquitectura.md)). Lo que entró el
2026-12-07 está en la nota del tablero (#182 a #190); lo último, #189, trae lo sellado, el carril del núcleo y el
re-congelado único. Lo que entró el 2026-12-06, lo fusionó Claude con la aprobación de Eugenio:
- **#163, la reestructuración del front** (`feature/front-b1`; unión `fc3fd7c6`; CI de `main` 47661092333 en verde):
  la cara «Papel y resaltador» en claro y oscuro, el marco y el Inicio, el Presupuesto nuevo (B1), Auditar un libro con
  su «Qué hacer» (B2), el registro con código de 20 caracteres, las notificaciones y la fecha de entrega, la actividad
  por persona, los gráficos y la accesibilidad. Trae también E3 (el cliente en la cabecera de la obra) y E4 (los avisos
  agrupados en uno). Sus requisitos son RF-215 a RF-225 (enmienda del 2026-11-28 del [ERS](ERS.md)). No cambió `core/`
  ni `aplicacion/hoja.py`. Qué trae en detalle, cómo se verificó y su plan de cierre: la última sección del
  [estado histórico](bitacora/2026-12-06-estado-historico.md).
- **#164, la Etapa 0 de la cadena con IA** (`feature/cadena-ia`; unión `073b8202`): el
  [protocolo de evaluación](tesis/2026-11-29-protocolo-evaluacion-ia.md) de A y B, los bancos ficticios con su línea
  base y su medición (`scripts/medicion_ia/`), y los ADR 13 a 18, con el árbitro aprobado. Antes de fusionarlo se unió
  `main` en la rama (`23ddeac6`; el único conflicto, `CHANGELOG.md`, se resolvió conservando las dos entradas) y su CI
  47661291880 salió en verde. El árbol de `073b8202` es el mismo de `23ddeac6`. CI de `main` sobre `073b8202`:
  47663551698, en verde en el intento 2; el intento 1 falló solo en la prueba intermitente
  `frontend-desktop/src/marco/EspacioDeCuenta.test.tsx:161` (§5, punto 9).

GitHub borró las ramas `feature/front-b1` y `feature/cadena-ia`. Antes de eso, lo último había sido la fase B0 de la
reestructuración del front (#161) y esta página al día (#162). Lo que entró del 2026-11-04 al 2026-11-26, PR por PR,
está en el [estado histórico](bitacora/2026-12-06-estado-historico.md), §1; lo que cambia en cada versión, en el
[CHANGELOG](../CHANGELOG.md).

## 2. PR y ramas abiertas

Comprobado el 2026-12-07 con `gh pr list --state open` (fuera de Dependabot solo queda #100; las 13 de Dependabot están
en §4) y `gh pr list --state merged`. #163 y #164 se fusionaron el 2026-12-06, y #182 a #190 el 2026-12-07 (§1).

| PR o rama | Qué trae | Estado |
|---|---|---|
| #100 `feature/nucleo-alias-ton-litro` (dd70dfa1) | Alias «ton»→t y «lt»/«litro»→l en `core/contracts/unidades.py` (expediente NUC-E1, [bitácora](bitacora/2026-10-sf-expedientes.md)) y su re-congelado del 2026-11-04 | Aval comunicado (2026-12-06). En conflicto con `main`; su CI del 2026-11-04 falló en Ubuntu y Windows. No se fusionó el 2026-12-06: cambia `core/` y la huella del experimento, así que va después de `medicion-v1` (tablero). Claude lo pone al día |
| `feature/etapa2-especificaciones` | Especificaciones A y B, el plan de D-1, las enmiendas del ERS (hasta RF-243 y RF-244), las bitácoras de D-1 y los expedientes de la auditoría del tutor | En `main` con el PR #165 (`3e41b178`, 2026-12-06) |
| `feature/auditoria-tutor-ci` (dc9e4ab5) | R8 (Actions fijadas por SHA y vigilancia de dependencias) y la CI de R13 (cobertura de `aplicacion`, `produccion` y `fusion`; piso global del 90 % en Linux) | En `main` con el PR #166 (`5197bb16`, 2026-12-06) |
| `feature/deuda-d1` (788a07ad) | D-1 unida (tablero), con los índices de `instalacion.db` | En `main` con el PR #183 (`1075e179`, 2026-12-07) |
| `archivo/b1-11-intento` (f13ad7f1) | El intento de B1-11 de Gemini, que no quedó en verde (tarea T11 del plan de cierre del front) | No se fusiona. Su trabajo no está en ninguna otra rama: borrarla lo decide Eugenio |

**Solo en el equipo, sin subir:** la única de la lista anterior, `feature/auditoria-nucleo` (en `.worktrees/sf`), está
en `main` con #189 (`f8230f70`, 2026-12-07).

**Se pueden borrar** (su trabajo ya está en otra rama; las borra Eugenio):
- **Ya en `main` (10):** `docs/plan-f6`, `feature/f6-t7-cartera`, `feature/integracion-fases`, `feature/lector-topes`,
  `feature/manual-f4`, `feature/tanda-2026-11-12`, `feature/tanda-detalles`, `feature/ventana-v4`,
  `feature/vial-16c` y `fix/ventana-arbitro`.
- **Unidas en `feature/deuda-d1` (8):** `feature/deuda-d1-calidad`, `feature/deuda-d1-cifras`,
  `feature/deuda-d1-datos`, `feature/deuda-d1-errores`, `feature/deuda-d1-front`, `feature/deuda-d1-frontera`,
  `feature/deuda-d1-membresia` y `feature/deuda-d1-seguridad`.
- **Ya en `main` con su PR (2026-12-07 y antes):** `feature/deuda-d1` (#183), `feature/auditoria-nucleo` (#189),
  `feature/etapa2-especificaciones` (#165) y `feature/auditoria-tutor-ci` (#166). Los borra Eugenio.

Los `.worktrees/` son copias de ramas de trabajo y **no** describen el programa actual. Hoy hay dos, `sf` y `tanda`. El
paso 0 de D-1 retiró los demás el 2026-12-02; su trabajo único quedó en ramas locales `archivo/*`, y sus datos, fuera
del repositorio, en `C:\RespaldoSilice\worktrees-2026-11-24` y `C:/Users/euger/Silice-respaldos/2026-12-02`.

## 3. Trabajo en curso

- **Índices de `instalacion.db`** (resto de la tarea 23 de D-1; R12, H07): hecho y unido a `feature/deuda-d1`
  (788a07ad) el 2026-12-06.
- **Carril del núcleo:** cerrado en `main` con #189 (2026-12-07). Queda la rebanada 2 de AUD-E6 (PRAGMA), después de
  defender (§4). La regla de hookify que bloquea `core/` volvió a encenderse.
- **Trinquete de complejidad** (rama `docs/cierre-2026-12-07`, `21760120`): 118 a 61. Pasa a `main` con esta página.
- **Ronda 3 de validación:** lotes 4 a 7 y lo que esperaba a lo sellado (§5, punto 11).

Lo último que se cerró, con su bitácora:
- **2026-12-07:** la ronda 2 de validación (#185 y #186), la ronda 3 de complejidad (lotes 1 a 3: #187, #188 y #190), el
  re-congelado único y el carril del núcleo (#189). Actas: [ronda 2](bitacora/2026-12-07-validacion-ronda-2.md) y
  [re-congelado](bitacora/2026-12-07-recongelado-unico.md). También D-1 (#183) y la prueba intermitente de Actividad (#182).
- **2026-12-06:** #163 y #164, fusionados en `main` (§1). Con #163 quedan resueltas las decisiones E1 a E5 del
  [plan de cierre del front](planes/2026-11-28-plan-cierre-rama-front.md): E1 y E2 el 2026-12-03, E3 y E4 construidas
  en `23accdfb` y E5 (fusionar el PR) el 2026-12-06.
- **2026-12-06:** la marca `medicion-v1`, etiqueta anotada `f4905816` sobre `073b8202`, publicada en GitHub. Antes de
  ponerla se comprobó que `core/`, `aplicacion/hoja.py` y los 11 archivos sellados no cambiaron desde
  `reglas-congeladas-2026-11-24` (`git diff` vacío).
- **2026-12-06:** la membresía por caso (tarea 25), unida en `feature/deuda-d1`
  ([bitácora](bitacora/2026-12-06-d1-membresia.md)).
- **2026-12-06:** las líneas de seguridad (tareas 21 y 22) y de datos (tarea 23), unidas
  ([bitácora](bitacora/2026-12-06-d1-seguridad-y-datos.md)).
- **2026-12-03:** las olas 1 y 2 de D-1 ([ola 1](bitacora/2026-12-03-d1-ola1-cierre.md),
  [ola 2](bitacora/2026-12-03-d1-ola2-cierre.md)), con el cuarto re-congelado del experimento por las tareas 2 y 20.
  Su acta, `docs/bitacora/2026-12-03-recongelado-experimento-4.md`, vive en `feature/deuda-d1`.
- **2026-12-03:** la auditoría técnica del tutor, H01 a H22 y R1 a R15
  ([bitácora](bitacora/2026-12-03-auditoria-del-tutor.md)).
- **2026-12-02:** la Etapa 2, olas 3 a 5 ([bitácora](bitacora/2026-12-02-etapa2-olas-3-a-5.md)).
- **2026-12-01:** la Etapa 0 de la cadena con IA, en `main` desde el 2026-12-06 con #164 (estado histórico, §4).
- Lo que esta sección contaba hasta el 2026-12-03 (F6, autocompletado, tanda de detalles, F5, F7, F8 y la ola 2) ya
  está en `main` (estado histórico, §3).

## 4. Lo que espera a Eugenio

El orden de lo urgente está en el tablero. Aquí va el detalle y lo que no tiene fecha.

### Decisión de Eugenio del 2026-12-07

| Decisión | Texto de Eugenio | Qué queda |
|---|---|---|
| La guardia del núcleo (`scripts/meta_alpha.py`, `_ramas_adaptador`) | «Afinar la guardia» (2026-12-07) | Cuenta como incorporación de un dominio solo la creación de `adapters/<X>/` o `ml/<X>/` (`_ramas_adaptador` extiende la regla a `ml/`; NORMAS.md:44 y :168 nombran solo `adapters/`). Se endureció tras tres rondas de revisión de arquitectura: renombres con `--no-renames`, base común, punto de partida original de la rama y fusiones de pulpo. Su límite está en el docstring: un dominio troceado en PR sucesivos, cuyo segundo PR nace después (apilado o rebasado), lo cubre la revisión humana |

### Decisiones de Claude del 2026-12-07 (reversibles; Eugenio puede cambiarlas)

| Decisión | Por qué | Cómo se revierte |
|---|---|---|
| AUD-E4 queda en la forma (a) con sus colisiones conocidas enumeradas en `aplicacion/huella_hallazgo.py`: dos insumos de R11 o R12 usados por las mismas partidas, un insumo con varios R12 en la misma versión, insumos sin partidas, y el aviso de tolerancia de `BalanceVolumetrico`. Las dos primeras quedan fijadas por pruebas de caracterización (`tests/integration/test_huella_hallazgo.py`); la del aviso de tolerancia, no. La receta y las pruebas viven en `feature/auditoria-nucleo`, aún sin fusionar | Corregirlo exige tocar `core/verification/`, que los expedientes AUD-E1 a AUD-E6 no tocan. La huella solo la usa P2, que no existe | Un expediente nuevo antes de construir P2 cambia la receta, que vive en un solo lugar (`aplicacion/huella_hallazgo.py`) |
| AUD-E6: solo la rebanada 1 (Excel) antes del 16-12; la rebanada 2 (los PRAGMA de SQLite) pasa a después de defender, con la 3 | El planificador de ECC midió que la 2 obliga a sacar `crear_motor` de `core/` y a cambiar el import en unos 192 archivos, sin achicar la lista de `core/` que importa `sqlalchemy`. El expediente ya la condicionaba a «si caben» | Construirla cuando se haga la 3 (repositorios) |
| Dependabot: las mayores (#167, #169, #170, #171, #172, #173, #175, #176) y #178 esperan a después de defender; las menores con la CI en verde (#168, #174, #177, #179) entran en un lote con un revisor | Cambiar React Router, TypeScript, jsdom o huggingface-hub en el cierre del código es riesgo sin ganancia para la tesis; cuatro de las que esperan fallan en la CI (#169, #171, #173 y #178) | Fusionarlas cuando Eugenio lo pida |

### Decisiones de la tesis

| Decisión | Estado | Fuente |
|---|---|---|
| Título | Fijado por Eugenio el 2026-12-03: «Sistema de auditoría de los presupuestos de obras viales y de anticipación del aumento de sus costos en una empresa productora de asfalto y agregados del estado Miranda» | [Ficha de la v9](tesis/2026-12-03-ficha-v9.md) |
| D1, la IA central | Decidida el 2026-11-29: A (cotizaciones) primero y B (sentido de los APU) después | [Plan maestro](planes/2026-11-29-plan-maestro-tesis.md) |
| D2, la privacidad de las cotizaciones, y el permiso de B | Abiertas. Las decide la empresa por la carta, que está en pausa; Eugenio propone «solo el texto». P7 de A importa solo si D2 es «no» | [Especificación de A](especificaciones/2026-12-02-capacidad-a-design.md) |
| D3, el tope de gasto de API | Decidido el 2026-12-02: 5 USD al mes por instalación y 20 USD para la corrida oficial de A y B juntas | [Diseño de la corrida](especificaciones/2026-12-02-corrida-api-design.md) |
| D4, la carta de la empresa | En pausa (2026-12-03). El número de presupuestos y de costos finales se cuenta en el diagnóstico; el P50/P80 y el costo final siguen como exploratorios | Abajo |
| D5, el compromiso del experto externo | En pausa y sin fecha. Hace falta antes de la Etapa 4 (abril de 2027) | Abajo |
| D6 y DR7, el reparto con Nicolaz | Eugenio lo habla con Nicolaz; el tope era el 2026-12-06 | [Brecha de los capítulos](tesis/2026-12-02-brecha-capitulos.md) |
| D7, el aval del tutor a la v9 y al protocolo | Eugenio comunicó el 2026-12-06: «el tutor avala toda decisión». La v9 aún tiene 3 comentarios sin responder | Tablero |
| DR1, DR2, DR4 y DR6 | Decididas el 2026-12-02: seis capítulos; marcadores en el repositorio y cifras en un archivo local; la tesis declara las herramientas usadas y Eugenio escribe la prosa; componentes heredados en una sección breve y el detalle en anexo | [Brecha de los capítulos](tesis/2026-12-02-brecha-capitulos.md) |
| La API real (Gemini) | El último paso, del 1 al 15-02 (calendario del 2026-12-06): Gemini 4 Hydrogen en razonamiento `low`, por lotes; 0 USD por el camino principal y tope de 20 USD | [Bitácora del 2026-12-02](bitacora/2026-12-02-etapa2-olas-3-a-5.md) |

En el Word de la v9, además de los 3 comentarios: la ficha del 2026-12-03 anotó que la portada decía «DESARROLLAR UN
SISTEMA PARA AUDITAR…» y que el Cuadro 1 seguía con las fases y los «doce (12) meses» viejos. Confirmar que ya se
corrigió.

### Escritos formales en pausa (2026-12-03, decisión de Eugenio)

«cancela los escritos de cartas y documentos, eso no es obligatorio ahora, ese punto es el unico que modificaremos,
pero dejaremos una documentacion escrita».
- **Qué se pausa:** la carta a la empresa (entregable 0.6; D4), el mensaje al experto externo (D5) y los demás escritos
  formales hacia afuera. No tienen fecha. Los borradores siguen, sin borrar, en la carpeta «Decisiones Silice», fuera
  del repositorio.
- **Lo que rige mientras tanto:**
  - D2: la cotización no sale del equipo, y B no se ofrece con un proveedor de nube (RF-240). La corrida con la API no
    cambia, porque usa solo casos construidos (aprobado el 2026-12-02).
  - Diagnóstico ([guion](tesis/2026-12-02-guion-diagnostico-etapa1.md)): el permiso de la empresa para observar y
    cronometrar lo gestiona Eugenio directamente; el consentimiento de cada economista sigue como dice el guion.

### Sin fecha

- **Auditoría del tutor:** decidir si H20 y la parte de H21 que no es el navegador (Hypothesis y los `time.sleep`)
  entran en alguna fase ([bitácora](bitacora/2026-12-03-auditoria-del-tutor.md)). La meta del 2026-12-06 pide cerrar o
  declarar H01 a H22 (§5), así que H20 y H21 necesitan una de las dos. El e2e en navegador sigue sin fecha: la
  reapertura del front es solo para las pantallas de A y B y la de miembros.
- **Para la medición con personas** (desde el 2026-11-24; [guion](tesis/2026-11-23-guion-prueba-con-usuarios.md)):
  - conseguir al tercero de la taxonomía (darle la [guía](tesis/2026-11-25-guia-taxonomia-tercero.md); hay una versión
    en Word en «Decisiones Silice»), los libros nuevos, el presupuestista de la línea base humana, a quien conduzca la
    prueba de comprensión y 5 personas para el SUS (los 3 economistas y 2 nuevas);
  - completar los datos que faltan en el consentimiento;
  - ratificar las tarjetas T8 de la prueba de comprensión: las frases de introducción, la clave de corrección y las
    preguntas marcadas «propuesta» ([tarjetas](tesis/2026-11-28-tarjetas-comprension-alertas.md), en `main` desde
    #163);
  - la respuesta de la Dirección de Investigación (mención publicación).
- **Firmar el [registro de decisiones](bitacora/registro-de-decisiones.md):** las filas «Por ratificar» (DS-59 a
  DS-127, todas reversibles) y las de «Decisiones de Eugenio en persona». Fuera de ese registro, el estado histórico
  marca «por ratificar» los topes del lector (d) a (f) (§4.10), el desperdicio en la Hoja (§5.4) y la opción de DS-75
  (§5.8).
- **Del front (#163):** quién puede fijar o quitar la fecha de entrega de una obra. Hoy, cualquier cuenta que arma
  (quien solo revisa no puede), y cada cambio deja rastro con el valor anterior; la recomendación es dejarlo así.
- **En su equipo:** negar en el IDE de Antigravity la lectura de `docs/auditoria` y `data/confidencial` (en su línea de
  comandos ya está), y revisar unas carpetas vacías que un agente dejó en `C:\c\Users\...`.
- **El commit `534b382f`**, ya en `main`, tiene una frase cortada en su mensaje («El resumen de la fusión pasa a ,»).
  Corregirlo obligaría a reescribir `main`; la recomendación es dejarlo así.

## 5. Trabajo técnico pendiente (orden recomendado)

1. **Lo que falta de D-1** ([plan](planes/2026-12-02-plan-deuda-d1.md)), para cerrarla en ramas hasta el 16-12:
   - el resto de la tarea 23, en construcción (§3); su parte de `core/models/` va en AUD-E2;
   - la 17, en parte: `scripts/medicion_ia` sigue fuera de `[tool.mypy] files`, que tiene hoy `aplicacion/cifras.py`,
     `api/errores.py` y la carpeta `seguridad` (#186);
   - la 26 (TLS en la red local y cookie `Secure`): hay que probarla en la ventana real del programa (punto 5);
   - la 5 y el `_rechazo` de `api/rutas/libros.py`: hechos en #189, según el acta del re-congelado (§3).

   Lo que dejó anotado cada línea está en «Lo que queda anotado» de su bitácora (§3).
2. **El carril del núcleo**, cerrado en `main` con #189 (2026-12-07): AUD-E1 a AUD-E4, AUD-E3 y AUD-E6 rebanada 1
   ([expedientes](expedientes/2026-12-03-expedientes-auditoria.md)). Queda la rebanada 2 de AUD-E6 (PRAGMA), después de
   defender. Después van los expedientes de `core/` más viejos, también con el aval comunicado el 2026-12-06:
   - `crear_lista_desde_archivo` (`core/catalog/precios.py`) pierde la fila de un equipo o de una mano de obra que trae
     unidad, y no guarda la fecha ni la fuente de cada fila ([precios §5](bitacora/2026-11-13-e2e-precios.md));
   - `Catalogo.cargar_composicion` y la colección de precios de la lista en la misma sesión, hoy esquivado en
     `aplicacion/libro_a_la_hoja.py` ([libro por frentes, D6](bitacora/2026-11-13-ola2-libro-por-frentes.md));
   - el saldo por renglón de las valuaciones: `origen_id` en `LineaValuacion` y `PartidaBase`
     ([re-congelado y plan §8](bitacora/2026-11-13-ola2-recongelado-y-plan.md));
   - la ola 5 del desenredo: salir de los ciclos con `Catalogo.rendimiento_vigente`;
   - **estos tocan reglas selladas y esperan a `medicion-v1`:** `_num` de `core/verification/reglas.py`, que escribe
     R1 con punto decimal, y R6 y otros mensajes del núcleo que van sin tildes
     ([front §4](bitacora/2026-11-13-e2e-front.md)).
3. **Lo sellado, hecho en #189 (2026-12-07)** con un solo re-congelado y su
   [acta](bitacora/2026-12-07-recongelado-unico.md): la tarea 5 de D-1, `a_decimal` (`asistente/herramientas.py`), L5,
   L7, AUD-E5 y partir `aplicacion/hoja.py` en `aplicacion/hoja/` (tarea 4.4). Las tildes que quedaron anotadas para el
   siguiente re-congelado (líneas del 422 de guardar en `aplicacion/hoja.py`) no constan en el acta: revisar si entran
   en el próximo.
4. **Las capacidades A y B** ([especificación de A](especificaciones/2026-12-02-capacidad-a-design.md),
   [especificación de B](especificaciones/2026-12-02-capacidad-b-design.md)): empiezan del 17 al 31-12, en paralelo;
   en enero quedan completas, con sus pantallas; del 1 al 15-02, el piloto y la corrida oficial con la API
   ([diseño de la corrida](especificaciones/2026-12-02-corrida-api-design.md); tope 20 USD).
5. **La ventana de escritorio:**
   - V5: probarla en el equipo de Eugenio y en el de la empresa, con el diálogo «Guardar como». La tarea 26 se prueba
     en la misma pasada.
   - WebView2 abre por su cuenta conexiones a servicios de Microsoft
     ([bitácora V0 §3.6](bitacora/2026-11-06-ventana-v0.md)), y RNF-08 y RF-98 dicen «0 conexiones salientes». Falta
     elegir entre declarar la excepción en el ERS o sacar la ventana de lo que mide RF-98. El aval del tutor ya está
     comunicado.
6. **Auditoría del tutor, aparte:** las copias v2 del SQL propuesto y del documento al tutor (H01, H04 y H05). Después
   de defender: R14 y R15.
7. **El front, después de medir:** el [plan del front tras medir](planes/2026-11-25-plan-front-tras-medir.md) (unos 170
   hallazgos de cinco auditorías) y lo que la rama del front dejó para después: B1-11; B1-12, solo si editar una celda
   con 500 filas tarda más de 200 ms; el plazo «Responder antes del» en las notificaciones; el código por correo
   (SMTP, C9b); una familia propia para cada insumo; y ver en oscuro los gráficos de Riesgo, Mercado histórico y
   Producción, que el cierre del front no alcanzó (T3). El detalle está en la última sección del
   [estado histórico](bitacora/2026-12-06-estado-historico.md). La reapertura del front (2026-12-06) es solo para las
   pantallas de A y B y la de miembros; lo de este punto queda fuera de ella.
8. **Mejoras anotadas, sin fecha:**
   - «Versiones» y «Revisar» siguen sin el insumo en el rótulo del desglose (DS-75).
   - Una obra aparte para ver más movimiento en Riesgo: la reserva de la demo es pequeña, unos 74 USD, para no
     desequilibrar Control.
   - La defensa de `patron_banda` sigue siendo una heurística: lo peor que acepta es cúbico.
   - Si la carpeta de la empresa se borra con el servidor encendido, `obtener_motor` la crea en su sitio y la cartera
     la omite unos segundos (riesgo bajo; T6 del cierre del front). El arreglo de raíz es crearla en un temporal y
     renombrarla, en `operacion/base_datos.py`.
9. **La prueba intermitente de la interfaz:** `frontend-desktop/src/marco/EspacioDeCuenta.test.tsx:161` («notificaciones
   tiene un único h1») hizo fallar el intento 1 de la CI 47663551698 de `main` (1 de 6.125 pruebas). Está arreglada de
   raíz en #180, y la de Actividad, en #182 (`7ff77175`, 2026-12-07).
10. **Reloj único en el producto.** El programa guarda la hora de Caracas con `date.today()` o `datetime.now()` del
    equipo, en 18 líneas de producto de `origin/main` (`f8230f70`): `api/rutas/hoja.py:274`,
    `api/rutas/hoja_llevar.py:122`, `api/rutas/vial.py:240`, `api/rutas/presupuestos.py:528`,
    `api/rutas/precios_empresa.py:369`, `aplicacion/precios_empresa.py:190`, `aplicacion/control_corte.py:25`,
    `aplicacion/listas_para_armar.py:144`, `aplicacion/vial.py:656`, `produccion/inventario.py:64` y `:330`,
    `operacion/primer_arranque.py:93` y `:106`, `operacion/eventos_perdidos.py:162`, `operacion/lanzador.py:369`,
    `operacion/respaldo.py:207` y `:368` (ahí la hora del equipo es el respaldo cuando no llega `ahora`) y
    `fusion/proceso.py:593`. Un equipo fuera de UTC−4 da otro día solo en las horas que su desfase cruza la medianoche
    de Caracas: en UTC, de 20:00 a 24:00; en UTC−5, de 00:00 a 01:00; en UTC+1, de 19:00 a 24:00.
    Quedan también `core/catalog/repositorio.py:107`, `:133` y `:143`, pero están en `core/`: necesitan expediente. Es
    el resto de AUD-E2 y de H07.
11. **Ronda 3 de validación, lotes 4 a 7**, y lo que esperaba a lo sellado (módulos grandes, rutas que llegan al núcleo
    profundo y H01 a H22), según el plan del workflow de medición. Esos módulos y rutas ya se pueden atacar.

### Metas de código ordenado y validado (mención publicación)

Adoptadas por Eugenio el 2026-12-06 («Adoptarlas»). Manda la
[enmienda del plan maestro del 2026-12-06](planes/2026-11-29-plan-maestro-tesis.md), que fija también su plazo. «Hoy»
es la cifra medida el 2026-12-07 en `origin/main` (`f8230f70`); la de complejidad, en la rama
`docs/cierre-2026-12-07`. Un guion quiere decir que no hay una medición de conjunto.

| Meta | Hoy (2026-12-07) | Objetivo |
|---|---|---|
| Requisitos sin fila de trazabilidad en el plan de pruebas | 31 (`RF_SIN_PRUEBA`, `tests/unit/test_arquitectura.py:2219`; eran 87 antes de #185) | 0 |
| Funciones con complejidad mayor que 10 | 118 en `main` (`f8230f70`); 61 en la rama `docs/cierre-2026-12-07` (`21760120`), pendiente de fusionar | 40 o menos, y ninguna del producto por encima de 20 |
| Módulos del producto con más de 1.000 líneas | 9 en `MODULOS_GRANDES` (`tests/unit/test_arquitectura.py:1782`): 4 del producto y 5 de `scripts/` | 0 |
| Rutas que llegan al núcleo profundo (`NUCLEO_PROFUNDO_EN_RUTAS`) | 21 (`tests/unit/test_arquitectura.py:1083`) | 0 |
| mypy estricto | 3 entradas en `[tool.mypy] files`: `aplicacion/cifras.py`, `api/errores.py` y la carpeta `seguridad` (#186) | Todo `core/`, `aplicacion/`, `api/`, `seguridad/` y `asistente/` |
| Mutantes detectados en el cálculo y las reglas (`core/costing/`, `core/verification/`) | — (solo se midió `reglas.py`: 98,0 % el 2026-11-25, estado histórico §1) | 80 % o más |
| Hallazgos H01 a H22 del tutor | — | Cerrados o declarados |
| Informe de calidad según ISO/IEC 25010 | Existe `docs/calidad_iso25010.md` en `main` | Hecho |

**Corrección pendiente del plan maestro** (`docs/planes/2026-11-29-plan-maestro-tesis.md`, líneas 42 y 46; esta página
no lo toca): su tabla dice 22 rutas en `NUCLEO_PROFUNDO_EN_RUTAS` (hoy son 21) y que el informe ISO/IEC 25010 «no
existe», aunque `docs/calidad_iso25010.md` está en `main`. No se ha verificado que ese documento cubra cada
característica.

### Declarado fuera de alcance (sprint 1120b, 2026-11-20)

- Tildes en `adapters/espacio/planos/`: el módulo entero va sin tildes.
- Carrera estrecha entre `GET /insumos` y un guardado en vuelo de Riesgo.
- `aplicacion/revision.py` tiene 992 líneas (comprobado el 2026-12-06); el tope de la guardia es 1000 y conviene
  partirlo antes del siguiente cambio.
- El patrón de DS-58 (A5) quedó copiado en `aplicacion/elaboracion.py`, `aplicacion/hoja_vial.py` y
  `aplicacion/libro_a_la_hoja.py` (nota 5 del árbitro): un ayudante común es una mejora opcional.
- Sin cambio de código por decisión: DS-100 (C4, cerrar el diálogo de anular conteo) y DS-109 (A13, prueba de guarda).
- Sin cambio por ser falso positivo: A10, B9 y C7 de la auditoría del 2026-11-20.

## 6. Auditorías en paralelo

Cuando otro agente (por ejemplo, Antigravity) audita a la vez, sus hallazgos van a
`bitacora/auditoria-agy-AAAA-MM-DD.md` y el orquestador escribe al lado el veredicto (confirmado,
falso positivo o ya resuelto en una rama). Lista abierta:
[bitacora/auditoria-agy-2026-11-04.md](bitacora/auditoria-agy-2026-11-04.md) y
[bitacora/auditoria-agy-2026-11-20.md](bitacora/auditoria-agy-2026-11-20.md) (Neon sobre el diff `5f910132..main`, con los
diez detalles del 2026-11-04 resueltos) y [bitacora/auditoria-agy-2026-11-21.md](bitacora/auditoria-agy-2026-11-21.md)
(la ola 1121, con veredicto por fila).

En la otra dirección, el orquestador le encarga trabajo a Antigravity con el subagente
`silice-antigravity` (`.claude/agents/silice-antigravity.md`), que llama a
`agy -p "…" --sandbox </dev/null`, siempre en modo de solo lectura, o directamente con el servidor MCP
`antigravity` (`scripts/mcp_antigravity.py`, registrado en `.mcp.json`: herramientas
`encargar_a_antigravity` y `arbitrar_rama`). Los permisos de `agy` viven fuera del repositorio, en
`~/.gemini/antigravity-cli/settings.json`: `proceed-in-sandbox`, comandos de lectura permitidos y
lectura de `docs/auditoria` y `data/confidencial` negada (comprobado con un archivo ficticio).
