# Especificación: capacidad B («Revisar el sentido» de los APU de un libro)

**Fecha:** 2026-12-02 · **Estado:** APROBADA por Eugenio el 2026-12-02, para la Etapa 3 (tarjeta E2-B); la revisan `silice-rev-requisitos`,
`silice-rev-hechos`, `silice-rev-arquitectura` y `silice-rev-seguridad`, y la aprueba Eugenio · **Formato:**
`ecc:product-capability`, escrita con `ub-mode` (regla 12 del [manual de orquestación](../manual_orquestacion.md))
**Detalla:** la fila C2 del [diseño de la cadena con IA](2026-11-29-cadena-ia-design.md) (§3, §4.5, §13.3), los
ADR 13 a 18 ([arquitectura.md §6](../arquitectura.md)), la Parte I.B del
[protocolo de evaluación](../tesis/2026-11-29-protocolo-evaluacion-ia.md) (§4 y §5.2) y la Etapa 3 del
[plan maestro](../planes/2026-11-29-plan-maestro-tesis.md) (§6).
**No cambia:** `core/`, las reglas de auditoría, sus contratos ni el dictamen.

Cada afirmación sobre el código cita `archivo:línea` del árbol de `feature/etapa2-especificaciones` (2026-12-02).
**Se apoya en** la [especificación de A](2026-12-02-capacidad-a-design.md) (la columna `capacidad` y el `decidir` con
conteo de filas) y en el [plan de deuda D-1](../planes/2026-12-02-plan-deuda-d1.md) (tareas 6 y 13).
**Ronda 2 (2026-12-02):** se adoptan todos los hallazgos de `silice-rev-arquitectura` y `silice-rev-hechos`.

---

## 1. CAPABILITY

**El economista** abre un libro de presupuesto en «Libro de la empresa» y ya tiene la auditoría por reglas (fórmulas,
referencias, sumas y umbrales). Esas reglas no juzgan el **sentido** de un APU. **Con B**, pulsa «Revisar el sentido»
y Sílice le devuelve **avisos informativos de clase «S»**, cada uno con su evidencia en palabras y las celdas del libro
que la sostienen, de cuatro tipos:

| Código | Tipo (`TipoSentido`) | Ejemplo |
|---|---|---|
| S1 | `componente_faltante` | un concreto sin cemento |
| S2 | `rendimiento_fuera_de_rango` | una excavación a mano con un rendimiento diez veces el del oficio |
| S3 | `unidad_incorrecta` | una pintura medida en m3 |
| S4 | `partida_duplicada` | la misma partida con otra redacción y los mismos insumos |

Los tipos son los del catálogo mínimo (`scripts/medicion_ia/__init__.py:121-131`; protocolo §4.3). El economista
acepta o rechaza cada aviso. **Ningún aviso cambia la auditoría:** ni su dictamen (`cumple`), ni sus conteos por
severidad, ni sus causas raíz.

**Lo que cambia para él:** hoy el sentido de un APU no se revisa (diseño §3, fila C2); con B tiene una segunda lectura
con cita, bajo demanda y con costo acotado.

---

## 2. CONSTRAINTS

### 2.1 Fijas (vienen del diseño, de los ADR o de NORMAS)

1. **La IA no escribe ninguna cifra** (diseño §4.1; ADR 13). Un aviso no tiene campo numérico: su esquema es estricto
   (`extra="forbid"`, como `_Estricto` en `asistente/herramientas.py:49-50`; ADR 16), y un número que aparezca en la
   evidencia tiene que estar en las celdas citadas (§3.3, capa 3). Un «rendimiento sugerido» no se puede escribir.
2. **Todo aviso trae su cita de celdas** (diseño §4.2), y cada celda citada **existe en la `PartidaVista`** de la fila
   que señala (o de su par, si es S4). Una celda inventada se rechaza.
3. **Los «S» son informativos y bajo demanda** (diseño §13.3): no entran en `cumple`, `por_severidad`, `hallazgos`,
   `causas` ni `no_aplicables` de `LibroAuditadoRespuesta` (`api/rutas/libros.py:218-247`), ni en el historial de
   auditorías (`fusion/historial.py`). Corren solo cuando la persona pulsa el botón.
4. **Los «S» no entran a los contratos del núcleo.** No son `Hallazgo` (`core/contracts/verificacion.py:21-38`) ni
   tienen `Severidad` (`core/contracts/verificacion.py:14-18`); no hay `ReglaVerificacion` nueva
   (`core/contracts/verificacion.py:41-56`). `core/` no cambia (NORMAS; `scripts/guardia_nucleo.py`).
5. **Cada capacidad funciona sin IA** (diseño §4.6). Sin IA, «Libro de la empresa» es exactamente el de hoy: solo las
   reglas (§3.6).
6. **Datos** (NORMAS §1; diseño §4.5):
   - al modelo va solo la lista blanca ampliada de la §3.5: nunca precios, montos, totales, la PORTADA ni nombres de
     empresa, obra o usuarios;
   - la ampliación (nombres de insumos y rendimientos) **solo se usa con libros reales si la empresa lo permite**
     (diseño §12, pregunta 6; protocolo §4.3, punto 4). Sin ese permiso, B corre solo sobre libros construidos;
   - el libro no se conserva (RNF-28, [ERS.md:1616](../ERS.md); `api/rutas/libros.py:24-25`, «en memoria», F-D9):
     tampoco la vista que se envió, solo su SHA-256 (§3.4).
7. **Reutilizar, no duplicar** (ADR 14): `TipoPropuesta`, `EstadoPropuesta`, el registro `ia_*` y el puerto
   `ProveedorIA` (`asistente/proveedores/base.py:111-123`). Ninguna tabla nueva; un campo nuevo va en una migración
   aditiva.
8. **El contrato lo manda la API** (ADR 18): cada ruta nueva con su prueba de contrato, su entrada en `docs/api.json`
   (`tests/unit/test_openapi.py:21-25`) y su lector de respuesta en `frontend-desktop/src/api/`. El lector usa el
   parámetro `leer` de `pedir` (`frontend-desktop/src/api/cliente.ts:181-186`) y se arma con los lectores pequeños de
   `frontend-desktop/src/api/lectores.ts`, que crea la tarea 13 del plan D-1.
