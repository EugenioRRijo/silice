# Expedientes de la auditoría del tutor (AUD‑E1 a AUD‑E6)

**Fecha:** 2026‑12‑03 · **Origen:** auditoría técnica del tutor del 2026‑12‑03 (hallazgos H01 a H22), resumida y
verificada en [la bitácora](../bitacora/2026-12-03-auditoria-del-tutor.md) · **Decisión de Eugenio:** «Pedir el aval
con un expediente» para lo que toca `core/` o `aplicacion/hoja.py` · **Plan:** las tareas sin núcleo van en
[D‑1, «Ola de la auditoría del tutor»](../planes/2026-12-02-plan-deuda-d1.md#ola-de-la-auditoría-del-tutor-desde-el-2026-12-17).
· **Enmienda del 2026‑12‑06:** aval comunicado por Eugenio; ver [«Aval del tutor»](#aval-del-tutor), al final.

Cada expediente sigue el método de NUC‑E1 (rama `feature/nucleo-alias-ton-litro`, en la
[bitácora de expedientes](../bitacora/2026-10-sf-expedientes.md)): la regla que lo motiva, por
qué es genérico, el cambio, la prueba que lo demuestra (en rojo **antes** que la implementación, en su propio commit),
el impacto y el costo si es erróneo. Aquí se añade lo que la auditoría pide ver: qué **no** cambia, si hay migración y
en qué ola entra.

**Reglas comunes a los seis:**
- **No cambian** el cálculo, los resultados de ningún presupuesto ni los sellos de reglas (etiqueta
  `reglas-congeladas-2026-11-24`, que guarda la huella SHA‑256 de reglas, umbrales, criterio de fracaso y taxonomía).
  Ninguno toca `core/verification/` ni `core/costing/`. Ningún contrato de `core/contracts/` cambia (NORMAS §5).
- **Un solo carril de núcleo a la vez** (NORMAS, tabla de ramas): rama `feature/auditoria-nucleo` desde `main`, que
  toca solo `core/`, `migraciones/`, `tests/` y `docs/`. Orden propuesto: AUD‑E1 → AUD‑E2 → AUD‑E4 → AUD‑E3 →
  AUD‑E6. AUD‑E5 no es del núcleo y va en su propia rama.
- **Nada antes del 2026‑12‑17:** hasta `medicion-v1` el producto está congelado, y `core/` y `aplicacion/hoja.py` no
  cambian (ESTADO, nota del 2026‑11‑25).
- **Toda migración lleva `downgrade`**, con una prueba que sube, baja y vuelve a subir una base construida, y el
  respaldo previo obligatorio del caso. La numeración es la siguiente libre al empezar (hoy `caso_0025`).
- **Ningún dato de la empresa** en las pruebas: casos construidos.

---

## AUD‑E1: la evidencia forense no se borra en cascada (H06)

- **Regla que lo motiva:** la bitácora de cambios y la cadena de sellos son la prueba de quién cambió qué y en qué
  orden. Hoy se borran solas si se borra su proyecto o su versión: `registro_cambio` tiene `ondelete="CASCADE"` hacia
  `proyecto` y `presupuesto` (`core/models/entidades.py:546,551`), y `eslabon_version` hacia `presupuesto` y
  `proyecto` (`core/models/cadena.py:31,33`). Con `PRAGMA foreign_keys=ON` (`core/catalog/sesion.py:73`) la base
  ejecuta esas cascadas.
- **Por qué es genérico:** conservar la evidencia de una auditoría no depende de ninguna especialidad ni dominio.
- **Cambio:** las cuatro claves pasan a `ondelete="RESTRICT"`. Borrar un proyecto o una versión con historia falla
  en la base en vez de llevarse la evidencia. Hoy ningún código de producción borra proyectos ni versiones (no hay
  `delete` sobre ellos en `core/`, `aplicacion/` ni `api/`), así que ningún flujo del programa cambia.
- **Qué no cambia:** las filas, las huellas de los eslabones (`core/budget/cadena.py`) y la verificación de la cadena.
- **Prueba (rojo primero):** `tests/integration/test_evidencia_no_se_borra.py`: en un caso construido con dos
  versiones selladas y un cambio registrado, borrar el proyecto con SQL debe lanzar `IntegrityError` y dejar intactas
  las filas de `registro_cambio` y `eslabon_version` (hoy las borra: rojo). Otra prueba: la cadena verifica igual
  antes y después de migrar.
- **Migración:** sí, en los casos. SQLite no altera una clave foránea: la migración reconstruye las dos tablas con
  `batch_alter_table`, con `foreign_keys` apagado durante la copia y comprobado al final. El `downgrade` las
  reconstruye con `CASCADE`.
- **Riesgo y reversión:** que una función futura de «borrar proyecto» falle. Es lo buscado: borrar evidencia debe ser
  una decisión explícita (archivar, o una función que la exporte antes). Se revierte con el `downgrade` y el
  revert del commit.
- **Costo si es erróneo:** un borrado legítimo pide un paso más. No se pierde ningún dato.
- **Ola:** primera del carril de núcleo, en la ola de la auditoría (desde el 2026‑12‑17), tras el aval.
- **Estado:** espera el aval del tutor. **Enmienda del 2026‑12‑06:** aval comunicado por Eugenio («el tutor avala toda
  decisión»). En construcción en `feature/auditoria-nucleo`; no se fusiona antes de `medicion-v1`.

## AUD‑E2: índices en las claves foráneas y fechas con zona (H07)

- **Regla que lo motiva:** 24 de las 37 claves foráneas de la base no tienen índice, y 46 de 75 en la última
  migración; cada lectura por proyecto o por versión recorre la tabla entera. Además hay 34 `datetime.now()` sin zona
  (p. ej. `core/budget/cadena.py:222`, `api/sesion_web.py:68`): la hora depende del reloj del equipo y no dice de qué
  zona es.
- **Por qué es genérico:** indexar las claves de relación y fechar sin ambigüedad no dependen del dominio.
- **Cambio, parte 1 (índices):** `index=True` en las claves foráneas sin índice de los modelos de `core/models/`, y
  la migración que los crea con su nombre explícito. Las tablas fuera de `core/` (`aplicacion/tablas_*.py`,
  `instalacion.db`) se indexan en la tarea 23 de D‑1, sin este expediente.
- **Cambio, parte 2 (fechas):** un solo reloj consciente de zona en un solo lugar, que todas las llamadas usan en
  vez de `datetime.now()`. Las fechas nuevas se guardan con su zona; las antiguas, sin zona, se leen como hora de
  Caracas (UTC−4, sin horario de verano), que es la hora con la que se escribieron.
- **Qué no cambia:** el cálculo y los montos. **La cadena de sellos:** `fecha_hora` entra en la huella del eslabón
  (`core/budget/cadena.py:222` y `huella_del_eslabon`); un eslabón ya sellado se verifica con la fecha tal como se
  guardó. Si el texto de la fecha nueva cambia de forma, se sube `VERSION_FORMATO` para los eslabones nuevos y los
  viejos siguen verificando con su formato.
- **Prueba (rojo primero):** (a) una prueba recorre `Base.metadata` y exige un índice que empiece por cada clave
  foránea de `core/models/` (hoy falla con la lista de las que faltan); (b) una prueba exige que ningún archivo de
  `core/` llame `datetime.now()` sin zona (hoy falla en 34 sitios, entre ellos los de `core/`); (c) un caso sellado con
  el formato anterior verifica su cadena después del cambio (verde antes y después: fija el comportamiento).
- **Migración:** sí, en los casos: `create_index` por cada índice nuevo; el `downgrade` los quita. Las fechas no
  necesitan migración, porque las antiguas se interpretan al leer.
- **Riesgo y reversión:** una comparación entre una fecha con zona y otra sin zona lanza `TypeError`; el reloj único
  y la lectura de las antiguas en un solo lugar lo evitan, y la suite completa lo muestra. Se revierte con el
  `downgrade` y el revert.
- **Costo si es erróneo:** escrituras algo más lentas por los índices, que no se notan en bases de este tamaño.
- **Ola:** segunda del carril de núcleo, en la ola de la auditoría, tras el aval. La parte 2 puede ir en un commit
  aparte si el tutor la aprueba después de la 1.
- **Estado:** espera el aval del tutor. **Enmienda del 2026‑12‑06:** aval comunicado por Eugenio («el tutor avala toda
  decisión»), para las dos partes. En construcción en `feature/auditoria-nucleo`, después de AUD‑E1; no se fusiona
  antes de `medicion-v1`.

## AUD‑E3: el tipo de los montos según el motor de base (H02)

- **Regla que lo motiva:** `DecimalExacto` guarda los montos como texto (`core/models/tipos.py:14`, `impl = String`
  en `:25`) en cualquier motor. En SQLite es lo correcto (no pierde cifras). En PostgreSQL quedaría como `VARCHAR`:
  ordenar o sumar en SQL daría resultados de texto. Y `aplicacion/eleccion.py:15` usa el `insert` del dialecto SQLite.
- **Por qué es genérico:** guardar un decimal exacto en cada motor con su tipo exacto no depende del dominio.
- **Cambio:** `DecimalExacto.load_dialect_impl` devuelve `NUMERIC` sin precisión fija (exacto y de escala libre) en
  PostgreSQL y sigue devolviendo el texto de hoy en SQLite. `aplicacion/eleccion.py` elige el `insert` del dialecto
  de la sesión (esta parte no es del núcleo y va en el mismo commit para que el cambio quede entero).
- **Qué no cambia:** en SQLite, ni un byte: el mismo texto con la misma escala. Ningún monto ni resultado.
- **Prueba (rojo primero):** compilar el tipo con el dialecto de PostgreSQL da `NUMERIC` (hoy da `VARCHAR`: rojo),
  sin necesitar un servidor; con SQLite, una ida y vuelta de «12345678901234567890.123456789012345» devuelve el mismo
  texto (verde antes y después).
- **Migración:** no. SQLite no cambia y no hay bases PostgreSQL.
- **Riesgo y reversión:** ninguno para la instalación de hoy, que solo usa SQLite. Se revierte con el revert.
- **Costo si es erróneo:** nulo mientras el producto sea local; preparará el camino de R15 (después de defender).
- **Ola:** cuarta del carril de núcleo, tras el aval. No tiene prisa: si el tutor lo prefiere, pasa a después de
  defender, con R15.
- **Estado:** espera el aval del tutor. **Enmienda del 2026‑12‑06:** aval comunicado por Eugenio («el tutor avala toda
  decisión»). Sigue en el carril de núcleo, en el orden de las reglas comunes (después de AUD‑E4).

## AUD‑E4: una huella estable para cada hallazgo (H03)

- **Regla que lo motiva:** cada guardado vuelve a crear los hallazgos con un `id` nuevo
  (`core/budget/persistencia.py:226-237`). Una decisión sobre un hallazgo (la tabla P2 de la propuesta SQL) atada a
  `hallazgo.id` se pierde en la versión siguiente, aunque el hallazgo sea el mismo.
- **Por qué es genérico:** reconocer «el mismo hallazgo» en dos versiones es propio de cualquier auditoría.
- **Cambio:** una huella SHA‑256 del hallazgo hecha con lo que no cambia entre versiones: la regla y los
  identificadores de origen (`origen_ids`), ordenados; sin la descripción ni los valores, que cambian con el monto.
  Los hallazgos sin origen (p. ej. `core/verification/reglas.py:302`) usan la regla y el código de la partida. P2 se
  ata a (proyecto, huella), no al `id`. **Dos formas, para que elija el tutor:**
  - (a) **recomendada:** la huella se calcula al leer, en una función pura de `aplicacion/`, con los campos que ya se
    guardan. No toca `core/` y no lleva migración del núcleo.
  - (b) una columna `huella` en `Hallazgo` (`core/models/entidades.py:406`) que se llena al guardar. Permite
    consultarla en SQL, pero toca el núcleo.
- **Qué no cambia:** las reglas, sus resultados y qué hallazgos salen.
- **Prueba (rojo primero):** guardar dos versiones del mismo presupuesto construido, sin tocar la partida que
  dispara un hallazgo: los dos hallazgos tienen la misma huella; cambiar el monto no la cambia; cambiar el origen sí
  (hoy no existe la función: rojo). La prueba comprueba también que `origen_id` se conserva entre las dos versiones;
  si no se conserva, la huella usa el código de partida.
- **Migración:** con (a), solo la de la tabla P2 en `aplicacion/` (línea de base de datos). Con (b), además, una
  migración de casos que añade la columna y la llena para los hallazgos existentes; el `downgrade` la quita.
- **Riesgo y reversión:** dos hallazgos distintos con la misma regla y el mismo origen compartirían huella; la
  prueba lo busca en los casos construidos de la suite. Se revierte con el revert (y el `downgrade` en (b)).
- **Costo si es erróneo:** una decisión se muestra en un hallazgo que no era; se corrige cambiando la receta de la
  huella, que vive en un solo lugar.
- **Ola:** tercera del carril de núcleo si el tutor elige (b); con (a), tarea sin núcleo en la ola de la auditoría.
  En los dos casos va antes de construir P2.
- **Estado:** espera el aval del tutor. **Enmienda del 2026‑12‑06:** aval comunicado por Eugenio («el tutor avala toda
  decisión»). Sigue en el carril de núcleo, en el orden de las reglas comunes (después de AUD‑E2). El aval no elige
  entre (a) y (b); este expediente recomienda la (a).

## AUD‑E5: partir `aplicacion/hoja.py` (H13)

- **Regla que lo motiva:** `aplicacion/hoja.py` tiene 3195 líneas y su cabecera (`:3-8`) dice que es una copia de
  `ui/hoja.py` vigilada por `tests/unit/test_aplicacion_hoja_paridad.py`; ni el original ni esa prueba existen desde
  que se retiró Streamlit. Es un archivo que no cambia hasta `medicion-v1` (ESTADO, nota del 2026‑11‑25), por eso
  pide aval aunque no sea del núcleo.
- **Por qué es genérico:** es orden del código; ninguna regla de negocio cambia de lugar ni de forma.
- **Cambio:** un paquete `aplicacion/hoja/` con un módulo por responsabilidad (por ejemplo: borrador, edición,
  versiones, exportar), cuyo `__init__.py` reexporta los mismos nombres públicos, para que `api/` y las pruebas no
  cambien ni una importación. Se corrige la cabecera. Se hace por rebanadas: una responsabilidad por commit.
- **Qué no cambia:** las funciones públicas, sus firmas, lo que devuelven y la cifra de la medición.
- **Prueba (rojo primero):** es un refactor: primero se fija el comportamiento. Las pruebas de la Hoja que ya existen
  (`tests/unit/test_api_hoja*.py`, `tests/unit/test_aplicacion_hoja_*.py`, `tests/integration/test_api_hoja_libro.py`)
  corren en verde antes y después de cada rebanada. La prueba nueva, en rojo: ningún módulo de `aplicacion/hoja/`
  pasa de un tope de líneas fijado en el aval (hoy falla con un solo archivo de 3195).
- **Migración:** no.
- **Riesgo y reversión:** una importación circular entre los módulos nuevos o un nombre privado que otra capa usaba;
  la suite completa lo muestra. Cada rebanada se revierte sola.
- **Costo si es erróneo:** horas de trabajo; ningún dato ni resultado.
- **Ola:** después de `medicion-v1` y del aval; rama propia fuera del carril de núcleo. Si no cabe en la ola de la
  auditoría, Eugenio fija la fecha.
- **Estado:** espera el aval del tutor. **Enmienda del 2026‑12‑06:** aval comunicado por Eugenio («el tutor avala toda
  decisión»). Espera a después de `medicion-v1`: parte `aplicacion/hoja.py`, que está sellado y congelado hasta esa
  marca (decisión de Eugenio «Respetar el sello», ratificada el 2026‑12‑06: «Sí, hasta medicion-v1»).

## AUD‑E6: puertos para la persistencia y el Excel (H15)

- **Regla que lo motiva:** `core/` importa bibliotecas de infraestructura: openpyxl en `core/budget/excel.py:40`, y
  SQLAlchemy con la configuración propia de SQLite en `core/catalog/sesion.py:73,81-82`; en total, 30 archivos. El
  núcleo queda atado a un formato de archivo y a un motor (arquitectura hexagonal: el dominio no importa
  infraestructura).
- **Por qué es genérico:** separar las reglas del almacenamiento y de los formatos no depende del dominio.
- **Cambio, por rebanadas (estrangulamiento, sin reescritura):**
  1. **Excel:** `core/` produce la descripción del libro (hojas, filas, celdas y formatos, en datos puros) y un puerto
     `EscritorLibro` (un `Protocol` en `core/`); el adaptador que escribe el `.xlsx` con openpyxl vive fuera del
     núcleo y se elige en la raíz de composición.
  2. **Configuración de SQLite:** los `PRAGMA` de `core/catalog/sesion.py` pasan a la raíz de composición
     (`operacion/` o `aplicacion/`), que es quien elige el motor.
  3. **Repositorios:** el acceso a datos de `core/` detrás de puertos. Es la rebanada grande; se propone para
     después de defender.
- **Qué no cambia:** los modelos, el esquema, los montos y el libro exportado, celda por celda.
- **Prueba (rojo primero):** (a) un trinquete: la lista de archivos de `core/` que importan `openpyxl` o
  `sqlalchemy` no crece y cada rebanada la achica (en rojo al exigir que `core/budget/excel.py` salga de la lista);
  (b) el libro exportado de un caso construido es igual, celda por celda y formato por formato, antes y después
  (verde antes y después: fija el comportamiento); (c) una base abierta por la raíz de composición tiene los mismos
  `PRAGMA` que hoy.
- **Migración:** no.
- **Riesgo y reversión:** un formato del libro que se pierde al pasar por la descripción intermedia; la prueba (b) lo
  detecta. Cada rebanada se revierte sola.
- **Costo si es erróneo:** trabajo; ni datos ni resultados.
- **Ola:** quinta del carril de núcleo: rebanadas 1 y 2 tras el aval, si caben en la ola de la auditoría; la 3 después
  de defender.
- **Estado:** espera el aval del tutor. **Enmienda del 2026‑12‑06:** aval comunicado por Eugenio («el tutor avala toda
  decisión»). Sigue en el carril de núcleo, en el orden de las reglas comunes (el último, después de AUD‑E3).

---

## Aval del tutor

| Expediente | Aval (sí / no / con cambios) | Observación |
|---|---|---|
| AUD‑E1 (H06, cascadas) | | |
| AUD‑E2 (H07, índices y fechas con zona) | | |
| AUD‑E3 (H02, tipo de los montos según el motor) | | |
| AUD‑E4 (H03, huella del hallazgo; forma a o b) | | |
| AUD‑E5 (H13, partir `aplicacion/hoja.py`) | | |
| AUD‑E6 (H15, puertos; rebanadas 1 y 2) | | |

Firma del tutor: ______________________________ Fecha: ____________

### Enmienda del 2026‑12‑06: aval comunicado por Eugenio

- **Lo que escribió Eugenio el 2026‑12‑06:** «el tutor avala toda decisión».
- **Cómo se registra:** como aval comunicado por Eugenio para los seis expedientes. No hay firma ni acta del tutor en el
  repositorio; por eso la tabla y la línea de firma de arriba quedan en blanco.
- **Qué no cambia:** el aval no levanta el sello. Hasta `medicion-v1`, en `main` no cambian `core/`, los archivos
  sellados por `reglas-congeladas-2026-11-24` ni `aplicacion/hoja.py`. Ningún expediente se fusiona antes de esa marca.
- **Cada expediente:**
  - AUD‑E1 y AUD‑E2: en construcción en `feature/auditoria-nucleo`.
  - AUD‑E4, AUD‑E3 y AUD‑E6: siguen en el carril de núcleo, en el orden de las reglas comunes. Para AUD‑E4 el aval no
    elige forma; la recomendada es la (a).
  - AUD‑E5: espera a después de `medicion-v1`, porque parte `aplicacion/hoja.py`.
- **Calendario** (decisión de Eugenio del 2026‑12‑06; manda la enmienda del plan maestro de esa fecha): el carril de
  núcleo se cierra en ramas hasta el 16‑12 y Eugenio lo fusiona del 17 al 31‑12. AUD‑E5 va del 17 al 31‑12, con la
  tarea 5 de D‑1 y `a_decimal`, en un solo re-congelado con acta.
- **Dos datos que las reglas comunes dicen de otro modo (comprobados en git el 2026‑12‑06):**
  - La rama `feature/auditoria-nucleo` salió de `feature/deuda-d1` (d2f7acfd), no de `main`. Por eso trae las
    migraciones de D‑1, y la siguiente migración de casos libre es `caso_0028`, no `caso_0025`.
  - La construcción empezó el 2026‑12‑06, antes del 2026‑12‑17. Lo que se cumple es que nada entra a `main` antes de
    `medicion-v1`.
