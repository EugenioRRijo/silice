# Estado del proyecto

**Actualizado:** 2026-12-06 · lo mantiene el orquestador (Claude) al cerrar cada fase o al fusionar un PR.

Esta página es la **única fuente del estado actual**. Los planes de la raíz y de [planes/](planes/) y la
[bitácora](bitacora/) cuentan cómo se llegó aquí; si dicen otra cosa, manda esta página. Las cifras de pruebas y de
requisitos no se repiten aquí: viven en su fuente ([metodologia.md §5](metodologia.md)). Lo que esta página decía hasta
el 2026-12-06, punto por punto, está tal cual en el [estado histórico](bitacora/2026-12-06-estado-historico.md).

## Tablero (2026-12-06)

| Bloque | Dónde | Estado | Qué falta | Quién |
|---|---|---|---|---|
| Rediseño del front: cara «Papel y resaltador», Presupuesto nuevo y Auditar un libro | PR #163, `feature/front-b1` | CI verde; sin conflictos con `main` | Fusionarlo, primero | Eugenio |
| Cadena con IA, Etapa 0: protocolo, bancos ficticios y medición de A y B | PR #164, `feature/cadena-ia` | Árbitro aprobado; CI verde; sin conflictos | Fusionarlo, después de #163 | Eugenio |
| Marca `medicion-v1`: la versión que se mide con personas | `main` | Tope: 2026-12-16 | Ponerla cuando entren #163 y #164 | Eugenio |
| Etapa 2: especificaciones A y B, y el ERS con RF-243 y RF-244 | `feature/etapa2-especificaciones`, sin PR | Especificaciones aprobadas; CI 47620394396 verde sobre f233fe5b | Abrir el PR cuando entre #164; fusionarlo del 17 al 31-12 | Claude abre; Eugenio fusiona |
| Auditoría del tutor, parte de CI (R8 y R13) | `feature/auditoria-tutor-ci`, sin PR | Hecha; CI verde | Fusionarla del 17 al 31-12 | Eugenio |
| Deuda D-1 | `feature/deuda-d1` (d2f7acfd), sin PR, apilada sobre `feature/front-b1` | Unidas las tareas 1 a 4, 6 a 25 y 27 (la 17 y la 23, en parte); CI 47657003293 verde | Cerrarla en ramas hasta el 16-12: el resto de la 23, la 17 y la 26 (la 5 va con lo sellado, §5); fusionarla del 17 al 31-12 | Claude construye; Eugenio fusiona |
| Índices de `instalacion.db` (`ins_0019`, resto de la tarea 23) | `feature/deuda-d1-indices-instalacion`, solo en el equipo | En construcción | Terminarla y unirla a `feature/deuda-d1`; no entra antes de `medicion-v1` | Claude |
| Carril del núcleo: AUD-E1 (cascadas) y AUD-E2 (índices y fechas con zona) | `feature/auditoria-nucleo`, solo en el equipo | En construcción; aval comunicado | Seguir con AUD-E4, AUD-E3 y AUD-E6 y cerrarlo en ramas hasta el 16-12; fusionarlo del 17 al 31-12 | Claude construye; Eugenio fusiona |
| NUC-E1: alias «ton» y «litro» en el núcleo | PR #100, `feature/nucleo-alias-ton-litro` | Aval comunicado; en conflicto con `main`; su CI del 2026-11-04 falló | Ponerlo al día; fusionarlo cuando entren #163 y #164 (ver el punto 3 de abajo) | Claude lo pone al día; Eugenio fusiona |
| Detenido por el sello hasta `medicion-v1` | — | La tarea 5 de D-1, `a_decimal`, AUD-E5 y los expedientes que tocan reglas selladas | La 5, `a_decimal` y AUD-E5: del 17 al 31-12, con un solo re-congelado con acta. Los expedientes de reglas selladas: después de `medicion-v1` (§5) | Claude |
| Anteproyecto v9 y reparto con Nicolaz | Word, fuera del repositorio | 3 comentarios sin responder; DR7 sin hablar | Responderlos; hablar DR7 | Eugenio |
| Escritos formales: carta a la empresa y mensaje al experto | Carpeta «Decisiones Silice», fuera del repositorio | En pausa por decisión de Eugenio (2026-12-03, §4) | Nada, hasta que Eugenio los retome | Eugenio |
| Código terminado antes de marzo | [Enmienda del plan maestro del 2026-12-06](planes/2026-11-29-plan-maestro-tesis.md) | Decidido por Eugenio el 2026-12-06 | Seguir el calendario de abajo | Claude, el código; Eugenio, la tesis |
| Capacidades A (cotizaciones) y B (sentido de los APU) | Especificaciones en `feature/etapa2-especificaciones` | Aprobadas; sin construir | Empezar del 17 al 31-12; completas, con sus pantallas, en enero; piloto y corrida oficial con la API del 1 al 15-02 (tope 20 USD) | Claude |
| Front (`frontend-desktop/`) | — | Cerrado (2026-12-03: «no hagas nada aún») | Se reabre al fusionar #163, solo para las pantallas de A y B y la de miembros | Claude |
| Metas de código ordenado y validado (mención publicación) | §5 | Adoptadas por Eugenio el 2026-12-06 | Llegar a cada meta (§5; el plazo lo fija la enmienda del plan maestro) | Claude |