9. **Coma decimal y punto de miles** en toda cifra mostrada; las cifras se leen con `aplicacion/cifras.py`
   (`cifra_escrita`).

### 2.2 Ningún gasto en la API del modelo hasta el último paso (requisito de Eugenio del 2026-12-02)

En esta especificación, «API del modelo» es el servicio del proveedor de IA, el que cuesta dinero. Las rutas HTTP de
Sílice se llaman siempre «rutas».

1. **Todo el sistema que somete a la IA se construye y se prueba entero sin llamar a la API del modelo.** Cada tarea
   de la §7, salvo la última, usa el proveedor guionado (`asistente/proveedores/guionado.py:25-58`) con turnos grabados
   en JSON (`turno_de_json`, `asistente/proveedores/guionado.py:59`; `guion_desde_archivo`, `:74-75`). El guionado no
   abre la red y guarda lo que recibe (`recibidos`, `asistente/proveedores/guionado.py:39`), así que las pruebas
   comprueban también lo que se envió.
2. Con turnos grabados se prueban: el esquema estricto del aviso; la cita de celdas que existen en la `PartidaVista`;
   el rechazo de avisos sobre filas o celdas inexistentes; la separación de los «S» del dictamen; la marca en `ia_*`;
   los topes; y la medición con el banco de sentido (`tests/fixtures/sentido/`).
3. **Pruebas de hostilidad:** guiones que se portan mal (§3.3, tabla de rechazos). El sistema rechaza todo eso, lo
   registra en `ia_llamadas` con su motivo y conserva los avisos válidos.
4. **El adaptador del modelo real va en la ÚLTIMA tarea** (T10), con **una sola corrida de medición oficial**, por
   el camino y con la cota del [diseño de la corrida](2026-12-02-corrida-api-design.md) (§3 y §5) y el tope de la corrida de RNF-32. D3 quedó decidido el 2026-12-02
   (protocolo §4.6).

### 2.3 Preferencias de arquitectura (de Claude; Eugenio las puede cambiar)

- **El contrato de B sale de `scripts/` y entra al paquete `asistente/sentido/`**, como A con `asistente/cotizaciones/`.
  `TipoSentido`, `Componente`, `PartidaVista`, `Aviso` y `Revisor` viven hoy en
  `scripts/medicion_ia/__init__.py:118-217`, y la API **no puede** importar `scripts`
  (`tests/unit/test_arquitectura.py:381`, `PROHIBIDOS_EN_API`; tampoco de forma transitiva,
  `tests/unit/test_arquitectura.py:415`).
- **No van en `aplicacion/`.** `asistente` solo puede importar `aplicacion.hoja`, `aplicacion.errores` y
  `aplicacion.cifras` (`tests/unit/test_arquitectura_asistente.py:26-31` y `:54-60`), y el revisor de IA vive en
  `asistente`.
- **El reparto en `asistente/sentido/`:**

  | Módulo | Qué tiene |
  |---|---|
  | `contrato.py` | el contrato |
  | `vista.py` | `vista_de_libro` |
  | `validacion.py` | `validar_aviso` |
  | `revisor.py` | `RevisorIA` |
  | `servicio.py` | la coordinación (§3.2) |

  `scripts/medicion_ia/__init__.py` y `banco_sentido.py` importan de ahí: cada decisión vive en un solo lugar, y el
  revisor de IA cumple el mismo `Revisor` que mide `medir_sentido.py`. `asistente` sí puede leer
  `adapters.hoja_empresa`, como ya lee `adapters.espacio` (`asistente/privacidad.py:21`). `cifra_escrita` llega por
  `aplicacion.cifras`, que está permitido.
- **Ojo con el nombre:** ya existe otra `PartidaVista` en `asistente/catalogo.py:18` (la del catálogo de partidas, que
  usa `asistente/privacidad.py:23`). Las dos se importan siempre cualificadas (`sentido.PartidaVista`).
- **Las rutas solo traducen HTTP.** Van en un módulo propio, `api/rutas/libros_sentido.py`, como
  `api/rutas/libros_causas.py`, que existe para que `api/rutas/libros.py` no pase el tope de líneas
  (`api/rutas/libros_causas.py:3-4`). Leer el libro, armar la vista y revisar es trabajo del servicio de `asistente`.

---

## 3. IMPLEMENTATION CONTRACT

### 3.1 Actores y superficies

| Actor | Qué hace con B |
|---|---|
| Economista (arma o revisa; `ACCESO_LIBROS`, `api/rutas/libros.py:561`) | Pulsa «Revisar el sentido», ve la vista previa, acepta o rechaza cada aviso |
| Administrador | Activa el asistente (`asistente/configuracion.py:21`, `activo`) y registra el permiso de la empresa (§3.5) |
| Experto externo | Fuera del producto: marca la verdad de referencia (protocolo §4.4) |
| Conductor de la medición | Fuera del producto: comprueba la marca en `ia_*` (protocolo §5.2) |

**Superficie:** la pantalla «Libro de la empresa» (`frontend-desktop/src/paginas/libros/index.tsx:6-20`), que monta el
`Visor`. La lista de hallazgos que hay que respetar vive en `frontend-desktop/src/visor/ListaHallazgos.tsx` (no en
`paginas/libros/`), y el `Visor` la pone en el panel lateral (`frontend-desktop/src/visor/Visor.tsx:504-518`).

### 3.2 Cómo se construye la `PartidaVista` desde un libro real

**Con el único lector de hoy, dentro del servicio de `asistente`.**

- `asistente/sentido/servicio.py::revisar_libro(datos, nombre, proveedor, registro, topes)` recibe los bytes del libro
  que le pasa la ruta. Lee el libro con `adapters.hoja_empresa.lector.leer_libro`
  (`adapters/hoja_empresa/lector.py:837`), el mismo que usa la auditoría (`fusion/proceso.py:44`), arma la vista y
  revisa. La ruta no coordina nada.
- El libro se lee una vez para auditar y otra para revisar: son dos peticiones y dos pulsaciones distintas, y el libro
  no se guarda entre ellas (F-D9).
- El banco de desarrollo ya hace la traducción en `_vista` (`scripts/medicion_ia/banco_sentido.py:484-516`). Esa
  función pasa a `asistente/sentido/vista.py` como `vista_de_libro(libro: LibroLeido) -> tuple[PartidaVista, ...]`, y
  el banco la importa: una sola traducción.

