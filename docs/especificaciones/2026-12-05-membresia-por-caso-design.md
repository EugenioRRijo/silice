# Membresía por caso: quién entra en cada carpeta de trabajo (tarea 25; R7 y H11)

**Fecha:** 2026-12-05, enmendada el 2026-12-06 tras la revisión adversarial (§14) · **Estado:** LISTA PARA CONSTRUIR.
Las tres decisiones de fondo están APROBADAS por Eugenio el 2026-12-05 (§2); lo demás lo decide este diseño con
`ub-mode` (§12), y ninguna pregunta pendiente bloquea. Se construye en la tarea 25 de D-1, sobre `feature/deuda-d1` ·
**Formato:** `ecc:product-capability`, `ecc:api-design`, `ecc:database-migrations` y `ecc:security-review`, escrita con
`ub-mode`

**Parte de:** [plan de la deuda D-1, tarea 25](../planes/2026-12-02-plan-deuda-d1.md#tarea-25-r7-h11-membresía-por-caso)
(con su enmienda del 2026-12-05) y [auditoría del tutor, H11](../bitacora/2026-12-03-auditoria-del-tutor.md).
**Requisitos:** RF-243 y RF-244, en la enmienda del 2026-12-06 del [ERS](../ERS.md).

**De dónde salen las citas.** Esta rama solo lleva documentos. Toda cita `archivo:línea` es de `origin/feature/deuda-d1`
(`e51d496e`), que une la línea de seguridad (permisos, claves con alcance, `ins_0017`) y la de datos (`caso_0026`).

## 1. Qué cambia y para quién

**Hoy** toda cuenta con sesión ve y abre todas las carpetas de trabajo de la instalación. Los permisos son por rol, no
por caso: `ABRIR_CARPETA` la tienen los tres roles (`seguridad/permisos.py:78`). Es el hallazgo H11.

**Después de la tarea 25** el administrador puede dar miembros a una carpeta. Una carpeta con miembros queda para ellos
y para quien revisa o administra. Una cuenta que solo arma y no es miembro no la ve en la lista, no la puede elegir y no
puede trabajar en ella. Una carpeta sin miembros sigue abierta, como hoy.

**No cambia:**
- lo que cada rol puede hacer: la matriz de `seguridad/permisos.py:65-86` sigue siendo la única fuente;
- la clave de API (decisión 3);
- `core/`, los archivos sellados (`tests/unit/test_sellos_de_reglas.py`) y `aplicacion/hoja.py`;
- el front (`frontend-desktop/`): usará las rutas nuevas más adelante. Hasta entonces ninguna carpeta tiene miembros
  y Sílice se comporta como hoy.

**Este diseño decide:** la forma de las dos tablas, cuándo nace y cuándo cambia la identidad de un caso, la única regla
de permiso, dónde se comprueba, el contrato de las cuatro rutas del administrador, las dos migraciones, las pruebas en
rojo y el orden de construcción.

**No decide:** la pantalla del front, ni lo que la §13 deja fuera.

## 2. Las decisiones de Eugenio (2026-12-05)

Se le hicieron tres preguntas con una recomendación cada una; eligió la recomendada en las tres.

1. **Identidad.** Cada caso guarda su propio identificador dentro de su `.db`, y lo crea una migración de casos. Un caso
   sin miembros sigue abierto como hoy; cuando el administrador asigna el primer miembro, queda solo para sus miembros.
   La identidad sobrevive a mover o renombrar el archivo. **Reemplaza** el paso del plan «tras la migración, todo
   usuario que existía es miembro de todo caso que existía»: nadie pierde acceso y no se siembra nada.
2. **Exentos.** El administrador y quien revisa ven todo. Así se respeta su decisión del 2026-11-05, que dio
   `ABRIR_CARPETA` también a quien revisa (`seguridad/permisos.py:38-40`). La membresía solo restringe a quien arma.
3. **Claves de API.** Se rigen por su alcance (un rol, tarea 22), no por membresía. Lo que hacen queda firmado a su
   nombre (tipo de evento «accion con clave de api», `seguridad/eventos.py:26-27`).

## 3. Lo que hay hoy en el código

- **Un caso es un archivo `.db` sin identificador.** Viven en `<datos>/casos/`. La lista son los archivos de esa
  carpeta, por nombre (`operacion/base_datos.py:542-552`). Un nombre que llega del usuario pasa por `resolver_caso`
  (`:555-568`).
- **Una migración de `instalacion.db` no sabe qué casos existen.** Por eso la línea de seguridad paró la tarea 25: una
  tabla (caso, usuario) en la instalación no tenía con qué nombrar el caso, y el nombre del archivo cambia al
  renombrarlo.
- **Todo caso se abre con `preparar_base`** (`operacion/base_datos.py:428-446`). Uno nuevo nace en `head` por las
  revisiones (`_crear`, `:313-335`); uno viejo se respalda y se migra sobre una copia de trabajo (`_migrar`,
  `:380-425`). Así, una revisión de casos llega a todo caso que se abra.
- **El caso de una petición lo resuelve `url_de_la_peticion`** (`api/dependencias.py:69-79`):
  - con la clave de API, el caso del proceso;
  - con la cookie, el que eligió la ficha (`api/caso_web.py:27`, en memoria) o, sin elección, el del proceso
    (`url_del_proceso`, `api/dependencias.py:64-66`; por omisión `casos/<CASO_POR_DEFECTO>`,
    `operacion/config.py:73-74`).
  - La usan las sesiones del caso (`api/dependencias.py:119-145`), el abridor perezoso (`:124-128`) y el nombre de la
    carpeta (`carpeta_de_la_peticion`, `:82-85`).
  - Aparte, `PUT /v1/sesion/proyecto` busca la obra en la carpeta elegida (`caso_web.elegido`) o en la del proceso
    sin pasar por ella (`recordar_obra` y `_buscar_obra`, `api/rutas/sesion.py:528` y `:209-214`), como la entrada
    (`_restaurar`, `:241`).
- **Se elige un caso en tres sitios, y los tres terminan en `caso_web.fijar`** (`api/caso_web.py:37-40`):
  `POST /v1/casos/actual` (`api/rutas/casos.py:157-178`), `POST /v1/aprobaciones/abrir`
  (`api/rutas/aprobaciones.py:580-606`) y la restauración al entrar (`api/rutas/sesion.py:235-284`). Aparte,
  `POST /v1/proyectos` con `carpeta` escribe en otra carpeta sin elegirla (`api/rutas/proyectos.py:153-177`).
- **Se leen varias carpetas a la vez** en tres lugares:
  - `GET /v1/casos` (`api/rutas/casos.py:133-143`);
  - las rutas `/v1/obras/*/todas`, por `carpetas_visibles` (`aplicacion/casos.py:232-260`, llamada en
    `api/rutas/obras.py:290-298`);
  - «Por aprobar», que lee el índice de todas las carpetas en la instalación (`api/rutas/aprobaciones.py:519-530` y
    `:550-562`).
- **Una carpeta entra a `casos/` por un solo punto de la aplicación:** `_publicar` (`aplicacion/casos.py:376-396`).
  Lo usan crear (`:478-489`), subir (`:492-514`) y la demostración (`:517-539`). La línea de órdenes tiene tres más:
  `crear_caso`, `subir_caso` y `adoptar_base` (`operacion/base_datos.py:586-646`). Restaurar un respaldo devuelve los
  archivos tal como estaban (`operacion/respaldo.py:321-337`).
- **Las cuentas no se borran:** se desactivan (evento «baja», `seguridad/cuentas.py:678-691`).
- **Las cuentas las administra una persona:** `/v1/cuentas` exige la sesión de un administrador y responde 403 a la
  clave de API (`api/rutas/cuentas.py:8-9` y `:102-110`).
- **Fronteras entre paquetes** (`tests/unit/test_arquitectura.py:807-905`): `operacion` puede importar `migraciones`,
  `ml`, `scripts` y `seguridad`, pero no `aplicacion` (`:877-884`); `migraciones` puede importar `seguridad`, pero no
  `operacion` (`:864-875`).
- **Cabezas de migración:** `caso_0026_indices_fk` (`migraciones/caso/versions/caso_0026_indices_fk.py:17`) e
  `ins_0017_clave_api_roles` (`migraciones/instalacion/versions/ins_0017_clave_api_roles.py:21`).

## 4. La forma de los datos

### 4.1 En cada caso: `caso_identidad`

| Columna | Tipo | Restricción |
|---|---|---|
| `id` | `INTEGER`, clave primaria | `CHECK (id = 1)` (`ck_caso_identidad_unica`) |
| `identificador` | `VARCHAR(32) NOT NULL` | `CHECK (length(identificador) = 32 AND identificador NOT GLOB '*[^0-9a-f]*')` (`ck_caso_identidad_formato`) |

- **A lo sumo una fila,** por el `CHECK (id = 1)`, como `empresa_propia` (`seguridad/modelo.py:125-129`). **Al menos
  una,** porque la escribe la migración y ninguna ruta la borra.
- **El identificador** son 32 cifras hexadecimales en minúscula (`secrets.token_hex(16)`, 128 bits al azar). El
  segundo `CHECK` hace imposible guardar otra cosa.
- **Sin fecha ni autor:** lo que le pasa a la identidad queda en la bitácora de la instalación (§8.5).
- **Dónde se declara:** en `seguridad/membresia.py` (nuevo), con una `MetaData` propia (`METADATA_IDENTIDAD_CASO`)
  que entra a `METADATAS_CASO` (`migraciones/metadatos.py:36-54`). Va en `seguridad/` porque la identidad es materia
  de acceso y la pueden importar quien la lee (`operacion`) y la lista de `MetaData` (`migraciones`), según las
  fronteras de la §3 (`tests/unit/test_arquitectura.py:864-884`); `migraciones/` no declara tablas de dominio, solo las
  reúne. Así el nombre de la tabla vive en un solo lugar; la forma del identificador, en `seguridad/modelo.py` (§4.2).

**Un archivo sin identidad** (sin la tabla, o con la tabla vacía, como los que crean las pruebas con `create_all`) es
un caso sin miembros: está abierto. No puede tener miembros, porque la membresía se guarda por identificador.

### 4.2 En la instalación: `caso_miembro`

| Columna | Tipo | Restricción |
|---|---|---|
| `caso_identificador` | `VARCHAR(32) NOT NULL` | parte 1 de la clave primaria; `CHECK (length(caso_identificador) = 32 AND caso_identificador NOT GLOB '*[^0-9a-f]*')` (`ck_caso_miembro_identificador`) |
| `usuario_id` | `INTEGER NOT NULL` | parte 2 de la clave primaria; clave foránea a `usuario.id` con nombre `fk_caso_miembro_usuario_id` |

Índice: `ix_caso_miembro_usuario_id (usuario_id)`.

- **Clave primaria (caso, usuario):** una persona es miembro una sola vez. Agregarla dos veces no cambia nada.
- **El índice** cumple la regla de R12 (H07): toda clave foránea con un índice que empieza por ella. Sirve además para
  saber de qué carpetas es miembro una cuenta.
- **La clave foránea lleva nombre** porque el modo por lotes de Alembic lo exige (como `FK_SOLICITUD_RESUELTA_POR`,
  `seguridad/modelo.py:51-52`). **No lleva `ON DELETE`:** las cuentas no se borran.
- **Sin clave foránea al caso,** que vive en otro archivo. Una fila cuyo caso ya no está en la carpeta queda huérfana
  e inofensiva; si el archivo vuelve de un respaldo, vuelven sus miembros.
- **Modelo:** `MiembroCaso` en `seguridad/modelo.py`, en la `Base` de la instalación.
- **La forma del identificador se escribe una vez,** en `seguridad/modelo.py`, como `FK_SOLICITUD_RESUELTA_POR`
  (`:51-52`): una función que da el texto del `CHECK` para una columna, y el patrón en Python. La usan `MiembroCaso`, la
  tabla de `seguridad/membresia.py` e `identidad_de`; las revisiones copian el texto (§9.1). No va en
  `seguridad/membresia.py`, porque este importa `seguridad/modelo.py` y se formaría un ciclo.

**¿Un rol por membresía? No.** Basta (caso, usuario):
- el rol de una cuenta ya es global (`usuario.roles`, `seguridad/modelo.py:41`) y la exención es por rol (decisión 2);
- un rol por membresía sería una segunda fuente de roles que puede contradecir a la primera, y la auditoría valoró justo
  lo contrario: «RBAC con una sola fuente» ([bitácora](../bitacora/2026-12-03-auditoria-del-tutor.md), «Lo que la auditoría valoró bien»);
- es lo más pequeño que resuelve el pedido.

**¿Una columna «restringida»? No.** Una carpeta está restringida si y solo si tiene al menos una fila en
`caso_miembro`. Se deriva y no se guarda, así que nunca puede quedar en desacuerdo con las filas.

### 4.3 Glosario

- **Carpeta de trabajo** o **caso:** un `.db` de `casos/`. La interfaz dice «carpeta de trabajo»; el código, «caso».
- **Identidad:** `caso_identidad.identificador`.
- **Miembro:** una fila de `caso_miembro`.
- **Abierta / restringida:** sin miembros / con al menos uno.
- **Exenta** (una cuenta): tiene el rol `revisa` o el rol `administrador`.
- **Ajena** (una carpeta, para una cuenta): restringida, la cuenta no es miembro y no está exenta.
- **Gemelas:** dos archivos de `casos/` con la misma identidad (una copia hecha a mano, o un juego restaurado después
  de renombrar el original; §8.3).

## 5. La vida del identificador

| Momento | Qué pasa con el identificador | Dónde |
|---|---|---|
| Migrar un caso que ya existe | `caso_0027` crea la tabla y, si no tiene fila, escribe uno nuevo. Con fila, no toca nada: correrla dos veces, o de nuevo tras un corte, deja lo mismo | `caso_0027_identidad_caso` (§9.1) |
| Crear un caso (aplicación u orden de línea) | Nace en `head` por `preparar_base`, así que `caso_0027` le da uno | sin código nuevo |
| Subir un `.db` (aplicación u orden de línea) | **Uno nuevo siempre,** aunque traiga otro | `renovar_identidad` en `_publicar` y en `subir_caso` |
| Adoptar una base de fuera de `casos/` (orden de línea) | Uno nuevo: es una copia, y el original conserva el suyo | `renovar_identidad` en `adoptar_base` |
| La demostración | Uno nuevo: se prepara y pasa por `_publicar`, como crear y subir | `_preparar` en `demostracion` (abajo) |
| Duplicar una carpeta | Hoy no hay ruta para duplicar. Si llega, pasa por `_publicar` y recibe uno nuevo | — |
| Mover o renombrar el archivo | Se conserva, y con él los miembros (decisión 1) | — |
| Restaurar un respaldo | Se conserva: vuelve el mismo caso, con sus miembros. Si el original se renombró después del respaldo, el restaurado y el renombrado quedan gemelas (§8.3) | — |
| Copiar el archivo a mano dentro de `casos/` | Las dos copias comparten identidad: son gemelas (§8.3) | fuera de Sílice |
| Bajar `caso_0027` | Se pierde. Al volver a subir nace otro, y los miembros del anterior quedan huérfanos: la carpeta queda abierta | §9.1 |

**La regla:** «un archivo que entra a `casos/` como caso nuevo recibe una identidad nueva». La cumple una sola función,
`renovar_identidad(ruta: Path) -> str`, en `operacion/base_datos.py`:
- en una transacción, borra toda fila de `caso_identidad` e inserta `(1, <nuevo>)`, así que deja una sola fila válida
  aunque el archivo traiga otras (un `.db` subido que ya declara `head` no se migra ni se revisa la forma de sus
  tablas: `operacion/base_datos.py:262-264` y `:441-442`); cualquier `sqlite3.Error` sale como `MigracionFallida`;
- devuelve el identificador escrito;
- exige que la tabla exista (el archivo ya está en `head`); si no, `MigracionFallida`.

**Quién la llama:**
- `_publicar` (`aplicacion/casos.py:376-396`), sobre la copia temporal, entre `respaldo.copiar_sqlite` y `os.rename`
  (`:382-385`). El archivo aparece en `casos/` ya con su identidad nueva, de una vez. Cubre crear, subir y la
  demostración; para crear y la demostración no cambia nada de fondo, porque ya eran nuevos.
  - **La demostración se prepara antes de publicarse.** Hoy `demostracion` (`aplicacion/casos.py:517-539`) publica sin
    `_preparar`, a diferencia de crear (`:487`) y subir (`:509`), y la siembra real crea solo las tablas del núcleo
    (`scripts/seed_demo.py:475`). Sin la tabla, `renovar_identidad` lanzaría `MigracionFallida` y «Crear
    demostración» daría 503 `MENSAJE_PREPARACION` (`api/rutas/casos.py:265-266`). Por eso `demostracion` llama a
    `_preparar(salida)` dentro de su `try`, después de `_validar` (`:534-535`): un fallo sale como hoy, como
    `DemostracionFallida`. Las tres altas siguen un solo camino y `_publicar` renueva siempre, sin un parámetro.
  - **No cambia lo que ve la persona.** Una base con las tablas del núcleo y sin `alembic_version` es «pendiente»
    (`operacion/base_datos.py:262-269`) y se adopta con respaldo y migración a `head`, como una de la 0.5.0
    (`tests/integration/test_preparar_base.py:186`). Hoy eso mismo ocurre al abrir la carpeta por primera vez
    (`obtener_motor`, `api/dependencias.py:94-107`); ahora ocurre al crearla, y el juego de respaldo lleva
    `MOTIVO_SUBIDA` (`aplicacion/casos.py:402`).
- `subir_caso` y `adoptar_base` (`operacion/base_datos.py:598-646`), después de `preparar_base` y dentro de su mismo
  `try` (`:617-621` y `:642-646`): si falla, el archivo se borra, como cuando falla la preparación. La orden de línea
  escribe directamente en `casos/` (`:615-618`), así que el archivo tiene por un instante su identidad vieja; la orden
  corre en el equipo y no la ve nadie más (§13).

**Por qué subir da una identidad nueva.** Un `.db` subido puede ser la copia de una carpeta de esta instalación
(descargada y vuelta a subir) o de otra. Si conservara la identidad, dos archivos compartirían miembros sin que nadie lo
decidiera. Una carpeta que viene de otra instalación no tiene miembros aquí, así que la identidad nueva no le quita
nada.

**Leer la identidad:** `identidad_de(ruta: Path) -> str | None`, en `operacion/base_datos.py`, en solo lectura como
`leer_estado` (`:218-244`):
- lee `SELECT identificador FROM caso_identidad WHERE id = 1`;
- `None` si el archivo no existe, no tiene la tabla o la tabla no tiene esa fila (vacía, por ejemplo);
- `BaseIlegible` si el valor no tiene la forma o la tabla tiene más de una fila (un archivo hecho a mano, sin los
  `CHECK`);
- `BaseBloqueada` o `BaseIlegible` si SQLite no lo lee, con los mismos mensajes de `leer_estado`.

Se lee en cada petición que la usa, **sin caché entre peticiones:** restaurar un respaldo puede cambiar el archivo que
hay detrás de una ruta (§7.2).

## 6. La única regla de permiso

En `seguridad/permisos.py`, junto a `permitido` (`:121-122`):

```python
#: Los roles a los que la membresía no restringe (Eugenio, 2026-12-05, decisión 2).
EXENTOS_DE_MEMBRESIA: frozenset[Rol] = frozenset({Rol.REVISA, Rol.ADMINISTRADOR})


def exento_de_membresia(roles: Iterable[Rol]) -> bool:
    """Si la membresía no restringe a la cuenta: basta un rol exento (decisión 2; §12, decisión 5)."""
    return not EXENTOS_DE_MEMBRESIA.isdisjoint(roles)


def puede_entrar_al_caso(roles: Iterable[Rol], usuario_id: int, miembros: frozenset[int]) -> bool:
    """Si una cuenta puede ver, elegir y trabajar en un caso (R7, H11). Sin miembros, abierto; con
    miembros, solo para ellos y para los exentos. Lo que hace dentro lo sigue decidiendo `permitido`."""
    return not miembros or usuario_id in miembros or exento_de_membresia(roles)
```

- **Es pura:** no lee nada; recibe los datos.
- **La exención vive en `exento_de_membresia`:** la usan esta función y el atajo de `caso_web.puede_entrar` (§7.1),
  así que la decisión 2 queda escrita una sola vez.
- **Recibe el conjunto de miembros,** no un par de booleanos («tiene miembros», «es miembro»), porque ese par admite una
  combinación imposible: sin miembros y miembro a la vez.

**Tabla de verdad** (la prueba la escribe a mano, fila por fila, como hace con la matriz):

| Roles de la cuenta | Carpeta sin miembros | Con miembros, es miembro | Con miembros, no es miembro |
|---|---|---|---|
| arma | sí | sí | **no** |
| revisa | sí | sí | sí |
| administrador | sí | sí | sí |
| arma y revisa | sí | sí | sí (exenta por revisar; §12, decisión 5) |
| arma y administrador | sí | sí | sí (exenta por administrar) |
| ningún rol | sí | sí | no |
| clave de API | no se consulta (decisión 3) | no se consulta | no se consulta |

Una cuenta sin roles «entra», pero `permitido` no le deja ninguna acción, así que no hace nada.

**Cómo se compone con la matriz.** `puede_entrar_al_caso` decide si la cuenta entra en la carpeta; `permitido(roles,
accion)` decide qué hace dentro. Una cuenta que entra conserva todos sus roles.

## 7. Dónde se comprueba

### 7.1 Quién junta la cuenta y los miembros: `caso_web.puede_entrar`

`api/caso_web.py` gana `puede_entrar(activa)`. Recibe la sesión (`SesionActiva`, o `None` con la clave de API) y
devuelve un predicado sobre la ruta de un caso. Es el único sitio que junta la cuenta, la identidad y los miembros:
- con la clave de API o con una cuenta exenta (`exento_de_membresia(activa.roles)`, §6), el predicado siempre dice
  sí, sin leer nada;
- si no, lee una vez los miembros de la instalación (`seguridad.membresia.leer`, una consulta que devuelve, por
  identificador, el conjunto de cuentas) y, por cada ruta, lee su identidad (`identidad_de`) y aplica
  `puede_entrar_al_caso`;
- una ruta nula (el proceso no trabaja sobre un archivo) dice sí: no hay caso que restringir;
- si la identidad no se puede leer, dice **no**: falla cerrada. Por eso el texto de `MENSAJE_SIN_ENTRADA` no afirma
  que la cuenta no sea miembro (§8.4). Quien está exento no pasa por aquí y recibe, al abrir esa carpeta, el 503 de
  siempre.

`caso_web.fijar(huella, ruta)` no cambia: sigue siendo un registro en memoria, sin lecturas (`api/caso_web.py:37-40`).
La membresía se comprueba solo en los de la §7.3, antes de leer la carpeta y de recordarla, y en `url_de_la_peticion`
(§7.2). Una ficha que queda en una carpeta ajena, porque cambiaron los miembros o por una carrera con el administrador
entre la comprobación y `fijar`, recibe 403 en la petición siguiente. Lo que la cuenta ya recordó se deja: `_restaurar`
lo ignora (§7.3).

### 7.2 En cada petición: `url_de_la_peticion`

`url_de_la_peticion` (`api/dependencias.py:69-79`) resuelve el caso de una petición. Por ella pasan las sesiones del
caso, el abridor perezoso y el nombre de la carpeta. Fuera de ella solo lo resuelven los de la §7.3, cada uno con su
fila: los que eligen o listan, la entrada (`_restaurar`) y `recordar_obra`. Ahí va la comprobación:
1. **Con la clave de API:** el caso del proceso, como hoy (decisión 3).
2. **Con una sesión vigente:** el caso que resuelve hoy; si `puede_entrar(activa)` dice que no, **403** con
   `MENSAJE_SIN_ENTRADA` (§8.4).
3. **Sin sesión vigente:** como hoy. La dependencia de acceso de la ruta ya responde 401 (`exigir_sesion`,
   `api/sesion_web.py:89-96`, con el 401 en `:93`; la llama `exigir_clave_o_sesion` en `:124`), y FastAPI no llama a
   la ruta si alguna dependencia falla.

**Una sola comprobación por petición (trabajo nuevo).** Hoy `sesion_web.sesion_vigente` (`api/sesion_web.py:71-86`)
valida la ficha en cada llamada. Pasa a guardar `(ficha, activa)` en `request.state` y a reutilizarlo, así que la
dependencia de acceso y esta comprobación lo comparten en cualquier orden. `url_de_la_peticion` guarda también en
`request.state` la URL ya comprobada, o el 403, y las demás llamadas de la misma petición la reutilizan: la hoja la
llama dos veces, por `SesionDep` y por `_vivo` (`api/rutas/hoja.py:303`). Nada pasa de una petición a otra: el «sin
caché» de la §5 y de la §12 es entre peticiones.

**El cambio de miembros vale desde la petición siguiente,** sin volver a entrar. Si a la persona le quitan la carpeta
abierta, lo que tenga a medio guardar en la hoja ya no se guarda allí: la hoja compara con `url_de_la_peticion`
(`api/rutas/hoja.py:303`).

**Costo.** Con una cuenta exenta o con la clave, ninguno. Con una cuenta que solo arma, una lectura de la identidad y
una consulta a la instalación por petición. Una prueba los cuenta: cuenta operaciones, no segundos.

**Tres lugares no comprueban, a propósito.** Usan `url_sin_comprobar_membresia(request)`, que es lo que hoy hace
`url_de_la_peticion`, renombrado. Solo nombran la carpeta abierta o deciden saltarla; no leen sus datos:
- `GET /v1/casos` (`api/rutas/casos.py:133-143`), para `actual` y `empresa`: la persona tiene que poder ver la lista y
  salir de una carpeta ajena;
- `_carpetas_visibles` (`api/rutas/obras.py:290-298`), que solo rotula la carpeta abierta (la lista sí se filtra,
  §7.3);
- `GET /v1/notificaciones` (`api/rutas/notificaciones.py:190-210`): con la carpeta ajena, barre sin ella
  (`abrir_carpeta=None`, que `barrer` ya admite, `aplicacion/avisos_por_evento.py:597` y `:615`), en vez de responder
  403. La ruta deja de llamar a `carpeta_de_la_peticion` (`api/rutas/notificaciones.py:205`), que comprueba y daría
  el 403 antes de barrer: el nombre (`caso`) y la decisión de saltarla salen de `url_sin_comprobar_membresia(request)`
  y del predicado de §7.1. Con la carpeta ajena, `caso=None` y `abrir_carpeta=None`. `carpeta_de_la_peticion` sigue
  comprobada para todos los demás.

Una prueba fija esa lista: ningún otro módulo importa `url_sin_comprobar_membresia`. Todo código nuevo que pida «el caso
de esta petición» a `url_de_la_peticion` queda comprobado sin hacer nada, siempre que su acceso pase por
`exigir_clave_o_sesion`: la rama de la clave (paso 1) confía en que esa dependencia ya validó la clave, y lo hace con la
cabecera presente aunque venga vacía (`api/sesion_web.py:121-123`). Las rutas de `api/rutas/sesion.py` solo miran la
cookie (`_sesion_completa`, `:480-485`) y no usan `url_de_la_peticion`: si necesitan la carpeta de la ficha, la leen de
`caso_web.elegido` con el predicado de §7.1 (§7.3).

### 7.3 Los que eligen o listan carpetas

Todos usan el predicado de §7.1. `accesible` es un parámetro **obligatorio, sin valor por omisión**: quien llama no
puede olvidarlo.

| Dónde | Hoy | Con la membresía |
|---|---|---|
| `aplicacion/casos.py`: `carpetas_de_la_lista(*, accesible)` (nueva) | — | `listar_casos()` sin las ajenas. Es la única lista de lo que una cuenta puede abrir |
| `aplicacion/casos.py:293-301`: `carpeta_de_la_lista(nombre, *, accesible)` | `CarpetaFueraDeLaLista` si no está | también si es ajena |
| `aplicacion/casos.py:232-260`: `carpetas_visibles(..., accesible)` | todas con `ABRIR_CARPETA`; si no, la abierta | lo mismo sin las ajenas, también la de la empresa y la abierta |
| `GET /v1/casos` (`api/rutas/casos.py:133-143`) | todas | `casos` sale de `carpetas_de_la_lista`; `actual` y `empresa`, por nombre (§7.2). `consultar_casos` pasa a recibir `activa` (hoy solo recibe `request`, y `CUALQUIER_ROL` va en `dependencies`) para construir `accesible` |
| `POST /v1/casos/actual` (`:157-178`) | 404 si no está | 404 también si es ajena, con el mismo mensaje (`MENSAJE_NO_ESTA`, `:81-83`): lo que no se ve en la lista no se elige, y esta respuesta no distingue una carpeta ajena de una que no está |
| `DELETE /v1/casos/actual` (`:181-197`) | vuelve a la del proceso | 403 `MENSAJE_SIN_ENTRADA` si la de la empresa es ajena |
| `POST /v1/proyectos` con `carpeta` (`api/rutas/proyectos.py:141-177`) | exige `ABRIR_CARPETA` | además, el destino pasa por el predicado en las dos ramas de `_ruta_de_destino` (`:141-150`): un nombre, por `carpeta_de_la_lista(nombre, accesible=...)`; el centinela `empresa`, por `caso_web.puede_entrar(activa)` sobre la carpeta del proceso. Si es ajena, 422 con `MENSAJE_CARPETA` (`:84`), como una carpeta que no está, y no se crea nada |
| `POST /v1/aprobaciones/abrir` (`api/rutas/aprobaciones.py:415-425` y `:580-606`) | 404 si no está | 404 `SIN_ENVIO` también si es ajena; la de la empresa pasa por el mismo predicado |
| `GET /v1/aprobaciones/pendientes` y `/resumen` (`:519-530` y `:550-562`) | filas de todas las carpetas | sin las filas de carpetas ajenas, también en la cifra y en «La más antigua» de `/resumen` (`:564-576`). El índice guarda el nombre del archivo, no la identidad (`aplicacion/tablas_indice_aprobacion.py:41`), y no se poda (`aplicacion/indice_aprobaciones.py:156-158`). Para una cuenta no exenta, una fila se muestra solo si `_carpeta(fila.caso)` no es `None` (`:415-425`) y el predicado dice sí sobre esa ruta. Si el nombre ya no está (carpeta renombrada, movida o borrada a mano), la fila se omite: falla cerrada, sin pasar `None` al predicado. Con la clave de API o una cuenta exenta, todas, como hoy |
| Entrada y `GET /v1/sesion` (`_restaurar`, `api/rutas/sesion.py:235-284`) | sin `ABRIR_CARPETA`: `caso: null` y la fila intacta (`:250-256`) | igual con una carpeta ajena. Y no lee ninguna carpeta ajena para buscar la obra recordada: si la de la empresa es ajena, `proyecto: null` |
| `PUT /v1/sesion/proyecto` con una obra no nula (`recordar_obra`, `api/rutas/sesion.py:511-533`) | busca la obra en la carpeta elegida o, sin elección, en la del proceso (`_buscar_obra`, `:209-214`; `:528`) | antes, el predicado de §7.1 sobre esa carpeta: si es ajena (la abierta que le quitaron, o la de la empresa restringida sin elección), 403 `MENSAJE_SIN_ENTRADA` sin abrirla ni guardar nada en `mp_eleccion`. Con `proyecto: null` no lee la carpeta y sigue igual. No pasa por `url_de_la_peticion` (§7.2) |

- `GET /v1/aprobaciones/mias` no se filtra: son los envíos de la propia cuenta.
- **Con una carpeta ajena abierta** (se la quitaron, o la de la empresa quedó restringida), toda ruta que la abre
  responde 403, también `/pendientes` y `/mias`, que la reflejan con `SesionDep` (`api/rutas/aprobaciones.py:519-548`).
  Siguen sirviendo: la lista, elegir otra, volver a la de la empresa si no es ajena, las rutas de la sesión (salvo
  recordar una obra, que da 403), las notificaciones y todo lo que no toca la carpeta.

## 8. Las rutas del administrador

### 8.1 Reglas comunes

- **Archivo nuevo:** `api/rutas/miembros.py`. Se registra en `api/main.py`, junto a `casos` y `cuentas`
  (`api/main.py:180-183`).
- **Acceso, como `/v1/cuentas`:**
  - `Administrador` (`api/rutas/cuentas.py:102-110`): sesión de administrador con `ADMINISTRAR_CUENTAS`. La clave de
    API da 403, porque quién entra en una carpeta lo decide una persona. Esto no contradice la decisión 3, que trata de
    trabajar en un caso, no de administrar el acceso.
  - `RutaCuentas` (`:71-92`): `Cache-Control: no-store` en toda respuesta y errores `{"detalle": "..."}`.
  - CSRF y `Origin` en las que escriben, por `exigir_clave_o_sesion` (`api/sesion_web.py:110-131`, que llama a
    `exigir_csrf_y_origen`, `:99-107`; el `Origin` propio lo decide `origen_propio`, `api/origen.py:18-22`).
  - `ADMINISTRAR_CUENTAS` ya cubre «accesos» (`seguridad/permisos.py:43`): no hace falta otra acción.
- **Las rutas solo traducen.** Las consultas y escrituras de `caso_miembro` (leer, agregar, quitar y abrir), con su
  evento y la regla del último miembro, van en `seguridad/membresia.py`, que no importa `operacion`: cerraría el ciclo
  `operacion.base_datos` → `migraciones.metadatos` → `seguridad.membresia` (`operacion/base_datos.py:87`), que rechaza
  `test_no_aparecen_ciclos_nuevos` (`tests/unit/test_arquitectura.py:1382`). Las gemelas se buscan en
  `aplicacion/casos.py`, con `listar_casos` e `identidad_de`. La ruta resuelve `{caso}`, lee la identidad y pasa el
  identificador. Las firmas (ninguna confirma: confirma la dependencia de la ruta, `api/dependencias.py:159-180`):

  ```python
  # seguridad/membresia.py
  def leer(sesion: Session) -> dict[str, frozenset[int]]: ...  # por identificador, sus cuentas
  def miembros_de(sesion: Session, identificador: str) -> list[Usuario]: ...  # por login
  def agregar(sesion: Session, actor: SesionActiva, caso: str, identificador: str, usuario_id: int,
              ahora: datetime) -> bool: ...  # True si la agregó; LookupError si la cuenta no existe
  def quitar(sesion: Session, actor: SesionActiva, caso: str, identificador: str, usuario_id: int,
             ahora: datetime) -> bool: ...  # True si la quitó; ValueError(MENSAJE_ULTIMO_MIEMBRO) si es la última
  def abrir(sesion: Session, actor: SesionActiva, caso: str, identificador: str,
            ahora: datetime) -> list[str]: ...  # los logins quitados, por login; vacía si ya estaba abierta

  # aplicacion/casos.py
  def gemelas_de(ruta: Path, identificador: str) -> list[str]: ...  # §8.3
  ```

  - `agregar`, `quitar` y `abrir` escriben su evento (§8.5) solo cuando devuelven `True` o una lista no vacía; el
    `bool` y la lista dicen si algo cambió. `caso` es el nombre del archivo, solo para el evento.
  - `gemelas_de` da los nombres de las otras carpetas de `listar_casos()` con ese identificador (con `.db`, por
    nombre). Un `ErrorDeBase` de `identidad_de` sale tal cual, y la ruta responde 503 (§8.4).
- **`{caso}`** es el nombre de la carpeta como lo da `GET /v1/casos` (`casos[].nombre`, con `.db`), codificado en la
  URL. Pasa por `carpeta_de_la_lista` con el predicado del administrador, que siempre dice sí:
  - 422 si trae rutas, `..`, `:` o un nombre reservado;
  - 404 si no está en la carpeta de casos.
  Se nombra la carpeta y no su identificador porque así nombra los casos el resto de la API, y `GET /v1/casos` no
  cambia de forma. La identidad se resuelve en el servidor en cada petición.
- **`{usuario_id}`** es el `id` de la cuenta en `GET /v1/cuentas`; entero positivo.
- **Todas responden 200 con el estado de la carpeta** después de la operación (`MiembrosRespuesta`). Ninguna lleva
  cuerpo de entrada.
- **Las tres que escriben son idempotentes:** repetirlas deja el mismo estado y no escribe otro evento.
- **Escriben con `SesionInstalacionEscrituraDep`** (`BEGIN IMMEDIATE`, `api/dependencias.py:194-213`): leen los
  miembros y escriben con el bloqueo tomado. Dos administradores a la vez no se pisan, y la comprobación del último
  miembro no tiene carrera.
- **Contrato primero** (regla 13 del [manual de orquestación](../manual_orquestacion.md)): modelos, firmas (el cuerpo
  responde 501) y `docs/api.json` regenerado con `scripts/exportar_openapi.py`, antes del código.

### 8.2 Las cuatro rutas

| Método y ruta | Qué hace | Errores propios |
|---|---|---|
| `GET /v1/casos/{caso}/miembros` | Devuelve el estado. No prepara la carpeta: sin identidad, `restringida: false` y sin miembros | 404, 422, 503 |
| `PUT /v1/casos/{caso}/miembros/{usuario_id}` | Agrega la cuenta. Antes prepara la carpeta (`obtener_motor`, `api/dependencias.py:94-107`) para que tenga identidad. Si después sigue sin identidad (el motor ya estaba en caché y el archivo cambió por debajo, fuera de Sílice), 503 `MENSAJE_BASE` sin cambios: no se dan miembros a una carpeta sin identidad | 404 (carpeta o cuenta), 409 (gemelas), 422, 503 |
| `DELETE /v1/casos/{caso}/miembros/{usuario_id}` | Quita la cuenta. Si no era miembro, 200 sin cambios. No responde 404 por una cuenta que no existe: no hay nada que quitar | 404 (carpeta), **409 si es el último miembro**, 422, 503 |
| `DELETE /v1/casos/{caso}/miembros` | Abre la carpeta: quita a todos | 404, 409 (gemelas), 422, 503 |

Y las comunes a las cuatro: 401 sin sesión; 403 sin el rol, con la clave de API, o sin CSRF u `Origin` en las que
escriben.

**Orden de los errores:** 422 y 404 de la carpeta; después, en `PUT` y en abrir, 409 por gemelas; después 404 de la
cuenta (`PUT`) o 409 por último miembro (`DELETE` de un miembro). Una identidad que no se puede leer da 503 (§8.4).

**Respuesta** (`MiembrosRespuesta`), con datos ficticios:

```json
{
  "caso": "obra-norte.db",
  "restringida": true,
  "miembros": [
    {"id": 7, "login": "arma1", "nombre": "Persona de prueba", "activa": true}
  ],
  "gemelas": []
}
```

- **`miembros`**, ordenados por `login`. Cada uno tiene la forma de una cuenta de `GET /v1/cuentas` sin los roles
  (`CuentaRespuesta`, `api/rutas/cuentas.py:115-120`); los roles ya los da esa pantalla.
- **`restringida`:** si tiene al menos un miembro. Una cuenta desactivada sigue contando: desactivarla no abre la
  carpeta.
- **`gemelas`:** `list[str]`, los nombres de los otros archivos de `casos/` con la misma identidad, con `.db` como
  `caso` y ordenados por nombre (§8.3); de ordinario, vacía.

**Por qué 409 al quitar al último miembro.** Quitarlo abriría la carpeta a toda cuenta que arma. Ese paso se pide
aparte (`DELETE` de la colección), queda en la bitácora como «carpeta abierta» y no ocurre por un clic de más. Para
cambiar a la única persona, primero se agrega la nueva y después se quita la otra.

**Agregar solo cuentas exentas es válido:** deja la carpeta cerrada a todas las que arman (por ejemplo, una obra
archivada).

### 8.3 Gemelas

Dos archivos con la misma identidad nacen de una copia hecha a mano dentro de `casos/`, o al restaurar un juego después
de renombrar a mano el original: la restauración escribe con el nombre que el archivo tenía en el juego
(`operacion/respaldo.py:362-367` y `:412-417`), y el renombrado sigue en su sitio.
- Comparten miembros. El miembro de una entra a la otra, que tiene los mismos datos, así que no se filtra nada nuevo.
- Pero agregar a alguien a una le daría también la otra, sin que el administrador lo sepa.

Por eso, mientras haya gemelas, `PUT` y abrir (`DELETE /v1/casos/{caso}/miembros`) responden **409** con
`MENSAJE_GEMELAS`, que nombra las otras carpetas y dice qué hacer: sacar una de `casos/` y subirla con «Subir carpeta»,
que le da una identidad propia (§5). Quitar a un miembro no las mira: solo reduce el acceso en las dos, y el 409 del
último miembro ya impide abrirlas. El `GET` las muestra en `gemelas`.

Encontrarlas cuesta leer la identidad de cada carpeta de la lista (100 como máximo, `aplicacion/casos.py:103`), y solo
en `GET`, `PUT` y abrir. Si la identidad de otra carpeta de la lista no se puede leer, la ruta responde 503 (§8.4): no
se cambian miembros sin saber si hay gemelas (falla cerrada).

### 8.4 Mensajes

| Constante | Dónde | Texto |
|---|---|---|
| `MENSAJE_SIN_ENTRADA` | `api/caso_web.py` (403 de §7.2 y §7.3); `{nombre}` es el nombre del archivo, con `.db` (`ruta.name`), como en `MENSAJE_NO_ESTA` | «No puede trabajar en la carpeta de trabajo «{nombre}»: no es miembro o no se pudo comprobar. Elija otra o pida acceso al administrador.» |
| `MENSAJE_NO_ESTA` | el de hoy (`api/rutas/casos.py:81-83`), sin cambios; es también el 404 de la carpeta en las cuatro rutas, con el nombre que lleva `CarpetaFueraDeLaLista` (`aplicacion/casos.py:300`); el 422 es el de `POST /v1/casos/actual` (`api/rutas/casos.py:168-171`) | «La carpeta de trabajo «{nombre}» no está en la carpeta de datos: elija una de la lista.» |
| `MENSAJE_ULTIMO_MIEMBRO` | `seguridad/membresia.py`, junto a la regla: la función que quita lanza `ValueError` con este texto y la ruta lo traduce a 409 | «Si quita a la última persona, «{caso}» queda abierta a todas las cuentas que arman. Si es lo que quiere, ábrala a todos; si no, agregue antes a otra persona.» |
| `MENSAJE_GEMELAS` | `aplicacion/casos.py`, junto a la función que busca las gemelas (409); `{otras}`, los nombres unidos con «, », por nombre | ««{caso}» comparte su identidad con {otras}. Saque una de ellas de la carpeta de casos y súbala con «Subir carpeta»: tendrá una identidad propia.» |
| 404 de la cuenta | el `LookupError` de `_usuario` (`seguridad/cuentas.py:173-177`), que ya traduce `/v1/cuentas`; pasa a pública para que `seguridad/membresia.py` lo use sin copiar el texto | «no hay una cuenta con id {usuario_id}», sin cambios |
| `MENSAJE_BASE` | el de hoy (`api/errores.py:32`), sin cambios (503 de las cuatro rutas) | «No se pudo leer o guardar en la carpeta de trabajo. Intente de nuevo.» |

Ningún mensaje de esta tabla lleva rutas del servidor ni el texto de SQLite. Cuando una identidad no se puede leer (la
de la carpeta pedida o la de otra al buscar gemelas), las cuatro rutas responden 503 con `MENSAJE_BASE` y el detalle va
al registro. Solo el 503 del `PUT` al preparar la carpeta es el de `obtener_motor` (`api/dependencias.py:102-105`), como
hoy en `POST /v1/casos/actual` (`api/rutas/casos.py:174`); lo ve solo el administrador.

### 8.5 La bitácora

`seguridad/eventos.py:12-28` gana tres tipos: «miembro agregado», «miembro quitado» y «carpeta abierta». Se escriben
en la misma transacción que el cambio, y solo si algo cambió. Siguen la forma de los eventos de cuentas
(`seguridad/cuentas.py:652-659`): la cuenta afectada en `login` y `usuario_id`, y el autor en `detalle`.

| Tipo | `login` y `usuario_id` | `detalle` |
|---|---|---|
| miembro agregado | la cuenta agregada | `"{caso} [{identificador}]; por {actor.login}"`, más `"; primer miembro: la carpeta queda solo para sus miembros"` cuando lo es |
| miembro quitado | la cuenta quitada | `"{caso} [{identificador}]; por {actor.login}"` |
| carpeta abierta | vacíos | `"{caso} [{identificador}]: quitó a {logins}; por {actor.login}"` |

- El identificador va completo: no es secreto, y separa dos carpetas que tuvieron el mismo nombre.
- `{logins}` van unidos con «, », por login.
- El administrador ya ve estos eventos en «Accesos» (`GET /v1/accesos`, `api/rutas/cuentas.py:23-24`), sin tocar el
  front.
- Un 403 por membresía no deja evento, como hoy un 403 por rol.

## 9. Migraciones

### 9.1 `caso_0027_identidad_caso` (casos)

- `revision = "caso_0027_identidad_caso"`, `down_revision = "caso_0026_indices_fk"` (la cabeza de hoy).
- **Subir:**
  1. si la tabla no existe, la crea con sus dos `CHECK`;
  2. si no tiene fila, inserta `(1, secrets.token_hex(16))`.
  Correrla dos veces deja la misma fila. Un corte a la mitad no deja nada: `preparar_base` migra sobre una copia de
  trabajo y solo la devuelve si llegó entera a `head` (`operacion/base_datos.py:380-425`).
- **Una fila en la misma revisión que la tabla.** `ecc:database-migrations` separa el esquema de los datos por los
  bloqueos largos de los rellenos en tablas grandes. Aquí es una sola fila, en una base local que se migra sobre una
  copia: no hay bloqueo que cuidar.
- **La revisión copia el texto de los `CHECK`** en vez de importarlo de `seguridad/membresia.py`: una revisión queda
  fija en el tiempo, como `ins_0017`, que copia sus roles (`ins_0017_clave_api_roles.py:28-29`).
- **Bajar:** borra la tabla, si existe, como las revisiones vecinas. **Cuidado al bajar,** como avisa `caso_0025`
  (`caso_0025_entrega_de_obra.py:10-12`): se pierde la identidad; al volver a subir nace otra, y los miembros de la
  anterior quedan huérfanos en la instalación, con lo que la carpeta queda abierta. Quien baje debe tener el respaldo
  previo que deja `preparar_base`.
- **Pruebas** (`tests/integration/test_migracion_identidad_caso.py`, nueva; el patrón de
  `tests/integration/test_migracion_entrega_de_obra.py:81`):
  - subir sobre una base en `caso_0026` crea una fila con un identificador de 32 cifras hexadecimales;
  - subir de nuevo, o sobre una base que ya trae la tabla con su fila, no la cambia;
  - una base con la tabla vacía (hecha con `create_all`) recibe su fila;
  - los `CHECK` rechazan una segunda fila y un identificador mal formado;
  - **subir, bajar y subir:** bajar quita solo la tabla y lo de antes queda; volver a subir deja una fila válida.

### 9.2 `ins_0018_miembro_caso` (instalación)

- `revision = "ins_0018_miembro_caso"`, `down_revision = "ins_0017_clave_api_roles"`.
- **Subir:** crea la tabla y el índice si faltan; una base que ya los trae (creada con `create_all`) se adopta sin
  tocarla. **No siembra filas** (decisión 1): tras migrar, toda carpeta está abierta, como hoy.
- **Bajar:** borra el índice y la tabla, si existen. **Cuidado al bajar:** se pierden los miembros y toda carpeta
  vuelve a quedar abierta. El respaldo previo lo deja `preparar_base`.
- **Pruebas** (`tests/integration/test_migracion_miembro_caso.py`, nueva):
  - tras subir, la tabla está vacía y tiene su índice;
  - el `CHECK` rechaza un identificador mal formado; la clave primaria, una fila repetida; la clave foránea, una cuenta
    que no existe (con `PRAGMA foreign_keys` encendido);
  - **subir, bajar y subir**, y la base adoptada sin cambios.

### 9.3 Lo que ya cubren las pruebas de hoy

- `tests/integration/test_migraciones.py:274` fija la cabeza de la instalación: pasa a `ins_0018_miembro_caso`.
- Como hizo `ins_0017` (commit `2e2f4d11`), pasan a `ins_0018_miembro_caso` todas las pruebas que fijan la cabeza
  `ins_0017_clave_api_roles` (`git grep ins_0017_clave_api_roles -- tests`: 16 archivos, sin contar
  `tests/unit/test_claves_api_alcance.py`, que prueba esa revisión y no la cabeza). `caso_miembro` entra en los
  conjuntos exactos de tablas de `test_migraciones.py:279-305`, `test_migracion_instalacion.py:23-50`,
  `test_respaldo.py:103-129` (con 0 filas) y `test_preparar_base.py:383-409`.
- `tests/unit/test_arquitectura.py::test_toda_tabla_esta_en_el_modelo_de_datos` (`:2155`) exige que `caso_identidad` y
  `caso_miembro` aparezcan en `docs/modelo_datos.md`: cada una entra allí en su commit (§11), y no en
  `TABLAS_SIN_DOCUMENTAR` (`:2140`), una lista que solo se achica.
- Sin cambios, una vez declaradas las tablas, cubren las dos revisiones: `:159` (`head` en vacío es igual a
  `create_all`), `:167` (la autogeneración contra `head` no propone cambios) y `:255` (cada revisión baja y vuelve a
  subir).

**Orden de las ramas.** La tarea 25 se construye sobre `feature/deuda-d1`, que tiene las dos líneas: `caso_0027` cuelga
de `caso_0026` e `ins_0018` de `ins_0017`. Si otra tarea toma antes el número 18 de `instalacion.db`, esta revisión pasa
a ser la siguiente libre, con la cabeza de ese momento como `down_revision`; las pruebas de la cabeza lo avisan.

## 10. Pruebas en rojo

Adaptadas de (a) a (d) del plan (tarea 25, paso 1) a las decisiones del 2026-12-05. Todas con casos y cuentas
construidos, nunca con libros de la empresa. Las de la API llaman a las rutas con sesiones reales, como lo hará el
front, y miran lo que vería la persona.

| Prueba | Archivo | Qué comprueba | Por qué falla hoy |
|---|---|---|---|
| (a) La que arma no entra en una ajena | `tests/unit/test_membresia_caso.py` (nueva) | Con otra persona como miembro de «norte»: elegirla da 404; si ya la tenía abierta, la petición siguiente da 403 `MENSAJE_SIN_ENTRADA`; con la carpeta de la empresa restringida y sin ser miembro, `DELETE /v1/casos/actual` da 403 `MENSAJE_SIN_ENTRADA` y la ficha no cambia | no existen la tabla ni las rutas para dar miembros (`ImportError` de `seguridad.membresia`) |
| (b) La lista de quien arma | la misma | `GET /v1/casos` da exactamente las abiertas y aquellas de las que es miembro | ídem |
| (c) Los exentos y la clave | la misma | Quien revisa, quien administra y las cuentas mixtas listan y entran en todas; la clave de API trabaja en el caso del proceso aunque tenga miembros | ídem |
| (d) Nadie pierde acceso (reemplaza la (d) del plan) | la misma | Instalación con casos y cuentas de antes: tras las dos migraciones, `caso_miembro` está vacía, todo caso tiene identidad válida y la respuesta de `GET /v1/casos` de cada cuenta es igual a la de antes | ídem |
| (e) El cambio vale en la petición siguiente | la misma | Agregar a otra persona deja a quien la tenía abierta con 403 en la siguiente; la lista sigue respondiendo, sin esa carpeta | ídem |
| (f) Lo que lee varias carpetas | la misma | `/v1/obras/todas`, `/v1/aprobaciones/pendientes` y `/v1/aprobaciones/resumen` (la cifra y «La más antigua») omiten lo de una carpeta ajena para quien arma y lo muestran para quien revisa; tampoco muestran a quien arma las filas pendientes de una carpeta restringida que se renombró o se borró a mano. Lo mismo `/v1/obras/pendientes/todas` y `/v1/obras/resumen/todas`, que comparten `_carpetas_visibles` (`api/rutas/obras.py:290-298`); y con una carpeta ajena abierta, `/v1/aprobaciones/mias` da 403 | ídem |
| (g) La entrada y la obra recordada | la misma | Con una carpeta recordada ajena, `eleccion.caso` es `null` y la fila de `mp_eleccion` no cambia; con la carpeta abierta ajena, o la de la empresa ajena y sin elección, `PUT /v1/sesion/proyecto` con el código de una obra que existe y con uno que no da 403 en los dos casos, y `mp_eleccion` no cambia | ídem |
| (h) Crear en otra y abrir un envío | la misma | `POST /v1/proyectos` con `carpeta` ajena da 422, y también con `carpeta: "empresa"` si la de la empresa está restringida y la cuenta solo arma, no es miembro y tiene abierta otra permitida (no crea nada); `POST /v1/aprobaciones/abrir` en una ajena da 404, y también con un envío de la carpeta de la empresa restringida (el mismo atajo, `api/rutas/aprobaciones.py:418-420`): 404 `SIN_ENVIO` y la ficha no cambia | ídem |
| (i) Identidad ilegible | la misma | Una carpeta con un identificador mal formado (hecha a mano, sin `CHECK`) no aparece para quien arma y sí para el administrador | `identidad_de` no existe |
| (j) La lista de los que no comprueban | la misma | Solo `api/rutas/casos.py`, `api/rutas/obras.py` y `api/rutas/notificaciones.py` importan `url_sin_comprobar_membresia`; con una carpeta ajena, `GET /v1/notificaciones` da 200 y `GET /v1/casos/actual` da 403 (en `api/rutas/casos.py` solo `GET /v1/casos` la usa) | la función no existe |
| (k) El costo | la misma | En `GET /v1/hoja/borradores/{id}` (`api/rutas/hoja.py:501-510`), que resuelve el caso dos veces (`SesionDep` y `_vivo`): con una cuenta que solo arma, una validación de sesión, una lectura de identidad y una consulta de miembros; exenta o con clave, ninguna lectura de identidad ni de miembros | ídem |
| (l) La demostración con la siembra real | la misma | Un doble con la forma real de la siembra (solo `crear_esquema` del núcleo, como `scripts/seed_demo.py:475`) pasa por `POST /v1/casos/demostracion` (`casos.demostracion`): 201, y al abrir la carpeta `identidad_de` da un identificador válido. Los dobles de hoy copian plantillas ya preparadas; la prueba con el proceso hijo real (`tests/unit/test_api_casos_carpetas.py:448`) no mira la identidad | `identidad_de` no existe |
| Tabla de verdad | `tests/unit/test_permisos.py` | `puede_entrar_al_caso` fila por fila (§6), escrita a mano; `EXENTOS_DE_MEMBRESIA` es revisa y administrador | `ImportError` |
| Las cuatro rutas | `tests/unit/test_api_miembros.py` (nueva) | Forma de la respuesta y `no-store`; `PUT` dos veces deja un miembro y un evento; `DELETE` de quien no es miembro da 200 sin evento; quitar al último da 409 sin cambios; abrir da 200 y un evento con los logins; 401, 403 (arma, revisa, clave con alcance de administrador, sin CSRF), 404 y 422; gemelas: 409 en `PUT` y en abrir, y `DELETE` de un miembro funciona y lo quita de las dos; `PUT` sobre una carpeta sin identidad la prepara y funciona | 404 (las rutas no existen) |
| La vida de la identidad | `tests/unit/test_identidad_caso.py` (nueva) | Crear da una; subir con `subir_caso` dos veces el mismo archivo con nombres distintos da dos distintas, y distintas de la del archivo; un `.db` en `head` con dos filas en `caso_identidad` queda al subir con una sola fila nueva; adoptar da una nueva y el original no cambia (misma huella); restaurar y renombrar la conservan; `identidad_de` da `None` sin la tabla o con la tabla vacía, y `BaseIlegible` con un valor mal formado | `ImportError` de `identidad_de` |
| Las migraciones | §9.1 y §9.2 | Lo que dicen allí | las revisiones no existen |

**Paso 2 del plan, con estas pruebas:** fallan todas, y cada una por la razón de la última columna. Si alguna falla por
otra razón (una cuenta mal sembrada, una ruta mal escrita), se arregla la prueba antes de seguir.

**La última columna da la razón frente al código de hoy.** Cada prueba se escribe en su commit de la §11, y basta con
que falle porque falta lo que construye ese tramo (un `ImportError` de un nombre del tramo, un 501 o la aserción), nunca
por su preparación. (d) fija lo de hoy y puede quedar en verde desde 1.3. `test_identidad_caso.py` (1.4) prueba las
órdenes de `operacion`: `crear_caso`, `subir_caso`, `adoptar_base` y restaurar. Que `_publicar` renueve la identidad al
subir por la API (`subir_seguro`, `aplicacion/casos.py:492-514`) y en la demostración, (l), se prueba en 3.1, en
`test_membresia_caso.py`; `test_api_miembros.py` también va en 3.1. El 2.1 es la prueba de contrato: las cuatro rutas
en la tabla de `test_api_acceso_por_ruta.py` y en `test_openapi.py`.

**Paso 4 del plan:** en verde estas y, además, `tests/unit/test_permisos.py`, `tests/unit/test_api_casos*.py`,
`tests/unit/test_api_caso_web_hoja.py`, `tests/unit/test_openapi.py`, `tests/unit/test_api_acceso_por_ruta.py` (con las
cuatro rutas en su tabla escrita a mano), `tests/integration/test_migraciones.py`, `tests/unit/test_api_obras_todas.py`,
`tests/unit/test_aplicacion_carpetas_visibles.py` (`accesible` es obligatorio), las de aprobaciones, sesión,
notificaciones y cuentas, y `tests/unit/test_arquitectura.py`. Al cerrar, la suite completa.

## 11. Orden de construcción y commits (regla 13)

La regla 13 del [manual](../manual_orquestacion.md) reparte los archivos: la línea de base de datos tiene `migraciones/`,
`operacion/base_datos.py` y `docs/modelo_datos.md`; la línea back, el resto. `seguridad/membresia.py` y
`seguridad/modelo.py` los toma primero la de base de datos (las declaraciones de las tablas) y después la back (las
funciones), una a la vez.

1. **Base de datos:**
   1. `test(migraciones): identidad de cada caso y membresia (rojo; R7, H11)`
   2. `feat(migraciones): identidad de cada caso (caso_0027; R7, H11)`, con la tabla en `seguridad/membresia.py`,
      `METADATAS_CASO` y su sección en `docs/modelo_datos.md` (§9.3)
   3. `feat(migraciones): membresia por caso (ins_0018; R7, H11)`, con `MiembroCaso`, su sección en
      `docs/modelo_datos.md` y las pruebas que fijan la cabeza (§9.3)
   4. `test(operacion): la identidad nace, se renueva al subir y se conserva al restaurar (rojo)`
   5. `feat(operacion): leer y renovar la identidad de un caso (R7, H11)`
2. **Back, contrato primero:**
   1. `test(api): contrato de /v1/casos/{caso}/miembros (rojo)`
   2. `feat(api): contrato de /v1/casos/{caso}/miembros`, con los modelos, las firmas (501) y `docs/api.json`
3. **Back, la regla:**
   1. `test(seguridad): membresia por caso (rojo; R7, H11)`
   2. `feat(seguridad): permisos por caso (R7, H11)`: la regla, `caso_web`, `sesion_web`, `url_de_la_peticion`, las
      listas, las rutas, los eventos, `_publicar` y `_preparar` en `demostracion` (§5)

Cada commit dice por qué, qué cambió y cómo se probó. Sin `--no-verify`.

**Requisitos al unir las ramas.** RF-243 y RF-244 viven hoy solo en el ERS de `feature/etapa2-especificaciones`
(enmienda del 2026-12-06); el de `feature/deuda-d1` llega a RF-225. Los commits de la tarea 25 citan esos RF, y el ERS
se reconcilia al unir las ramas.

## 12. Decisiones que tomó este diseño (con `ub-mode`)

Ninguna es irreversible ni contradice lo decidido; las que cambian conducta están en las pruebas de la §10.

1. **Sin rol por membresía** (§4.2). Lo más pequeño, y una sola fuente de roles.
2. **Sin columna «restringida»** (§4.2). Se deriva de las filas: el estado ilegal no se puede escribir.
3. **La tabla de la identidad se declara en `seguridad/`** (§4.1). Es el único paquete que pueden importar `operacion` y
   `migraciones` a la vez.
4. **Subir y adoptar renuevan la identidad; restaurar, mover y renombrar la conservan** (§5). Una sola función,
   `renovar_identidad`, y un solo punto de la aplicación, `_publicar`, al que las tres altas (crear, subir y la
   demostración) llegan ya preparadas.
5. **La exención es por cuenta.** Una cuenta con `arma` y `revisa` (o con `arma` y `administrador`) está exenta y
   conserva todos sus roles en una carpeta ajena: es «quien revisa» de la decisión 2.
   - **La alternativa:** que en una carpeta ajena valgan solo los roles exentos, de modo que una cuenta mixta vea pero
     no edite. Pide saber la acción donde se resuelve el caso (`url_de_la_peticion` no la sabe), o una lista de las
     acciones «dentro del caso» que no se puede trazar: `APROBAR_VERSION` sirve a la vez para leer todas las carpetas,
     para cambiar de carpeta y para dictaminar dentro de una (`api/rutas/aprobaciones.py:11-28`).
   - **Si Eugenio la prefiere,** cambia solo `puede_entrar_al_caso` y su llamada; las tablas no cambian.
   - Las cuentas mixtas ya son la excepción: la pantalla de cuentas avisa al crearlas (`seguridad/permisos.py:131-139`).
6. **404 al elegir una carpeta ajena, 403 al trabajar en ella** (§7.3, §7.2). Lo que no está en la lista no se elige, y
   elegirla no dice si existe; la que ya tenía abierta, la persona sabe que existe.
7. **409 al quitar al último miembro, y una ruta aparte para abrir** (§8.2). Ninguna carpeta se abre por accidente.
8. **409 con gemelas al agregar o abrir** (§8.3). Nadie recibe acceso a una carpeta que el administrador no nombró;
   quitar a alguien nunca da acceso.
9. **Rutas solo con sesión, con `ADMINISTRAR_CUENTAS`** (§8.1). Es el precedente de `/v1/cuentas`.
10. **Falla cerrada** con una identidad ilegible (§7.1).
11. **Se comprueba en cada petición, sin caché entre peticiones** (§7.2, §5). El cambio vale enseguida y un respaldo
    restaurado no engaña a una caché.
12. **`{caso}` por nombre, no por identificador** (§8.1). Es como nombra los casos el resto de la API, y `GET /v1/casos`
    no cambia de forma.
13. **La comprobación vive en `url_de_la_peticion` y en los de la §7.3, y en ningún otro sitio** (§7.1). `caso_web.fijar`
    no comprueba: una red que llega después de las lecturas no protege nada, y su `PermissionError` saldría como un 500
    sin traducir (`api/errores.py:121-128` no lo atiende).

## 13. Riesgos y lo que queda fuera

**Riesgos:**
- **La carpeta de la empresa** es `casos/<CASO_POR_DEFECTO>` (`operacion/config.py:73-74`), está en la lista y se puede
  restringir. Si se restringe, quien arma y no es miembro no tiene carpeta por omisión: toda ruta del caso le da 403
  hasta que elija otra, y la lista se lo permite. Es la regla de siempre, no una excepción. Para el front: si `actual`
  no está en `casos`, mostrar el selector.
- **`APU_BASE` o `SILICE_CASO` fuera de `casos/`** (configuración de quien arranca, `operacion/base_datos.py:20-21`):
  ese caso no está en la lista, así que sus miembros no se administran (404) y siempre está abierto. La clave de API
  trabaja en él (decisión 3).
- **Casos de otra carpeta de datos.** Si cambia la carpeta de datos, `instalacion.db` está en ella
  (`operacion/config.py:57-60`), así que los miembros viajan con sus casos. Con `SILICE_INSTALACION` apuntando a otro
  lugar, la membresía sigue valiendo, porque la identidad va dentro de cada archivo. Un caso que llega de otra
  instalación por «Subir» trae identidad nueva y ningún miembro.
- **Gemelas** (§8.3). Sílice las muestra y no deja agregar miembros ni abrirlas hasta separarlas.
- **Un nombre reutilizado en «Por aprobar».** El índice guarda el nombre y no la identidad. Si una carpeta restringida
  se renombra a mano y después se sube otra con el nombre viejo, sus filas pendientes se muestran bajo la nueva, que está
  abierta, hasta que esta se refleja (`api/rutas/aprobaciones.py:374-392`). Cerrarlo pediría guardar la identidad en
  `mp_indice_aprobacion`; queda fuera.
- **El nombre no es secreto.** La membresía oculta la lista y el contenido de una carpeta, no su nombre. Lo siguen
  nombrando, sin abrirla: el 409 al crear o subir con un nombre en uso (`aplicacion/casos.py:341-344`); la carpeta de
  una publicación de costo propio, que elige el administrador (`api/rutas/produccion_planta.py:468-475`); y el aviso
  «Lista de precios nueva», que llega a toda cuenta que arma con el nombre de la carpeta, el de la lista y el de quien la
  cargó, que es el administrador (`aplicacion/avisos_por_evento.py:539-552`; `ADMINISTRAR_PRECIOS` es solo suya,
  `seguridad/permisos.py:82`). `GET /v1/actividad` no se filtra: muestra lo que hizo la propia cuenta, como `/mias`, o
  lo ve el administrador (`api/rutas/actividad.py:95-98`). Filtrar a los destinatarios de ese aviso queda fuera (abajo).
- **Restaurar solo una parte.** Un juego anterior a `ins_0018` deja todas las carpetas abiertas, como hoy. Un caso de
  un juego anterior a `caso_0027` recibe una identidad nueva al abrirse y no tiene miembros.
- **Bajar las migraciones** pierde identidades o miembros (§9). La bajada nunca se ofrece al usuario (DA-S5-6).
- **El instante de la orden de línea** (§5): `subir_caso` y `adoptar_base` renuevan la identidad justo después de
  preparar, con el archivo ya en `casos/`. La orden corre en el equipo; la API usa `_publicar`, que no tiene ese
  instante.
- **Acceso al disco.** Quien puede abrir `casos/` con otro programa lee cualquier `.db`. La membresía protege lo que
  pasa por la API, no el disco (como hoy los roles).
- **Una cuenta sin miembros recibe 403 en «Por aprobar»** si su carpeta abierta es ajena (§7.3). Es el costo de una regla
  sin excepciones; se resuelve eligiendo otra carpeta.
- **El aviso «Dictamen» llega a quien envió aunque ya no sea miembro** (`aplicacion/avisos_por_evento.py`,
  `_avisar_cierre`), con las notas de quien revisó. Es coherente con «Mis envíos» (`/mias`), que tampoco se filtra.
  Anotado tras la revisión de seguridad de la construcción (2026-12-06,
  [bitácora](../bitacora/2026-12-06-d1-membresia.md)).

**Fuera de esta tarea:**
- la pantalla del front para dar y quitar miembros (más adelante, con estas rutas);
- un resumen de las membresías de todas las carpetas en una sola ruta (cuando el front lo pida);
- que un miembro vea quiénes son los demás;
- limpiar filas huérfanas de `caso_miembro`;
- un evento por cada 403 de membresía;
- filtrar con `puede_entrar_al_caso` a los destinatarios del aviso «Lista de precios nueva» (§13, «El nombre no es
  secreto»);
- la línea de órdenes (`python -m operacion`), que corre en el equipo y no mira miembros.

## 14. Cambios tras la revisión adversarial (2026-12-06)

Seis revisores, con dos verificadores por hallazgo. Se aplicaron los 20 confirmados, cada uno con el arreglo más pequeño
que cierra su escenario de falla; los descartados no se aplicaron. Las tres decisiones de Eugenio (§2) no cambian.

| H | Sección | Cambio |
|---|---|---|
| H1 | §7.3 (`POST /v1/proyectos`), §10 (h) | El centinela `empresa` también pasa por el predicado: con la de la empresa ajena, 422 y nada creado |
| H2 | §3, §7.2, §7.3 (fila nueva), §10 (g) | `PUT /v1/sesion/proyecto` mira la carpeta con el predicado antes de buscar la obra: si es ajena, 403 y nada guardado |
| H3 | §5, §7.2, §10 (k), §11 (3.2), §12.11 | La sesión y la URL comprobada se guardan en `request.state` por petición; (k) mide una ruta que resuelve dos veces |
| H4 | §7.1, §12.13 | `caso_web.fijar` no cambia ni comprueba; la comprobación vive en `url_de_la_peticion` y en la §7.3 |
| H5 | §8.1, §8.4 | Las reglas van en `seguridad/membresia.py`, que no importa `operacion`, y las gemelas en `aplicacion/casos.py`; la ruta solo traduce |
| H6 | §6, §7.1 | `exento_de_membresia` escribe la exención una vez; la usan la regla y el atajo de `caso_web` |
| H8 | §7.2 | Dividido: ver el párrafo de abajo |
| H9 | §7.3 («Por aprobar»), §10 (f), §13 | Una fila cuyo nombre ya no está en la lista se omite (falla cerrada); el nombre reutilizado queda como riesgo |
| H10 | §7.2 (notificaciones) | La ruta deja `carpeta_de_la_peticion`: el nombre y el salto salen de `url_sin_comprobar_membresia` y del predicado |
| H11 | §7.3 (`POST /v1/casos/actual`), §12.6, §13 | «No se revela que existe» pasa a «no distingue una ajena de una que no está»; se declara que el nombre no es secreto |
| H12 | §7.1, §8.3, §8.4 | `MENSAJE_SIN_ENTRADA` vale también si no se pudo comprobar; los 503 llevan `MENSAJE_BASE`; otra carpeta ilegible al buscar gemelas da 503 |
| H13 | cabecera, §9.3, §11 | RF-243 y RF-244 en la enmienda del ERS del 2026-12-06; `docs/modelo_datos.md` entra en los commits 1.2 y 1.3 |
| H14 | §9.3 | Se nombran las 16 pruebas que fijan la cabeza y los cuatro conjuntos exactos de tablas |
| H15 | §10 (a), (f), (j) | Pruebas de `DELETE /v1/casos/actual`, `/resumen` y `GET /v1/casos/actual` con una carpeta ajena |
| H16 | §10 (párrafo nuevo) | La columna del rojo es frente al código de hoy; qué prueba va en cada commit |
| H17 | §4.3, §5, §8.3, §8.4, §13 | Las gemelas nacen también al restaurar tras renombrar; `MENSAJE_GEMELAS` no culpa a una copia hecha fuera |
| H18 | §4.2, §5, §9.1, §9.2, §10 | `renovar_identidad` deja una sola fila; `identidad_de` lee `id = 1`; texto exacto del `CHECK`; bajar salta lo que falte |
| H19 | §4.1, §4.2 | La razón de `seguridad/`, sin «único»; la forma del identificador, una vez en `seguridad/modelo.py` |
| H23 | §8.2, §8.4, §8.5 | Orden de los errores; `gemelas` es `list[str]`; `{otras}` y `{logins}` unidos con «, » |
| H26 | §7.2 | El 401 se cita en `exigir_sesion` (`api/sesion_web.py:89-96`) |
| H27 | §8.2, §8.3, §10, §12.8, §13 | Quitar a un miembro no mira las gemelas: solo agregar y abrir dan 409 |

**H8 (dividido): el hueco no se alcanza; su premisa sí, y queda escrita.** La rama de la clave de `url_de_la_peticion`
sale con la sola cabecera, aunque venga vacía (`api/dependencias.py:72-73`). Pero toda ruta que llega a esa función
entra por `exigir_clave_o_sesion`, que con la cabecera valida la clave (`api/sesion_web.py:121-123`), y
`api/rutas/sesion.py`, cuyo acceso solo mira la cookie, no la importa (`:72-77`). El arreglo de H2 no pasa
`recordar_obra` por `url_de_la_peticion`, así que el escenario no aparece. Se aplica solo la frase de la §7.2 que escribe
esa premisa; no la marca en `request.state` ni la prueba nueva.

**Citas.** Pasan a `origin/feature/deuda-d1` (`e51d496e`). Al unir las líneas cambiaron `ins_0017` (`:21` y `:28-29`),
`caso_0026` (`:17`) y `api/sesion_web.py`: `exigir_clave_o_sesion` está en `:110-131`, y `origen_propio`, que vivía
allí, está en `api/origen.py:18-22`.

**Segunda vuelta (2026-12-06).** Un revisor de seguridad verificó `b1352336`: H1, H2, H9, H11 y H13 quedaron cerrados.
Encontró un hallazgo mayor nuevo (N1) y varios menores:

| H | Sección | Cambio |
|---|---|---|
| N1 (mayor) | §5, §10 (l), §11 (3.2), §12.4 | `demostracion` llama a `_preparar` antes de `_publicar`, como crear y subir. Sin eso, `renovar_identidad` no encuentra la tabla en la siembra real y «Crear demostración» da 503 |
| N2 | §10 (h) | `POST /v1/aprobaciones/abrir` con un envío de la carpeta de la empresa restringida: 404 `SIN_ENVIO` y la ficha no cambia |
| H5 (2.ª) | §8.1 | Firmas de `leer`, `miembros_de`, `agregar`, `quitar`, `abrir` y `gemelas_de`, y qué devuelven para saber si algo cambió |
| H23 (2.ª) | §8.2, §8.4 | El 404 de la carpeta es `MENSAJE_NO_ESTA`; `{nombre}` lleva `.db`; el `PUT` sin identidad tras preparar da 503 sin cambios |
| H15 (2.ª) | §10 (f) | `/v1/obras/pendientes/todas`, `/v1/obras/resumen/todas` y el 403 de `/v1/aprobaciones/mias` |
| N3 | §7.3 (`GET /v1/casos`) | `consultar_casos` pasa a recibir `activa` para construir `accesible` |
| Aviso de listas | §13 | Filtrar sus destinatarios va también en «Fuera de esta tarea» |
| Unión de ramas | §11 | RF-243 y RF-244 viven solo en `feature/etapa2-especificaciones`; el ERS se reconcilia al unir |