### Calendario hasta el código terminado (decisión de Eugenio, 2026-12-06)

Eugenio: «me gustaría terminar antes de marzo para tener un margen de pruebas y control, en ese tiempo yo escribo la
tesis con Nicolaz y los expertos». Manda la
[enmienda del plan maestro del 2026-12-06](planes/2026-11-29-plan-maestro-tesis.md).

| Cuándo | El código (Claude) | Eugenio |
|---|---|---|
| Hasta el 16-12 | Cerrar D-1 y el carril del núcleo en ramas | Fusionar #163 y #164; poner `medicion-v1` |
| Del 17 al 31-12 | Lo sellado (tarea 5, `a_decimal` y AUD-E5) con un solo re-congelado con acta; empezar las capacidades A y B en paralelo | Fusionar D-1 y el carril del núcleo |
| Enero | A y B completas, con sus pantallas, y el orden del código | Escribir la tesis con Nicolaz y los expertos |
| Del 1 al 15-02 | El piloto y la corrida oficial con la API (tope 20 USD) | Sigue la tesis |
| Del 16 al 28-02 | La validación y la marca `v1.0-tesis`: código terminado | Sigue la tesis |
| Marzo | Margen de pruebas y control: solo arreglos | — |

### Lo que depende de Eugenio, en el orden en que conviene hacerlo