Lo que hace `vista_de_libro`, comprobado en el código:

| Campo de `PartidaVista` | De dónde sale | Cita |
|---|---|---|
| `fila`, `descripcion`, `unidad` | `PartidaLeida.fila`, `.descripcion`, `.unidad` | `adapters/hoja_empresa/modelo.py:234-238` |
| `hoja` | `ApuLeido.hoja` si la partida tiene `hoja_apu`; si no, `None` | `adapters/hoja_empresa/modelo.py:195`, `:241`; `LibroLeido.apu`, `:317-318` |
| `rendimiento` | `ApuLeido.rendimiento` | `adapters/hoja_empresa/modelo.py:200` |
| `componentes` | cada `LineaApu` como `Componente(codigo, descripcion, unidad, cantidad, celda_cantidad)`; **el `precio` de la línea no se copia** | `adapters/hoja_empresa/modelo.py:164-171`; `Componente` no tiene campo de precio, `scripts/medicion_ia/__init__.py:143-151` |
| `celdas["descripcion"]`, `celdas["unidad"]` | la hoja lógica `PRESUPUESTO` del perfil y sus columnas | `cargar_perfil(leido.perfil)`, `perfil.hoja(...)`, `perfil.columnas_presupuesto`: `adapters/hoja_empresa/perfil.py:361`, `:170`, `:158` |
| `celdas["rendimiento"]` | `ApuLeido.rotulos[Rotulo.REND]` | `adapters/hoja_empresa/modelo.py:98`, `:206` |

`PartidaVista` ya impide los estados ilegales: rendimiento si y solo si hay hoja APU, sin componentes si no hay hoja, y
exactamente las celdas que corresponden (`scripts/medicion_ia/__init__.py:168-175`). La `Portada` (`cliente`, `obra`,
`adapters/hoja_empresa/modelo.py:106-115`) y los `ParametrosLibro` nunca entran en la vista.

**La ruta de B no recibe la vista del front:** recibe el `.xlsx` (como la auditoría) y arma la vista en el servidor.
Así la vista que se valida es la misma que se envía al modelo.

### 3.3 El aviso: esquema estricto, cita de celdas y validación

**La herramienta que ve el modelo** (una `EsquemaHerramienta`, `asistente/proveedores/base.py:96-100`):

```
avisar_sentido(fila: int, tipo: TipoSentido, evidencia: str, celdas: list[str])
terminar_revision()
```

- `tipo`: uno de los cuatro valores de `TipoSentido`.
- `evidencia`: texto de 1 a 500 caracteres. **El 500 es una PROPUESTA de esta especificación:** toma el valor del tope
  del mensaje del historial (`TOPE_MENSAJE`, `fusion/historial.py:51`), que hoy rige solo los hallazgos del historial.
- `celdas`: de 1 a 4 referencias `HOJA!REF`.
- Sin ningún otro campo (`extra="forbid"`). No hay campo de cifra, de corrección ni de severidad.

**La validación es una función pura** (`asistente/sentido/validacion.py::validar_aviso(argumentos, vista) -> Aviso |
Rechazo`), en capas, como `asistente/validacion.py`:

| Capa | Comprueba | Motivo del rechazo |
|---|---|---|
| 1. Esquema | tipos, campos de más o de menos, largo de `evidencia` (sin espacios no puede quedar vacía), número de celdas | `esquema` |
| 1. Esquema | `tipo` dentro de `TipoSentido` (`scripts/medicion_ia/__init__.py:134-140`) | `tipo_desconocido` |
| 1. Esquema | `evidencia` vacía o solo espacios. Hoy `Aviso.__post_init__` valida solo el tipo (`scripts/medicion_ia/__init__.py:206-207`); la capa lo cubre sin cambiar el contrato que usa la medición | `sin_evidencia` |
| 2. Referencias | `fila` es una fila de la vista | `fila_inexistente` |
| 2. Referencias | cada celda es de la partida `fila`: sus `celdas` (descripción, unidad, rendimiento) o la `celda` de uno de sus componentes | `celda_ajena` |
| 2. Referencias | S4: las celdas citan la descripción de `fila` y la de **otra** partida existente (la misma convención de la clave, `scripts/medicion_ia/banco_sentido.py:540-541`); sin campo `par`, para no cambiar `Aviso` | `par_invalido` |
| 3. Cifras | `cifras_en(evidencia, con_punto_decimal=PUNTO_DECIMAL_EN_SENTIDO)` ⊆ `cifras_en(lo citado, con_punto_decimal=PUNTO_DECIMAL_EN_SENTIDO)`. «Lo citado» se escribe con `texto_de_cifra`, como la vista (§3.5): así un «1.234» que invente el modelo se lee 1234, no coincide con «1,234» y se rechaza, que es el lado seguro. Los dos lados se leen con la vía del punto para que «7.5» y «7,5» sean el mismo número y para que una cifra que la IA escriba con punto no escape a la comparación: con `False` se descartaría y el subconjunto se cumpliría sin comprobar nada. La decisión vive en una sola constante, `PUNTO_DECIMAL_EN_SENTIDO: Final[bool] = True`, en `asistente/sentido/validacion.py`. «Lo citado» es el texto de las celdas citadas: la descripción y el rendimiento, la cantidad de un componente o un número escrito en la descripción. **Hay un solo lector:** `cifras_en` de A (su T1, en `aplicacion/cifras.py`), que aplica `cifra_citada` (tarea 20 de D-1) a cada candidato. B no escribe otro lector ni usa `normalizar` ni `numeros_de` de `asistente/validacion.py` | `cifra_no_citada` |
| 4. Repetición | un segundo aviso con la misma `(fila, tipo)` se ignora: la unidad de la medición es la partida (protocolo §4.5) | (no es rechazo; se anota «repetido») |

**El aviso aceptado** es el `Aviso(fila, tipo, evidencia, celdas)` de hoy (`scripts/medicion_ia/__init__.py:197-207`),
ya movido a `asistente/sentido/contrato.py`. Lo que el sistema le suma para mostrarlo (el código S1 a S4, el texto del tipo y el
estado) no viaja de vuelta al modelo.

