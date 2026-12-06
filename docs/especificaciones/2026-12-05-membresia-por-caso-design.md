# Membresía por caso: quién entra en cada carpeta de trabajo (tarea 25; R7 y H11)

**Fecha:** 2026-12-05 · **Estado:** LISTA PARA CONSTRUIR. Las tres decisiones de fondo están APROBADAS por Eugenio el
2026-12-05 (§2); lo demás lo decide este diseño con `ub-mode` (§12), y ninguna pregunta pendiente bloquea. Se construye en
la tarea 25 de D-1, en la línea de seguridad · **Formato:** `ecc:product-capability`, `ecc:api-design`,
`ecc:database-migrations` y `ecc:security-review`, escrita con `ub-mode`

**Parte de:** [plan de la deuda D-1, tarea 25](../planes/2026-12-02-plan-deuda-d1.md#tarea-25-r7-h11-membresía-por-caso)
(con su enmienda del 2026-12-05) y [auditoría del tutor, H11](../bitacora/2026-12-03-auditoria-del-tutor.md).

**De dónde salen las citas.** Esta rama solo lleva documentos. Toda cita `archivo:línea` es de
`origin/feature/deuda-d1-seguridad` (`ff5dc351`: permisos, claves con alcance, `ins_0017`), salvo las marcadas **[D]**,
que son de `origin/feature/deuda-d1-datos` (`0f269f1a`: `caso_0026`).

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
- **El caso de una petición lo resuelve una sola función,** `url_de_la_peticion` (`api/dependencias.py:69-79`):
  - con la clave de API, el caso del proceso;
  - con la cookie, el que eligió la ficha (`api/caso_web.py:27`, en memoria) o, sin elección, el del proceso
    (`url_del_proceso`, `api/dependencias.py:64-66`; por omisión `casos/<CASO_POR_DEFECTO>`,
    `operacion/config.py:73-74`).
  - La usan las sesiones del caso (`api/dependencias.py:119-145`), el abridor perezoso (`:124-128`) y el nombre de la
    carpeta (`carpeta_de_la_peticion`, `:82-85`).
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
- **Cabezas de migración:** `caso_0026_indices_fk` ([D] `migraciones/caso/versions/caso_0026_indices_fk.py:14`) e
  `ins_0017_clave_api_roles` (`migraciones/instalacion/versions/ins_0017_clave_api_roles.py:19`).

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
  que entra a `METADATAS_CASO` ([D] `migraciones/metadatos.py:36-54`). Va en `seguridad/` porque es el único paquete
  que pueden importar a la vez quien la lee (`operacion`) y la lista de `MetaData` (`migraciones`); ver las fronteras
  de la §3. Así el nombre de la tabla y su forma viven en un solo lugar.

**Un archivo sin identidad** (sin la tabla, o con la tabla vacía, como los que crean las pruebas con `create_all`) es
un caso sin miembros: está abierto. No puede tener miembros, porque la membresía se guarda por identificador.

### 4.2 En la instalación: `caso_miembro`

| Columna | Tipo | Restricción |
|---|---|---|
| `caso_identificador` | `VARCHAR(32) NOT NULL` | parte 1 de la clave primaria; el mismo `CHECK` de forma que `caso_identidad` (`ck_caso_miembro_identificador`) |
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
- **Gemelas:** dos archivos de `casos/` con la misma identidad (una copia hecha a mano).

## 5. La vida del identificador

| Momento | Qué pasa con el identificador | Dónde |
|---|---|---|
| Migrar un caso que ya existe | `caso_0027` crea la tabla y, si no tiene fila, escribe uno nuevo. Con fila, no toca nada: correrla dos veces, o de nuevo tras un corte, deja lo mismo | `caso_0027_identidad_caso` (§9.1) |
| Crear un caso (aplicación u orden de línea) | Nace en `head` por `preparar_base`, así que `caso_0027` le da uno | sin código nuevo |
| Subir un `.db` (aplicación u orden de línea) | **Uno nuevo siempre,** aunque traiga otro | `renovar_identidad` en `_publicar` y en `subir_caso` |
| Adoptar una base de fuera de `casos/` (orden de línea) | Uno nuevo: es una copia, y el original conserva el suyo | `renovar_identidad` en `adoptar_base` |
| La demostración | Uno nuevo (pasa por `_publicar`) | sin código nuevo |
| Duplicar una carpeta | Hoy no hay ruta para duplicar. Si llega, pasa por `_publicar` y recibe uno nuevo | — |
| Mover o renombrar el archivo | Se conserva, y con él los miembros (decisión 1) | — |
| Restaurar un respaldo | Se conserva: vuelve el mismo caso, con sus miembros | — |
| Copiar el archivo a mano dentro de `casos/` | Las dos copias comparten identidad: son gemelas (§8.3) | fuera de Sílice |
| Bajar `caso_0027` | Se pierde. Al volver a subir nace otro, y los miembros del anterior quedan huérfanos: la carpeta queda abierta | §9.1 |

**La regla:** «un archivo que entra a `casos/` como caso nuevo recibe una identidad nueva». La cumple una sola función,
`renovar_identidad(ruta: Path) -> str`, en `operacion/base_datos.py`:
- escribe un identificador nuevo con `INSERT ... ON CONFLICT(id) DO UPDATE`, así que siempre deja una fila válida;
- devuelve el identificador escrito;
- exige que la tabla exista (el archivo ya está en `head`); si no, `MigracionFallida`.

**Quién la llama:**
- `_publicar` (`aplicacion/casos.py:376-396`), sobre la copia temporal, entre `respaldo.copiar_sqlite` y `os.rename`
  (`:382-385`). El archivo aparece en `casos/` ya con su identidad nueva, de una vez. Cubre crear, subir y la
  demostración; para crear y la demostración no cambia nada de fondo, porque ya eran nuevos.
- `subir_caso` y `adoptar_base` (`operacion/base_datos.py:598-646`), después de `preparar_base`. La orden de línea
  escribe directamente en `casos/` (`:615-618`), así que el archivo tiene por un instante su identidad vieja; la orden
  corre en el equipo y no la ve nadie más (§13).

**Por qué subir da una identidad nueva.** Un `.db` subido puede ser la copia de una carpeta de esta instalación
(descargada y vuelta a subir) o de otra. Si conservara la identidad, dos archivos compartirían miembros sin que nadie lo
decidiera. Una carpeta que viene de otra instalación no tiene miembros aquí, así que la identidad nueva no le quita
nada.

**Leer la identidad:** `identidad_de(ruta: Path) -> str | None`, en `operacion/base_datos.py`, en solo lectura como
`leer_estado` (`:218-244`):
- `None` si el archivo no existe, no tiene la tabla o la tabla está vacía;
- `BaseIlegible` si el valor no tiene la forma (un archivo hecho a mano, sin el `CHECK`);
- `BaseBloqueada` o `BaseIlegible` si SQLite no lo lee, con los mismos mensajes de `leer_estado`.

Se lee en cada uso, **sin caché:** restaurar un respaldo puede cambiar el archivo que hay detrás de una ruta.

## 6. La única regla de permiso

En `seguridad/permisos.py`, junto a `permitido` (`:121-122`):

```python
#: Los roles a los que la membresía no restringe (Eugenio, 2026-12-05, decisión 2).
EXENTOS_DE_MEMBRESIA: frozenset[Rol] = frozenset({Rol.REVISA, Rol.ADMINISTRADOR})


def puede_entrar_al_caso(roles: Iterable[Rol], usuario_id: int, miembros: frozenset[int]) -> bool:
    """Si una cuenta puede ver, elegir y trabajar en un caso (R7, H11). Sin miembros, abierto; con
    miembros, solo para ellos y para los exentos. Lo que hace dentro lo sigue decidiendo `permitido`."""
    return not miembros or usuario_id in miembros or not EXENTOS_DE_MEMBRESIA.isdisjoint(roles)
```

- **Es pura:** no lee nada; recibe los datos.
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
- con la clave de API o con una cuenta exenta, el predicado siempre dice sí, sin leer nada;
- si no, lee una vez los miembros de la instalación (`seguridad.membresia.leer`, una consulta que devuelve, por
  identificador, el conjunto de cuentas) y, por cada ruta, lee su identidad (`identidad_de`) y aplica
  `puede_entrar_al_caso`;
- una ruta nula (el proceso no trabaja sobre un archivo) dice sí: no hay caso que restringir;
- si la identidad no se puede leer, dice **no**: falla cerrada. Quien está exento no pasa por aquí y recibe, al abrir esa
  carpeta, el 503 de siempre.

`caso_web.fijar` pasa a recibir la cuenta: `fijar(activa, ruta)` en vez de `fijar(huella, ruta)`
(`api/caso_web.py:37-40`). Lanza `PermissionError` si la cuenta no puede entrar. Así ningún camino puede dejar a una
ficha en una carpeta ajena. Los que eligen comprueban antes (§7.3), para responder 404 sin tocar nada; esta es la red
de seguridad. `heredar` (cambio de contraseña, `:49-55`) no comprueba: es la misma persona.

### 7.2 En cada petición: `url_de_la_peticion`

`url_de_la_peticion` (`api/dependencias.py:69-79`) es la única función que resuelve el caso de una petición. Por ella
pasan las sesiones del caso, el abridor perezoso y el nombre de la carpeta. Ahí va la comprobación:
1. **Con la clave de API:** el caso del proceso, como hoy (decisión 3).
2. **Con una sesión vigente:** el caso que resuelve hoy; si `puede_entrar(activa)` dice que no, **403** con
   `MENSAJE_SIN_ENTRADA` (§8.4).
3. **Sin sesión vigente:** como hoy. La dependencia de acceso de la ruta ya responde 401 (`api/dependencias.py:11-12`), y
   FastAPI no llama a la ruta si alguna dependencia falla.

**Una sola validación de la sesión por petición.** `sesion_web.sesion_vigente` (`api/sesion_web.py:71-86`) guarda su
resultado en `request.state`, y la dependencia de acceso y esta comprobación lo comparten.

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
  403.

Una prueba fija esa lista: ningún otro módulo importa `url_sin_comprobar_membresia`. Todo código nuevo que pida «el caso
de esta petición» queda comprobado sin hacer nada.

### 7.3 Los que eligen o listan carpetas

Todos usan el predicado de §7.1. `accesible` es un parámetro **obligatorio, sin valor por omisión**: quien llama no
puede olvidarlo.

| Dónde | Hoy | Con la membresía |
|---|---|---|
| `aplicacion/casos.py`: `carpetas_de_la_lista(*, accesible)` (nueva) | — | `listar_casos()` sin las ajenas. Es la única lista de lo que una cuenta puede abrir |
| `aplicacion/casos.py:293-301`: `carpeta_de_la_lista(nombre, *, accesible)` | `CarpetaFueraDeLaLista` si no está | también si es ajena |
| `aplicacion/casos.py:232-260`: `carpetas_visibles(..., accesible)` | todas con `ABRIR_CARPETA`; si no, la abierta | lo mismo sin las ajenas, también la de la empresa y la abierta |
| `GET /v1/casos` (`api/rutas/casos.py:133-143`) | todas | `casos` sale de `carpetas_de_la_lista`; `actual` y `empresa`, por nombre (§7.2) |
| `POST /v1/casos/actual` (`:157-178`) | 404 si no está | 404 también si es ajena, con el mismo mensaje (`MENSAJE_NO_ESTA`, `:81-83`): lo que no se ve en la lista no se elige, y no se revela que existe |
| `DELETE /v1/casos/actual` (`:181-197`) | vuelve a la del proceso | 403 `MENSAJE_SIN_ENTRADA` si la de la empresa es ajena |
| `POST /v1/proyectos` con `carpeta` (`api/rutas/proyectos.py:141-177`) | exige `ABRIR_CARPETA` | además, el destino pasa por `carpeta_de_la_lista` con el predicado: 422 con su texto fijo, como una carpeta que no está |
| `POST /v1/aprobaciones/abrir` (`api/rutas/aprobaciones.py:415-425` y `:580-606`) | 404 si no está | 404 `SIN_ENVIO` también si es ajena; la de la empresa pasa por el mismo predicado |
| `GET /v1/aprobaciones/pendientes` y `/resumen` (`:519-530` y `:550-562`) | filas de todas las carpetas | sin las filas de carpetas ajenas (el índice guarda el nombre del archivo, `aplicacion/tablas_indice_aprobacion.py:41`) |
| Entrada y `GET /v1/sesion` (`_restaurar`, `api/rutas/sesion.py:235-284`) | sin `ABRIR_CARPETA`: `caso: null` y la fila intacta (`:250-256`) | igual con una carpeta ajena. Y no lee ninguna carpeta ajena para buscar la obra recordada: si la de la empresa es ajena, `proyecto: null` |

- `GET /v1/aprobaciones/mias` no se filtra: son los envíos de la propia cuenta.
- **Con una carpeta ajena abierta** (se la quitaron, o la de la empresa quedó restringida), toda ruta que la abre
  responde 403, también `/pendientes` y `/mias`, que la reflejan con `SesionDep` (`api/rutas/aprobaciones.py:519-548`).
  Siguen sirviendo: la lista, elegir otra, volver a la de la empresa si no es ajena, las rutas de la sesión, las
  notificaciones y todo lo que no toca la carpeta.

## 8. Las rutas del administrador

### 8.1 Reglas comunes

- **Archivo nuevo:** `api/rutas/miembros.py`. Se registra en `api/main.py`, junto a `casos` y `cuentas`
  (`api/main.py:180-183`).
- **Acceso, como `/v1/cuentas`:**
  - `Administrador` (`api/rutas/cuentas.py:102-110`): sesión de administrador con `ADMINISTRAR_CUENTAS`. La clave de
    API da 403, porque quién entra en una carpeta lo decide una persona. Esto no contradice la decisión 3, que trata de
    trabajar en un caso, no de administrar el acceso.
  - `RutaCuentas` (`:71-92`): `Cache-Control: no-store` en toda respuesta y errores `{"detalle": "..."}`.
  - CSRF y `Origin` en las que escriben, por `exigir_clave_o_sesion` (`api/sesion_web.py:106-114`).
  - `ADMINISTRAR_CUENTAS` ya cubre «accesos» (`seguridad/permisos.py:43`): no hace falta otra acción.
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
| `PUT /v1/casos/{caso}/miembros/{usuario_id}` | Agrega la cuenta. Antes prepara la carpeta (`obtener_motor`, `api/dependencias.py:94-107`) para que tenga identidad | 404 (carpeta o cuenta), 409 (gemelas), 422, 503 |
| `DELETE /v1/casos/{caso}/miembros/{usuario_id}` | Quita la cuenta. Si no era miembro, 200 sin cambios. No responde 404 por una cuenta que no existe: no hay nada que quitar | 404 (carpeta), **409 si es el último miembro**, 409 (gemelas), 422, 503 |
| `DELETE /v1/casos/{caso}/miembros` | Abre la carpeta: quita a todos | 404, 409 (gemelas), 422, 503 |

Y las comunes a las cuatro: 401 sin sesión; 403 sin el rol, con la clave de API, o sin CSRF u `Origin` en las que
escriben.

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
- **`gemelas`:** los otros archivos de `casos/` con la misma identidad (§8.3); de ordinario, vacía.

**Por qué 409 al quitar al último miembro.** Quitarlo abriría la carpeta a toda cuenta que arma. Ese paso se pide
aparte (`DELETE` de la colección), queda en la bitácora como «carpeta abierta» y no ocurre por un clic de más. Para
cambiar a la única persona, primero se agrega la nueva y después se quita la otra.

**Agregar solo cuentas exentas es válido:** deja la carpeta cerrada a todas las que arman (por ejemplo, una obra
archivada).

### 8.3 Gemelas

Dos archivos con la misma identidad solo nacen fuera de Sílice: una copia hecha a mano dentro de `casos/`.
- Comparten miembros. El miembro de una entra a la otra, que tiene los mismos datos, así que no se filtra nada nuevo.
- Pero agregar a alguien a una le daría también la otra, sin que el administrador lo sepa.

Por eso, mientras haya gemelas, `PUT` y los dos `DELETE` responden **409** con `MENSAJE_GEMELAS`, que nombra la otra
carpeta y dice qué hacer: sacar la copia de `casos/` y subirla con «Subir carpeta», que le da una identidad propia
(§5). El `GET` las muestra en `gemelas`.

Encontrarlas cuesta leer la identidad de cada carpeta de la lista (100 como máximo, `aplicacion/casos.py:103`), y solo
en estas cuatro rutas.

### 8.4 Mensajes

| Constante | Dónde | Texto |
|---|---|---|
| `MENSAJE_SIN_ENTRADA` | `api/caso_web.py` (403 de §7.2 y §7.3) | «Su cuenta no es miembro de la carpeta de trabajo «{nombre}». Elija otra o pida acceso al administrador.» |
| `MENSAJE_NO_ESTA` | el de hoy (`api/rutas/casos.py:81-83`), sin cambios | «La carpeta de trabajo «{nombre}» no está en la carpeta de datos: elija una de la lista.» |
| `MENSAJE_ULTIMO_MIEMBRO` | `api/rutas/miembros.py` (409) | «Si quita a la última persona, «{caso}» queda abierta a todas las cuentas que arman. Si es lo que quiere, ábrala a todos; si no, agregue antes a otra persona.» |
| `MENSAJE_GEMELAS` | `api/rutas/miembros.py` (409) | ««{caso}» comparte su identidad con {otras}, una copia hecha fuera de Sílice. Saque la copia de la carpeta de casos y súbala con «Subir carpeta»: tendrá una identidad propia.» |
| 404 de la cuenta | el de `seguridad/cuentas.py` (el `LookupError` que ya traduce `/v1/cuentas`) | sin cambios |

Ningún mensaje lleva rutas del servidor ni el texto de SQLite.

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
- El administrador ya ve estos eventos en «Accesos» (`GET /v1/accesos`, `api/rutas/cuentas.py:23-24`), sin tocar el
  front.
- Un 403 por membresía no deja evento, como hoy un 403 por rol.

## 9. Migraciones

### 9.1 `caso_0027_identidad_caso` (casos)

- `revision = "caso_0027_identidad_caso"`, `down_revision = "caso_0026_indices_fk"` (cabeza de [D]).
- **Subir:**
  1. si la tabla no existe, la crea con sus dos `CHECK`;
  2. si no tiene fila, inserta `(1, secrets.token_hex(16))`.
  Correrla dos veces deja la misma fila. Un corte a la mitad no deja nada: `preparar_base` migra sobre una copia de
  trabajo y solo la devuelve si llegó entera a `head` (`operacion/base_datos.py:380-425`).
- **Una fila en la misma revisión que la tabla.** `ecc:database-migrations` separa el esquema de los datos por los
  bloqueos largos de los rellenos en tablas grandes. Aquí es una sola fila, en una base local que se migra sobre una
  copia: no hay bloqueo que cuidar.
- **La revisión copia el texto de los `CHECK`** en vez de importarlo de `seguridad/membresia.py`: una revisión queda
  fija en el tiempo, como `ins_0017`, que copia sus roles (`ins_0017_clave_api_roles.py:26-27`).
- **Bajar:** borra la tabla. **Cuidado al bajar,** como avisa `caso_0025` ([D]
  `caso_0025_entrega_de_obra.py:10-12`): se pierde la identidad; al volver a subir nace otra, y los miembros de la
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
- **Bajar:** borra el índice y la tabla. **Cuidado al bajar:** se pierden los miembros y toda carpeta vuelve a quedar
  abierta. El respaldo previo lo deja `preparar_base`.
- **Pruebas** (`tests/integration/test_migracion_miembro_caso.py`, nueva):
  - tras subir, la tabla está vacía y tiene su índice;
  - el `CHECK` rechaza un identificador mal formado; la clave primaria, una fila repetida; la clave foránea, una cuenta
    que no existe (con `PRAGMA foreign_keys` encendido);
  - **subir, bajar y subir**, y la base adoptada sin cambios.

### 9.3 Lo que ya cubren las pruebas de hoy

- `tests/integration/test_migraciones.py:274` fija la cabeza de la instalación: pasa a `ins_0018_miembro_caso`.
- Sin cambios, una vez declaradas las tablas, cubren las dos revisiones: `:159` (`head` en vacío es igual a
  `create_all`), `:167` (la autogeneración contra `head` no propone cambios) y `:255` (cada revisión baja y vuelve a
  subir).

**Orden de las ramas.** La tarea 25 se construye sobre una rama que tenga las dos líneas: `caso_0027` cuelga de
`caso_0026` ([D]) e `ins_0018` de `ins_0017`. Si la parte de `instalacion.db` de la tarea 23 toma antes el número 18,
esta revisión pasa a ser la siguiente libre, con la cabeza de ese momento como `down_revision`; la prueba de la cabeza
lo avisa.

## 10. Pruebas en rojo

Adaptadas de (a) a (d) del plan (tarea 25, paso 1) a las decisiones del 2026-12-05. Todas con casos y cuentas
construidos, nunca con libros de la empresa. Las de la API llaman a las rutas con sesiones reales, como lo hará el
front, y miran lo que vería la persona.

| Prueba | Archivo | Qué comprueba | Por qué falla hoy |
|---|---|---|---|
| (a) La que arma no entra en una ajena | `tests/unit/test_membresia_caso.py` (nueva) | Con otra persona como miembro de «norte»: elegirla da 404; si ya la tenía abierta, la petición siguiente da 403 `MENSAJE_SIN_ENTRADA` | no existen la tabla ni las rutas para dar miembros (`ImportError` de `seguridad.membresia`) |
| (b) La lista de quien arma | la misma | `GET /v1/casos` da exactamente las abiertas y aquellas de las que es miembro | ídem |
| (c) Los exentos y la clave | la misma | Quien revisa, quien administra y las cuentas mixtas listan y entran en todas; la clave de API trabaja en el caso del proceso aunque tenga miembros | ídem |
| (d) Nadie pierde acceso (reemplaza la (d) del plan) | la misma | Instalación con casos y cuentas de antes: tras las dos migraciones, `caso_miembro` está vacía, todo caso tiene identidad válida y la respuesta de `GET /v1/casos` de cada cuenta es igual a la de antes | ídem |
| (e) El cambio vale en la petición siguiente | la misma | Agregar a otra persona deja a quien la tenía abierta con 403 en la siguiente; la lista sigue respondiendo, sin esa carpeta | ídem |
| (f) Lo que lee varias carpetas | la misma | `/v1/obras/todas` y `/v1/aprobaciones/pendientes` omiten lo de una carpeta ajena para quien arma y lo muestran para quien revisa | ídem |
| (g) La entrada | la misma | Con una carpeta recordada ajena, `eleccion.caso` es `null` y la fila de `mp_eleccion` no cambia | ídem |
| (h) Crear en otra y abrir un envío | la misma | `POST /v1/proyectos` con `carpeta` ajena da 422; `POST /v1/aprobaciones/abrir` en una ajena da 404 | ídem |
| (i) Identidad ilegible | la misma | Una carpeta con un identificador mal formado (hecha a mano, sin `CHECK`) no aparece para quien arma y sí para el administrador | `identidad_de` no existe |
| (j) La lista de los que no comprueban | la misma | Solo `api/rutas/casos.py`, `api/rutas/obras.py` y `api/rutas/notificaciones.py` importan `url_sin_comprobar_membresia`; con una carpeta ajena, `GET /v1/notificaciones` da 200 | la función no existe |
| (k) El costo | la misma | Por petición: con una cuenta que solo arma, una lectura de identidad y una consulta a la instalación; exenta o con clave, ninguna | ídem |
| Tabla de verdad | `tests/unit/test_permisos.py` | `puede_entrar_al_caso` fila por fila (§6), escrita a mano; `EXENTOS_DE_MEMBRESIA` es revisa y administrador | `ImportError` |
| Las cuatro rutas | `tests/unit/test_api_miembros.py` (nueva) | Forma de la respuesta y `no-store`; `PUT` dos veces deja un miembro y un evento; `DELETE` de quien no es miembro da 200 sin evento; quitar al último da 409 sin cambios; abrir da 200 y un evento con los logins; 401, 403 (arma, revisa, clave con alcance de administrador, sin CSRF), 404 y 422; gemelas, 409; `PUT` sobre una carpeta sin identidad la prepara y funciona | 404 (las rutas no existen) |
| La vida de la identidad | `tests/unit/test_identidad_caso.py` (nueva) | Crear da una; subir dos veces el mismo archivo con nombres distintos da dos distintas, y distintas de la del archivo; adoptar da una nueva y el original no cambia (misma huella); restaurar y renombrar la conservan; `identidad_de` da `None` sin la tabla o con la tabla vacía, y `BaseIlegible` con un valor mal formado | `ImportError` de `identidad_de` |
| Las migraciones | §9.1 y §9.2 | Lo que dicen allí | las revisiones no existen |

**Paso 2 del plan, con estas pruebas:** fallan todas, y cada una por la razón de la última columna. Si alguna falla por
otra razón (una cuenta mal sembrada, una ruta mal escrita), se arregla la prueba antes de seguir.

**Paso 4 del plan:** en verde estas y, además, `tests/unit/test_permisos.py`, `tests/unit/test_api_casos*.py`,
`tests/unit/test_api_caso_web_hoja.py`, `tests/unit/test_openapi.py`, `tests/unit/test_api_acceso_por_ruta.py` (con las
cuatro rutas en su tabla escrita a mano), `tests/integration/test_migraciones.py`, `tests/unit/test_api_obras_todas.py`,
`tests/unit/test_aplicacion_carpetas_visibles.py` (`accesible` es obligatorio), las de aprobaciones, sesión,
notificaciones y cuentas, y `tests/unit/test_arquitectura.py`. Al cerrar, la suite completa.

## 11. Orden de construcción y commits (regla 13)

La regla 13 del [manual](../manual_orquestacion.md) reparte los archivos: la línea de base de datos tiene `migraciones/`
y `operacion/base_datos.py`; la línea back, el resto. `seguridad/membresia.py` y `seguridad/modelo.py` los toma primero
la de base de datos (las declaraciones de las tablas) y después la back (las funciones), una a la vez.

1. **Base de datos:**
   1. `test(migraciones): identidad de cada caso y membresia (rojo; R7, H11)`
   2. `feat(migraciones): identidad de cada caso (caso_0027; R7, H11)`, con la tabla en `seguridad/membresia.py` y
      `METADATAS_CASO`
   3. `feat(migraciones): membresia por caso (ins_0018; R7, H11)`, con `MiembroCaso`
   4. `test(operacion): la identidad nace, se renueva al subir y se conserva al restaurar (rojo)`
   5. `feat(operacion): leer y renovar la identidad de un caso (R7, H11)`
2. **Back, contrato primero:**
   1. `test(api): contrato de /v1/casos/{caso}/miembros (rojo)`
   2. `feat(api): contrato de /v1/casos/{caso}/miembros`, con los modelos, las firmas (501) y `docs/api.json`
3. **Back, la regla:**
   1. `test(seguridad): membresia por caso (rojo; R7, H11)`
   2. `feat(seguridad): permisos por caso (R7, H11)`: la regla, `caso_web`, `url_de_la_peticion`, las listas, las
      rutas, los eventos y `_publicar`

Cada commit dice por qué, qué cambió y cómo se probó. Sin `--no-verify`.

## 12. Decisiones que tomó este diseño (con `ub-mode`)

Ninguna es irreversible ni contradice lo decidido; las que cambian conducta están en las pruebas de la §10.

1. **Sin rol por membresía** (§4.2). Lo más pequeño, y una sola fuente de roles.
2. **Sin columna «restringida»** (§4.2). Se deriva de las filas: el estado ilegal no se puede escribir.
3. **La tabla de la identidad se declara en `seguridad/`** (§4.1). Es el único paquete que pueden importar `operacion` y
   `migraciones` a la vez.
4. **Subir y adoptar renuevan la identidad; restaurar, mover y renombrar la conservan** (§5). Una sola función,
   `renovar_identidad`, y un solo punto de la aplicación, `_publicar`.
5. **La exención es por cuenta.** Una cuenta con `arma` y `revisa` (o con `arma` y `administrador`) está exenta y
   conserva todos sus roles en una carpeta ajena: es «quien revisa» de la decisión 2.
   - **La alternativa:** que en una carpeta ajena valgan solo los roles exentos, de modo que una cuenta mixta vea pero
     no edite. Pide saber la acción donde se resuelve el caso (`url_de_la_peticion` no la sabe), o una lista de las
     acciones «dentro del caso» que no se puede trazar: `APROBAR_VERSION` sirve a la vez para leer todas las carpetas,
     para cambiar de carpeta y para dictaminar dentro de una (`api/rutas/aprobaciones.py:11-28`).
   - **Si Eugenio la prefiere,** cambia solo `puede_entrar_al_caso` y su llamada; las tablas no cambian.
   - Las cuentas mixtas ya son la excepción: la pantalla de cuentas avisa al crearlas (`seguridad/permisos.py:131-139`).
6. **404 al elegir una carpeta ajena, 403 al trabajar en ella** (§7.3, §7.2). Lo que no está en la lista no se elige ni
   se revela; la que ya tenía abierta, la persona sabe que existe.
7. **409 al quitar al último miembro, y una ruta aparte para abrir** (§8.2). Ninguna carpeta se abre por accidente.
8. **409 con gemelas** (§8.3). Nadie recibe acceso a una carpeta que el administrador no nombró.
9. **Rutas solo con sesión, con `ADMINISTRAR_CUENTAS`** (§8.1). Es el precedente de `/v1/cuentas`.
10. **Falla cerrada** con una identidad ilegible (§7.1).
11. **Se comprueba en cada petición, sin caché** (§7.2, §5). El cambio vale enseguida y un respaldo restaurado no
    engaña a una caché.
12. **`{caso}` por nombre, no por identificador** (§8.1). Es como nombra los casos el resto de la API, y `GET /v1/casos`
    no cambia de forma.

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
- **Copias a mano** (gemelas, §8.3). Sílice las muestra y no deja cambiar sus miembros hasta separarlas.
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

**Fuera de esta tarea:**
- la pantalla del front para dar y quitar miembros (más adelante, con estas rutas);
- un resumen de las membresías de todas las carpetas en una sola ruta (cuando el front lo pida);
- que un miembro vea quiénes son los demás;
- limpiar filas huérfanas de `caso_miembro`;
- un evento por cada 403 de membresía;
- la línea de órdenes (`python -m operacion`), que corre en el equipo y no mira miembros.