1. **Fusionar el PR #163** (rediseño del front), antes del 16-12. Va primero: D-1 está apilada encima. Al fusionarlo se
   reabre el front, solo para las pantallas de A y B y la de miembros («Al fusionar #163»).
2. **Fusionar el PR #164** (cadena con IA, Etapa 0), antes del 16-12.
3. **El PR #100** (alias «ton» y «litro»): el plan es que lo fusione cuando entren #163 y #164, después de que Claude
   lo ponga al día. Ojo: cambia `core/contracts/unidades.py` y la huella del experimento, y la regla del 2026-11-25
   dice que `core/` no cambia antes de `medicion-v1`. Si prefiere respetarla, va con el punto 7.
4. **Hablar DR7 con Nicolaz.** El tope era hoy, 2026-12-06 (con D6).
5. **Responder en el Word de la v9 los 3 comentarios:** la fuente de las 4 horas y las 4 reuniones, el día de la
   Gaceta 6.806 y los editores de Hart y Staveland.
6. **Poner la marca `medicion-v1` en `main` antes del 2026-12-16.** Antes de la prueba con personas, ratificar las
   tarjetas T8 (§4).
7. **Del 17 al 31-12, después de `medicion-v1`, fusionar en este orden:** `feature/etapa2-especificaciones`,
   `feature/auditoria-tutor-ci`, `feature/deuda-d1` y el carril del núcleo (que salió de D-1). Claude abre los PR.
8. **Enero y febrero:** escribir la tesis con Nicolaz y los expertos.
9. **Opcional:** decir si quiere una ruta para cambiar el alcance de una clave de API. Hoy se revoca la clave y se crea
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
  «Respetar el sello» el 2026-12-06: «Sí, hasta medicion-v1».
- **Aval del tutor.** El 2026-12-06 Eugenio escribió: «el tutor avala toda decisión». Queda como aval comunicado por
  Eugenio para todo lo que esperaba al tutor: el PR #100 (NUC-E1), los
  [expedientes AUD-E1 a AUD-E6](expedientes/2026-12-03-expedientes-auditoria.md), los expedientes de `core/` de §5 y
  lo que §4 dejaba para cotejar con él. En el repositorio no hay firma ni acta del tutor. El aval no levanta el sello:
  lo que toca reglas selladas o `aplicacion/hoja.py` espera a `medicion-v1`.
- **Hookify.** La regla que bloquea `core/` (`.claude/hookify.bloquear-core-sin-expediente.local.md`) está apagada
  desde el 2026-12-06, con autorización de Eugenio («Apágala tú»). Es solo mientras dura el carril del núcleo: se
  enciende al cerrarlo.
- **Código terminado antes de marzo** (2026-12-06): el calendario de arriba.
- **El front se reabre al fusionar #163** (2026-12-06, Eugenio: «Al fusionar #163»), solo para las pantallas de A y B y
  la de miembros. Hasta entonces sigue «no hagas nada aún» (2026-12-03).
- **Metas de código ordenado y validado para la mención publicación** (2026-12-06, Eugenio: «Adoptarlas»): §5.
- **La API de Gemini va al final** (2026-12-02): Eugenio dijo «dejemos pendiente esa api, ese será el último paso que
  hagamos» (§4). Con el calendario, el piloto y la corrida oficial van del 1 al 15-02.
- `main` la fusiona Eugenio en GitHub. El trabajo nuevo vive en ramas `feature/*`, con su PR.

## 1. Qué hay en `main`

`main` está en `3ea5e986` (PR #162, 2026-11-26) y es **el programa completo**:
- la API FastAPI (`api/`) y la interfaz React (`frontend-desktop/`), en un solo proceso Uvicorn;
- los módulos Auditoría, Presupuestos y obras, y Producción;
- el instalador con huella SHA-256 firmada.

Streamlit y el Visor 3D se retiraron el 2026-10-21 (enmienda de [arquitectura.md](arquitectura.md)). Lo último que
entró fue la fase B0 de la reestructuración del front (#161) y esta página al día (#162). Lo que entró del 2026-11-04
al 2026-11-26, PR por PR, está en el [estado histórico](bitacora/2026-12-06-estado-historico.md), §1; lo que cambia en
cada versión, en el [CHANGELOG](../CHANGELOG.md).

## 2. PR y ramas abiertas

Comprobado el 2026-12-06 con `gh pr list --state open`, `git ls-remote --heads origin` y `git branch -r --merged`.

| PR o rama | Qué trae | Estado |
|---|---|---|
| #163 `feature/front-b1` (23accdfb) | La reestructuración del front: cara «Papel y resaltador» en claro y oscuro, marco e Inicio, Presupuesto nuevo (B1), Auditar un libro (B2), registro con código, notificaciones y fecha de entrega, actividad, gráficos y accesibilidad | CI verde; sin conflictos. Lo fusiona Eugenio, primero |
| #164 `feature/cadena-ia` (81fc4c7e) | Etapa 0 de la cadena con IA: el [protocolo de evaluación](tesis/2026-11-29-protocolo-evaluacion-ia.md) de A y B, los bancos ficticios con su línea base y su medición (`scripts/medicion_ia/`), y los ADR 13 a 18 | Árbitro aprobado; CI verde; sin conflictos. Después de #163 |
| #100 `feature/nucleo-alias-ton-litro` (dd70dfa1) | Alias «ton»→t y «lt»/«litro»→l en `core/contracts/unidades.py` (expediente NUC-E1, [bitácora](bitacora/2026-10-sf-expedientes.md)) y su re-congelado del 2026-11-04 | Aval comunicado (2026-12-06). En conflicto con `main`; su CI del 2026-11-04 falló en Ubuntu y Windows. Claude lo pone al día; Eugenio lo fusiona (tablero, punto 3) |
| `feature/etapa2-especificaciones` (f233fe5b en GitHub) | Especificaciones A y B, el plan de D-1, las enmiendas del ERS (hasta RF-243 y RF-244), las bitácoras de D-1 y los expedientes de la auditoría del tutor | Sin PR; apilada sobre #164. CI 47620394396 verde sobre f233fe5b. En el equipo lleva además commits de documentos sin subir. PR cuando entre #164 |
| `feature/auditoria-tutor-ci` (dc9e4ab5) | R8 (Actions fijadas por SHA y vigilancia de dependencias) y la CI de R13 (cobertura de `aplicacion`, `produccion` y `fusion`; piso global del 90 % en Linux) | Sin PR; CI 47165810739 verde. Se fusiona después de `medicion-v1` |
| `feature/deuda-d1` (d2f7acfd) | D-1 unida (tablero) | Sin PR; apilada sobre `feature/front-b1`. CI 47657003293 verde en sus siete trabajos. Se fusiona después de `medicion-v1` |
| `archivo/b1-11-intento` (f13ad7f1) | El intento de B1-11 de Gemini, que no quedó en verde (tarea T11 del plan de cierre del front) | No se fusiona. Su trabajo no está en ninguna otra rama: borrarla lo decide Eugenio |

**Solo en el equipo, sin subir:** `feature/deuda-d1-indices-instalacion` (en `.worktrees/tanda`) y
`feature/auditoria-nucleo` (en `.worktrees/sf`; salió de `feature/deuda-d1` en d2f7acfd, no de `main`).

**Se pueden borrar** (su trabajo ya está en otra rama; las borra Eugenio):
- **Ya en `main` (10):** `docs/plan-f6`, `feature/f6-t7-cartera`, `feature/integracion-fases`, `feature/lector-topes`,
  `feature/manual-f4`, `feature/tanda-2026-11-12`, `feature/tanda-detalles`, `feature/ventana-v4`,
  `feature/vial-16c` y `fix/ventana-arbitro`.
- **Unidas en `feature/deuda-d1` (8):** `feature/deuda-d1-calidad`, `feature/deuda-d1-cifras`,
  `feature/deuda-d1-datos`, `feature/deuda-d1-errores`, `feature/deuda-d1-front`, `feature/deuda-d1-frontera`,
  `feature/deuda-d1-membresia` y `feature/deuda-d1-seguridad`.

Los `.worktrees/` son copias de ramas de trabajo y **no** describen el programa actual. Hoy hay dos, `sf` y `tanda`. El
paso 0 de D-1 retiró los demás el 2026-12-02; su trabajo único quedó en ramas locales `archivo/*`, y sus datos, fuera
del repositorio, en `C:\RespaldoSilice\worktrees-2026-11-24` y `C:/Users/euger/Silice-respaldos/2026-12-02`.

## 3. Trabajo en curso

- **Índices de `instalacion.db`** (resto de la tarea 23 de D-1; R12, H07): la migración `ins_0019`, en
  `feature/deuda-d1-indices-instalacion`. Al terminar se une a `feature/deuda-d1`.
- **Carril del núcleo:** AUD-E1 y AUD-E2, en `feature/auditoria-nucleo`. Un solo carril a la vez (NORMAS); la regla de
  hookify que bloquea `core/` está apagada mientras dura.

Lo último que se cerró, con su bitácora:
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
- **2026-12-01:** la Etapa 0 de la cadena con IA, hoy en el PR #164 (estado histórico, §4).
- Lo que esta sección contaba hasta el 2026-12-03 (F6, autocompletado, tanda de detalles, F5, F7, F8 y la ola 2) ya
  está en `main` (estado histórico, §3).

## 4. Lo que espera a Eugenio

El orden de lo urgente está en el tablero. Aquí va el detalle y lo que no tiene fecha.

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
    preguntas marcadas «propuesta» (`docs/tesis/2026-11-28-tarjetas-comprension-alertas.md`, en `feature/front-b1`);
  - la respuesta de la Dirección de Investigación (mención publicación).
- **Firmar el [registro de decisiones](bitacora/registro-de-decisiones.md):** las filas «Por ratificar» (DS-59 a
  DS-127, todas reversibles) y las de «Decisiones de Eugenio en persona». Fuera de ese registro, el estado histórico
  marca «por ratificar» los topes del lector (d) a (f) (§4.10), el desperdicio en la Hoja (§5.4) y la opción de DS-75
  (§5.8).
- **Del front (#163):** quién puede fijar o quitar la fecha de entrega de una obra. Hoy, cualquier cuenta que arma;
  la recomendación es dejarlo así.
- **En su equipo:** negar en el IDE de Antigravity la lectura de `docs/auditoria` y `data/confidencial` (en su línea de
  comandos ya está), y revisar unas carpetas vacías que un agente dejó en `C:\c\Users\...`.
- **El commit `534b382f`**, ya en `main`, tiene una frase cortada en su mensaje («El resumen de la fusión pasa a ,»).
  Corregirlo obligaría a reescribir `main`; la recomendación es dejarlo así.

## 5. Trabajo técnico pendiente (orden recomendado)

1. **Lo que falta de D-1** ([plan](planes/2026-12-02-plan-deuda-d1.md)), para cerrarla en ramas hasta el 16-12:
   - el resto de la tarea 23, en construcción (§3); su parte de `core/models/` va en AUD-E2;
   - la 17 entera: falta `scripts/medicion_ia` en mypy, que llega con #164;
   - la 26 (TLS en la red local y cookie `Secure`): hay que probarla en la ventana real del programa (punto 5);
   - la 5 y el `_rechazo` de `api/rutas/libros.py`: del 17 al 31-12, con lo sellado (punto 3).

   Lo que dejó anotado cada línea está en «Lo que queda anotado» de su bitácora (§3).
2. **El carril del núcleo**, uno a la vez y con aval comunicado, para cerrarlo en ramas hasta el 16-12: AUD-E1 → AUD-E2
   → AUD-E4 → AUD-E3 → AUD-E6 ([expedientes](expedientes/2026-12-03-expedientes-auditoria.md)). Para AUD-E4 el aval no eligió forma; el expediente
   recomienda la (a), que no toca `core/`. Después van los expedientes de `core/` más viejos, también con el aval
   comunicado el 2026-12-06:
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
3. **Lo sellado, del 17 al 31-12, con un solo re-congelado del experimento con acta** (calendario del 2026-12-06): la
   tarea 5 de D-1, `a_decimal` (`asistente/herramientas.py`) y AUD-E5, partir `aplicacion/hoja.py` (es la tarea 4.4).
   Lo que estaba anotado para el próximo re-congelado: L5, L7 y las tildes que quedan en `aplicacion/hoja.py` (las
   líneas del 422 de guardar).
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
   hallazgos de cinco auditorías) y lo que la rama del front deja para después: B1-11; B1-12, solo si editar una celda
   con 500 filas tarda más de 200 ms; el plazo «Responder antes del» en las notificaciones; el código por correo
   (SMTP, C9b); y una familia propia para cada insumo. El detalle está en el `ESTADO.md` de `feature/front-b1`, que
   llega con #163. La reapertura del front al fusionar #163 es solo para las pantallas de A y B y la de miembros; lo de
   este punto queda fuera de ella.
8. **Mejoras anotadas, sin fecha:**
   - «Versiones» y «Revisar» siguen sin el insumo en el rótulo del desglose (DS-75).
   - Una obra aparte para ver más movimiento en Riesgo: la reserva de la demo es pequeña, unos 74 USD, para no
     desequilibrar Control.
   - La defensa de `patron_banda` sigue siendo una heurística: lo peor que acepta es cúbico.

### Metas de código ordenado y validado (mención publicación)

Adoptadas por Eugenio el 2026-12-06 («Adoptarlas»). Manda la
[enmienda del plan maestro del 2026-12-06](planes/2026-11-29-plan-maestro-tesis.md), que fija también su plazo. «Hoy»
es la cifra con que se adoptaron; un guion quiere decir que no hay una medición de conjunto.

| Meta | Hoy (2026-12-06) | Objetivo |
|---|---|---|
| Requisitos sin fila de trazabilidad en el plan de pruebas | 97 | 0 |
| Funciones con complejidad mayor que 10 | 118 | 40 o menos, y ninguna del producto por encima de 20 |
| Módulos del producto con más de 1.000 líneas | 12 | 0 |
| Rutas que llegan al núcleo profundo (`NUCLEO_PROFUNDO_EN_RUTAS`) | 22 | 0 |
| mypy estricto | 2 archivos | Todo `core/`, `aplicacion/`, `api/`, `seguridad/` y `asistente/` |
| Mutantes detectados en el cálculo y las reglas (`core/costing/`, `core/verification/`) | — (solo se midió `reglas.py`: 98,0 % el 2026-11-25, estado histórico §1) | 80 % o más |
| Hallazgos H01 a H22 del tutor | — | Cerrados o declarados |
| Informe de calidad según ISO/IEC 25010 | — | Hecho |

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