**Un rechazo vuelve al modelo** como `ResultadoHerramienta(es_error=True)` con el motivo
(`asistente/proveedores/base.py:59-63`) y se registra en `ia_llamadas` (`asistente/registro.py:65-76`). Los avisos
válidos se conservan.

### 3.4 El registro en `ia_*` y su marca

**Propuestas.** Se agrega `TipoPropuesta.SENTIDO = "sentido"` (`asistente/propuestas.py:29-35`; ADR 14). Cada aviso
válido se guarda como una `Propuesta` pendiente (`asistente/propuestas.py:53-67`), con
`filas = ({"fila", "tipo", "evidencia"},)` y `citas = celdas`. Dos ajustes, cada uno con su prueba:

- `Propuesta.clave` hoy cae en `fila.get("id") or fila.get("necesidad", "")` (`asistente/propuestas.py:79`). Para
  `SENTIDO` la clave es `S:<fila>:<tipo>`.
- `aplicar` nunca recibe un `SENTIDO`: hoy indexaría `TABLA_DE` y fallaría con `KeyError` (`asistente/propuestas.py:151-155`;
  `TABLA_DE` solo tiene ambiente, fuente y punto, `:46-50`). Un aviso no entra a ningún borrador ni a ningún módulo
  determinista. Se trata igual que `SIN_PARTIDA` (`:132-133`).

**Estados** (`asistente/propuestas.py:38-42`): `pendiente`, después `aceptada` («sí, es un error») o `rechazada` («no
lo es»). En B no se ofrece `editada`, porque no hay dato que corregir (pregunta abierta 7). Como manda el diseño §13.6,
ese rastro mide el uso y el esfuerzo, **nunca la calidad**.

**Decidir es una sola vez y se comprueba en la base.**

- No se usa `Pendientes.marcar` (`asistente/propuestas.py:207-212`): vive en memoria y se pierde entre peticiones.
- Se usa el `decidir` con conteo de filas que crea la tarea T8 de A: `UPDATE … WHERE estado = 'pendiente'`, y si no
  cambió exactamente una fila, es 409 (especificación de A, §3.8).
- Hoy `RegistroIA.decidir` (`asistente/registro.py:229-234`) no cuenta las filas que cambia. B no crea su propia
  variante.

**La marca** que pide el protocolo §5.2 para distinguir B de «armar con IA»:

- **Un solo diseño de la columna, y es el de A.** La columna `ia_sesiones.capacidad` se define **una vez**, en
  `asistente/registro.py`, como enumeración cerrada (`armar`, `cotizaciones`, `sentido`) con `armar` por omisión para
  las sesiones que ya existen. La crea la tarea T3 de A con la migración `caso_0025_ia_capacidad` (RF-231 de A).
  Hoy la tabla no tiene campo de capacidad (`asistente/registro.py:35-49`). B solo escribe `capacidad="sentido"`.
- Las herramientas `avisar_sentido` y `terminar_revision` tienen nombres propios en `ia_llamadas.herramienta`
  (`asistente/registro.py:71`).
- `ia_propuestas.tipo = "sentido"` (`asistente/registro.py:83`, `String(20)`).

**Qué se guarda de una revisión, dentro de RNF-28.** Las columnas obligatorias (`NOT NULL`) de `ia_sesiones`
(`asistente/registro.py:39-46`) se llenan así:

| Columna | Valor |
|---|---|
| `proyecto` | `"libro:"` seguido de los primeros 16 caracteres del SHA-256 del libro (el SHA-256 ya lo guarda el historial) |
| `version_partida` | `""`: la revisión no es de una versión, como en A (las columnas admiten el texto vacío) |
| `proveedor` y `modelo_pedido` | `proveedor.nombre` y `proveedor.modelo` (`asistente/proveedores/base.py:112-113`) |
| `pedido` | `"revisar_sentido; instrucciones=<versión>; vista=<sha256 de la vista enviada>"` |
| `topes` | los de la §3.7 |
| `inicio` | lo pone `RegistroIA.iniciar` con su reloj (`asistente/registro.py:151`) |
| `capacidad` | `"sentido"` |

La vista enviada **no se guarda**: solo su huella.

- **PROPUESTA nueva (no existe hoy):** el servicio corta el texto de cada turno con `limpiar(texto, 500)` **antes** de
  `RegistroIA.turno`. Hoy `turno` escribe el texto tal cual (`asistente/registro.py:168-181`), y `limpiar` corta a 80
  por omisión (`asistente/privacidad.py:26`, `:53-56`). La tarea T5 lo construye, con su prueba: un turno guionado de
  501 caracteres queda en `ia_turnos.texto` con 500.
- La evidencia llega cortada a 500 por el esquema (§3.3, también propuesta).

**Dónde vive el registro.** Las tablas `ia_*` son del **caso** (`asistente/registro.py:3`; migración
`migraciones/caso/versions/caso_0007_s4_asistente.py`). Pero la auditoría de un libro **no tiene caso**: corre en
memoria y deja su historial en `instalacion.db` (`api/rutas/libros.py:28-30`). Por eso B guarda en `instalacion.db`
**el mismo `METADATA_IA`** (`asistente/registro.py:33`), sin tabla nueva:

- se registra también en `METADATAS_INSTALACION` (`migraciones/metadatos.py:53-60`);
- la crea la migración aditiva `ins_0013_ia` (la última de hoy es `ins_0012_conteo_anulado`), con la columna
  `capacidad` ya incluida;
- una prueba compara columna por columna el esquema de `ia_*` en el caso y en la instalación: si una cambia, la
  prueba se pone roja;
- `RegistroIA` sirve igual, porque recibe una `Connection` cualquiera (`asistente/registro.py:116-125`).

Esto enmienda el diseño §13.1 («C2 a C4 viven en el caso») solo para B.

### 3.5 La lista blanca ampliada (condicionada al permiso de la empresa)

**Hoy** la lista blanca admite «ids, geometría, códigos, descripciones, unidades y cantidades» y **excluye los APU**
(`asistente/privacidad.py:3-5`).

**B la amplía, en una función nueva y única,** `privacidad.vista_para_sentido(vista) -> dict`, con la composición de
cada APU:

- se agregan los nombres de los insumos y sus cantidades, el rendimiento y las referencias de las celdas;
- siguen fuera los precios, los montos, los totales, la PORTADA, los parámetros del libro y cualquier nombre de
  empresa, obra o usuario.

Reglas que se reutilizan, sin copiarlas:

- cada texto pasa por `limpiar` (80 caracteres, sin caracteres de control ni de formato:
  `asistente/privacidad.py:26`, `:53-56`);
- el bloque viaja dentro de `delimitar` (`:59-62`);
- las cifras **no** se escriben con `_n` (`:77-79`), que usa punto decimal: un rendimiento de 1,234 llegaría al modelo como «1.234», que la regla de la casa lee como 1234 (`aplicacion/cifras.py:86-90` advierte esa trampa). La vista y «lo citado» de la capa 3 escriben cada cifra con `texto_de_cifra` (`aplicacion/cifras.py:86`), con coma decimal, igual que A pide en F8 y que NORMAS.

La vista previa (RF-94, [ERS.md:1209](../ERS.md)) muestra **exactamente** ese texto antes de enviarlo.

**El permiso.**

- Se agrega a `ConfiguracionIA` (`asistente/configuracion.py:20-29`) un campo `sentido_en_la_nube: bool = False`, que
  solo cambia el administrador y que exige anotar la fecha y la referencia de la carta de la empresa.
- Mientras esté en `False`, B no se ofrece con un proveedor que `envia_fuera_del_equipo`
  (`asistente/proveedores/base.py:114`). Con un modelo local no hace falta: RNF-18 (a), [ERS.md:1271](../ERS.md); hoy
  el modo local está en pausa (RS-8).
- La medición con libros **construidos** no depende de este permiso (protocolo §4.3, punto 4).

**Riesgo declarado.** Una descripción de partida puede traer un nombre de obra o de sector. La lista blanca no lo
puede detectar: lo cubre el permiso de la empresa, igual que en C1 (diseño §13.2).

### 3.6 Dónde se muestran los «S» sin tocar el dictamen, y el flujo sin IA

**Pantalla** (antes de construirla, `disenar-desde-la-tarea` e `interfaz-silice`, diseño §6). Va en el panel lateral
del `Visor`, **debajo** de `ListaHallazgos`, como un componente aparte (`ListaSentido`), con el título «Revisión de
sentido (IA, informativa)». Lo que se respeta:

- **No cambian** el conteo «Hallazgos (n)» (`frontend-desktop/src/visor/ListaHallazgos.tsx:312`), el apartado «Por
  causa raíz» (`:353-356`), el de las reglas que no aplicaron (`:467-490`) ni el resumen por hoja de las pestañas
  (`frontend-desktop/src/visor/Visor.tsx:442-469`).
- **Sin halos** en la hoja en el primer corte: los halos son de los hallazgos (`CapaHalos`,
  `frontend-desktop/src/visor/Visor.tsx:491-500`). Elegir un aviso lleva a su celda con el mismo `irACelda` que ya
  recibe la lista (`:514`).
- Cada aviso muestra su código y tipo («S2, Rendimiento fuera de rango»), la evidencia, sus celdas y los botones
  «Es un error» y «No lo es».

**Flujo sin IA.** Si el asistente está apagado (`asistente/fabrica.py:29-31`), si falta el permiso o si no hay
proveedor disponible:

- el apartado muestra solo el motivo, en una línea, y no hay botón;
- la auditoría es la de hoy, byte a byte;
- la línea base por palabras clave (`scripts/medicion_ia/linea_base_sentido.py:206-209`) **no** entra al producto: es
  el competidor de la medición (protocolo §4.2). Ver la pregunta abierta 11.

**Si la IA falla a medias** (sin conexión, tope de costo o de tiempo, rechazos seguidos): la respuesta trae los avisos
válidos que alcanzaron a llegar y el motivo del fin, como `MotivoFin` del orquestador
(`asistente/orquestador.py:62`). La auditoría no se toca.

### 3.7 Los topes

| Tope | Valor | De dónde sale |
|---|---|---|
| Costo por revisión | `ConfiguracionIA.tope_usd`, hoy 2 USD | `asistente/configuracion.py:26`; `Topes.costo`, `asistente/orquestador.py:102` |
| Costo por mes (D3) | El tope de D3, **por instalación**. Lo calcula **la misma función de A** (`asistente/gasto.py`; especificación de A, §3.11 y su T7): la suma de `ia_turnos.costo` del mes, de todas las capacidades, en todos los casos y en `instalacion.db`, donde B guarda su registro. Si el mes ya llegó al tope, `GET /v1/libros/sentido/disponible` responde `disponible=false` con el motivo `tope_mensual`, y `POST /v1/libros/sentido` responde **503** `tope_mensual`, como en A. La pantalla muestra solo el motivo y la auditoría no cambia (§3.6) | Plan maestro §2, D3 |
| Turnos | **2**: uno principal y uno de corrección, si hubo rechazos | Propuesta: así la medición se hace en dos rondas (diseño de la corrida, §6) |
| Fichas de salida por turno | **16.384** (provisional) | RNF-34 |
| Rechazos seguidos | 3 | `Topes.rechazos_seguidos`, `asistente/orquestador.py:103` |
| Partidas por revisión | **300** (propuesta). Si el libro tiene más, la revisión **no corre** y lo dice; nunca revisa una parte en silencio, porque S4 necesita ver todas las partidas (`scripts/medicion_ia/__init__.py:212-213`) | Pregunta abierta 5 |
| Avisos por revisión | **100** (propuesta). Los que pasen el tope se descartan y se cuentan | Pregunta abierta 5 |
| Tiempo | **120 s** por revisión, dentro de la petición y sin cola de trabajos (ADR 15; ADR 9, un proceso y un hilo) | Pregunta abierta 5 |
| Texto | descripciones a 80 caracteres (existe hoy); evidencia y `ia_turnos.texto` a 500 (**propuesta**, §3.3 y §3.4) | `asistente/privacidad.py:26`; el valor de `TOPE_MENSAJE`, `fusion/historial.py:51` |
| Medición (T10) | la cota de costo del [diseño de la corrida](2026-12-02-corrida-api-design.md) (§5), calculada **antes** y sin red, con los turnos 2 incluidos (§5 y §6 del diseño); no se corre si lo gastado más la cota pasa el tope de la corrida | [diseño de la corrida](2026-12-02-corrida-api-design.md); RNF-32 |

### 3.8 Las rutas y sus pruebas de contrato

Las rutas viven en `api/rutas/libros_sentido.py`, bajo el prefijo `/v1/libros` y la misma puerta `ACCESO_LIBROS`
(`api/main.py:143`). La entrada multipart y sus errores son los de `entrada_del_libro`: 415, 413 y 422
(`api/rutas/libros.py:464-508`). Un fallo propio pasa por la frontera única `api.errores.rechazo`, que crea la tarea 6
del plan D-1 a partir del `_rechazo` de hoy (`api/rutas/libros.py:524-533`).

**Lo que hace cada ruta:** valida la entrada, llama a `asistente/sentido/servicio.py` y traduce el resultado a HTTP. No
lee el libro, no arma la vista ni revisa (§2.3).

| Ruta | Entrada | Respuesta | Prueba de contrato |
|---|---|---|---|
| `GET /v1/libros/sentido/disponible` | — | `{disponible, motivo, envia_fuera_del_equipo, permiso_empresa}` | Asistente apagado: `disponible=false` y el motivo de `fabrica.py:30`. Proveedor guionado: `true` |
| `POST /v1/libros/sentido/vista-previa` | `libro` | `{destino, texto, partidas, costo_estimado}` | El texto es igual a `vista_para_sentido` del libro construido. No contiene ningún precio del libro (se buscan todos los de `LineaApu.precio`) ni la PORTADA. **El guionado no recibe nada** (`recibidos` vacío) |
| `POST /v1/libros/sentido` | `libro` | `{sesion, revisor, motivo_fin, avisos: [{id, codigo, tipo, tipo_texto, fila, evidencia, celdas, estado}], rechazados, descartados}` | Con un guion grabado: los avisos y el orden esperados, las filas `ia_*` esperadas y la marca `capacidad="sentido"`. Sin disponibilidad: **409** con mensaje fijo. Más de 300 partidas: **422** con el número |
| `POST /v1/libros/sentido/{sesion}/avisos/{id}/decision` | `{estado: "aceptada" \| "rechazada"}` | `{id, estado}` | Deja `decidida_por` y `decidida_en`. `"editada"` da 422. Un aviso ya decidido da 409, por el `decidir` con conteo de filas de A (§3.4): el segundo intento cambia cero filas. La prueba decide dos veces la misma propuesta en dos peticiones |

**La prueba que protege el dictamen.** Para el mismo libro, la respuesta de `POST /v1/libros/auditoria` es idéntica
antes y después de una revisión de sentido: `cumple`, `por_severidad`, `hallazgos`, `causas` y `no_aplicables`
(`api/rutas/libros.py:731-767`). La fila del historial tampoco cambia.

**Para cada ruta:**

- una entrada en `docs/api.json` (`tests/unit/test_openapi.py:21-25`);
- un lector en `frontend-desktop/src/api/sentido.ts`, armado con `frontend-desktop/src/api/lectores.ts` (tarea 13 de
  D-1), con su prueba de Vitest (ADR 18);
- en las pruebas, la dependencia del proveedor se sustituye por el `ProveedorGuionado`, sin red (RNF-18 (d)).

**Hoy ninguna ruta de la API construye un proveedor de IA.** Solo `api/rutas/admin_asistente.py` importa `asistente`
para administrarlo (`api/rutas/admin_asistente.py:33-36`), y el otro uso en la aplicación es el registro en
`aplicacion/entrega.py:34`. B es la primera ruta que lo hace. Por eso el proveedor entra por una dependencia de
FastAPI (`proveedor_de_sentido`), que en las tareas T7 a T9 devuelve «no disponible» por omisión y que solo la T10 une
a `asistente.fabrica.proveedores` (`asistente/fabrica.py:19`).

### 3.9 Requisitos propuestos para la enmienda del ERS (Etapa 2)

**Numeración.** Los números libres empiezan en RF-226, RNF-31 y UC-31
([orquestación de la Etapa 0](../planes/2026-11-29-orquestacion-etapa0.md), tarjeta de reserva). **El reparto que
sigue es una PROPUESTA de esta especificación** (no lo fijó nadie antes):

- RF-226 a RF-232 para A (cotizaciones). La enmienda del ERS del 2026-12-02 usó **RF-233 para la evaluación reproducible de B** (punto 9 de la tarjeta) y dejó RF-234 y RF-235 reservados sin usar.
- RF-236 en adelante para B; el informe de costo por libro quedó en RF-242.
- UC-31 es de A (misma tarjeta); B propone **UC-32**.
- RNF-31 a RNF-33 son de A (los usa su especificación); B empieza en **RNF-34**.

**La marca de capacidad no tiene requisito propio en B:** la cubre RF-231 de A. B solo la usa, con
`capacidad="sentido"`.

Todos se confirman con `scripts/meta_silice.py` antes de entrar al ERS.

| N.º | Requisito | Prioridad | Verificación |
|---|---|---|---|
| UC-32 | Revisar el sentido de los APU de un libro | — | — |
| RF-236 | «Revisar el sentido» corre **bajo demanda** sobre el libro abierto y devuelve avisos S1 a S4 | Esencial | Ruta `POST /v1/libros/sentido` con guion grabado |
| RF-237 | Cada aviso cumple el esquema estricto y cita celdas que existen en la vista de su partida (o de su par en S4); un aviso que no cumple se rechaza con su motivo y los válidos se conservan | Esencial | Tabla de hostilidad (T3 y T5) |
| RF-238 | Los avisos «S» no cambian `cumple`, `por_severidad`, `hallazgos`, `causas`, `no_aplicables` ni el historial | Esencial | Prueba de igualdad de la §3.8 |
| RF-239 | La persona marca cada aviso como «es un error» o «no lo es»; queda quién y cuándo | Esencial | Ruta de decisión |
| RF-240 | La vista previa muestra exactamente lo que se enviará; la lista blanca ampliada (insumos, cantidades y rendimientos, sin precios) solo se usa en la nube con el permiso de la empresa registrado | Esencial | Instantánea de `vista_para_sentido`; permiso apagado ⇒ no disponible |
| RF-241 | Sin IA (apagada, sin permiso o con fallo) la pantalla y la auditoría son las de hoy | Esencial | Prueba de igualdad con el asistente apagado |
| RNF-34 | Topes de la §3.7 (costo, turnos, partidas, avisos y tiempo), cada uno con su prueba en el turno exacto | Esencial | Proveedor guionado con `Uso` grabado |
| RNF-35 | La vista enviada no se guarda: solo su SHA-256. La evidencia y `ia_turnos.texto` se cortan a 500 caracteres | Esencial | Búsqueda de los textos de la vista en todas las tablas; turno guionado de 501 caracteres |
| RNF-36 | Ninguna cifra que no esté en las celdas citadas aparece en un aviso aceptado | Esencial | Guion hostil `cifra_no_citada` |

**Enmiendas de requisitos que ya existen** (de la tarjeta de reserva):

- **RF-02** ([ERS.md:1112](../ERS.md)) y **RF-88** ([ERS.md:1201](../ERS.md)): aclarar que los «S» no son parte del
  informe de auditoría.
- **RF-91** ([ERS.md:1206](../ERS.md)): acotarlo a UC-09; en B, la regla equivalente es «ninguna cifra sin cita de
  celda».
- **RF-92 y RF-93** ([ERS.md:1207-1208](../ERS.md)): el tipo `sentido` y su rastro.
- **RF-94 y RNF-18 (b)** ([ERS.md:1209](../ERS.md), [ERS.md:1271](../ERS.md)): la ampliación de la lista blanca.

### 3.10 Observabilidad

- Cada turno registra fichas, costo y texto (`asistente/registro.py:159-183`).
- El costo por libro se lee de `ia_turnos` agrupado por sesión: es el informe de costo del plan maestro §6, punto 5.
- El anexo `anexos/ia.json` (`asistente/registro.py:276-366`) filtra por proyecto y por versión guardada, y una
  revisión de libro no tiene ninguna de las dos: no aparece en ningún paquete. Así se declara.

---

## 4. NON-GOALS

- Que un aviso corrija el libro, proponga un valor o entre a un cálculo.
- Reglas nuevas en `core/` o en `fusion/`; severidades para los «S»; meter los «S» en el `.xlsx` devuelto o en el PDF
  de hallazgos (pregunta abierta 8).
- El libro con un APU por hoja (`POST /v1/libros/apu-por-hoja`) en el primer corte. Su `ResultadoApuPorHoja.libro`
  también es un `LibroLeido` (`fusion/apu_por_hoja.py:152`), pero lo lee otro perfil (pregunta abierta 6).
- Revisar en cada auditoría, o revisar una parte del libro.
- Promover la línea base por palabras clave al producto.
- Un interruptor por capacidad (necesita una enmienda del ERS, protocolo §5.2).
- Entrenar un modelo (diseño §8).

---

## 5. OPEN QUESTIONS

**Decididas el 2026-12-02.** Eugenio adoptó todas las recomendaciones («acepto todas las recomendaciones»), incluida la enmienda del diseño §13.1 de la pregunta 1: 2, basta la casilla del administrador con la fecha y la referencia a la carta (el permiso mismo espera la respuesta de la empresa); 3, se acepta el reparto de números; 4, Gemini 4 Hydrogen en `low`, el mismo modelo de A, por el camino del [diseño de la corrida](2026-12-02-corrida-api-design.md) (§3); 5, los topes quedan como provisionales hasta el diagnóstico de la Etapa 1; 6, fuera del primer corte; 7, sin `editada`; 8, no van; 10, un solo interruptor; 11, no. La lista queda como registro de lo que se preguntó.

1. **Resuelta en la ronda 2:** el registro de B vive en `instalacion.db` (`ins_0013_ia`, §3.4). Falta que Eugenio
   apruebe la enmienda del diseño §13.1 que eso supone.
2. **(Bloquea el uso con libros reales.)** El permiso de la empresa para la lista blanca ampliada: diseño §12,
   pregunta 6. El encargo lo llama «D6/carta», pero en el plan maestro D6 es el reparto con Nicolaz; el permiso va en
   la carta (entregable 0.6, junto a D4). ¿Basta la casilla del administrador con la fecha y la referencia a la
   carta?
3. El reparto de los números (§3.9) es una propuesta de esta especificación: ¿se acepta?
4. El proveedor y el modelo de B en el producto (Claude ya existe; Gemini es para A, ADR 15). Para la medición, ¿qué
   API del modelo por lotes?
5. Los topes de 300 partidas, 100 avisos y 120 s son propuestas. Se calibran con el diagnóstico de la Etapa 1: cuántas
   partidas tiene un libro vial de la empresa.
6. ¿Entra el libro con un APU por hoja (el formato vial de F5) en el primer corte?
7. ¿Hace falta `editada` en B, por ejemplo para que el economista cambie el tipo del aviso?
8. ¿Los «S» aceptados se llevan al `.xlsx` devuelto o al PDF de hallazgos, como una hoja aparte?
9. **Resuelta en la ronda 2:** la columna `capacidad` la define y la crea A (su T3); B solo la usa.
10. En S+IA el interruptor es uno solo (protocolo §5.2). Se mantiene la consigna escrita al conductor.
11. Si el grupo «S» (Sílice sin IA) debería tener la línea base por palabras clave. Hoy no: el diseño §4.6 dice
    «C2, solo las reglas».

---

## 6. HANDOFF

**Lista para construir** en la Etapa 3, **después de A** (plan maestro §6), por la vía `ecc:tdd-workflow` y con
`ub-mode`. Antes de empezar tienen que estar hechas:

- de A, sus tareas T3 (la columna `capacidad`) y T8 (`decidir` con conteo de filas);
- de D-1, sus tareas 6 (`api.errores.rechazo`) y 13 (`lectores.ts`).

Con libros reales hace falta además la pregunta 2. Cada tarea
cierra con la suite completa; la rama pasa por `ecc:code-review`, los revisores `silice-rev-*` y el árbitro; el PR lo
fusiona Eugenio.

## 7. Tareas TDD de la Etapa 3, en orden

Cada tarea empieza con su prueba en rojo, que falla por la razón esperada. **T0 a T9 no llaman a la API del modelo:**
usan el proveedor guionado y turnos grabados en `tests/fixtures/asistente/sentido/*.json`, construidos a mano.

| # | Tarea | Prueba en rojo primero |
|---|---|---|
| T0 | Mover `TipoSentido`, `Componente`, `PartidaVista`, `Aviso` y `Revisor` a `asistente/sentido/contrato.py`, y `_vista` a `asistente/sentido/vista.py` como `vista_de_libro`. `scripts/medicion_ia` y `banco_sentido.py` importan de ahí | `medir_sentido.py` da la misma carga JSON sobre `tests/fixtures/sentido/` antes y después; `test_arquitectura` y `test_arquitectura_asistente` en verde; `vista_de_libro` de un libro construido no trae ningún precio y todas sus celdas existen en el libro |
| T1 | `TipoPropuesta.SENTIDO`, su `clave` y que `aplicar` lo ignore | `aplicar` con un `SENTIDO` deja el borrador igual; la clave es `S:<fila>:<tipo>` |
| T2 | `METADATA_IA` en `instalacion.db`: registrarlo en `METADATAS_INSTALACION` y escribir la migración `ins_0013_ia` (con la columna `capacidad` que definió A en su T3) | La prueba de deriva de RNF-20 en la instalación; el esquema de `ia_*` es igual, columna por columna, en el caso y en la instalación; una revisión deja `capacidad="sentido"`. **Nota:** hay que actualizar dos aserciones exactas de hoy: la tupla de `METADATAS_INSTALACION` en `tests/unit/test_migraciones_metadatos.py:35` y en `tests/integration/test_migracion_instalacion.py:58`, y en ese mismo archivo, en la línea 57, la cabeza `ins_0012_conteo_anulado` pasa a `ins_0013_ia` |
| T3 | `validar_aviso` (`asistente/sentido/validacion.py`), función pura, con la **tabla de hostilidad**: celda inventada, celda de otra partida, fila inexistente, tipo desconocido, evidencia vacía o de solo espacios, campo de más (`valor_sugerido`), cifra que no está en las celdas citadas, S4 sin par o con par en la misma fila, más de 4 celdas | Un caso por motivo y su frontera (500 y 501 caracteres; 4 y 5 celdas) |
| T4 | `privacidad.vista_para_sentido` y el permiso `sentido_en_la_nube` | Instantánea exacta del texto; un rendimiento de 1,234 se escribe «1,234» (con `texto_de_cifra`, no con `_n`), y un aviso que cite «1234» se rechaza con `cifra_no_citada` mientras uno con «1,234» pasa; ningún precio, PORTADA ni parámetro; con el permiso apagado y un proveedor de nube, B no está disponible |
| T5 | `RevisorIA` (`asistente/sentido/revisor.py`) sobre `ProveedorIA`: bucle de 2 turnos, devolución de rechazos, topes y registro `ia_*` con el corte a 500 de `ia_turnos.texto` (propuesta nueva, §3.4). El servicio `asistente/sentido/servicio.py` lee el libro con `leer_libro`, arma la vista y revisa | Guiones buenos y **guiones hostiles** (los de T3, más una respuesta cortada, `FinTurno.LIMITE` y `RECHAZO`, `asistente/proveedores/base.py:18-22`, y una excepción `ErrorDeProveedor`): conserva los válidos; filas `ia_*` exactas (`volcado`, `asistente/registro.py:266-273`), con todas las columnas obligatorias de la §3.4; un turno de 501 caracteres queda en 500; el tope de costo corta en el turno exacto |
| T6 | `RevisorIA` cumple `Revisor` y se mide con el banco de desarrollo | `medir_sentido.medir` con un revisor guionado que repite la clave da detección 100 % y cero falsos avisos; con un guion vacío, 0 % (`scripts/medir_sentido.py:123`); el guionado no se registra en `REVISORES` del producto |
| T7 | Las rutas de la §3.8 con `proveedor_de_sentido` inyectable: solo traducen HTTP, con `api.errores.rechazo` (D-1, tarea 6), y deciden con el `decidir` con conteo de A (su T8); la vista previa muestra la cota con `Tarifa.cota` y `fichas_de_entrada_cota` (de A, T7; [diseño de la corrida](2026-12-02-corrida-api-design.md), §5) | Las pruebas de contrato de la §3.8; la de igualdad del dictamen; decidir dos veces da 409; `docs/api.json` |
| T8 | El lector `frontend-desktop/src/api/sentido.ts`, armado con `lectores.ts` (D-1, tarea 13), y `ListaSentido` (antes, la ficha de `interfaz-silice`) | Vitest: el lector rechaza una respuesta mal formada; el conteo «Hallazgos (n)» no cambia con avisos «S»; sin disponibilidad, solo el motivo |
| T9 | La cota de costo en la medición (la fórmula única del [diseño de la corrida](2026-12-02-corrida-api-design.md), §5, con los turnos 2 incluidos), las dos rondas de B (§6: el `RevisorIA` sobre el `ProveedorGrabado` pide los turnos 2) y el informe de costo por libro; la medición de B reutiliza la maquinaria de la corrida de T11 de A (clave, grabación, diario, cerrojo, reanudación y gasto) | Con una `Tarifa` de prueba, la cota y el costo registrado se calculan a mano y coinciden; la cota impresa incluye los turnos 2; la ronda 2 envía solo los turnos 2 que pidió el revisor; el turno 1 y el turno 2 tienen claves distintas; reanudar con todo grabado no envía nada |
| **T10 (ÚLTIMA)** | **El adaptador del modelo real:** unir `proveedor_de_sentido` a `asistente.fabrica.proveedores`, registrar el revisor de IA en `REVISORES` de `scripts/medir_sentido.py:71` y agregar a la medición las k corridas, el manifiesto con hashes y la estabilidad pass^k (protocolo §3.6 y §4.5) | Primero, con el guionado: el manifiesto, la cota y la negativa a correr si pasa el tope. **Después, los peldaños 1 a 3 del [diseño de la corrida](2026-12-02-corrida-api-design.md)**, con el piloto solo en el plan B y una sola corrida oficial por el camino de su §3; en el plan B se imprime la cota, Eugenio la confirma y se corre; una falla técnica deja solo esa clave pendiente para la ronda siguiente y se anota |
