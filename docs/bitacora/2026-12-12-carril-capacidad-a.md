# Carril de la capacidad A: lo congelado que cambia cada tarea (seguimiento para el acta final)

**Abierto:** 2026-12-12 · **Rama:** `feature/capacidad-a-carril`, desde `origin/main` en `01a19b3f` ·
**Autoriza:** Eugenio, 2026-12-12, opción (A), «Uno solo al final». T3, T5, T6 y T7 de la
[especificación de A](../especificaciones/2026-12-02-capacidad-a-design.md) tocan archivos de `archivos_del_auditor`
(`asistente/experimento/protocolo.json`). Se construyen en este carril, que se une a `main` **de una sola vez**, con **un
solo** re-congelado con acta al final (hacia el 2027-01-05). Está anotado en el plan maestro (PR #233).

**Para qué sirve este archivo.** El árbitro y el acta del re-congelado lo leen para saber qué archivo congelado cambió
cada tarea, por qué y con qué diff. En el carril **no se re-congela**: `asistente/experimento/congelado.json` y
`tests/unit/test_sellos_de_reglas.py` no se tocan. Hasta el acta, la suite del carril tiene en rojo **solo** las
pruebas que comparan huellas del congelado (lista exacta en cada fila).

**Cruce con lo sellado.** Ninguna tarea del carril puede tocar un archivo de `SELLOS`
(`tests/unit/test_sellos_de_reglas.py`). Si una lo necesita, se detiene y se consulta. Tampoco se toca `core/`.

## Tabla de cambios en archivos congelados

| Tarea | Commit | Archivo congelado | Por qué | Diff mínimo |
|---|---|---|---|---|
| T3 (RF-231) | `78ac4e12` | `asistente/propuestas.py` | El tipo nuevo de la observación de precio (especificación de A, §3.4). No entra en `TABLA_DE` ni en `aplicar` | +1 línea (36): `OBSERVACION_PRECIO = "observacion_precio"` al final de `TipoPropuesta` |
| T3 (RF-231) | `78ac4e12` | `asistente/orquestador.py` | `RegistroIA.iniciar` exige `capacidad` como argumento con nombre (RF-231), y el orquestador es «armar con IA» | 1 línea cambiada (57): `from asistente.registro import CapacidadIA, RegistroIA`; +1 línea (474): `capacidad=CapacidadIA.ARMAR,` en la llamada a `registro.iniciar` |

Diff literal de T3 en los congelados:

```diff
--- a/asistente/propuestas.py
+++ b/asistente/propuestas.py
@@ -33,6 +33,7 @@ class TipoPropuesta(StrEnum):
     RECORRIDO = "recorrido"
     PARTIDA = "partida"
     SIN_PARTIDA = "sin_partida"
+    OBSERVACION_PRECIO = "observacion_precio"
--- a/asistente/orquestador.py
+++ b/asistente/orquestador.py
@@ -54,7 +54,7 @@
-from asistente.registro import RegistroIA
+from asistente.registro import CapacidadIA, RegistroIA
@@ -471,6 +471,7 @@ def ejecutar(
         registro.iniciar(
+            capacidad=CapacidadIA.ARMAR,
             proyecto=servicios.proyecto,
```

**Lo que el árbitro tiene que comprobar en T3:**
- Ningún camino del auditor lee `TipoPropuesta.OBSERVACION_PRECIO`.
- `asistente/experimento/ejecucion.py:85` (`TipoPropuesta(d["tipo"])`) solo lee los tipos del banco, que no la usan.
- El orquestador sigue escribiendo la misma sesión, ahora con `capacidad="armar"`, que es además el valor por omisión
  de la base. Lo prueba `tests/unit/test_asistente_orquestador.py::test_el_mismo_guion_dos_veces_deja_el_mismo_registro_en_el_mismo_orden`.

**Fuera de los congelados, en T3:**
- `asistente/registro.py`: `CapacidadIA`, la columna `ia_sesiones.capacidad` y el argumento obligatorio de `iniciar`.
- La migración `migraciones/caso/versions/caso_0030_ia_capacidad.py`. La especificación la llamaba
  `caso_0025_ia_capacidad`; la nota del 2026-12-12 en su §3.4 da el nombre real.
- Las pruebas.

## T5 (RF-227): el validador puro y la tabla de monedas

**Uniones previas (2026-12-12).** T5 usa `cifras_en` de T1 y el esquema de T4, que aún no están en `main`. Se unieron
al carril con `git merge --no-ff`, sin conflictos:
- `origin/feature/capacidad-a-t1` (PR #234), en `35343609`;
- `origin/feature/capacidad-a-t4` (PR #236), en `4c1d6b50`.

Al fusionar el carril, los PR #234 y #236 quedan contenidos en él.

| Tarea | Commit | Archivo congelado | Por qué | Diff mínimo |
|---|---|---|---|---|
| T5 (RF-227) | `3f05ad06` | `asistente/validacion.py` | Las cuatro causas nuevas de la §3.6, en el catálogo cerrado `Causa` | +4 líneas (52-55) al final de `Causa`. No cambia `_rechazar_pydantic` ni ninguna capa de «armar» |

Diff literal de T5 en el congelado:

```diff
--- a/asistente/validacion.py
+++ b/asistente/validacion.py
@@ -49,6 +49,10 @@ class Causa(StrEnum):
     NUMERO_AUSENTE_DE_LA_CITA = "numero_ausente_de_la_cita"
     FILA_NO_CONSTRUIBLE = "fila_no_construible"
     NOTAS_CON_MONTOS = "notas_con_montos"
+    PRECIO_NO_POSITIVO = "precio_no_positivo"
+    MONEDA_SIN_CITA = "moneda_sin_cita"
+    MONEDA_CONTRADICE_LA_CITA = "moneda_contradice_la_cita"
+    LINEA_REPETIDA = "linea_repetida"
```

**Lo que el árbitro tiene que comprobar en T5:**
- Ningún camino de «armar con IA» ni del auditor produce las causas nuevas. Solo las produce
  `asistente/cotizaciones/validacion.py`, y el esquema de T4 las nombra en sus errores.
- `validar_llamada` y `_rechazar_pydantic` no cambian. El validador de A traduce aparte los errores del esquema que
  ya traen el nombre de su causa, en `_rechazo_del_esquema`.

**Fuera de los congelados, en T5:**
- `asistente/cotizaciones/validacion.py`, con `validar_lectura`, y `asistente/cotizaciones/monedas.py`, con `MARCAS` y
  `monedas_en`.
- Los guiones de `tests/fixtures/asistente/grabaciones/cotizaciones/`. Dos de ellos van con su texto construido:
  `orden_inyectada.txt` y `miles_con_espacio.txt`.
- Las pruebas `tests/unit/test_asistente_cotizaciones_validacion.py` y
  `tests/unit/test_asistente_cotizaciones_monedas.py`. El ERS las llamaba `test_cotizaciones_validacion.py`; se
  siguió el nombre que eligió T4, `test_asistente_cotizaciones_esquema.py`.
- Las notas fechadas de la §3.6: la defensa de «miles con espacio», la línea recortada y la firma.

### T5, correcciones de seguridad (2026-12-13)

La revisión de seguridad de T5 aprobó con cinco observaciones, H1 a H5. Las cinco se corrigieron con TDD en el
módulo nuevo:
- rojo: `bc4a4e42`;
- verde: `bf4927d2`.

| Tarea | Commit | Archivo congelado | Por qué | Diff mínimo |
|---|---|---|---|---|
| T5, correcciones de seguridad | `bf4927d2` | ninguno | Las correcciones viven en `asistente/cotizaciones/` (`validacion.py`, `monedas.py` y `esquema.py`, que no son del congelado) | `asistente/validacion.py` no cambia después de `3f05ad06` |

Las reglas nuevas están en la nota del 2026-12-13 de la §3.6:
- la cita es un renglón;
- la cita del precio y la de la tasa traen una palabra de contexto;
- se quitan los caracteres `Cf`;
- el apóstrofo es separador de miles;
- el texto propio tiene un tope de 20.000 caracteres;
- se revisan como mucho 16 apariciones de cada cita;
- el motivo tiene un tope de 200 caracteres;
- los guiones y signos menos de Unicode se escriben «-», y una cita no empieza entre el signo y su cifra
  (rojo `44087ecc`, verde `f1e68a87`; tampoco toca el congelado).

## T6 (RNF-33): los adjuntos en el puerto y la preparación del envío, con D2

**D2, decidida por Eugenio el 2026-12-12: «No, hasta tener facturación».** El proyecto de Google solo tiene capa
gratuita, y en ella Google puede usar lo que recibe. Por omisión, ninguna cotización de la empresa sale a un proveedor
que envía fuera del equipo, y Gemini se usa solo con casos construidos (la medición).
- **Dónde vive.** En una sola constante: `D2_VIGENTE: Final[D2] = D2.NO`, en `asistente/cotizaciones/envio.py`.
  `preparar_envio` la toma como valor por omisión de `d2`.
- **Cómo se cambia.** Se cambia esa línea a `D2.SOLO_TEXTO`, con su acta en la §3.10, cuando haya proyecto con
  facturación y la empresa lo autorice.
- **Por qué no va en `ia_config.json`.** Es una decisión de privacidad con acta, no un ajuste de Administración.
- La nota del 2026-12-13 de la §3.10 de la especificación lo anota.

| Tarea | Commit | Archivo congelado | Por qué | Diff mínimo |
|---|---|---|---|---|
| T6 (RNF-33) | `44140fcd` | `asistente/proveedores/base.py` | El puerto lleva adjuntos (§3.10) | +6 líneas: `Adjunto`; +1 línea: `Mensaje.adjuntos = ()`, **al final**, para que las llamadas posicionales de hoy (`orquestador.py`, `explicar_riesgo.py`) no cambien; +1 línea: `admite_adjuntos: bool` en `ProveedorIA` |
| T6 (RNF-33) | `44140fcd` | `asistente/proveedores/claude.py` | Cambia el puerto: cada adaptador declara `admite_adjuntos` | +1 línea: `admite_adjuntos = False` (el adaptador de hoy no envía adjuntos) |
| T6 (RNF-33) | `44140fcd` | `asistente/proveedores/ollama_local.py` | Lo mismo | +1 línea: `admite_adjuntos = False` |
| T6 (RNF-33) | `44140fcd` | `asistente/privacidad.py` | La lista blanca nombra la excepción de las cotizaciones (§3.10, punto 4) | Solo el docstring (líneas 3-8). El código no cambia: `contiene_secreto` se usa tal cual |

Diff literal de T6 en los congelados:

```diff
--- a/asistente/privacidad.py
+++ b/asistente/privacidad.py
@@ -1,8 +1,11 @@
 * Lista blanca: ids, geometria, codigos, descripciones, unidades y cantidades. Nunca precios,
-  montos, totales, APU, curva, punto de equilibrio, cotizaciones, nombres de proyecto, de empresa,
-  de usuarios ni archivos; el campo `impacto` de un hallazgo tampoco.
+  montos, totales, APU, curva, punto de equilibrio, nombres de proyecto, de empresa, de usuarios
+  ni archivos; el campo `impacto` de un hallazgo tampoco.
+* Cotizaciones (capacidad A, §3.10, RNF-33): solo la cotizacion del proveedor, solo si D2 lo
+  permite (`D2_VIGENTE`, en `asistente/cotizaciones/envio.py`; hoy «No»: no sale del equipo), sin
+  secretos y con los nombres conocidos reemplazados (`preparar_envio`).
--- a/asistente/proveedores/base.py
+++ b/asistente/proveedores/base.py
@@ -63,6 +63,12 @@ class ResultadoHerramienta:
+@dataclass(frozen=True, slots=True)
+class Adjunto:
+    tipo: Literal["application/pdf", "image/png", "image/jpeg"]
+    datos: bytes
+
+
 @dataclass(frozen=True, slots=True)
 class Mensaje:
@@ -70,6 +76,7 @@ class Mensaje:
     crudo: object | None = None
+    adjuntos: tuple[Adjunto, ...] = ()
@@ -112,6 +119,7 @@ class ProveedorIA(Protocol):
     envia_fuera_del_equipo: bool
+    admite_adjuntos: bool
--- a/asistente/proveedores/claude.py
+++ b/asistente/proveedores/claude.py
@@ -139,6 +139,7 @@ class ProveedorClaude:
     envia_fuera_del_equipo = True
+    admite_adjuntos = False
--- a/asistente/proveedores/ollama_local.py
+++ b/asistente/proveedores/ollama_local.py
@@ -86,6 +86,7 @@ class ProveedorOllama:
     nombre = "ollama"
+    admite_adjuntos = False
```

**Lo que el árbitro tiene que comprobar en T6:**
- Ningún camino de «armar con IA» ni del auditor construye un `Mensaje` con adjuntos, ni lee `admite_adjuntos`. Lo usa
  solo `asistente/cotizaciones/envio.py`.
- `Mensaje` sigue igual para las llamadas posicionales, porque el campo nuevo va al final y su valor por omisión es `()`.
- `claude.py` y `ollama_local.py` no cambian su conversación con el modelo: solo declaran `False`.

**Fuera de los congelados, en T6:**
- `asistente/cotizaciones/envio.py`, con `D2`, `D2_VIGENTE`, `NombresConocidos`, `EnvioNegado`,
  `MotivoDeNoEnvio` y `preparar_envio`. Es pura, y sus pasos son:
  1. sanea el texto;
  2. un secreto lo niega (`SECRETO`, 422 en T9);
  3. reemplaza los nombres conocidos por `<empresa>`, `<obra>` y `<usuario>`;
  4. aplica la tabla de D2 (`DESTINO_NO_AUTORIZADO`);
  5. un adjunto solo va a un proveedor que los admite (`PROVEEDOR_SIN_ADJUNTOS`).
- `asistente/proveedores/guionado.py`: recibe `admite_adjuntos` al construirse, y por omisión es `False`.
- `asistente/cotizaciones/validacion.py`: `_saneado` pasa a ser pública, como `saneado`. Así el envío y el validador
  sanean igual, y un U+200B o un guion de Unicode no esconden un nombre ni un `sk-ant-`.
- Las pruebas:
  - `tests/unit/test_asistente_cotizaciones_envio.py` (rojo `a9bedfcb`). El ERS la llamaba
    `test_cotizaciones_envio.py`; se siguió el nombre de T4 y T5;
  - `test_cada_proveedor_declara_si_admite_adjuntos`, en `tests/unit/test_asistente_proveedores.py`.

### T6, correcciones de seguridad (2026-12-13)

La revisión de seguridad de T6 aprobó con observaciones (H1 a H5). Se corrigieron con TDD, con la entrada del guion de
ataque del revisor:
- rojo: `1cc35817`;
- verde de H3: `fc96f6d6`;
- verde de H1 y H2: `6451d73c`;
- verde de H5: `69f60b53`.

H4, la ruta de la medición con casos construidos, no se implementa en T6. Su diseño está en la nota del 2026-12-13 de
la §3.13 y se construye en T11 y T12.

**La unión del PR #232** (`origin/feature/pulido-antes-de-gemini`) entró en `efe009c1`, con `git merge --no-ff` y sin
conflictos de texto. La pidió H3, por su tabla `seguridad/formatos_de_clave.py`. Pero **su CI no estaba en verde**:
`pruebas` fallaba en ubuntu y en windows 1/4, 3/4 y 4/4. La unión trajo al carril cuatro pruebas en rojo:
- `tests/unit/test_arquitectura_asistente.py::test_asistente_solo_importa_seguridad_secretos_de_seguridad[asistente/clave.py]`.
  Se corrigió en `fc96f6d6`: `asistente` puede importar `seguridad.formatos_de_clave`, la capa más baja según su propio
  docstring, y H3 también lo necesita.
- Tres pruebas de los 503 de la base, del trabajo A6 del mismo PR. Fallan también en la CI del PR y no son de T6, así
  que no se tocaron:
  - `tests/unit/test_api_admin.py::test_respaldar_con_error_de_base_da_503_y_no_422`;
  - `tests/unit/test_api_casos.py::test_un_caso_que_no_se_puede_preparar_da_503_y_no_queda_elegido`;
  - `tests/integration/test_api_preparar_base.py::test_una_base_mas_nueva_responde_503_y_no_se_toca`.
  Se arreglan en el PR #232, y su arreglo llega al carril con una nueva unión.

Se intentó deshacer la unión, que aún no estaba subida, para traer solo los commits de A2. El guardián de órdenes
destructivas no dejó correr `git reset --hard` (se reintentó y no se esquivó), así que la unión quedó, como pedía el
encargo.

| Tarea | Commit | Archivo congelado | Por qué | Diff mínimo |
|---|---|---|---|---|
| T6, seguridad (H3) | `fc96f6d6`, `6451d73c` | `asistente/privacidad.py` | `contiene_secreto` delega en la tabla única; desaparece `MARCAS_DE_SECRETO` | 1 importación; −1 constante; el cuerpo de `contiene_secreto` (2 líneas) y una línea del docstring |
| T6, seguridad (H5) | `69f60b53` | `asistente/proveedores/ollama_local.py` | El rebinding de DNS: el cliente se conecta a la IP de bucle local ya comprobada | `direccion_de_bucle_local` (sale de `es_bucle_local`, que la usa), `con_direccion` y `_destino`; el cliente y `_version_del_servicio` usan `_destino()` |

Fuera de los congelados:
- `asistente/cotizaciones/envio.py`: la `preparar_envio` pública ya no recibe `d2`; están `_preparar_envio` y
  `puede_leer_cotizaciones`, y el texto pasa a NFC.
- `asistente/fabrica.py`: la capacidad es obligatoria, y con «cotizaciones» la fábrica devuelve `NO_AUTORIZADO`.
- `asistente/instalacion.py`: pasa `capacidad=ARMAR`.
- `seguridad/formatos_de_clave.py`: tiene el formato `AQ.`.
- Las pruebas.

Diff literal de las correcciones en los congelados:

```diff
--- a/asistente/privacidad.py
+++ b/asistente/privacidad.py
@@ -10,7 +10,8 @@
-* Una respuesta del usuario con `sk-ant-` o `-----BEGIN` no se envia ni se registra.
+* Una respuesta del usuario con un secreto de `seguridad/formatos_de_clave.py` no se envia ni se
+  registra.
@@ -25,13 +26,13 @@
 from core.verification.informe import InformeAuditoria
+from seguridad import formatos_de_clave
@@
-MARCAS_DE_SECRETO = ("sk-ant-", "-----BEGIN")
@@ -74,7 +75,8 @@
 def contiene_secreto(texto: str) -> bool:
-    return any(marca in texto for marca in MARCAS_DE_SECRETO)
+    """Un secreto de la tabla de `seguridad/formatos_de_clave.py`, tambien partido por blancos."""
+    return formatos_de_clave.contiene(texto) or formatos_de_clave.contiene("".join(texto.split()))
--- a/asistente/proveedores/ollama_local.py
+++ b/asistente/proveedores/ollama_local.py
@@ -38,19 +38,35 @@
-def es_bucle_local(url: str, resolver: Resolvedor = socket.getaddrinfo) -> bool:
-    """True solo si TODAS las IP a las que resuelve el anfitrion son de bucle local."""
+def direccion_de_bucle_local(url: str, resolver: Resolvedor = socket.getaddrinfo) -> str | None:
+    """Una IP de bucle local del anfitrion si TODAS las que resuelve lo son; si no, `None`."""
     nombre = _anfitrion(url)
     if not nombre:
-        return False
+        return None
     try:
-        direcciones = {info[4][0].split("%", 1)[0] for info in resolver(nombre, None)}
+        direcciones = sorted({info[4][0].split("%", 1)[0] for info in resolver(nombre, None)})
     except OSError:
-        return False
+        return None
     try:
-        return bool(direcciones) and all(ipaddress.ip_address(d).is_loopback for d in direcciones)
+        locales = bool(direcciones) and all(
+            ipaddress.ip_address(d).is_loopback for d in direcciones
+        )
     except ValueError:
-        return False
+        return None
+    return direcciones[0] if locales else None
+
+
+def es_bucle_local(url: str, resolver: Resolvedor = socket.getaddrinfo) -> bool:
+    """True solo si TODAS las IP a las que resuelve el anfitrion son de bucle local."""
+    return direccion_de_bucle_local(url, resolver) is not None
+
+
+def con_direccion(url: str, ip: str) -> str:
+    """`url` con el nombre del anfitrion cambiado por la IP ya comprobada (H5: rebinding de DNS)."""
+    partes = urlparse(url if "//" in url else f"http://{url}")
+    anfitrion = f"[{ip}]" if ":" in ip else ip
+    puerto = f":{partes.port}" if partes.port else ""
+    return partes._replace(netloc=f"{anfitrion}{puerto}").geturl()
@@ -105,7 +121,10 @@ class ProveedorOllama:
-        self._local = es_bucle_local(anfitrion, resolver)
+        #: La IP de bucle local comprobada UNA vez: el cliente se conecta a ella y no vuelve a
+        #: resolver el nombre, que podria apuntar fuera del equipo despues (rebinding de DNS).
+        self._direccion = direccion_de_bucle_local(anfitrion, resolver)
+        self._local = self._direccion is not None
@@ -117,11 +136,17 @@ class ProveedorOllama:
+    def _destino(self) -> str:
+        """A donde se conecta de verdad: la IP comprobada si es local; si no, el anfitrion."""
+        if self._direccion is None:
+            return self._anfitrion
+        return con_direccion(self._anfitrion, self._direccion)
+
@@
-            self._cliente = ollama.Client(host=self._anfitrion)
+            self._cliente = ollama.Client(host=self._destino())
@@ -146,7 +171,8 @@ class ProveedorOllama:
-        base = self._anfitrion if "//" in self._anfitrion else f"http://{self._anfitrion}"
+        destino = self._destino()
+        base = destino if "//" in destino else f"http://{destino}"
```

**Lo que el árbitro tiene que comprobar en estas correcciones:**
- **`contiene_secreto` también la usa «armar»** (`orquestador.py:313`, sobre la respuesta del usuario). Ahora detecta
  más: `AIza`, `AQ.`, `x-goog-api-key` y claves partidas por blancos. Hay que confirmar que ningún texto del banco
  del experimento cae en la tabla nueva. Un «sk-ant-» suelto, sin nada detrás, ya no es secreto, como decide la tabla
  del PR #232.
- **`es_bucle_local` da el mismo resultado que antes en toda la tabla de RNF-18 (a)**
  (`test_el_bucle_local_se_decide_por_la_ip_resuelta_y_no_por_el_nombre`).

## T7 (RF-226, RF-231, RNF-32): el servicio de lectura, el gasto del mes y la cota única

Rojo y verde, en orden:
- la cota, la forma de `precios_ia.json` y los dos motivos: rojo `33b066c7`, verde `08da882d`;
- `gasto_del_mes`: rojo `1d89df41`, verde `97e7fb05`;
- el diff de `orquestador.py` se achica a `MotivoFin`: `7362af21`;
- el servicio: rojo `f92f9534`, verde `0b1ff7eb`.

| Tarea | Commit | Archivo congelado | Por qué | Diff mínimo |
|---|---|---|---|---|
| T7 | `08da882d`, `7362af21` | `asistente/orquestador.py` | Los dos motivos nuevos de la §3.3 | +3 líneas al final de `MotivoFin`. `MENSAJES` no cambia: «armar» no produce esos motivos y el mensaje lo da el servicio de A |
| T7 | `08da882d` | `asistente/proveedores/base.py` | Las piezas puras de la cota (diseño de la corrida, §5 y §6) | +2 importaciones (`base64`, `json`); `Tarifa.cota`; `a_json`, mudada de `privacidad.py`; `_mensaje_plano` y `fichas_de_entrada_cota`, al final |
| T7 | `08da882d` | `asistente/privacidad.py` | `a_json` es una sola y vive en `base.py` | −`import json`; −`a_json` (4 líneas); +1 importación: `from asistente.proveedores.base import a_json`. `privacidad.a_json` sigue existiendo (es la misma función) |
| T7 | `08da882d` | `asistente/tarifas.py` | La forma nueva de `precios_ia.json` (diseño de la corrida, §2) | `cargar_precios`, `PrecioDeModelo` y `TarifaInvalida`; `cargar_tarifas` sale de `cargar_precios`; `fecha_de_los_precios(modelo)` recibe el modelo. `tarifa_de` no cambia de firma |
| T7 | `08da882d` | `asistente/precios_ia.json` | Fecha y fuente por modelo; los cuatro campos en cada modelo | Los mismos valores, dentro de `{"modelos": {m: {fecha_verificacion, fuente, usd_por_millon_de_fichas}}}` |

Diff literal de T7 en los congelados (`git diff 62a780ae`):

```diff
--- a/asistente/orquestador.py
+++ b/asistente/orquestador.py
@@ -71,6 +71,9 @@ class MotivoFin(StrEnum):
     CANCELADO = "cancelado"
     ERROR_DE_PROVEEDOR = "error_de_proveedor"
     ESPERANDO_RESPUESTA = "esperando_respuesta"
+    #: De la lectura de cotizaciones (capacidad A, §3.3); «armar» no los produce.
+    TOPE_DE_TIEMPO = "tope_de_tiempo"
+    ESQUEMA_INVALIDO = "esquema_invalido"
--- a/asistente/privacidad.py
+++ b/asistente/privacidad.py
@@ -17,7 +17,6 @@
-import json
 import unicodedata
@@ -25,6 +24,7 @@ from decimal import Decimal
 from asistente.catalogo import PartidaVista
+from asistente.proveedores.base import a_json
 from core.verification.informe import InformeAuditoria
@@ -66,10 +66,6 @@ def delimitar(contenido: str) -> str:
-def a_json(datos: object) -> str:
-    return json.dumps(datos, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
-
-
--- a/asistente/proveedores/base.py
+++ b/asistente/proveedores/base.py
@@ -8,6 +8,8 @@
 from __future__ import annotations
 
+import base64
+import json
 from collections.abc import Mapping, Sequence
@@ -48,6 +50,18 @@ class Tarifa:
         return total / Decimal(1_000_000)
 
+    def cota(self, fichas_entrada: int, tope_salida: int) -> Decimal:
+        """El costo maximo de una peticion, ANTES de enviarla (diseno de la corrida, §5): toda la
+        entrada a precio de entrada (sin cache, lo mas caro) y la salida hasta su tope."""
+        if fichas_entrada < 0 or tope_salida < 0:
+            raise ValueError("la cota no admite fichas negativas")
+        return (fichas_entrada * self.entrada + tope_salida * self.salida) / Decimal(1_000_000)
+
+
+def a_json(datos: object) -> str:
+    """El JSON unico del asistente: claves ordenadas, sin espacios y sin escapar las tildes."""
+    return json.dumps(datos, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
+
@@ -129,3 +143,42 @@ class ProveedorIA(Protocol):
     ) -> Turno: ...
+
+
+def _mensaje_plano(mensaje: Mensaje) -> dict[str, object]:
+    return {
+        "rol": mensaje.rol,
+        "texto": mensaje.texto,
+        "llamadas": [
+            {"id": c.id, "nombre": c.nombre, "argumentos": dict(c.argumentos)}
+            for c in mensaje.llamadas
+        ],
+        "resultados": [
+            {"llamada_id": r.llamada_id, "contenido": r.contenido, "es_error": r.es_error}
+            for r in mensaje.resultados
+        ],
+    }
+
+
+def fichas_de_entrada_cota(
+    sistema: str,
+    mensajes: Sequence[Mensaje],
+    herramientas: Sequence[EsquemaHerramienta],
+    esquema_salida: Mapping[str, object] | None = None,
+) -> int:
+    """(…) los bytes UTF-8 de `a_json` de todo lo que se envia, mas los bytes en base64 de cada
+    adjunto. `crudo` no cuenta (…). La cuenta fija por imagen o pagina la agrega T12 [verificar]."""
+    enviado = {
+        "sistema": sistema,
+        "mensajes": [_mensaje_plano(m) for m in mensajes],
+        "herramientas": [
+            {"nombre": h.nombre, "descripcion": h.descripcion, "esquema": dict(h.esquema)}
+            for h in herramientas
+        ],
+        "esquema_salida": None if esquema_salida is None else dict(esquema_salida),
+    }
+    adjuntos = sum(len(base64.b64encode(a.datos)) for m in mensajes for a in m.adjuntos)
+    return len(a_json(enviado).encode("utf-8")) + adjuntos
--- a/asistente/tarifas.py
+++ b/asistente/tarifas.py
 (docstring nuevo con la forma de precios_ia.json)
-from decimal import Decimal
+from dataclasses import dataclass
+from datetime import date
+from decimal import Decimal, InvalidOperation
+LOCAL = "local"
+CAMPOS = ("entrada", "salida", "cache_lectura", "cache_escritura")
+_NUNCA_CERO_EN_LA_NUBE = ("entrada", "salida", "cache_lectura")
+class TarifaInvalida(ValueError): ...
+class PrecioDeModelo: tarifa, fecha, fuente
+def _cifra(modelo, campo, valor) -> Decimal: cifra finita >= 0; en la nube, entrada, salida y
+    cache_lectura > 0
+def _tarifa(modelo, precios) -> Tarifa: exactamente los cuatro CAMPOS
+def _precio(modelo, datos) -> PrecioDeModelo: fecha AAAA-MM-DD y fuente no vacia
+def cargar_precios(ruta=RUTA_PRECIOS) -> dict[str, PrecioDeModelo]
 def cargar_tarifas(ruta: Path = RUTA_PRECIOS) -> dict[str, Tarifa]:
-    datos = json.loads(ruta.read_text(encoding="utf-8"))["usd_por_millon_de_fichas"]
-    return {
-        modelo: Tarifa(**{campo: Decimal(valor) for campo, valor in precios.items()})
-        for modelo, precios in datos.items()
-    }
+    return {modelo: precio.tarifa for modelo, precio in cargar_precios(ruta).items()}
-def fecha_de_los_precios(ruta: Path = RUTA_PRECIOS) -> str:
-    return json.loads(ruta.read_text(encoding="utf-8"))["fecha_verificacion"]
+def fecha_de_los_precios(modelo: str, ruta: Path = RUTA_PRECIOS) -> str:
+    return cargar_precios(ruta)[modelo].fecha.isoformat()
 def tarifa_de(modelo: str, *, local: bool = False) -> Tarifa:
-    return cargar_tarifas()["local" if local else modelo]
+    return cargar_tarifas()[LOCAL if local else modelo]
--- a/asistente/precios_ia.json
+++ b/asistente/precios_ia.json
 {
-  "fecha_verificacion": "2026-10-12",
-  "fuente": "https://platform.claude.com/docs/en/about-claude/pricing (…)",
-  "usd_por_millon_de_fichas": {
+  "modelos": {
     "claude-opus-5-5": {
-      "entrada": "4.00", (…los cuatro campos…)
+      "fecha_verificacion": "2026-10-12",
+      "fuente": "https://platform.claude.com/docs/en/about-claude/pricing (…)",
+      "usd_por_millon_de_fichas": {"entrada": "4.00", "salida": "20.00",
+                                    "cache_lectura": "0.20", "cache_escritura": "5.00"}
     },
     "local": {
-      "entrada": "0", (…los cuatro en cero…)
+      "fecha_verificacion": "2026-10-12",
+      "fuente": "Sin costo por ficha: el modelo corre en este equipo y se registran el tiempo y el equipo (S4 §8.4)",
+      "usd_por_millon_de_fichas": {"entrada": "0", "salida": "0",
+                                    "cache_lectura": "0", "cache_escritura": "0"}
     }
   }
 }
```

El diff completo de `tarifas.py` y de `precios_ia.json` sale con `git diff 62a780ae -- asistente/tarifas.py
asistente/precios_ia.json`. Arriba se resume lo que no cambia de lógica (docstrings y formato).

**Lo que el árbitro tiene que comprobar en T7:**
- **«Armar» carga sus tarifas igual.** `tarifa_de("claude-opus-5-5")` y `tarifa_de(…, local=True)` dan los mismos
  valores que antes (`tests/unit/test_asistente_tarifas.py::test_armar_sigue_cargando_sus_tarifas_igual`).
  `scripts/evaluar_asistente.py` y `scripts/_experimento.py`, del auditor, solo usan `tarifa_de`, que no cambió de
  firma. `fecha_de_los_precios` ahora pide el modelo; solo la usaban dos pruebas.
- **`a_json` da la misma cadena.** El cuerpo no cambió de una letra; `privacidad.a_json is base.a_json`. El registro
  (`registro._json`, que no es del congelado) usa la misma.
- **Los dos motivos nuevos** no los produce «armar» ni el auditor: solo `asistente/cotizaciones/servicio.py`.
- `Tarifa.cota` y `fichas_de_entrada_cota` no las llama ningún camino de «armar».

**Fuera de los congelados, en T7:**
- `asistente/cotizaciones/servicio.py`: `leer_cotizacion`, `Documento`, `TopesDeLectura`, `LecturaNegada`,
  `ResultadoLectura`, `estado_de` y `nombres_conocidos`.
- `asistente/cotizaciones/instrucciones.txt`: las instrucciones al modelo, en su archivo propio. Es un borrador; se
  afinan en el peldaño 1 (T12) y su huella va al manifiesto (T11). Su SHA-256 ya va en `ia_sesiones.pedido`.
- `asistente/cotizaciones/esquema.py`: `esquema_de_la_herramienta`. La envoltura valida `lineas` sin tipar, pero el
  modelo tiene que ver los campos de la línea, así que el esquema que viaja apunta cada elemento a
  `LineaDeCotizacion`.
- `asistente/gasto.py`: `gasto_del_mes` y `gasto_de_la_base`. Usa `operacion.respaldo.abrir_solo_lectura` y
  `tablas_de`, y `operacion.base_datos.listar_casos`; la arista `asistente -> operacion` ya estaba en la matriz.
- `asistente/registro.py`: `_json` desaparece y se usa `a_json` de `base.py`.
- Las pruebas: `test_asistente_cota_de_costo.py`, `test_asistente_tarifas.py`, `test_asistente_gasto.py`,
  `test_asistente_cotizaciones_servicio.py`, dos pruebas en `test_asistente_cotizaciones_esquema.py` y una en
  `test_asistente_orquestador.py`. Se ajustaron `test_config_ia.py`, `test_asistente_claude.py` y
  `test_asistente_proveedores.py` a la forma nueva. El ERS llama a las del servicio `test_cotizaciones_servicio.py`;
  se siguió el nombre de T4 a T6.

**Decisiones de T7, con su porqué:**
1. **La cotización va entre los delimitadores de `privacidad.delimitar`.** Es la defensa que la §3.6 declara contra
   la orden inyectada (R1). Se valida contra el texto de dentro (`Mensaje.texto` de `preparar_envio`: saneado, en
   NFC y con los nombres reemplazados), no contra el envoltorio: los renglones de las marcas no tienen cifras, y el
   escape de «<<<» no toca un precio.
2. **El tope de 20.000 caracteres se aplica dos veces antes de enviar:** al recibir y después de reemplazar los
   nombres. «Ana» pasa a «<usuario>» y el texto crece; sin la segunda, el validador rechazaría la lectura entera
   después de pagarla.
3. **El tope de tiempo lo decide el servicio con su reloj** (90 s o más), sobre el `ErrorDeProveedor` del adaptador.
   No se crea una subclase en `base.py`: el diff del congelado queda más chico. Un turno que vuelve pasado el tope se
   registra, porque se pagó, y no propone nada.
4. **El tope mensual se cumple «al llegar»** (RNF-32): con lo gastado en 5 USD o más, 503. No se le suma la cota de
   la lectura. Lo gastado lo calcula el llamador con `gasto_del_mes`: el servicio no lee el disco.
5. **`ia_llamadas`:** `resultado` es `propuesta` o `rechazo`, como manda la §3.4, y `motivo` es la causa. En
   `respuesta` va el id de la propuesta o el detalle del rechazo, para que `GET /v1/cotizaciones/lecturas/{id}` (T9)
   arme la respuesta desde el registro. **Se agrega `resultado = "ilegible"`**, una fila por ilegible, por la misma
   razón; la §3.4 no lo nombraba.
6. **La envoltura fuera del esquema** deja una sola fila: la llamada ajena con su nombre (hasta 40 caracteres) y sus
   argumentos, o, si llegaron varias, `{"llamadas": [nombres]}`.
7. **Con `FinTurno.LIMITE` no hay propuestas,** como en «armar» (9j) y en la tabla de la §3.6 («sin propuestas»).
8. **Una negativa nueva: `documento_vacio`.** Un texto de solo blancos no se envía: sería una llamada pagada para nada.
9. **`precios_ia.json`:** en la nube, `entrada`, `salida` y `cache_lectura` no van en cero; **`cache_escritura` sí
   puede ser cero**, escrito a propósito, porque la caché implícita de Gemini no la cobra [verificar en T12]. Los
   cuatro campos son obligatorios en todo modelo: ninguno queda gratis por omisión. `Tarifa` conserva sus valores
   por omisión (cambiarlos tocaría más el congelado); el que los exige es el cargador.
10. **`fichas_de_entrada_cota` no cuenta `crudo`** (solo lo reenvía «armar», que no usa la cota) y cuenta cada
    adjunto por sus bytes en base64. La cuenta fija por imagen o página que publique el proveedor la suma T12.
11. **Los nombres conocidos:** el nombre de la empresa propia y el de cada usuario, de `instalacion.db`, y el de cada
    obra (`proyecto.nombre`) del caso. Se leen con SQL de texto, porque `asistente` no puede importar
    `seguridad.modelo` (`test_arquitectura_asistente.py`). El `login` de los usuarios no se reemplaza: es corto y
    rompería palabras comunes sin proteger mucho.
12. **`ia_sesiones.pedido`** lleva también la huella de las instrucciones (`instrucciones`), para saber con cuáles se
    leyó. **`topes`** lleva los de la §3.11, sin la cota.

**Diferido a T8-T12:**
- **T8:** aceptar, editar y rechazar (`decidir_con_conteo`).
- **T9:**
  - la ruta arma el `Documento`: extrae la capa de texto del PDF con `pdfplumber` y cuenta sus páginas;
  - traduce `LecturaNegada` a 422 (o a 503 con `tope_mensual`) y `categoria` a la del 503;
  - arma `GET …/lecturas/{id}` desde el registro;
  - calcula lo gastado con `gasto_del_mes(hoy, entorno=…)`;
  - pasa a la frontera de errores la excepción del proveedor que no sea `ErrorDeProveedor`: hoy deja la sesión
    abierta, sin `motivo_fin`, como en «armar».
- **T11:** la huella de `instrucciones.txt` en el manifiesto; `ExtractorIA` puede leer el registro con `volcado`.
- **T12:**
  - el adaptador real recibe los 90 s y las 4.096 fichas al construirse;
  - la cuenta fija por imagen o página en `fichas_de_entrada_cota`;
  - las tarifas de Gemini (normal y `:lotes`) con su fecha y su fuente;
  - afinar `instrucciones.txt` en el peldaño 1.
- **Cierre del carril:** el ERS (RNF-32) nombra `tests/unit/test_cotizaciones_servicio.py`; el archivo real es
  `tests/unit/test_asistente_cotizaciones_servicio.py`.

### T7, correcciones de la revisión (2026-12-13)

La revisión de T7 aprobó con observaciones. Se corrigieron con TDD, con el escenario del revisor:
- rojo: `258896a7`;
- verde de H2 y de la clave «modelos»: `7f062945`;
- verde de H4: `c6376287`;
- verde de H1 y H5: `3742671d`.

Qué se corrigió:
- **H1, se pagaba una lectura vacía.** `Documento.de_texto("​​​")` y un PDF con `texto="  "` o `texto=""` llegaban
  al proveedor. El vacío se mira ahora sobre el texto que se enviaría, ya saneado, para el texto y para el PDF con
  capa de texto (`documento_vacio`, 422). La comprobación de antes, sobre el texto recibido, se quitó, porque esta la
  cubre.
- **H2, la cota con caché.** `claude.py` marca bloques con `cache_control`, que se cobran como escritura de caché
  (5 USD por millón en Opus, más que los 4 de la entrada). La cota cobra ahora cada ficha de entrada a
  `max(entrada, cache_escritura)`: `OPUS.cota(10 000, 4 096)` = 10.000·5/10⁶ + 4.096·20/10⁶ = **0,13192**. La
  prueba decía que la caché no entraba porque «lo más caro» era no leerla; eso era falso con escritura.
- **H4, `-wal` y `-shm` en una base WAL.** `mode=ro` sobre `instalacion.db` en WAL y cerrada creaba los dos archivos.
  Ahora, si la cabecera dice WAL y no hay `-wal`, se abre con `immutable=1`; si hay `-wal` (un escritor vivo), con
  `mode=ro`, que lee lo confirmado sin crear nada. El riesgo residual está en el docstring de `_abrir`: un escritor
  que abra la base y haga un punto de control justo durante la lectura. Entonces la suma sale con lo de un instante
  antes, o falla como base dañada (un error, no un cero). `respaldo.abrir_solo_lectura` no cambia: la copia de
  respaldo necesita los cerrojos.
- **H5, una excepción que no es `ErrorDeProveedor`.** Con la sesión abierta, cualquier excepción (del adaptador, del
  validador o al registrar) la cierra como `error_de_proveedor` y se relanza. El costo del turno, si ya se escribió,
  queda.
- **H6, las bases de prueba.** Las de `test_asistente_gasto.py` y las del servicio se copian ahora de plantillas
  migradas con Alembic (`aplicar_revisiones`, una vez por módulo), no de `create_all` ni de `crear_esquema_ia`.
  `instalacion.db` todavía no tiene tablas `ia_*`, porque las agrega la migración de B. Hasta entonces su plantilla
  se migra con Alembic y se le agrega `METADATA_IA` con `crear_esquema_ia`.
- **Menor.** `precios_ia.json` sin «modelos», o que no es un objeto, da `TarifaInvalida` y no `KeyError`.
- **H3, no se implementa en T7.** Queda en la fila de T12 de la especificación, con fecha 2026-12-13. El adaptador
  real aplica como máximo de salida el mismo número que `TOPES.fichas_de_salida` (4.096), con una prueba de contrato.
  El servicio registra si `uso.salida` de un turno lo excede.

| Tarea | Commit | Archivo congelado | Por qué | Diff mínimo |
|---|---|---|---|---|
| T7, revisión (H2) | `7f062945` | `asistente/proveedores/base.py` | La cota cobra la entrada a lo más caro entre la entrada y la escritura de caché | El docstring de `Tarifa.cota` (3 líneas) y 2 líneas de su cuerpo |
| T7, revisión (menor) | `7f062945` y `7c454777` | `asistente/tarifas.py` | Sin «modelos», `TarifaInvalida` | +3 líneas en `cargar_precios` |

Diff literal:

```diff
--- a/asistente/proveedores/base.py
+++ b/asistente/proveedores/base.py
@@ -51,11 +51,13 @@ class Tarifa:
     def cota(self, fichas_entrada: int, tope_salida: int) -> Decimal:
-        """El costo maximo de una peticion, ANTES de enviarla (diseno de la corrida, §5): toda la
-        entrada a precio de entrada (sin cache, lo mas caro) y la salida hasta su tope."""
+        """El costo maximo de una peticion, ANTES de enviarla (diseno de la corrida, §5): cada
+        ficha de entrada a lo mas caro entre la entrada y la escritura de cache (un bloque con
+        `cache_control` se cobra como escritura), y la salida hasta su tope."""
         if fichas_entrada < 0 or tope_salida < 0:
             raise ValueError("la cota no admite fichas negativas")
-        return (fichas_entrada * self.entrada + tope_salida * self.salida) / Decimal(1_000_000)
+        por_entrada = max(self.entrada, self.cache_escritura)
+        return (fichas_entrada * por_entrada + tope_salida * self.salida) / Decimal(1_000_000)
--- a/asistente/tarifas.py
+++ b/asistente/tarifas.py
@@ -74,7 +74,10 @@ def _precio(modelo: str, datos: dict[str, object]) -> PrecioDeModelo:
 def cargar_precios(ruta: Path = RUTA_PRECIOS) -> dict[str, PrecioDeModelo]:
-    modelos = json.loads(ruta.read_text(encoding="utf-8"))["modelos"]
+    archivo = json.loads(ruta.read_text(encoding="utf-8"))
+    modelos = archivo.get("modelos") if isinstance(archivo, dict) else None
+    if not isinstance(modelos, dict):
+        raise TarifaInvalida(f"{ruta.name}: falta «modelos» con la tarifa de cada modelo")
     return {modelo: _precio(modelo, datos) for modelo, datos in modelos.items()}
```

**Lo que el árbitro tiene que comprobar:** ningún camino de «armar» llama a `Tarifa.cota`. «Armar» cuida su gasto con
`Tarifa.costo` y con el tope de 2 USD por sesión, y `estimar_costo` no usa la cota.

## T8 (RF-228, RF-229): aceptar, editar y rechazar, y el aviso de la tasa

**Unión previa (2026-12-13).** T8 registra la observación con `registrar_observacion(..., moneda=...)`, que trae T2.
`origin/feature/capacidad-a-t2` (PR #235) se unió al carril con `git merge --no-ff`, sin conflictos, en `cb9b1bdc`.
Las pruebas de mercado siguieron en verde (`test_mercado.py` y `test_api_mercado.py`). Al fusionar el carril, el PR
#235 queda contenido en él.

Rojo y verde:
- rojo: `0befaa0c`. Los dos módulos de prueba no cargaban (`ImportError`: no existían `aplicacion.cotizaciones` ni
  `registro.ESTADOS_FINALES`), y la guardia ampliada fallaba porque `aplicacion/cotizaciones.py` no existía;
- verde: `374c13c3`.

| Tarea | Commit | Archivo congelado | Por qué | Diff mínimo |
|---|---|---|---|---|
| T8 | `374c13c3` | ninguno | T8 vive en `aplicacion/cotizaciones.py`, `asistente/registro.py` y `aplicacion/mercado.py`, que no son del congelado | — |

**Qué hace:**
- **`asistente/registro.py`.** `RegistroIA.decidir_con_conteo(sesion, id_, estado, quien) -> int` hace
  `UPDATE … WHERE estado = 'pendiente'` y devuelve cuántas filas cambió. Solo admite un estado de `ESTADOS_FINALES`
  (`aceptada`, `editada`, `rechazada`); otro da `ValueError`. Junto a ella están `PENDIENTE` y `ESTADOS_FINALES`, con
  una prueba que los compara con `EstadoPropuesta`. `decidir` no cambia («armar» la sigue usando).
- **`aplicacion/cotizaciones.py`.** `aceptar_propuesta(sesion, *, sesion_ia, propuesta, decidido: LoDecidido,
  responsable, ahora) -> Aceptada(observacion_id, estado, aviso_de_tasa)` hace, en una transacción que confirma ella:
  1. lee la propuesta: de una sesión `cotizaciones`, de tipo `observacion_precio` y pendiente. Si no existe,
     `NoExiste` (404, la de `mercado.py`); si está decidida, `YaDecidida` (409);
  2. llama a `registrar_observacion` (compra, `fuente_tipo="cotizacion"`);
  3. marca la propuesta con `decidir_con_conteo`; si no cambió exactamente una fila, `YaDecidida`;
  4. confirma. Ante cualquier error, `rollback` y la propuesta sigue pendiente.

  `rechazar_propuesta` usa la misma guarda y no escribe en `mp_observacion`. `aviso_de_tasa(sesion, tasa_declarada,
  fecha)` es pública, porque T9 la usa también al mostrar la lectura.
- **`aplicacion/mercado.py`.** `sin_tasa_del(fecha)` es el texto «sin tasa del BCV del dd/mm/aaaa» en un solo sitio.
  Lo usan `convertir_o_sin_tasa` y el aviso.

**Decisiones de T8, con su porqué:**
1. **La función de `aplicacion/` confirma**, contra la costumbre de `mercado.py` («ninguna función confirma»). La
   §3.8 pide «confirma una vez», y así la ruta de T9 no puede olvidar deshacer la observación cuando
   `decidir_con_conteo` da 0.
2. **Fecha vacía.** Si la cotización no traía fecha, ponerla no es editar: la IA no se equivocó, faltaba el dato, como
   al elegir el insumo. La nota tampoco cuenta: solo precio, moneda y fecha (§3.3).
3. **La fecha del aviso** es la de la cotización; si no trae, la de la observación (§3.7). Con tasa declarada y sin
   tasa del BCV de ese día, el aviso dice «sin tasa del BCV del dd/mm/aaaa para comparar».
4. **La tolerancia es estricta:** avisa solo si |declarada − BCV| / BCV > 0,01. Con 1 % exacto no avisa («pasa la
   tolerancia»).
5. **La nota de la cotización** lleva solo lo que la cotización trae, en el orden de la §3.4. La persona puede
   escribir la suya (`LoDecidido.nota`): `None` es la de la cotización.
6. **La fuente:** «Cotización de {proveedor} (ia:{sesión}:{propuesta})», con `PREFIJO_ORIGEN_IA`; sin proveedor,
   «Cotización (ia:…)».
7. **`decidir_con_conteo` no lanza** con 0 filas: devuelve el número, como pide la §3.8, y quien llama decide.
8. **La carrera** se prueba sin hilos: una decisión ajena entra entre leer y marcar, y la aceptación se deshace
   entera (`test_si_otra_decision_gana_entre_leer_y_marcar_se_deshace_la_observacion`).
9. **La prueba de la única puerta (ADR 13)** se escribió después del verde, como guardia: no tuvo rojo propio.

**Diferido a T9:** las rutas `/v1/cotizaciones/…/aceptar` y `…/rechazar`, con la traducción de `YaDecidida` a 409 y de
`NoExiste` a 404, y el aviso al mostrar la lectura. **Al cierre del carril:** en el ERS, RF-228 y RF-229 dicen
«`tests/unit/test_aplicacion_cotizaciones.py` (por crear en T8 de A)»; el archivo ya existe.

### T8, correcciones de la revisión (2026-12-13)

La revisión de T8 aprobó con observaciones (H1 a H6). Se corrigieron con TDD, en commits aparte de T9:
- rojo: `5a2039df` (cinco pruebas en rojo: la nota se reemplazaba, `RuntimeError: tasa rota` deshacía la aceptación,
  y `aplicacion/cotizaciones.py` nombraba `mp_observacion` en su docstring);
- guardia de la carrera (H2): `67f5a970`. Rojo visto por mutación: con la sesión diferida en la ruta de aceptar,
  `assert [503, 201] == [201, 409]`;
- verde: `682da663`.

| Tarea | Commit | Archivo congelado | Por qué | Diff mínimo |
|---|---|---|---|---|
| T8, revisión | `682da663` | ninguno | `aplicacion/cotizaciones.py` y `aplicacion/mercado.py` no son del congelado | — |

**Qué se corrigió:**
- **H1, la única puerta en toda la producción.** La guardia mira `api/`, `aplicacion/`, `asistente/`, `adapters/`,
  `ml/`, `paquete/`, `scripts/` y `operacion/`. `registrar_observacion` (importada, llamada, con alias o como atributo)
  solo la usan `api/rutas/mercado.py`, `aplicacion/procura.py` y `aplicacion/cotizaciones.py`; `ObservacionDeMercado(` y
  el texto `mp_observacion`, solo `aplicacion/mercado.py`, `aplicacion/tablas_mercado.py` y `paquete/anexos.py` (las
  migraciones quedan fuera). Comprobado a mano: un `aplicacion/zz_otra_puerta_temporal.py` con
  `registrar_observacion as anotar` hace fallar la guardia; se borró. Una prueba fija lo mismo con un archivo temporal.
- **H2, la carrera.** Aceptar y rechazar usan `SesionDeEscrituraDep` (`BEGIN IMMEDIATE`). Prueba por HTTP sobre el
  archivo del caso: dos aceptaciones a la vez de la misma propuesta dan 201 y 409 y queda una sola observación.
- **H3.** El docstring dice que la sesión es la de escritura y llega limpia: la función confirma o deshace todo lo que
  la sesión traiga.
- **H4.** Nota fechada en la §3.3: poner fecha a una cotización que no la traía y cambiar la nota no son editar.
- **H5, la nota.** Si la persona escribe la suya, la de la cotización se anexa detrás (con «. » si la propia no acaba en
  puntuación). La propia va entera; lo anexado se recorta con «…» hasta `LARGO_NOTA` (500), que pasa a ser público en
  `aplicacion/mercado.py` (la regla única de la nota). Una propia de más de 500 se rechaza como al teclear.
- **H6, el aviso.** `aviso_de_tasa` atrapa un fallo inesperado, deja la traza en el registro (`WARNING`) y da `None`:
  el aviso nunca deshace una aceptación ni tumba la lectura que lo muestra.
- **Para T10 (nota fechada en la §3.2 y P11 en la §5):** un insumo con otra unidad que la de la cotización entra sin
  convertir; la pantalla muestra las dos unidades.

## T9 (§3.12, ADR 18; RNF-31 y RNF-32): las rutas `/v1/cotizaciones` y sus contratos

Rojo y verde:
- rojo: `388d425f`. Los módulos de prueba no cargaban (`ModuleNotFoundError` de `asistente.cotizaciones.entrada`,
  `.disponibilidad` y `api.rutas.cotizaciones`); `test_el_contrato_de_las_cotizaciones` y la tabla de acceso por ruta
  fallaban porque las rutas no existían; vitest no resolvía `./cotizaciones`;
- verde: `2e34ded9`.

| Tarea | Commit | Archivo congelado | Por qué | Diff mínimo |
|---|---|---|---|---|
| T9 | `2e34ded9` | ninguno | Las rutas, la lectora, la entrada y la consulta viven fuera del congelado; tampoco se tocó nada de `SELLOS` ni `core/` | — |

**Rutas y códigos:**

| Ruta | Éxito | Errores |
|---|---|---|
| `GET /v1/cotizaciones/lectura/disponible` | 200 `CotizacionDisponible` | — (sin IA: 200 con `disponible=false`, su `categoria` y su `motivo`) |
| `POST /v1/cotizaciones/lecturas` (multipart `texto` o `archivo`) | 201 `LecturaRespuesta` | 422 (sin entrada o con las dos; formato por los bytes; PDF dañado, cifrado o con JavaScript; más de 10 MB; más de 5 páginas; más de 20.000 caracteres; vacía; secreto; destino que D2 no autoriza; proveedor sin adjuntos; costo estimado); 503 `{detalle, categoria}`; 500 fijo si falla el programa |
| `GET /v1/cotizaciones/lecturas/{sesion_id}` | 200 `LecturaRespuesta` | 404; 422 de forma |
| `POST …/propuestas/{propuesta_id}/aceptar` | 201 `{observacion_id, estado, aviso_de_tasa}` | 404 (lectura, propuesta o insumo); 409 (ya decidida o carpeta sin moneda); 422 (`ReglaDeMercado`, `CifraInvalida`, forma) |
| `POST …/propuestas/{propuesta_id}/rechazar` | 200 `{estado: "rechazada"}` | 404; 409 |

Todas con `EDITAR_HOJA` (revisa: 403), CSRF en los `POST` y `Cache-Control: no-store`.

**Cómo se ve hoy, con D2 = «No»:** con el asistente apagado (de fábrica), `disponible=false`, `categoria="apagado"` y
el motivo «El asistente esta apagado: lo activa el administrador de la instalacion.»; leer da 503 con lo mismo. Con el
asistente encendido y sin modelo local, `categoria="no_autorizado"` y el motivo «La empresa no autorizo que sus
cotizaciones salgan del equipo (D2 = «No»): solo se ofrece el modelo local. No hay un modelo local configurado.». La
pantalla ofrece «Teclear la observación» (RNF-31).

**Diferidos de T6 y T7 que se cerraron aquí:**
- el `Documento` (`asistente/cotizaciones/entrada.py`): el tipo real por los bytes iniciales; la capa de texto del PDF
  con `pdfplumber` en `adapters/hoja_empresa/pdf.py::capa_de_texto`, que reutiliza las defensas de `_abrir` (cabecera,
  `/Encrypt`, `/JavaScript`, páginas); un PDF sin capa viaja como adjunto; más de 10 MB no se abre;
- `LecturaNegada` a 422, salvo `tope_mensual`, que es 503 (`disponibilidad.sin_lectura`);
- `GET …/lecturas/{id}` desde el registro (`asistente/cotizaciones/consulta.py`), el mismo camino que la respuesta del
  `POST`;
- lo gastado con `gasto_del_mes(ahora().date())`, el reloj de la sesión (`api.sesion_web.ahora`); `entorno` es el del
  proceso, como el resto de la API;
- una excepción del proveedor que no es `ErrorDeProveedor` llega a `api.errores.rechazo`: 500 con «No se pudo leer la
  cotización; teclee la observación.» y la traza en el registro; la sesión queda cerrada como `error_de_proveedor`;
- `SECRETO`, `DESTINO_NO_AUTORIZADO` y `PROVEEDOR_SIN_ADJUNTOS` son 422 con su mensaje;
- aceptar y rechazar, con `YaDecidida` a 409 y `NoExiste` a 404, y el aviso de la tasa al mostrar la lectura.

**Decisiones de T9, con su porqué:**
1. **Una categoría nueva, `no_autorizado`.** Con D2 = «No» y sin modelo local no hay proveedor por decisión, no por una
   falla; decir `sin_conexion` sería falso. `sin_clave` no se agrega: con D2 = «No» no se produce (dead code).
2. **El modo local no se bloquea por RS-8 en el código.** La prueba aprobada de T6
   (`test_con_d2_no_la_fabrica_no_ofrece_para_cotizaciones_un_proveedor_que_envia_fuera`) ofrece el local con D2 =
   «No». Si un administrador configura Ollama, la lectura va al equipo. Que RS-8 lo impida es una decisión de Eugenio
   (P7); hoy no hay modelo local configurado y la lectura no está disponible.
3. **Un proveedor que no contestó es 503; uno que contestó es 201.** Así lo dicen la tabla de guiones de la §3.6
   (`sin_conexion` y tiempo: 503; `rechazo` y `cortado`: `fallida` e `incompleta`).
4. **La respuesta sale siempre del registro.** El `POST` y el `GET` arman la lectura con `lectura_registrada`: una sola
   forma. `segundos` es lo que duró la sesión (fin menos inicio), entero.
5. **Los precios con punto (`exacto`)**, no con `texto_de_cifra` como decía la §3.12: es el contrato de toda la API y el
   del lector `decimal` del front (D-1, tarea 13). La coma la pone el navegador.
6. **La lectura escribe por una conexión propia** (`ConexionDelCasoDep`, `RegistroIA(confirmar=True)`): el bloqueo de
   SQLite dura una sentencia y no los 90 s del proveedor, y una lectura que falla queda cerrada aunque la ruta responda
   500.
7. **`CarpetaSinMoneda` es 409 al aceptar**, como en `/v1/mercado`: la misma regla por las dos puertas.
8. **DRY:** `responsable_de` en `api/dependencias.py` reemplaza las dos copias idénticas de `_responsable` de
   `mercado.py` y `procura.py` (la de `control.py` usa otro usuario y se queda). `LINEAS_DE_LA_LECTURA` (60) es una
   constante del esquema y la informa `TopesDeLectura.lineas`. `proveedores_de_la_instalacion` pide la capacidad, como
   la fábrica.
9. **El tope de tiempo no se prueba por la API:** el reloj del servicio es un argumento por omisión que la ruta no pasa;
   la traducción a 503 `tope_de_tiempo` se prueba en `test_asistente_cotizaciones_disponibilidad.py`.

**Para T10 y T11:**
- **T10:** la pantalla usa `frontend-desktop/src/api/cotizaciones.ts` (`disponibilidadDeLectura`, `leerCotizacion`,
  `lecturaDeCotizacion`, `aceptarPropuesta`, `rechazarPropuesta`, `categoriaSinLectura`). Muestra la unidad del insumo
  junto a la de la propuesta (P11), «Teclear esta línea» con `insumo`, `precio` y `fragmento` de cada rechazo, el
  `mensaje` de la lectura y el `aviso_de_tasa`. «Editar» abre el formulario de teclear ya lleno: el precio llega con
  punto y se muestra con coma.
- **T11:** la huella de `instrucciones.txt` en el manifiesto; `ExtractorIA` puede leer el registro con `volcado` o con
  `lectura_registrada`.
- **Al cierre del carril:** el ERS (RNF-31 y RNF-32) dice `tests/unit/test_api_cotizaciones.py` «(por crear en T9 de
  A)»: ya existe.

## T10 (RNF-31; §3.2, §3.3 y §3.9): la pantalla «Leer cotización», con el flujo de teclear

Ficha de 10 partes (antes del código): [`docs/planes/2026-12-13-ficha-leer-cotizacion.md`](../planes/2026-12-13-ficha-leer-cotizacion.md).

Rojo y verde:
- ficha: `30284e97`;
- rojo: `89b003ba`. No existían `LeerCotizacion.tsx` ni `logicaCotizacion.ts` y el estudio no tenía la quinta pestaña (3 pruebas
  fallaban y 3 módulos de prueba no cargaban);
- verde: `26d83c91`.

| Tarea | Commit | Archivo congelado | Por qué | Diff mínimo |
|---|---|---|---|---|
| T10 | `26d83c91` | ninguno | Todo vive en `frontend-desktop/src/paginas/mercado/`, `src/comun/ayuda/textos.ts` y `DESIGN.md`; ni `core/`, ni `SELLOS`, ni `archivos_del_auditor`; no se tocó Python | — |

**Cómo se ve hoy, con D2 = «No»** (la lectura con IA no tiene proveedor; la ruta de T9 responde `disponible = false`):
- «Leer cotización» es la quinta pestaña del estudio de mercado, solo con `editar_hoja`. Una nota informativa dice la causa
  por categoría («La empresa no autorizó que sus cotizaciones salgan de este equipo, y aquí no hay un modelo local que las
  lea.», o «La lectura con IA está apagada en esta instalación; la enciende el administrador.») y termina siempre con la salida;
- el único botón principal es «Teclear la observación»: lleva a «Lo que compramos» con el foco en «Insumo», donde se tecleaba
  siempre. «Leer la cotización» sigue a la vista, **sin `disabled`** (`BotonInactivo`), y al pulsarlo repite la causa;
- no hay formulario que no sirva, ni error, ni pantalla vacía; el estudio de mercado sigue entero.

**Con lectura** (cuando haya proveedor): pegar el texto o subir PDF, PNG o JPEG (dos botones de opción excluyentes), con a dónde
va el documento dicho antes de enviar. Por cada línea: los datos leídos, el fragmento citado con el precio en `<mark>`, el aviso de
la tasa, el insumo de la carpeta (a mano), la unidad del insumo junto a la de la cotización y «Aceptar», «Editar» y «Rechazar».

**Estados** (§3.3): completa (éxito), incompleta (advertencia), fallida (error con `role="alert"`, «Teclear la observación» y
«Leer otra vez») y en curso («Ver si ya terminó» vuelve a pedir la lectura por su número). Un 503 del `POST` (con su categoría)
deja el texto escrito y manda a teclear; un 422 se dice con su mensaje.

**Decisiones de T10, con su porqué:**
1. **Una pestaña y no un diálogo.** La §3.2 habla de un botón que abre un diálogo, pero fija «qué muestran, no su forma». Es una
   captura larga y repetida con un formulario por línea (UX-23: va en página) y la lectura debe **conservarse** al ir al estudio
   de un insumo y volver: la pestaña se monta al elegirla y se queda montada (`conservar`). Las otras tres no cambian. Supuesto S4
   de la ficha, por confirmar con Eugenio.
2. **«Editar» y «Teclear esta línea» son el mismo formulario de siempre.** Se extrajo `FormularioDeObservacion` de
   `AnotarObservacion` (que queda como un envoltorio delgado, con sus pruebas intactas): una sola puerta (§3.9). «Editar» no
   pide «De dónde sale» ni «Fuente» (la fuente es la cotización y la pone el servidor); «Teclear esta línea» sí, porque anota por
   `POST /v1/mercado/observaciones`.
3. **El 409 se confirma contra la lectura.** La ruta responde 409 por dos causas («ya decidida» y «carpeta sin moneda»), y desde
   el navegador no se distinguen. Tras un 409 se vuelve a pedir `GET /v1/cotizaciones/lecturas/{id}`: si la línea ya no está
   pendiente se dice «Ya se decidió» con el estado en que quedó; si sigue pendiente, o si no se pudo volver a pedir, se dice el
   mensaje de la API y la línea sigue a mano. Así «ya se decidió» nunca se dice de una carpeta sin moneda.
4. **El precio aceptado sale de la API, no de la pantalla.** Aceptar envía el precio leído (`textoParaEscribir`: «1250.00» pasa a
   «1.250,00», que lee `cifra_escrita`), la moneda y la fecha leídos; `Editar` envía lo que la persona escribió. La interfaz no
   calcula montos: el resaltado del fragmento solo compara texto.
5. **Sin fecha en la cotización, se anota con la de hoy y la línea lo dice** (supuesto S1; el servidor no cuenta eso como edición,
   T8 H4).
6. **Unidad distinta, advertencia que no bloquea** (P11, supuesto S2): «La cotización dice «kg» y su insumo se mide en «saco»: el
   precio entra sin convertir. Revise antes de aceptar.», en una región viva con ícono y la palabra «Advertencia:». «m2» frente
   a «m²» o «Día» frente a «dia» cuentan como la misma unidad.
7. **Sin «Aceptar todas»** y sin elegir el insumo por la persona: la línea no se envía y el campo del insumo recibe el foco con
   su error («Elija el insumo de su carpeta para esta línea.»). Los botones no se deshabilitan para validar.
8. **Moneda de una línea rechazada: bolívares** (supuesto S3): esas líneas no traen moneda.
9. **La pestaña no pide nada al servidor mientras nadie la abre**, como «Histórico» y «Cotizaciones»: por eso las demás pruebas del
   estudio no cambian.

**Accesibilidad:** región viva «Avisos de la lectura» (`role="status"`, siempre montada) para «Leyendo la cotización…», el
resultado y cada línea decidida; las fallas con `role="alert"`; el foco va al título de las líneas al llegar la lectura, al
campo del insumo al faltar, al precio al abrir «Editar», al botón «Editar» al cancelar y a «Ver el estudio de …» al decidir (o al
título de la línea al rechazarla); cada línea es un `listitem` con nombre («Línea 1: …») y sus botones llevan el número
(«Aceptar la línea 1»); `aria-expanded` en «Editar» y en «Teclear esta línea»; el precio resaltado va en `<mark>`, negrita y
subrayado, no solo con color; todo por teclado.

**Pruebas:** `frontend-desktop/src/paginas/mercado/LeerCotizacion.test.tsx` (51), `logicaCotizacion.test.ts` (20),
`Mercado.test.tsx` (2 nuevas y la de las pestañas) y `QuienRevisa.test.tsx` (la de quien arma, con la quinta pestaña).

**Comprobación (2026-12-13, en `frontend-desktop`):** `npm run lint` (eslint y `tsc -b --noEmit`) sin hallazgos; `npx vitest run
--maxWorkers=3`: 402 archivos y 6.271 pruebas en verde; `npm run build` terminó; `npm run duplicado`: 0,62 % (umbral 1 %) y
ningún clon en `paginas/mercado`; `npm run muerto` sin hallazgos. No se tocó Python: solo las pruebas de documentos
(`test_r4_especificaciones_normalizadas`, `test_documentos_historial_auditorias` y `test_icono_silice`) por las ediciones de
docs, en verde. Una primera corrida completa, con el equipo cargado por los revisores, dio cuatro fallas de tiempo en
`Cotizaciones`, `VistaGeneral`, `Autocompletado` y `Tablero` (sin relación con T10) y se quedó colgada; cada archivo pasa solo y la
segunda corrida completa dio 0 fallas.

**Para el cierre del carril:**
- el texto de las causas por categoría vive en `logicaCotizacion.ts` (`textoSinLectura`): si D2 cambia y aparece `sin_clave`, hay
  que sumarla (hoy la API no la produce);
- la transcripción del modelo de una imagen (L-IMG) no viaja en `LecturaRespuesta`: la pantalla muestra la imagen que se envió
  junto a las líneas y sus fragmentos citados;
- P11 sigue abierta: la unidad no se convierte.

### T10, correcciones de diseño (2026-12-13)

Rama `feature/capacidad-a-t10-diseno`, sobre la punta del carril (`fb36fc55`). Revisión de diseño de T10: los supuestos S1 a
S3 de la ficha quedan **resueltos** por el orquestador (adoptó la recomendación del revisor: ninguno deja pasar un dato
equivocado en silencio) y se corrigen H2 a H5. H6 (plegar las líneas ya decididas) y H7 quedan anotados para después. Solo
`frontend-desktop/` y docs: ni Python, ni `core/`, ni archivos sellados o congelados. Rojo: `15272a4d` (32 pruebas en rojo y
un módulo que no cargaba); verde y docs, en los commits que siguen.

| | Hallazgo | Corrección | Prueba (`LeerCotizacion.test.tsx`) |
|---|---|---|---|
| H1 (a), S2 | Una línea con otra unidad («saco» frente a «kg») se aceptaba a ciegas | «Aceptar» pide en la misma línea «Entiendo que el precio entra sin convertir» (con «Cancelar»); el foco va al botón de confirmar, que se describe con el aviso de unidades; la confirmación vale solo para el insumo elegido y se retira si se cambia. «Editar» queda como la otra salida. Sin diálogo modal | «con otra unidad «Aceptar» no anota…», «cancelar la confirmación…», «si se cambia el insumo, la confirmación se retira…» |
| H1 (b), S1 | Sin fecha en la cotización se anotaba con la de hoy en silencio | El campo «Fecha de la cotización (obligatoria)» está abierto en la línea, vacío, fuera de «Editar»; sin fecha no se acepta, el error lleva el foco al campo. En «Editar» la fecha arranca vacía (o la ya escrita) y `FormularioDeObservacion` exige fecha | «sin fecha en la cotización» (4 pruebas) |
| H1 (c), S3 | Una línea rechazada con «USD 12» se anotaba como bolívares | `FormularioDeObservacion` recibe `monedaPorElegir`: la moneda arranca sin elegir y es obligatoria (error en el grupo y foco). `monedaLeida` (en `logicaCotizacion.ts`) toma «USD» o «Bs» del precio o del fragmento si dicen **una sola** moneda; con las dos, no adivina | «la moneda arranca sin elegir…», «…«USD 12» arranca en dólares…», «si el fragmento nombra las dos monedas…» y 4 de `logicaCotizacion.test.ts` |
| H2 | El error de «Ver si ya terminó» solo se pintaba en la vista de entrada | `AvisoError` también en la vista con lectura; `consultar` limpia el error al reintentar y `volver` lo suelta | «H2: el error de «Ver si ya terminó»…» |
| H3 | Los botones se deshabilitaban al enviar y soltaban el foco | Componente nuevo `comun/BotonOcupado.tsx` (`aria-disabled`, clic ignorado, `ref` al botón de Carbon): «Leer la cotización», «Ver si ya terminó», «Aceptar», «Editar», «Rechazar», «Entiendo…», «Cancelar» y, en el formulario, el botón de enviar. Tras un error el foco queda (o vuelve) en «Aceptar» y el aviso es `role="alert"` | «H3» (4 pruebas) y `BotonOcupado.test.tsx` (3) |
| H4 | El párrafo de unidades era siempre `role="status"`; una lectura fallida o vacía dejaba el foco en un botón que ya no existe | `role="status"` solo cuando advierte; el estado de la lectura va en un grupo con nombre («Estado de la lectura», `tabIndex=-1`) que recibe el foco si no hay líneas ni rechazadas | «sin advertencia el párrafo…», «H4» (2) |
| H5 | Jerga: «lectura con IA», «modelo local», «proveedor» | Textos en llano en `logicaCotizacion.ts`, `LeerCotizacion.tsx` y la ayuda de la pantalla (`textos.ts`): «La empresa no autorizó enviar sus cotizaciones fuera de este equipo, y Sílice todavía no puede leerlas aquí. Teclee la observación.», «lectura automática», «leer cotizaciones» | «H5» y 4 de `logicaCotizacion.test.ts` |

**Cómo se resolvió lo que el diseño dejaba abierto:**
- La confirmación de unidad es un segundo paso **en la misma línea** (no un modal, que la casa no usa para esto): el clic en
  «Aceptar» no cuesta nada cuando la unidad coincide y cuesta uno cuando no.
- La fecha vive en un solo campo a la vez: mientras «Editar» está abierto, el de la línea se pliega.
- Los mensajes que vienen de la API (por ejemplo, «El proveedor de IA rechazó el pedido…» en una lectura fallida) se dicen tal
  cual: reescribirlos es de `aplicacion/` y esta rama no toca Python. Queda anotado para el cierre del carril.
- Las pruebas de rechazadas teclean ahora la moneda (el nombre del precio es «Precio» hasta elegirla) y la propuesta de
  prueba arranca con la unidad del insumo (`saco`); los casos de otra unidad la piden con `conUnidadKg()`.

**Comprobación (2026-12-13 a 14, en `frontend-desktop`, sobre `ef3f7dff`):** `npm run lint` (eslint y `tsc -b --noEmit`) sin
hallazgos; `npx vitest run --maxWorkers=2`: 403 archivos y 6.297 pruebas en verde (T10 cerró con 402 y 6.271: suman
`BotonOcupado.test.tsx` y las de las correcciones); `npm run build` terminó; `npm run duplicado`: 0,62 % (umbral 1 %);
`npm run muerto` sin hallazgos. Solo `paginas/mercado`, `comun/ayuda` y `BotonOcupado`: 18 archivos, 281 pruebas. No se tocó
Python y no se corrió pytest. La suite completa tardó 2.975 s con la suite del carril corriendo a la vez en otro árbol.

## Correcciones de las revisiones de T9 y T11

Rama `feature/capacidad-a-correcciones-t9-t11`, sobre la punta del carril (`30284e97`), 2026-12-13. Cada corrección
con prueba en rojo primero y su escenario del revisor. Ninguna toca `core/`, `frontend-desktop/` ni un archivo de
`archivos_del_auditor` (se comprobó contra `asistente/experimento/protocolo.json`: ni `pdf.py`, ni `arquitectura.py`,
ni los archivos de la medición están entre los 72).

**T11 (rechazada; el punto a bloqueaba)**

| | Escenario del revisor | Antes | Después |
|---|---|---|---|
| a | El manifiesto huella el banco con `huella_lf` (CRLF a LF) y `CasoConstruido.cargar` con los bytes tal cual | Todo PNG (su firma lleva `0D 0A`) y todo `.txt` con CRLF daba «tiene otra huella que la del manifiesto» | Una sola regla, `asistente/cotizaciones/huella.py::huella_de_caso(datos, sufijo)`: bytes tal cual para PDF, PNG y JPEG y LF solo para `.txt`. La usan el manifiesto y `CasoConstruido`; `asistente/` no importa de `scripts/`. Prueba de integración con un PNG real, un PDF con relleno `\r\n` y un `.txt` con CRLF: `manifiesto_de_a(banco)["casos"]` carga los tres |
| b | Una línea cortada al final del diario o de las grabaciones | `DiarioInvalido` / `GrabacionInvalida` en cada lectura: la corrida no podía reanudarse | `scripts/medicion_ia/jsonl.py`: solo la última línea, si no termina en `\n` y no es JSON, se ignora al leer y se recorta antes de anotar; una completa sin salto se conserva y se separa; una mala en medio, o la última con salto, sigue siendo un error. Al anotar, `flush` y `fsync` |
| c | `recoger` y `correr` sin cerrojo | Con el cerrojo de otro conductor, `recoger` consultaba a Google y grababa | `correr` y `recoger` toman el cerrojo al entrar (`CorridaEnCurso` si es de otro), antes de leer el diario o consultar |
| d | `importaciones()` solo veía `level == 0` | `from .casos_construidos import X` pasaba la guardia | Las relativas se resuelven con el paquete del archivo (o el `paquete=` dado). Guardia AST nueva: ningún archivo de `api/`, `aplicacion/` o `asistente/` (salvo `cotizaciones/servicio.py`) llama `leer_cotizacion` o `armar_pedido` con `preparar=` ni con `**kwargs` (un `**` puede llevarlo sin nombrarlo). Mordidas comprobadas con archivos temporales y con dos mutaciones |

**T9 (aprobada con observaciones)**

| | Hallazgo | Corrección |
|---|---|---|
| e (H1) | Bomba de descompresión: un PDF de 51 KiB se inflaba a 50 MiB (2,0 s, 131 MiB de pico) y a más sin tope | `adapters/hoja_empresa/pdf_flujos.py::vigilar_flujos`, llamada desde `_abrir` antes de entregar el documento: decodifica con tope, filtro por filtro, los flujos de contenido de cada página, los formularios que invocan y los `ToUnicode`, contra UN presupuesto de 32 MiB por documento (`MAX_BYTES_INFLADOS`; `zlib.decompressobj().decompress(…, max_length=…)`; LZW y RunLength acotados). Si se pasa, `ArchivoRechazado`. La bomba del revisor de 50 MiB: rechazada en 0,66 s y 38 MiB de pico; de 1000 MiB, 0,66 s y 41 MiB. `capa_de_texto`, `leer_pdf_simple` y `leer_totales_impresos` comparten `_abrir`: una sola defensa |
| f (H3) | El 404 repetía el `propuesta_id` de la URL | `No hay esa propuesta en la lectura de cotización n.º N.` Prueba con un id hostil en aceptar y en rechazar |
| g (H2) | La lectura no decía quién la pidió | `leer_cotizacion(…, pedida_por=…)` anota el usuario en el `pedido` JSON de `ia_sesiones` (`responsable_de(activa)`, `Nombre <login>` o el de la clave de API); sin migración. Sin usuario (la medición) el pedido no cambia. El GET no se filtra por usuario |

Suite completa tras las correcciones (`uv run pytest -W error -n auto --dist loadfile`, 2026-12-13, en `c6aa3a9a`):
`4 failed, 17820 passed in 3110.66s`. Las cuatro son:
- la del congelado (esperada);
- `test_aplicacion_cotizaciones.py::test_una_propuesta_que_no_existe_es_no_existe` (2 casos), que aún exigía el eco del
  id en el mensaje: corregida en `45041f13` (la prueba ahora fija el mensaje sin eco);
- `tests/integration/test_arranque_real.py::test_arranca_en_el_bucle_local_y_se_detiene`, de carga en paralelo: sola
  pasa (`1 passed`).

**Lo que la defensa de e no cubre** (residuos, a la vista del próximo revisor): el flujo de referencias cruzadas y los
flujos de objetos (`/ObjStm`) que pdfminer decodifica al abrir el documento, antes de `vigilar_flujos`; los archivos
de fuente incrustados; y el tiempo de interpretar muchas veces un mismo formulario. Las imágenes no cuentan a propósito
(ni pdfminer ni pdfplumber las decodifican al leer el texto, y una de 4000 x 3000 píxeles pesa 36 MiB inflada).
El presupuesto de 32 MiB es un SUPUESTO_DECLARADO (el contenido de texto de una página pesa decenas de KiB).

**Requisitos de T12** (escritos en la fila T12 de la §6 del diseño, no implementados): `ClienteUnoPorUno` persiste cada
respuesta al recibirla y vuelve con menos líneas en el límite diario (un 429 de `crear` deja la corrida `EN_PAUSA`);
`CasoConstruido` compara el SHA del manifiesto con el sellado de fuera del banco, exige la `semilla` o la marca del banco
de Nicolaz y da una llave a `MensajeDeCaso`; `peticion_gemini` fija el tipo de la temperatura e incluye `maxOutputTokens`
en la clave.

## T12 (2026-12-14): el adaptador de Gemini, `ClienteUnoPorUno` y el banco sellado, sin gastar

Rama `feature/capacidad-a-t12`, desde la punta del carril (`8e591051`). **Sin clave y sin ninguna llamada a la red:**
toda la verificación es con respuestas SINTÉTICAS con la forma documentada y con un transporte falso. Rojo
`b0499d5a`, verde `90bcb2c8` (y `bd17637a`, una línea larga de una prueba).

**Lo verificado en la documentación oficial, el 2026-12-14** (con WebFetch; `ai.google.dev` redirige a
`aistudio.google.com`):

| URL | Lo que dice y se usó |
|---|---|
| <https://aistudio.google.com/docs/pricing> | Gemini 4 Hydrogen (`gemini-4-hydrogen`): capa gratuita «Free of charge» en entrada, salida y caché (Google puede usar lo que recibe); de pago Standard: entrada 1,50, salida (con el razonamiento) 7,50 y caché 0,075 USD por millón, «Implicit caching only». Lotes: 0,75, 3,75 y 0,0375. Es lo que dice el diseño de la corrida (§2), que lo traía de terceros: ahora está verificado |
| <https://aistudio.google.com/api-reference/generate-content> | `POST /v1beta/models/{model}:generateContent`; `GenerationConfig.temperature` (0,0 a 2,0; «silently ignored on Gemini 3.6 Flash and newer»), `maxOutputTokens`, `thinkingConfig.thinkingLevel` (`MINIMAL`, `LOW`, `MEDIUM`, `HIGH`, `XHIGH`); `usageMetadata` con `promptTokenCount`, `cachedContentTokenCount`, `candidatesTokenCount`, `thoughtsTokenCount` y `totalTokenCount`; `promptFeedback.blockReason`; `modelVersion`, `responseId`; la lista completa de `FinishReason`; `Part.thought` |
| <https://aistudio.google.com/docs/structured-output?generate-content=true> | El ejemplo REST de `gemini-4-hydrogen`: `POST …/models/gemini-4-hydrogen:generateContent`, cabeceras `x-goog-api-key` y `Content-Type: application/json`, y la salida estructurada en `generationConfig.responseFormat.text` con `mimeType: "APPLICATION_JSON"` y `schema` (los SDK la llaman `response_json_schema`) |
| <https://aistudio.google.com/docs/api-key> | La clave va en la cabecera `x-goog-api-key`; nunca en el control de versiones |
| <https://aistudio.google.com/docs/api-errors> | 400, 402, 403, 404; 429 `rate_limit_exceeded` (por minuto) y `quota_exceeded` («You have exceeded your daily quota»); 500; 503 `service_unavailable`; 504. El cuerpo de error es `{"error": {"code", "message"}}` |
| <https://aistudio.google.com/docs/troubleshooting> | Reintentar solo lo pasajero (429, 408, 5xx), nunca 400, 402 o 403 |
| <https://aistudio.google.com/docs/rate-limits> | RPM, TPM (fichas de **entrada**) y RPD; el día se reinicia a medianoche del Pacífico; los límites van **por proyecto**, no por clave. No publica los números de la capa gratuita de Hydrogen: los de esta tarea (5, 250.000 y 20) son los que ve Eugenio en AI Studio |
| <https://aistudio.google.com/docs/models/gemini-4-hydrogen> | Entradas: texto, imagen, video, audio y documentos (PDF); salida 65.536 por omisión; razonamiento `low`, `medium`, `high`, `xhigh`; salida estructurada, llamadas a funciones y lotes, sí; no dice nada de la temperatura |
| <https://aistudio.google.com/docs/whats-new-gemini-3.6?generate-content=true> | `temperature`, `top_p` y `top_k` están en desuso en los modelos nuevos: «The API ignores these parameters and returns an error in future model generations» |

**Lo construido, por punto del encargo:**

1. `asistente/proveedores/gemini.py` (solo biblioteca estándar, `urllib`):
   - `peticion_gemini(sistema, mensajes, herramientas) -> {"modelo", "cuerpo"}`, pura: el cuerpo exacto de
     `generateContent` (instrucciones, el turno de la persona con los adjuntos en `inlineData` y el texto,
     `generationConfig` con `temperature` en `float`, `maxOutputTokens = TOPES.fichas_de_salida`, `thinkingLevel`
     y `responseFormat`). El modelo viaja en el URL, pero va en la petición para que entre en la clave (§4).
   - `turno_de_respuesta(respuesta, *, herramienta)`, pura: `STOP` con un objeto JSON es UNA llamada; `MAX_TOKENS`
     es `LIMITE`; un bloqueo o un rechazo de Google (`SAFETY`, `PROHIBITED_CONTENT`…) es `RECHAZO` con su motivo; lo
     demás, un turno sin llamadas, que el validador rechaza como `esquema_invalido`. El uso: entrada =
     `promptTokenCount` − `cachedContentTokenCount`, caché aparte, salida = candidatos + razonamiento.
   - `ProveedorGemini` (`envia_fuera_del_equipo = True` y `admite_adjuntos = True`, constantes de clase): su
     `turno` nunca reintenta (un 503 se traduce a `ErrorDeProveedor("otro")` y la lectura termina `fallida`) y, con
     `D2_VIGENTE` = «No» (leída al llamar), rechaza todo mensaje que no sea `MensajeDeCaso` **antes** de tocar el
     transporte.
   - `TransporteHTTP`: el único que conoce la clave. La pone en `x-goog-api-key`; el mensaje de error lleva solo el
     código y, si tiene forma de nombre, el `status` o `code` de Google, nunca su `message`; el error se lanza fuera
     del `except`, así no queda encadenado el de urllib (que lleva el URL); y **no sigue redirecciones** (urllib
     copiaría la cabecera con la clave al nuevo anfitrión).
2. `ClienteUnoPorUno` (en `gemini.py`), con los límites de la capa gratuita de Hydrogen (5 por minuto, 250.000
   fichas de entrada por minuto y 20 por día) y la espera y el reloj inyectados. Su archivo local (uno por clave de
   Google, en la carpeta de la corrida) solo crece, con `asistente/jsonl.py`: `trabajo`, una `respuesta` o `falla`
   por petición **al recibirla**, y `fin`. `listar` y `resultados` leen de ese archivo. En el límite diario, o con
   un 429, `crear` termina normalmente con menos líneas y la corrida queda `EN_PAUSA` (ni 429 lanzado ni falla
   técnica); un 5xx o la falta de conexión es una falla técnica de esa petición, que vuelve en la ronda siguiente;
   un 400, 401 o 403 se lanza y la corrida se detiene de una vez. Usa el conductor (`corrida.py`), el diario, las
   grabaciones y `jsonl` tal como están: no hay un segundo conductor.
3. **`ClienteDeLotesGemini` no se construye** (decisión del orquestador del 2026-12-14, por la capa gratuita): la API
   por lotes no está al alcance de la capa gratuita y el plan B pagado no existe (Google no acepta la tarjeta de
   Eugenio). Anotado en la fila T12 de la especificación. Por lo mismo, `precios_ia.json` no trae `:lotes`.
4. **`CasoConstruido` endurecido** (requisito 2 de la revisión de T11): `BancoSellado.abrir(carpeta, manifiesto,
   sello)` exige que el sello (de fuera del banco) sea el `sha256` del manifiesto **y** la huella de su contenido
   (`huella_del_manifiesto`, la misma que usa `manifiesto_de_a`), que `indice.json` sea el del manifiesto
   (`sha256_indice`) y que traiga una `semilla` entera o la marca del banco de evaluación (`"banco": "evaluacion"`).
   `cargar(ruta, banco=BancoSellado)` reemplaza a `cargar(ruta, banco=Path, huellas=…)`: las huellas ya no se pasan
   sueltas. `BancoSellado` y `MensajeDeCaso` piden la llave del módulo; `dataclasses.replace` (el servicio delimita
   el texto con él) la conserva.
5. `asistente/precios_ia.json`: `gemini-4-hydrogen` con 1,50, 7,50, 0,075 y escritura de caché 0 (solo caché
   implícita), fecha 2026-12-14 y la URL de la página de precios. La capa gratuita no cobra y lo gastado no la suma
   (§7); la tarifa sirve de referencia en el informe y para el día en que D2 cambie. Entrada en `fabrica.py`, en
   `PROVEEDORES` y en las etiquetas de Administración.
6. **HTTP sin SDK:** el proyecto no tiene cliente HTTP en las dependencias de ejecución (`httpx2` es de desarrollo) y
   `urllib` basta para una petición POST con JSON. No hay dependencia nueva ni licencia que declarar, y
   `PAQUETES_DE_TERCEROS` no cambia.

**Decisiones propias, con su porqué:**
- **La salida estructurada por `responseFormat.text`**, la forma REST que la página de salida estructurada da para
  `gemini-4-hydrogen` (A §2.3: «el adaptador arma una `LlamadaHerramienta` desde la salida estructurada»). Como la
  respuesta no trae el nombre de la herramienta, `turno_de_respuesta` lo recibe (`herramienta=`); para el
  `ProveedorGrabado` se le pasa con `functools.partial(turno_de_respuesta, herramienta=HERRAMIENTA)`.
- **`thinkingLevel = "LOW"`**, el valor del enum de la referencia (la especificación decía `low`).
- **La temperatura queda en 1,0** (el valor por omisión de Gemini 3 en adelante), en `float`. La página de Gemini
  3.6 dice que los modelos nuevos la ignoran y que una generación futura dará error: **el peldaño 1 confirma si
  Hydrogen la acepta**; si no, se quita del cuerpo antes de congelar (cambia todas las claves, y por eso se decide
  ahí).
- **El esquema de la herramienta viaja tal cual** (con `$defs`, `$ref` y `anyOf`, como lo da Pydantic). La página
  de salida estructurada no lista `$ref` ni `anyOf` entre lo admitido: **lo confirma el peldaño 1**; si Google lo
  rechaza, hace falta una función que resuelva las referencias (cambia la clave).
- **Mudanzas por la capa:** `asistente/` no puede importar `scripts/` (`test_arquitectura_asistente.py`), y el
  cliente real vive en `asistente/proveedores/` (ADR 15). Como con `huella.py` en T11, lo compartido baja:
  `scripts/medicion_ia/jsonl.py` pasa a `asistente/jsonl.py`, y `EstadoDeTrabajo`, `TrabajoListado`,
  `ResultadoDeLinea` y `ErrorDeTransporte` pasan de `corrida.py` a `asistente/proveedores/trabajos.py`
  (`corrida.py` los importa y los sigue exportando). `huella_lf` y el sello del manifiesto usan
  `huella_de_texto` y `huella_del_manifiesto` de `huella.py`: una sola regla.
- **El límite diario cuenta las últimas 24 horas**, no el día del Pacífico: nunca pasa del límite de Google, que
  cabe en cualquier ventana de 24 horas, y no depende de la zona horaria del equipo. Cuenta también las peticiones
  que fallaron (más prudente).
- **Las fichas por minuto se cuentan con la cota** (`Peticion.fichas`, bytes UTF-8): nunca menos que las fichas
  reales. Una petición con más de 250.000 de cota no se envía (`ValueError`); las de A rondan 12.000.
- **Un 429 pausa sin distinguir** el de por minuto del de por día: con el ritmo propio no debería haber 429 por
  minuto, y los dos se resuelven reanudando.
- **`listar` da solo los trabajos con `fin`:** un corte a mitad de `crear` deja el trabajo sin `fin`; el conductor
  no lo encuentra, lo vuelve a crear con el mismo `display_name`, y `crear` sigue sin reenviar lo ya contestado.
- **La marca del banco de evaluación es `"banco": "evaluacion"`** en `indice.json`. Hay que avisarle a Nicolaz que la
  ponga al armar su banco.
- **Gemini en la fábrica nunca recibe la clave de la instalación** (es la de Claude: dársela a Google la
  filtraría). Con D2 = «No» no se ofrece para ninguna capacidad («armar»: `SOLO_CASOS_CONSTRUIDOS`; «cotizaciones»:
  `NO_AUTORIZADO`). Respuesta a la pregunta del diseño de la corrida (§7, «la T12 de A anota si hace falta una clave
  por proveedor»): **sí hace falta**, el día que D2 cambie; hoy no.
- **La guardia de `envia_fuera_del_equipo`** que la nota de T6 daba por hecha no existía: se agregó a
  `tests/unit/test_arquitectura_asistente.py` (AST: todo adaptador con `turno` fuera de `guionado` y `ollama_local`
  declara `envia_fuera_del_equipo = True` como constante de clase), con sus mordidas.
- **mypy estricto** sobre los tres módulos nuevos (`pyproject.toml` y `tests/unit/test_mypy_estricto.py`).

| Tarea | Commit | Archivo congelado | Por qué | Diff mínimo |
|---|---|---|---|---|
| T12 | `90bcb2c8` | `asistente/precios_ia.json` | La tarifa verificada de Gemini 4 Hydrogen | +10 líneas: el modelo `gemini-4-hydrogen` con su fecha, su fuente y sus cuatro campos. Los demás modelos no cambian |

Ningún otro archivo de `archivos_del_auditor` cambia (comprobado contra `asistente/experimento/protocolo.json`:
`base.py`, `claude.py`, `tarifas.py` y `privacidad.py` no se tocan), ni uno de `SELLOS`, ni `core/`.

**Lo que no cubre (residuos, a la vista del revisor):**
- `ClienteUnoPorUno` no comprueba la marca de caso construido: recibe cuerpos ya armados y confía en que vienen de
  `peticiones_del_banco` (que solo carga `CasoConstruido`). Lo usa solo la medición (`scripts/`).
- `fichas_de_entrada_cota` (`base.py`, congelado) no suma la cuenta fija por imagen o página de Google: el base64 del
  adjunto ya es una cota más alta que sus fichas.
- `peticion_gemini` arma solo el turno de la persona: el turno 2 de B lo arma su T10.
- El análisis de una línea del archivo de resultados de un lote no se construye, porque no hay cliente de lotes.

**Para el peldaño 1 (lo corre Eugenio con su clave, en el proyecto sin facturación):**
- registrar la clave con el identificador `tesis-gemini-gratis` (almacén de claves, nunca en un archivo del repo) y
  pasarla a `TransporteHTTP` desde un script local;
- 2 o 3 casos del banco de desarrollo con `ClienteUnoPorUno` y la carpeta de la corrida fuera del repositorio;
- confirmar: que Hydrogen acepta `temperature` (si no, quitarla), `thinkingLevel: "LOW"`, `responseFormat` con el
  esquema de Pydantic (`$defs`, `anyOf`), que `maxOutputTokens` incluye el razonamiento, y los nombres de
  `usageMetadata`;
- copiar las respuestas grabadas a `tests/fixtures/medicion_ia/respuestas_gemini/` (con su `esperado`): las pruebas
  de contrato las recorren todas;
- afinar ahí, y solo ahí, las instrucciones; congelarlas con su huella en el manifiesto;
- sellar el manifiesto del banco y guardar el sello fuera del banco (es el que recibe `BancoSellado.abrir`).

**Verificación** (2026-12-14, en `90bcb2c8`):

La primera suite completa (`uv run pytest -W error -q -n 3 --dist loadfile`, en `e3ef6ba4`) dio, además del
congelado, dos rojos de T12, corregidos en `7d4d38f9`:
- `tests/unit/test_formatos_de_clave.py::test_ningun_otro_modulo_de_produccion_compila_su_propio_formato_de_clave`
  («formatos de clave fuera de seguridad/formatos_de_clave.py: ['asistente/proveedores/gemini.py']»): la cabecera
  `x-goog-api-key` pasa a ser `CABECERA_DE_GOOGLE` en `seguridad/formatos_de_clave.py`, la tabla única, y la usan
  el formato que la tapa y `TransporteHTTP`;
- `tests/unit/test_config_ia.py::test_los_precios_traen_fecha_de_verificacion_por_modelo_y_el_documento_la_cita`
  («assert '2026-12-14' in …»): la tarifa de Gemini se anota también en `docs/fuentes/asistente_verificacion.md`.

La suite completa otra vez, en `7d4d38f9` (`uv run pytest -W error -q -n 3 --dist loadfile`; con `-q` doble pytest no
imprime el total y los números salen de contar los caracteres de progreso: 17.941 `.` y 1 `F`, sin omitidas):

```
=========================== short test summary info ===========================
FAILED tests/unit/test_experimento_congelado_vigente.py::test_los_archivos_del_auditor_siguen_como_se_congelaron
```

Es la del congelado, la única esperada. Además: `uv run ruff check .` → «All checks passed!»; `uv run mypy` →
«Success: no issues found in 288 source files»; `uv run python scripts/meta_datos.py` → «RESULTADO: 4/4 metas OK».
Ninguna prueba abrió la red: el transporte es falso en todas y el `abrir` de `TransporteHTTP`, de mentira.

### T12, correcciones de seguridad (2026-12-14)

La revisión de seguridad independiente de T12 dio **APROBADA CON OBSERVACIONES**, con siete hallazgos. H1 y H2 iban
antes del peldaño 1. Rojo `89e42987`, verde `814116b3`. Cada hallazgo, con el guion de ataque del revisor
(`ataque_t12.py`, `ataque_t12_cliente.py`, `ataque_guardia.py` y `ataque_incompleta.py`, en el scratchpad de la
sesión, fuera del repositorio), antes y después:

| | Escenario del revisor | Antes | Después |
|---|---|---|---|
| H1 | Una clave con `\n` o `\r\n` en `TransporteHTTP` | `ValueError` de `http.client` sin controlar, con la clave entera en el mensaje y en la traza | `__init__` exige el formato entero de una clave de Google (`seguridad/formatos_de_clave.py::es_clave_de_google`, la tabla única; tope de 200 caracteres) y su `ValueError` no repite el valor. `__call__` convierte también `ValueError` y `http.client.HTTPException` en `ErrorDeTransporte`, lanzado fuera del `except` |
| H2 | `ClienteUnoPorUno` enviaba cualquier `{"modelo", "cuerpo"}`: la barrera estaba solo en `ProveedorGemini.turno` y la corrida no pasa por ahí | Salía | `PeticionDeCaso` (en `casos_construidos.py`, con la llave) lleva los `MensajeDeCaso`; `peticiones_del_banco` la produce. Con D2 = «No», `crear` rehace `peticion_gemini(INSTRUCCIONES, mensajes, (HERRAMIENTA_DE_LECTURA,))` y solo envía si es el mismo cuerpo; si no, `PeticionNoAutorizada` antes de escribir o enviar nada. `clave_de_peticion` baja a `asistente/proveedores/trabajos.py` (la necesita `PeticionDeCaso`). Guardia nueva: `api/`, `aplicacion/` y `asistente/servicio*` no importan ni nombran `TransporteHTTP` ni `ClienteUnoPorUno` |
| H3 | La marca se forjaba con `object.__new__`, `pickle`, una subclase que pisa `__post_init__` o un sistema arbitrario | Salía | `es_mensaje_de_caso(m)`: tipo exacto `MensajeDeCaso` y la llave del módulo. `__reduce__` lanza `TypeError` (tampoco se copia con `copy`). Con D2 = «No», el adaptador exige además `sistema == INSTRUCCIONES` y `herramientas == (HERRAMIENTA_DE_LECTURA,)`. **`dataclasses.replace` conserva la marca por diseño** (el servicio delimita el texto con él): anotado en el docstring de `MensajeDeCaso` |
| H4 | `read()` sin tope; un JSON muy anidado daba `RecursionError` | Sin control | `read(4 MiB + 1)` y, si se pasa, `ErrorDeTransporte(502)`; `json.loads` captura `RecursionError`; el cuerpo de un error se lee con tope de 64 KiB |
| H5 | Una petición en vuelo no quedaba anotada: con un corte se reenviaba y no contaba para el límite (Google recibió `[0, 1, 2, 2, 3, 4]` y el cliente contaba 5 de 6) | 5 de 6 | `enviando` se anota ANTES de llamar a Google, y el ritmo y el límite cuentan los `enviando`: 6 de 6. Al reanudar, una clave con `enviando` y sin respuesta se avisa (`avisar`, por omisión el registro) antes de reenviarla |
| H6 | La guardia de `envia_fuera_del_equipo` no mordía «`= True`» seguido de «`= False`» ni una subclase que hereda `turno` y declara `False` | No mordía | Todas las declaraciones tienen que ser la constante `True`; una tupla o una propiedad no cuentan; entran `async def turno` y las clases que heredan `turno` en el mismo archivo. Prueba nueva en tiempo de ejecución sobre todas las clases de `asistente.proveedores.*` con `turno`, salvo `base`, `guionado` y `ollama_local` |
| H7 | Decisión del orquestador: mientras D2 = «No», «gemini» no se ofrece ni se guarda en Administración | Se ofrecía | `asistente/administracion.py::proveedores_que_se_ofrecen()` (lee D2 al llamar); `api/rutas/admin_asistente.py` lo usa en `_estado` y en `configurar` (400 «Elija un proveedor de la lista.»). `test_el_estado_de_fabrica` vuelve a la lista de dos |

**Salida de los guiones después de las correcciones** (`PYTHONIOENCODING=utf-8 PYTHONPATH=. uv run python <guion>`,
desde el worktree `sf`):
- `ataque_t12.py`: «a) object.__new__: bloqueado ErrorDeProveedor …». Después se corta en b) con `TypeError: un
  MensajeDeCaso no se serializa ni se copia`, porque el guion llama a `pickle.dumps` fuera de su `try`, y eso es el
  bloqueo. En una copia con cada intento dentro de su `try`, todo queda bloqueado:
  - de a) a g): bloqueados (`ErrorDeProveedor` o `TypeError`);
  - las tres claves con salto de línea: «ValueError al construir: la clave de Gemini no tiene el formato de una clave
    de Google | ¿clave en str? False | ¿en traceback? False»;
  - la redirección: «redir: Gemini respondió 307. … clave en tb: False», y «B recibio: []»;
  - el JSON anidado: «anidada -> ErrorDeTransporte La respuesta de Gemini no es un objeto JSON.» (en la primera
    corrida dio «Sin conexión…» una vez, con el equipo cargado por otra suite; las tres siguientes, el mensaje del
    JSON; las dos son `ErrorDeTransporte` controlado).
- `ataque_t12_cliente.py`: «PeticionNoAutorizada: Con D2 = «No», ClienteUnoPorUno solo envía peticiones de casos
  construidos.» (sus peticiones no son de casos construidos). En una copia con D2 forzada a «Solo texto», para
  medir H5: «Google recibió (corte en vuelo): [0, 1, 2, 2, 3, 4]» y «Enviadas que el cliente cuenta en 24 h: 6 de
  6», con el aviso «La petición k2… quedó en vuelo en un corte…».
- `ataque_guardia.py`: las cuatro variantes, «la prueba FALLA (muerde)».
- `ataque_incompleta.py`: «controlado: La respuesta de Gemini no es un objeto JSON.»

**Lo que queda, a la vista del próximo revisor:**
- La llave vive en el módulo (`casos_construidos._LLAVE`): código del mismo proceso que la importe a propósito puede
  forjar la marca. La barrera es contra el error y el descuido, no contra código hostil dentro del proceso.
- `copy.copy` de un `MensajeDeCaso` ahora falla (por `__reduce__`): nada del producto ni de la medición lo copia.
- El reloj hacia atrás (otro caso del guion del cliente) sigue dando una espera larga (3.660 s) y no se pasa del
  ritmo. Se deja así.

**Verificación** (2026-12-14, en `814116b3`):
- las pruebas tocadas (`test_proveedor_gemini`, `test_cliente_uno_por_uno`, `test_asistente_cotizaciones_casos_construidos`,
  `test_arquitectura_asistente`, `test_api_admin_asistente`, `test_extractor_ia`, `test_medicion_corrida`,
  `test_medicion_grabaciones`, `test_formatos_de_clave`, `test_asistente_instalacion`,
  `test_manifiesto_alimenta_casos_construidos` y `test_arquitectura_casos_construidos`) con `-W error -n 3 --dist
  loadfile`: «exit=0»;
- `uv run ruff check .` → «All checks passed!»; `uv run mypy` → «Success: no issues found in 288 source files»;
  `uv run python scripts/meta_datos.py` → «RESULTADO: 4/4 metas OK»;
- la suite completa (`uv run pytest -W error -q -n 3 --dist loadfile`): 18.238 en verde y 1 en rojo (contando los
  caracteres de progreso), sin omitidas:

```
=========================== short test summary info ===========================
FAILED tests/unit/test_experimento_congelado_vigente.py::test_los_archivos_del_auditor_siguen_como_se_congelaron
```

Es la del congelado, la única esperada. Ningún archivo nuevo de `archivos_del_auditor` cambió en estas correcciones
(`precios_ia.json` no se tocó), ni uno de `SELLOS`, ni `core/`. Ninguna prueba ni ningún guion llamó a Google: los
guiones usan servidores de `127.0.0.1` y transportes falsos.

## Rojo esperado en la suite del carril

| Tras | Prueba en rojo | Mensaje | Se arregla con |
|---|---|---|---|
| T3 | `tests/unit/test_experimento_congelado_vigente.py::test_los_archivos_del_auditor_siguen_como_se_congelaron` | `assert ['auditor cambio desde el congelado'] == []` | El re-congelado con acta al final del carril |
| T6 | La misma, y ninguna otra | El mismo | El mismo |
| T7 | La del congelado, y ninguna otra de T7. Las tres del PR #232 ya no fallan: las arregló la unión de `ea93c105` (`62a780ae`) | El mismo | El re-congelado |
| T12 | La del congelado, y ninguna otra: `asistente/precios_ia.json` está en `archivos_del_auditor` | El mismo | El re-congelado |
| T6, seguridad (unión del PR #232) | `test_api_admin.py::test_respaldar_con_error_de_base_da_503_y_no_422`, `test_api_casos.py::test_un_caso_que_no_se_puede_preparar_da_503_y_no_queda_elegido`, `integration/test_api_preparar_base.py::test_una_base_mas_nueva_responde_503_y_no_se_toca` | `assert 'versión más nueva' in 'No se pudo leer o guardar en la carpeta de trabajo. Intente de nuevo.'` | El PR #232 (fallan también en su CI); no son de T6 |

Suite completa tras T3 (`uv run pytest -W error -n auto --dist loadfile`, 2026-12-12): `2 failed, 16393 passed in
1655.50s`. La segunda falla, `tests/integration/test_arranque_real.py::test_arranca_en_el_bucle_local_y_se_detiene`
(«Uvicorn no respondió en 150 s»), fue de carga en paralelo: sola pasa (`1 passed in 31.99s`) y `import api.main`
funciona. No es del carril.

Suite completa tras T6 (`uv run pytest -W error -q -n auto --dist loadfile`, 2026-12-13, en `ad8aaa9b`): 16.685 pruebas, **1 en rojo** (la del congelado) y 16.684 en verde, sin omitidas. Con `-q` en `addopts` y `-q` en la
orden, pytest no imprime la línea del total: los números salen de contar los caracteres de progreso. `test_arranque_real` pasó esta vez.

Suite completa tras las correcciones de seguridad de T6 (`uv run pytest -W error -n auto --dist loadfile`, 2026-12-13, en `69f60b53`): `5 failed, 16728 passed in 1925.12s`. Las cinco son:
- la del congelado;
- las tres del PR #232 (tabla de arriba);
- `tests/integration/test_arranque_real.py::test_arranca_en_el_bucle_local_y_se_detiene`, de carga en paralelo: sola pasa
  (`1 passed in 34.70s`).

Suite completa tras T7 (`uv run pytest -W error -n auto --dist loadfile`, 2026-12-13, en `0b1ff7eb`): `3 failed, 16828
passed in 2179.53s`. Las tres son:
- la del congelado;
- `tests/integration/test_arranque_real.py::test_arranca_en_el_bucle_local_y_se_detiene` («Uvicorn no respondió en
  150 s»), de carga en paralelo;
- `tests/integration/test_primer_arranque_servidor.py::test_un_servidor_real_emite_el_codigo_crea_al_administrador_y_no_imprime_secretos`
  (`ConnectionAbortedError` 10053), de la misma carga.

Las dos de arranque pasan solas: `2 passed in 54.40s`.

Suite completa tras T8 (`uv run pytest -W error -n auto --dist loadfile`, 2026-12-13, en `374c13c3` con los docs de
`a60447a7`): `2 failed, 16904 passed in 1962.86s`. Las dos son:
- la del congelado (`assert ['auditor cambio desde el congelado'] == []`);
- `tests/integration/test_arranque_real.py::test_arranca_en_el_bucle_local_y_se_detiene` («Uvicorn no respondió en
  150 s»), de carga en paralelo. Sola pasa: con la del congelado, `1 failed, 1 passed in 36.95s` (la que falla es la
  del congelado).

## Capacidad B en el carril (2026-12-14)

**Por qué B entra aquí.** La capacidad B («Revisar el sentido», [especificación de B](../especificaciones/2026-12-02-capacidad-b-design.md))
toca archivos congelados: `asistente/propuestas.py` en su T1 y, más adelante, `asistente/privacidad.py` (T4). Eugenio
decidió **un solo** re-congelado al final del carril, con acta y árbitro; B entra en ese mismo re-congelado y no abre
otro. Sus tareas viven en la rama `feature/capacidad-b-base`, que sale de `feature/capacidad-a-carril` en `8e591051`.
El rojo esperado es el mismo de A: solo
`tests/unit/test_experimento_congelado_vigente.py::test_los_archivos_del_auditor_siguen_como_se_congelaron`.

| Tarea | Commit | Archivo congelado | Por qué | Diff mínimo |
|---|---|---|---|---|
| T0 | `eee9efe0` | ninguno | El contrato pasa a `asistente/sentido/contrato.py` y la vista a `asistente/sentido/vista.py`; cambian `scripts/medicion_ia/__init__.py` y `scripts/medicion_ia/banco_sentido.py`, que no son del congelado | — |
| T1 | `9c5a57f5` | `asistente/propuestas.py` | El tipo `SENTIDO`, su clave `S:<fila>:<tipo>` y que `aplicar` lo salte como a `SIN_PARTIDA` (§3.4) | +3 líneas y 2 cambiadas: `SENTIDO = "sentido"` (37); la rama de `clave` (81-82); la condición de `aplicar` (136) y una línea de su docstring (130) |
| T2 | `92fb58fc` | ninguno | `METADATA_IA` entra en `METADATAS_INSTALACION` (`migraciones/metadatos.py`) y la revisión `ins_0020_ia` crea las tablas `ia_*` en `instalacion.db`; ni `asistente/registro.py` ni las migraciones son del congelado | — |
| T3 | `bb1375c8` | ninguno | `validar_aviso` vive en `asistente/sentido/validacion.py`, nuevo; reutiliza `_Estricto` de `asistente/herramientas.py` sin cambiarlo | — |

Diff literal de T1 en el congelado:

```diff
--- a/asistente/propuestas.py
+++ b/asistente/propuestas.py
@@ -34,6 +34,7 @@ class TipoPropuesta(StrEnum):
     OBSERVACION_PRECIO = "observacion_precio"
+    SENTIDO = "sentido"
@@ -77,6 +78,8 @@ class Propuesta:
         if self.tipo is TipoPropuesta.PARTIDA:
             return fila["codigo"]
+        if self.tipo is TipoPropuesta.SENTIDO:
+            return f"S:{fila['fila']}:{fila['tipo']}"
         return fila.get("id") or fila.get("necesidad", "")
@@ -124,13 +127,13 @@ def aplicar(
-    No toca el `borrador` recibido (es inmutable). Las `SIN_PARTIDA` no cambian el borrador.
+    No toca el `borrador` recibido (es inmutable). Las `SIN_PARTIDA` y `SENTIDO` no lo cambian.
@@
-        if propuesta.tipo is TipoPropuesta.SIN_PARTIDA:
+        if propuesta.tipo in (TipoPropuesta.SIN_PARTIDA, TipoPropuesta.SENTIDO):
```

**Lo que el árbitro tiene que comprobar en T1:**
- Ningún camino del auditor lee `TipoPropuesta.SENTIDO`; `asistente/experimento/ejecucion.py` solo lee los tipos del
  banco, que no la usan.
- Para los demás tipos, `clave` y `aplicar` hacen lo mismo que antes: lo prueban las ocho pruebas que ya había en
  `tests/unit/test_asistente_propuestas.py`, que no cambiaron.

**T0, la carga de la medición.** La carga JSON de `scripts/medir_sentido.py` sobre `tests/fixtures/sentido/` es idéntica
antes y después del movimiento: SHA-256 `d3f494c7df831a267bcc03d1d16006a6e1d5584672e686b39a23c9c6b68c95bb` en las dos
(la de antes se guardó en el directorio temporal, en `8e591051`, y se comparó con `cmp`). La carga lleva la huella de
`scripts/medir_sentido.py` y de `scripts/medicion_ia/linea_base_sentido.py`, así que esos dos archivos no se tocaron:
siguen importando de `scripts.medicion_ia`, que reexporta el contrato.

**T2, la revisión de la instalación.** La especificación la llamaba `ins_0013_ia` sobre `ins_0012_conteo_anulado`. Alembic
da otra cabeza en esta rama (`ScriptDirectory(...).get_heads()` → `['ins_0019_indices_fk']`), así que la revisión es
`ins_0020_ia` y cuelga de `ins_0019_indices_fk`. Lleva la columna `capacidad` de A (`caso_0030_ia_capacidad`) y los
índices de `sesion_id` de `caso_0026_indices_fk`. Además de las dos aserciones que nombra la fila T2 (la tupla de
`METADATAS_INSTALACION` y la cabeza en `test_migracion_instalacion.py`), la cabeza `ins_0019_indices_fk` estaba fijada en
16 archivos de prueba de migraciones, respaldo y `preparar_base` (26 pruebas en rojo con la revisión y sin ese cambio), y
tres de ellos listaban las tablas exactas de la instalación. Pasaron a `ins_0020_ia` y suman `ia_*` en el commit `d3befdf9` (8 en rojo sin la revisión), como hizo cada
revisión anterior de la instalación.

**T3.** La capa 4 de la §3.3 (un segundo aviso con la misma fila y el mismo tipo se ignora) no es un rechazo y necesita
los avisos ya aceptados: queda para el revisor de T5, no para `validar_aviso`.

### Revisión independiente de T0 a T3 (2026-12-14): APROBADA CON OBSERVACIONES

Rojo `bfbced35`, verde `22a7c461`.

| Tarea | Commit | Archivo congelado | Por qué | Diff mínimo |
|---|---|---|---|---|
| Revisión de T3 | `22a7c461` | `asistente/propuestas.py` | `OBSERVACION_PRECIO` de A entra en la misma tupla que `SIN_PARTIDA` y `SENTIDO`: antes `aplicar` la buscaba en `TABLA_DE` y fallaba con `KeyError`. Prueba: `test_aplicar_una_observacion_de_precio_deja_el_borrador_igual` | Con las tres en la tupla la línea mide 114 columnas y ruff la parte en 5: +4 líneas sobre T1. La línea del docstring de `aplicar` cambia de texto («Las que no van a la hoja no lo cambian.») sin sumar líneas. Total del archivo desde `8e591051`: +9 y −2 |

Diff literal de `aplicar` en el congelado desde `8e591051` (la parte de `TipoPropuesta` y de `clave` sigue igual que en
T1):

```diff
-    No toca el `borrador` recibido (es inmutable). Las `SIN_PARTIDA` no cambian el borrador.
+    No toca el `borrador` recibido (es inmutable). Las que no van a la hoja no lo cambian.
@@
-        if propuesta.tipo is TipoPropuesta.SIN_PARTIDA:
+        if propuesta.tipo in (
+            TipoPropuesta.SIN_PARTIDA,
+            TipoPropuesta.SENTIDO,
+            TipoPropuesta.OBSERVACION_PRECIO,
+        ):
```

Las demás correcciones viven fuera del congelado:
- H1, H2, H3, H4, H5 y H7 en `asistente/sentido/validacion.py`;
- H1 también en `aplicacion/cifras.py`: `cifras_ilegibles_en` y `_lectura`, que ahora comparte `cifras_en`;
- `asistente/sentido` entra en `[tool.mypy] files` y en `MYPY_ESTRICTO_MINIMO`.

- **H1.** `cifras_ilegibles_en` cuenta las cifras Unicode de categoría Nd con `str.isdecimal`, no con `str.isdigit`.
  `isdigit` también es verdadero para los superíndices, y «m²» o «m³» en una evidencia se rechazarían sin motivo.
- **H7.** Los nombres se alinearon: `Rechazo(causa, motivo)`, con la enumeración `Causa` en
  `asistente/sentido/validacion.py`. Es otra `Causa`, distinta de la de `asistente/validacion.py`: se importan
  cualificadas. T5 registra `rechazo.causa` en `ia_llamadas.resultado` y `rechazo.motivo` en `ia_llamadas.motivo`.
- **Tope.** Una prueba fija `TOPE_EVIDENCIA == TOPE_MENSAJE == 500`.

**Hallazgo de A (corregido el 2026-12-14 por decisión del orquestador; ver abajo).** El validador de la capacidad A
(`asistente/cotizaciones/validacion.py`) **acepta** un precio cuando, en su fragmento, una cifra ASCII está pegada a
cifras de ancho completo o arábigo-índicas. Esas otras cifras no las ve el rastreo de `cifras_en`, así que el tramo
ASCII se lee solo. Las cuatro entradas exactas que se aceptan, todas con `precio="10,22"`, `moneda="USD"` y el texto
del documento igual al fragmento:

| Fragmento | Lo que dice el documento | Resultado |
|---|---|---|
| `- Cemento Portland tipo I: USD \uff1110,22 el saco` (U+FF11 y después «10,22») | 110,22 | ACEPTADA |
| `- Cemento Portland tipo I: USD \u066110,22 el saco` (U+0661 y después «10,22») | 110,22 | ACEPTADA |
| `- Cemento Portland tipo I: USD 10,22\uff15 el saco` («10,22» y después U+FF15) | 10,225 | ACEPTADA |
| `- Cemento Portland tipo I: USD 10,22\u0665 el saco` («10,22» y después U+0665) | 10,225 | ACEPTADA |

Cuando todas las cifras son de ancho completo o arábigo-índicas («USD １０,22», «USD １０,２２», «USD ١٠,٢٢»), la línea
se rechaza con `numero_ausente_de_la_cita`. La sonda está en el directorio temporal de la sesión (`sonda_a.py`). La
corrección posible sería la misma de B: rechazar el fragmento del precio si `cifras_ilegibles_en` no sale vacío.

**Corrección del hallazgo de A (2026-12-14).** Rama `feature/capacidad-a-cifras-ilegibles`, desde
`feature/capacidad-a-carril` en `f90afb4f`. Rojo `00a885e8`: las cuatro entradas de la sonda y una tasa con U+FF11
delante de 36,50, las cinco salían `LineaAceptada`. Verde `dff37da6`: `_cifra_en_la_cita`
(`asistente/cotizaciones/validacion.py`, capas 3 y 5, precio y tasa) rechaza con `numero_ausente_de_la_cita` si
`cifras_ilegibles_en(cita)` no sale vacío. Se reutiliza esa causa porque `Causa` vive en `asistente/validacion.py`, que
es del congelado, y no se crea ninguna nueva. Ningún archivo congelado cambia. «m²» y «m³» siguen pasando
(`test_los_superindices_de_m2_y_m3_no_son_cifras_ilegibles`). Las pruebas de cotizaciones, medición, extractor, casos
construidos, manifiesto y cifras dan 1739 en verde.

## Capacidad B, T4 a T6 (2026-12-14)

Rama `feature/capacidad-b-t4-t6`, que sale de `feature/capacidad-a-cifras-ilegibles` en `c219828b`. Sin IA real: solo el
proveedor guionado.

| Tarea | Rojo | Verde | Archivo congelado | Por qué | Diff mínimo |
|---|---|---|---|---|---|
| T4 | `af252a0d` | `defb8fec` | `asistente/privacidad.py` | `vista_para_sentido`, la única lista blanca de B (§3.5): la lista blanca vive en un solo módulo | +31 líneas, ninguna cambiada: 2 del docstring del módulo, 2 importaciones (`texto_de_cifra` y `asistente.sentido.contrato as sentido`) y la función (27) |
| T5 | `49a4dbb8` | `e448c527` | ninguno | `asistente/sentido/revisor.py` y `asistente/sentido/servicio.py`, nuevos. Usan `MotivoFin` de `asistente/orquestador.py` y `TipoPropuesta` y `EstadoPropuesta` de `asistente/propuestas.py` sin cambiarlos | — |
| T6 | — | `f2245eba` | ninguno | Solo una prueba: el comportamiento lo construyó T5 | — |

Diff literal de T4 en el congelado:

```diff
diff --git a/asistente/privacidad.py b/asistente/privacidad.py
index a9ae289f..b007a451 100644
--- a/asistente/privacidad.py
+++ b/asistente/privacidad.py
@@ -6,6 +6,8 @@
 * Cotizaciones (capacidad A, §3.10, RNF-33): solo la cotizacion del proveedor, solo si D2 lo
   permite (`D2_VIGENTE`, en `asistente/cotizaciones/envio.py`; hoy «No»: no sale del equipo), sin
   secretos y con los nombres conocidos reemplazados (`preparar_envio`).
+* Sentido de los APU (capacidad B, §3.5): `vista_para_sentido`, la lista ampliada con los insumos,
+  sus cantidades, el rendimiento y las celdas; las cifras con coma decimal y sin precios.
 * De las partidas de MaPreX, en modo nube solo el codigo y la unidad (P7, ratificada por Eugenio el
   2026-10-11).
 * Todo texto que una herramienta devuelve es dato NO confiable: se limpia (categorias Unicode `Cc`
@@ -22,9 +24,11 @@ from collections.abc import Iterable, Mapping
 from decimal import Decimal
 
 from adapters.espacio import Espacio
+from aplicacion.cifras import texto_de_cifra
 from aplicacion.hoja import Borrador
 from asistente.catalogo import PartidaVista
 from asistente.proveedores.base import a_json
+from asistente.sentido import contrato as sentido
 from core.verification.informe import InformeAuditoria
 from seguridad import formatos_de_clave
 
@@ -150,6 +154,33 @@ def resumen_del_borrador(borrador: Borrador) -> dict[str, object]:
     }
 
 
+def vista_para_sentido(vista: Iterable[sentido.PartidaVista]) -> dict[str, object]:
+    """Lo que ve el modelo de un libro para revisar el sentido (capacidad B, §3.5): cada texto con
+    `limpiar` y cada cifra con `texto_de_cifra`, no con `_n` (1,234 llegaria «1.234»)."""
+    partidas: list[dict[str, object]] = []
+    for p in vista:
+        datos: dict[str, object] = {
+            "fila": p.fila,
+            "descripcion": limpiar(p.descripcion),
+            "unidad": limpiar(p.unidad),
+            "celdas": {k: limpiar(v) for k, v in p.celdas.items()},
+        }
+        if p.rendimiento is not None:
+            datos["rendimiento"] = texto_de_cifra(p.rendimiento)
+            datos["componentes"] = [
+                {
+                    "codigo": limpiar(c.codigo),
+                    "descripcion": limpiar(c.descripcion),
+                    "unidad": limpiar(c.unidad),
+                    "cantidad": texto_de_cifra(c.cantidad),
+                    "celda": limpiar(c.celda),
+                }
+                for c in p.componentes
+            ]
+        partidas.append(datos)
+    return {"partidas": partidas}
+
+
 def describir_partida(partida: PartidaVista, *, nube: bool) -> dict[str, object]:
     """Codigo y unidad siempre; la descripcion no viaja si la partida es de MaPreX en modo nube."""
     datos: dict[str, object] = {"codigo": partida.codigo, "unidad": partida.unidad}
```

**Lo que el árbitro tiene que comprobar en T4:** ningún camino del auditor ni de «armar» llama a `vista_para_sentido`,
y las funciones que ya estaban no cambian. Lo prueban `tests/unit/test_asistente_privacidad.py`, sin cambios, y el
experimento, que no la importa.

**T4. El permiso y D2.**
- `ConfiguracionIA` gana `sentido_en_la_nube` (apagado), `sentido_permiso_fecha` y `sentido_permiso_carta`. Encenderlo
  sin la fecha y la carta es un `ValueError`. `asistente/configuracion.py` no es del congelado.
- `asistente/sentido/disponibilidad.py::disponibilidad_de_sentido` decide en este orden: asistente apagado (el motivo
  `APAGADO` de la fábrica), proveedor no disponible, proveedor local (se ofrece), nube sin permiso y nube con permiso
  pero D2 «No».
- D2 se lee con `puede_leer_cotizaciones` (`asistente/cotizaciones/envio.py`), que aplica la tabla única de D2 para el
  texto con `D2_VIGENTE` al llamar. **Con la decisión vigente (D2 = «No»), B no se ofrece en la nube aunque haya
  permiso.** La medición irá por casos construidos, como en A.
- La fábrica no se toca: unir `proveedor_de_sentido` a `asistente.fabrica.proveedores` es de T10.

**T5. Decisiones propias:**
- **El tope de costo y el de tiempo se miran al cerrar cada turno.** El turno ya pagado se procesa y el siguiente no se
  pide. La prueba del turno exacto da `tope_de_costo` con tope 0,002 USD y `terminar` con 0,0021.
- **Fin cortado (`FinTurno.LIMITE`).** El turno se registra (se pagó), sus llamadas no se procesan y la revisión
  termina como `limite_de_salida`.
- **Rechazos seguidos.** Al tercer rechazo seguido la revisión se detiene y no se procesa lo que quedaba del turno. Un
  aviso válido, o uno repetido, reinicia la cuenta.
- **Capa 4.** Un aviso con la misma fila y el mismo tipo que uno ya aceptado es «repetido»: va a `ia_llamadas` con
  `resultado="repetido"`, no crea propuesta y no cuenta como rechazo.
- **Nombres en `ia_llamadas`.**
  - Una herramienta desconocida es un rechazo de causa `esquema`.
  - Una llamada válida queda con `resultado="propuesta"`, `motivo="valida"` y `respuesta` = el id (`P1`, `P2`…).
  - Una pasada del tope de avisos queda con `resultado="descartado"` y `motivo="tope_de_avisos"`.
  - `terminar_revision` queda con `resultado="terminar"`.
- **Excepciones.** Una excepción que no sea `ErrorDeProveedor` cierra la sesión como `error_de_proveedor` y se
  relanza: no se esconde un defecto.
- **Lo que se guarda.**
  - `ia_sesiones.pedido` = `revisar_sentido; instrucciones=sentido-1; vista=<sha256 del texto enviado>`.
  - `ia_sesiones.topes` = `TopesDeRevision.registrados()`.
  - El texto de cada turno se guarda con `limpiar(texto, 500)`. La prueba de RNF-35 busca en todas las tablas textos
    de la vista que ningún aviso cita, y no los encuentra.
- **Sin registro.** `RevisorIA` funciona sin registro (`registro=None`, la medición): no escribe nada.

**T6.** No tiene rojo propio: no hizo falta código de producción. Para que la prueba no fuera vacía se rompió a mano
`RevisorIA.revisar` (que devolviera `[]`): la prueba de la clave entera cayó (1 en rojo y 3 en verde) y, restaurado,
pasan las cuatro. `REVISORES` sigue siendo solo `palabras_clave`.

### Revisión de seguridad de T4 a T6 (2026-12-14)

La revisión de seguridad independiente rechazó `feature/capacidad-a-cifras-ilegibles` y `feature/capacidad-b-t4-t6`.
Las correcciones de A (H6 y H7) van en su rama: rojo `88da183a`, verde `00d159a8`. Esa rama se unió a la de B
(`273eafc3`). Las de B van en `feature/capacidad-b-t4-t6`: rojo `cda12f26`, verde `cc1e7199`. **Ningún archivo
congelado cambia en esta ronda:** `asistente/privacidad.py` sigue como lo dejó T4.

| H | Qué era | Corrección | Prueba |
|---|---|---|---|
| H1 (bloqueante) | La vista enviada quedaba en `ia_llamadas`: el nombre de la herramienta y los argumentos se guardaban enteros (3.508 a 4.163 caracteres, con tramos de 501 de la vista) | El nombre se guarda cortado a 40. En un rechazo de `esquema` los argumentos son solo `{"claves", "sha256"}`. En lo demás, cada texto pasa por `limpiar` a 500, las listas se cortan a 4 elementos y las claves a 40 (`_registrables`) | `test_h1_la_vista_no_queda_en_ia_llamadas_aunque_el_modelo_la_repita`, con las tres formas de eco (evidencia, campo de más y nombre de herramienta); `test_h1_los_argumentos_de_un_rechazo_que_cumple_el_esquema_se_guardan_recortados` |
| H2 | `revisar_libro` no aplicaba D2 ni el permiso | `revisar_libro` recibe la `ConfiguracionIA` y llama primero a `disponibilidad_de_sentido`. Si B no está disponible, devuelve `RevisionNegada(no_disponible)` sin leer el libro, sin abrir sesión y sin enviar nada | `test_h2_el_servicio_no_envia_nada_a_la_nube_si_b_no_esta_disponible`, con el asistente apagado, sin permiso y con permiso pero D2 «No»: `recibidos == []` |
| H3 | La vista dejaba salir claves, nombres y precios escritos en celdas de texto | `asistente/sentido/vista.py::vista_saneada`, no en `privacidad.py`. Si un texto trae una clave (`contiene_secreto`), lanza `LibroConSecreto` y el servicio devuelve `RevisionNegada(secreto)`. Reemplaza los `NombresConocidos` y el cliente, el contratista, la obra y la ubicación de la PORTADA (`sin_nombres_conocidos`, el reemplazo de A). Tapa con `<cifra>` toda cifra suelta igual a un precio del libro: insumos, líneas, subtotales del APU y totales (`aplicacion/cifras.py::tapar_cifras`; «m3» y «Bs.250» no se tapan). El validador compara contra la vista saneada | Las tres `test_h3_*` con el libro hostil de `ataque_b_vista.py` |
| H4 | El tope de costo se pasaba: 1,9 + 1,9 = 3,8 con tope de 2 | Antes del turno 1, si `Tarifa.cota(fichas_de_entrada_cota(…), topes.salida)` pasa el tope, no se envía ni se registra (`tope_de_costo`, 0 turnos). Antes del turno 2, se estima como el turno 1 y no se pide si el total pasaría el tope | `test_el_tope_de_costo_no_pide_un_turno_que_lo_pasaria`, `test_un_turno_de_1_9_usd_no_deja_pedir_otro_con_tope_de_2` y `test_si_la_cota_del_primer_turno_pasa_el_tope_no_se_envia_ni_se_registra` |
| H5 | El permiso se encendía con `"no"`, `"x"` y `"x"` | `__post_init__` exige booleanos en `activo` y `sentido_en_la_nube`, una fecha ISO (`date.fromisoformat`) y una carta con 3 o más letras o cifras. Un `ia_config.json` editado a mano así vuelve a la configuración de fábrica, apagada | `test_h5_*` |
| H6 (A) | El arreglo de A rechazaba «42.5 kg», «1.5 pulgadas», «2.5 mm» y «ref. 12.3456» | En A, `cifras_sueltas_en`: solo cuentan las cifras Nd fuera de los candidatos y los numéricos pegados. Los candidatos ASCII que la regla no lee ya no cuentan. B sigue estricto (`cifras_ilegibles_en`) | `test_h6_*`, con nueve controles |
| H7 (A) | Se colaban «10½» (con 10), «¹10,22» y «10,22²» (con 10,22) | Un carácter con `unicodedata.numeric` (No, Nl) pegado a un candidato es una cifra suelta. «m²», «½ pulgada» y «Ⅳ» sueltos siguen pasando | `test_h7_*` y las pruebas de `cifras_sueltas_en` |
| H8 | La evidencia con U+202E se aceptaba | Una evidencia con caracteres `Cc` o `Cf` se rechaza con causa `esquema`. La de solo invisibles sigue siendo `sin_evidencia`, que se comprueba antes | `test_h8_*` (U+202E, U+200B, tabulador y salto de línea) |
| H9 (diseño) | Una inyección en el libro produce un aviso aceptado con un teléfono («FRAUDE… llame al 0414 5551234», citando la descripción que lo trae) | **No se corrige en código. Es requisito de T8:** la pantalla muestra la evidencia como texto de la IA, marcado como tal, junto al contenido de la celda citada, para que la persona vea de dónde salió. El aviso sigue siendo informativo y no toca el dictamen | — |
| H10 | Se aceptaban avisos que llegaban después de `terminar_revision` | `break` al terminar | `test_h10_lo_que_llega_despues_de_terminar_no_se_acepta` |

**Notas del revisor, atendidas:**
- `_cerrar` va dentro de `contextlib.suppress(Exception)` en el `except`, así que si también falla el cierre se relanza
  la excepción original (`test_si_tambien_falla_al_cerrar_se_relanza_la_excepcion_original`).
- T6 comprueba `len(banco.clave) > 0`.

**Para la integración del adaptador (T10):** el tiempo que queda de los 120 s no se le puede pasar al adaptador,
porque `ProveedorIA.turno(sistema, mensajes, herramientas)` no recibe un tiempo máximo. El revisor mira el reloj al
cerrar cada turno y no pide el siguiente si se pasó. Al unir el adaptador real hay que darle como tiempo máximo lo que
queda, o fijarlo en su construcción.

**Los guiones del revisor:**
- `ataque_a.py`: 13 de 13 OK.
- `ataque_b_revisor.py`: queda cerrado del 1 al 5. El 6 falla con `TypeError`, porque `revisar_libro` exige ahora
  `configuracion` y `nombres`. Una variante con esos argumentos (`ataque_b_vista_saneada.py`) da
  `RevisionNegada(no_disponible)` y `recibidos: 0` en los tres casos.
- `ataque_b_vista.py` sigue mostrando la fuga porque usa `vista_de_libro`, la traducción cruda que usa el banco de
  desarrollo (cambiarla movería las vistas del banco y la carga de T0). El camino del producto es `vista_saneada`. Por
  ese camino, la variante da `LibroConSecreto` con las claves y no deja salir el cliente, el contratista ni «14,49».

### Segunda pasada de seguridad: H11 a H14 (2026-12-14)

Rama `feature/capacidad-b-t7-t9`, que sale del carril en `a57e5893`. Rojo `b4e8b298` (12 en rojo), verde `f66191f2`.
**Ningún archivo congelado cambia.**

| H | Corrección | Prueba |
|---|---|---|
| H11 | `vista_saneada` normaliza primero cada texto: quita `Cc` y `Cf` y lo pasa a NFKC (`_normal`). Solo después busca la clave, en el texto crudo y en el normalizado; reemplaza los nombres, también normalizados; y tapa los precios | `test_h11_*` (cliente partido por U+200B, contratista en NFD, clave partida) |
| H12 | `_precios` suma lo guardado en cada partida del PRESUPUESTO (también las sin APU) y el redondeo HALF_UP a dos decimales de cada monto. Se tapa la cifra junto a una marca de moneda (`es_marca` de A, también pegada: «Bs.30», «USD10», «15USD», «$ 30»). NFKC antes de tapar | `test_h11_y_h12_*` (8 casos) y `test_h12_los_precios_de_una_partida_sin_apu_no_salen` |
| H13 | **Decisión del orquestador, 2026-12-14.** Se tapan solo las cifras que son precio del libro y llevan decimales o van junto a una moneda. Un entero suelto sin moneda («bloque de 15 cm», «tubo de 4 pulgadas») y una cifra pegada a una letra que no es moneda («m3») quedan. La medición del `RevisorIA` (T9) pasa por la misma `vista_saneada` que el producto. `vista_de_libro` sigue cruda para la carga de T0 y la línea base de reglas | `test_h13_un_entero_suelto_sin_moneda_no_se_tapa_aunque_sea_un_precio` |
| H14 | Antes del turno 2, su cota: `_cota(mensajes, minimo)` con el historial agregado. Como mínimo de fichas de entrada toma las de entrada y salida del turno 1, porque el turno 2 las lleva todas. El caso de 990.000 y 16.384 fichas corta en el tope | `test_h14_el_turno_2_se_acota_con_su_historial_y_corta_en_el_tope` |

`tapar_cifras` (`aplicacion/cifras.py`) recibe ahora la regla (`debe_tapar`) con el texto de antes y el de después de
cada cifra. La regla de B vive en `asistente/sentido/vista.py` (`_tapa_de_precio`), porque `aplicacion` no puede
importar las marcas de moneda de `asistente`. Los guiones `ataque_ronda2.py` y `ataque_ronda2b.py` quedan cerrados.

## Capacidad B, T7: las rutas `/v1/libros/sentido` (2026-12-14)

Rojo `3b3a96ca` (`ImportError` del módulo de rutas; la tabla de acceso en rojo), verde `33bf0168`. **Ningún archivo
congelado ni sellado cambia.** `api/rutas/libros.py` está sellado: el módulo nuevo solo importa de él `ACCESO_LIBROS`,
`ERRORES_DEL_USUARIO` y los ayudantes de la entrada (`_nombre`, `_exigir_extension`, `_leer`).

- **Rutas** (`api/rutas/libros_sentido.py`, con la puerta `ACCESO_LIBROS` desde `api/main.py`):
  - `GET disponible`;
  - `POST vista-previa`;
  - `POST` (la revisión);
  - `POST {sesion}/avisos/{aviso}/decision`.

  Solo traducen HTTP: la lógica está en `asistente/sentido/servicio.py` (`Revisora`, `disponibilidad` con el tope
  mensual de A, `vista_previa`, `revisar_libro` y `decidir_aviso`).
- **`revisora_de_la_instalacion`** devuelve «no conectada» (`NO_CONECTADA`, sin «IA» ni «modelo») hasta T10, que la une
  a la fábrica.
- **Códigos de respuesta:**
  - 409: sin disponibilidad. `revisar_libro` aplica D2 y el permiso.
  - 422: el tope de partidas, una clave en el libro o la cota de costo. Para la cota se traduce el `ResultadoRevision`
    con `sesion=None` y `tope_de_costo`.
  - 503: `tope_mensual`.
  - La decisión usa `decidir_con_conteo` de A: 409 la segunda vez, 404 si no existe, 422 con `editada`.
- **El registro** va por `conexion_de_instalacion_api` (nueva en `api/dependencias.py`), una conexión propia a
  `instalacion.db` que confirma cada escritura.
- **Para T8 (H9):** cada aviso trae `celdas: [{ref, contenido}]`, con el texto de la celda que vio el modelo
  (`textos_citados`, en `validacion.py`), junto a la `evidencia`, que es texto de la IA.
- **La prueba del dictamen:** la respuesta de `POST /v1/libros/auditoria` es la misma antes y después de una revisión.
- **`docs/api.json` regenerado.** Los modelos llevan nombres propios (`VistaPreviaDeSentido`, `AvisoDeSentido`…)
  para no chocar con otros del mismo nombre.
- **`SIN_PERMISO_D2`** ya no dice «modelo».

## Capacidad B, T8: el lector y «Revisión de sentido» (2026-12-14)

Ficha `2e4d90df`, rojo `cae973df`, verde `d63bd6c2`. La ficha de la pantalla, con sus 10 partes, es
[`docs/planes/2026-12-14-ficha-revisar-sentido.md`](../planes/2026-12-14-ficha-revisar-sentido.md) y se escribió antes del
código. **No se toca Python ni ningún archivo congelado o sellado**: solo cambian `frontend-desktop/src/` (que no está en
`archivos_del_auditor` ni en los `SELLOS`) y la ficha. `docs/api.json` no cambia: el contrato es el de T7.

**Qué se construyó**
- `frontend-desktop/src/api/sentido.ts`: un lector por ruta de T7 (`disponibilidadDeSentido`, `vistaPreviaDeSentido`,
  `revisarSentido` y `decidirAviso`), armado con `lectores.ts`. Rechaza como `respuesta_invalida` un código fuera de «S1» a
  «S4», un estado desconocido, una celda sin `contenido`, un costo con coma o un número, y no deja pasar lo que no declara.
- `frontend-desktop/src/visor/ListaSentido.tsx`, con `logicaSentido.ts` (lo puro) y sus estilos en `visor.scss`. Va en el
  panel lateral del `Visor`, **debajo** de `ListaHallazgos` y como hermano suyo (no dentro), con el título «Revisión de
  sentido (IA, informativa)». `Visor.tsx` solo lo monta, con la clave del SHA-256 del libro abierto.
- El libro que se revisa es el que ya está abierto en el visor (`archivo`): no se vuelve a subir.

**Cómo se cumple H9** (un libro con texto inyectado no puede hacerse pasar por Sílice ni por la IA)
1. Cada aviso tiene dos cajas, cada una un `role="group"` con su rótulo: «Lo que dice la IA (puede equivocarse)», con la
   `evidencia`, y «Lo que dice el libro (tal cual, de cada celda)», con la `ref` y el `contenido` de cada celda citada. Una
   prueba comprueba que ninguna contiene a la otra y que el texto de una no aparece en la otra.
2. Se distinguen por forma y no solo por color: la de la IA lleva borde discontinuo y fondo alzado; la del libro, borde
   continuo y el fondo de la hoja. Cada rótulo lleva su ícono y su palabra. No se usa ningún token de severidad: los avisos «S»
   son informativos.
3. Todo se pinta como texto de React: no hay `dangerouslySetInnerHTML`. Una prueba mete `<img onerror>`, `<b>` y `<script>` en
   la evidencia y en la celda y comprueba que el DOM no tiene ningún `img`, `b` ni `script`, y que el «Sílice dice:» del libro
   queda dentro de su caja.
4. El texto del libro va en un `bdi` con `unicode-bidi: isolate` y `white-space: pre-wrap`, para que un control de dirección
   (U+202E) no reordene el texto de alrededor.
5. Una referencia que no es una celda de la hoja (`APU-03!Rendimiento`) se ve como texto: no es botón y no lleva a ninguna parte.

**Lo que no cambia** (prueba en `Visor.test.tsx`): el conteo «Hallazgos (n)», el texto completo de la lista de hallazgos, los
filtros por severidad, las pestañas con su resumen por hoja, el número de halos y las llamadas a `/auditoria` y `/replica`
(una sola cada una) son iguales antes y después de una revisión con avisos «S». Sin halos: elegir un aviso solo llama al
`irACelda` de la lista.

**Decisiones de diseño** (la ficha, §9, las marca por confirmar)
- **S1.** «Es un error» envía `aceptada` y «No lo es» envía `rechazada`. Con 409 el aviso queda como «Ya estaba decidido», con
  el `detalle` de la API, sin saber en qué sentido; no cuenta como error marcado.
- **S2.** El motivo sin disponibilidad es el del servidor, salvo que diga «IA», «modelo» o «D2» (palabra entera): entonces sale
  una frase fija en lenguaje llano. `SIN_PERMISO_D2` y los motivos de `asistente/fabrica.py` los traen, y `disponible` no da
  categoría que traducir como en A. El título del apartado conserva «IA» por mandato del diseño §3.6; el mensaje no.
- **S3.** La pantalla no ofrece la vista previa: el lector existe y está probado (cada ruta lo tiene, §3.8), pero hoy no hay
  revisora conectada y no hay nada que previsualizar. Sí dice a dónde irá el texto con `envia_fuera_del_equipo` («este
  equipo» u «otro servicio, fuera del equipo»). «Ver qué se enviaría» va en T10, cuando exista la revisora.
- **S4.** Los avisos no sobreviven a abrir otro libro (clave: SHA-256); cambiar la fecha de la revisión no los borra.
- Con todos los avisos decididos, el paso siguiente es una `FranjaDelPaso`: «Ver la primera celda marcada» si hubo errores, o
  «Revisar otra vez» si no. Los botones de decisión usan `aria-disabled` mientras envían (`BotonOcupado`) y el foco pasa a la
  línea que dice qué quedó decidido.
- Sin permiso (403) el apartado no se pinta. Una respuesta mal formada de la disponibilidad es un error visible, nunca
  «disponible».

**Pruebas** (rojo visto fallar por la razón correcta antes del verde): `sentido.test.ts` (13), `logicaSentido.test.ts` (12),
`ListaSentido.test.tsx` (49) y 6 nuevas en `Visor.test.tsx`. Dos pruebas ajenas se tocaron porque la consulta de disponibilidad
del apartado nuevo las alteraba: `Visor.test.tsx` («al montar toma el archivo que Inicio dejó pendiente») contaba todas las
llamadas de red y ahora cuenta las del libro, y `VisorPdfHallazgos.test.tsx` («el error de un libro anterior…») devolvía el
mismo 500 del PDF a toda ruta desconocida. La prueba de `descartadosEnPalabras` se vio fallar (`is not a function`) antes de
escribir la función, pero su rojo va en el commit verde, no en el rojo.

**Comprobación:** `npm run lint` limpio; `npx vitest run --maxWorkers=3`, 406 archivos y 6.377 pruebas en verde; `npm run
build` ok; `npm run duplicado` 0,61 % (umbral 1 %); `npm run muerto` sin hallazgos. Sin captura de pantalla ni prueba en
navegador: la pantalla con avisos solo existe con una revisora, que llega con T10.

## Capacidad B, T9: la medición con su cota (2026-12-14)

Rojo `20cdf7c8` (los dos archivos de prueba no se importaban: falta `CostoDelLibro` en `asistente.sentido.servicio`, y con
él `costo_por_libro` y `scripts.medicion_ia.sentido_ia`), verde `b90ac6b3`. Sin IA real: cuerpo, lector y cliente de
mentira (`tests/fixtures/medicion_ia/`). **Ningún archivo congelado ni sellado cambia** (cruzado con
`archivos_del_auditor` de `asistente/experimento/protocolo.json`). No se toca T10: la fábrica, `REVISORES` y el adaptador
siguen igual.

**Qué se construyó**
- `scripts/medicion_ia/sentido_ia.py` (nuevo): `ronda_de_sentido` reproduce cada revisión (libro y repetición r) con el
  `RevisorIA` del producto sobre el `ProveedorGrabado` de A. Lo que el revisor pide y no está grabado es la ronda
  siguiente: primero los turnos 1; después, solo los turnos 2 que pidió porque hubo rechazos; con todo grabado, nada.
  `correr_ronda` prepara con los turnos por venir y después corre con la `Corrida` de A (diario, cerrojo, reanudación y
  gasto sin cambios).
- `scripts/medicion_ia/corrida.py`: `PorVenir` y `preparar(..., por_venir=...)`; el resumen dice «y n turnos por venir»
  cuando los hay (sin ellos, el texto de A no cambia).
- `asistente/sentido/revisor.py`: `fichas_de_entrada(mensajes, anterior)`, la regla única de las fichas de un turno (con el
  mínimo de H14), ahora pública para que la medición no cuente por su cuenta. El revisor se porta igual.
- `asistente/sentido/servicio.py`: `preparar_vista` (la lectura, el tope de partidas y la `vista_saneada`, sin la
  disponibilidad), `CostoDelLibro` y `costo_por_libro` (RF-242); `vista_previa` cuenta con `fichas_de_entrada`.

**Decisiones**
- **H13.** La medición arma la vista con `preparar_vista`, la misma `vista_saneada` del producto. Lo prueba un nombre
  conocido que cambia el texto enviado: es el de la vista saneada y no el de la cruda.
- **D2 = «No».** `ronda_de_sentido` solo acepta `CasoConstruido` (cargado de las fixtures o de un `BancoSellado`); otra
  cosa es `TypeError` antes de enviar nada. Salta solo la disponibilidad (D2 y el permiso), como A salta solo D2. Que
  `ClienteUnoPorUno` acepte las peticiones de B con D2 = «No» es de T10, con el adaptador.
- **La cota de los turnos 2 que todavía no existen** (corrida §5): por cada turno 1 por enviar, `turnos - 1` turnos por
  venir, cada uno con las fichas del turno 1 más el tope de salida (16.384) más el texto máximo de los rechazos. Ese texto
  es `TEXTO_DE_RECHAZOS = 10.000` bytes, el supuesto del diseño de la corrida, §8. Si el turno 2 real resulta mayor, la
  `Corrida` vuelve a comprobar el tope con su petición antes de enviarla.
- **Los topes.** `correr_ronda` llama a `preparar` con los turnos por venir: si lo gastado más esa cota pasa el tope de
  la corrida, `TopeExcedido` y el cliente no recibe nada (la prueba usa un tope que alcanza para los turnos 1 y no para
  los 2).
- **El informe de costo por libro.** La reproducción registra en una base `ia_*` en memoria, con `proyecto =
  proyecto_del_libro(datos)` como el producto; el informe es `costo_por_libro`, la misma función del servicio (RF-242).
  `costo_por_libro(conexion)` devuelve, por `proyecto`, las revisiones, los turnos, las fichas y la suma de
  `ia_turnos.costo`; solo cuentan las sesiones de `capacidad="sentido"`. Todavía no tiene ruta ni pantalla.
- **El turno de una petición** es 1 más los mensajes del asistente que lleva; el anterior de un turno 2 es el último que
  devolvió el grabado (el revisor pide los turnos de una revisión seguidos).

**Pruebas**
- `tests/unit/test_medicion_sentido_corrida.py` (9): un banco de 2 libros de `construir_banco` escrito en `tmp_path` y
  abierto con `BancoSellado`, k = 2 y `Tarifa(2, 10)`.
  - La cota impresa es la calculada a mano, con los 4 turnos 2 por venir.
  - La ronda 2 envía solo los 2 turnos 2 de LIB-01.
  - Hay 6 claves distintas: turno 1 y turno 2, y r = 1 y r = 2.
  - Reanudar con todo grabado no crea ningún trabajo, ni con otro conductor.
  - El costo registrado es 0,020 en LIB-01 y 0,008 en LIB-02; lo gastado, 0,028, es igual a la suma y no pasa de la cota.
  - La medición final detecta las 4 siembras sin falsos avisos.
- `tests/unit/test_sentido_costo.py` (2): la prueba que pide RF-242.

**La carga de T0.** `scripts/medir_sentido.py` y `scripts/medicion_ia/linea_base_sentido.py` no cambian. La carga de
`uv run python scripts/medir_sentido.py --banco tests/fixtures/sentido --salida <dir temporal nuevo>` es idéntica a la
guardada (`cmp` sin diferencias), con el SHA-256 `d3f494c7df831a267bcc03d1d16006a6e1d5584672e686b39a23c9c6b68c95bb` en las
dos.

**Comprobación:** `uv run pytest -W error -n 3 -p no:cacheprovider` sobre las pruebas tocadas y sus vecinas (17 archivos
de `tests/unit/` y `tests/integration/test_manifiesto_alimenta_casos_construidos.py`): 1702 en verde. `uv run ruff check
.` limpio; `uv run mypy` sin errores en 296 archivos; `scripts/meta_datos.py` 4/4. La suite completa queda para el
orquestador.

## Capacidad B: tercera pasada de seguridad (H15 a H22) y diseño (D1 a D6, S4) (2026-12-14)

Rama `feature/capacidad-b-t7-t9`. Seguridad: rojo `b40de54f` y verde `346c95bd`. Diseño: rojo `9c0325d4` y verde `245a9cb5`.
**Ningún archivo congelado ni sellado cambia.** No se tocan `api/rutas/libros.py` ni `core/`.

| H | Corrección | Prueba |
|---|---|---|
| H15 | `_normal` quita también los invisibles por omisión que no son `Cf`, pasa a NFKC y lleva cada cifra Nd a ASCII; la clave se busca en ese texto. B reconoce, además de las marcas de A, VES, VEF, Bs.D, BsD, BsS, Bs.F, BsF, EUR, € y U$S (`_es_moneda`; la capa 4 de A no cambia), con un punto o un «$» internos y signos sueltos entre la marca y la cifra. Los nombres se comparan también sobre un esqueleto sin separadores ni puntuación | `tests/unit/test_asistente_sentido_seguridad_t7.py::test_h15_*` |
| H16 | Redondeos HALF_UP a 0, 1, 2, 3 y 4 decimales de cada monto (el entero solo se tapa junto a una moneda, por H13). Los miles separados por un espacio, un NBSP, un U+202F, un apóstrofo o un guion bajo se juntan antes de tapar. «1,738» se compara también como 1738 | `test_h16_*` |
| H17 | Las rutas arman los nombres con `nombres_de_la_instalacion`: la empresa propia y los usuarios de `instalacion.db`. Es nueva en `asistente/cotizaciones/servicio.py`, y `nombres_conocidos` de A la usa. Obras no hay: la revisión no tiene caso | `test_api_libros_sentido.py::test_h17_*` |
| H18 | `vista_previa` y `revisar_libro` corren con `run_in_threadpool` | `test_h18_*`: la llamada no ve un bucle de eventos en su hilo |
| H19 | El pedido de la sesión anota `pedida_por` (`quien_anotado`). `decidir_aviso` solo deja decidir a quien pidió o a quien tiene el rol `revisa`; para los demás el aviso no existe (404) | `test_h19_*` |
| H20 | Se procesan como mucho `LLAMADAS_POR_TURNO = 150` llamadas por turno, con ids de hasta `ID_MAXIMO = 64` caracteres. Un turno con más termina la revisión con `tope_de_llamadas`, sin pedir el de corrección. Cada resultado se corta a `CONTENIDO_MAXIMO = 300`. `TEXTO_DE_RESULTADOS` (cada resultado en su peor caso, todo escapado) es ahora el `TEXTO_DE_RECHAZOS` de la medición: deja de ser el supuesto de 10.000 | `test_h20_*` (el patrón [repetido, rechazo, rechazo] de `ataque_rechazos.py`) |
| H21 | `_redondeos` corre en un `localcontext` con la precisión que haga falta: un precio de 1E+30 no rompe | `test_h21_*` |
| H22 | El código de cada insumo pasa por la misma limpieza | `test_h22_*` |

**Decisión del 2026-12-14 (H15, la palabra suelta).**
- Cada palabra de 5 letras o más de un nombre de empresa (empresa propia, cliente o contratista) o de persona
  (usuarios) se tapa también sola, salvo las de `_PALABRAS_COMUNES`, un léxico corto de palabras de razón social y de
  obra: constructora, condominio, inversiones, servicios, ingeniería, grupo…
- Los nombres de obra y de ubicación solo se tapan enteros, porque suelen ser descriptivos («Rehabilitación de
  fachada») y tapar sus palabras quitaría oficios de las partidas.
- El nombre entero se busca sobre el esqueleto solo con 6 letras o cifras o más, y siempre en un borde de palabra:
  «Ana» no se tapa dentro de «ventana».

**Otra decisión del 2026-12-14.** Una cifra con decimales igual a un precio se tapa aunque vaya pegada a una letra
(«14,49c/u», de `ataque_vista.py`). Un entero sigue la regla H13.

**Lo que sigue sin taparse, a propósito:**
- «Friso total 4.358»: un entero sin moneda. Lo deja así la regla H13, aunque sea el subtotal redondeado.
- El «,49» de «USD 14 ,49»: el revisor lo marcó con «?». La cifra 14 sí se tapa.

**Para H9 en `ataque_b_revisor.py`:** queda resuelto en la pantalla (T8).

**Diseño (T8):**
- D1: sin «IA» para la persona. El título es «Revisión de sentido (informativa)» y la caja dice «Lo que dice la lectura
  automática (puede equivocarse)».
- D2: guarda de reentrada; «Revisando…» se ve con la lista vieja a la vista.
- D3: cada aviso tiene un nombre accesible único («S2, Rendimiento fuera de rango, fila 12»), y los botones empiezan
  por su texto visible.
- D4: la ayuda dice «Cada decisión es definitiva en esta revisión.», y la pantalla muestra «Quedan N por decidir. M
  marcados como error.».
- D5: `aria-current="true"`.
- D6: la ficha, alineada con el código.
- S4: aviso visible de que la lista se pierde al abrir otro libro o al recargar.
- S1 a S4 quedan ratificados por el orquestador el 2026-12-14 (ficha §9).
- Pendientes de T10 (ficha §11): D7 (el alto del panel), D8 (la hoja en «Fila N»), «Ver qué se enviaría» (S3/RF-240)
  y atar las peticiones de B a `CasoConstruido` en `_exigir_caso`.

**Los guiones del revisor:**
- `ataque_vista.py`, `ataque_vista2.py`, `ataque_vista3.py`, `ataque_clave.py` y `ataque_enorme.py` quedan
  bloqueados, salvo los dos casos de arriba.
- El «codigo: StopIteration» de `ataque_vista2.py` es del generador de libros: H22 se prueba cambiando el código en el
  libro ya leído.
- `ataque_rechazos.py` falla al leer el turno 2 porque ya no se pide (`tope_de_llamadas`).

**Ajustes del 2026-12-14 (después de la tercera pasada).** Rojo `13f3673e`, verde `d8336018`.
- **Ampliación de H13.** Un entero escrito con separador de miles (punto, coma anglosajona, espacio, NBSP, U+202F,
  apóstrofo o guion bajo) no es una medida como «15 cm». Si es un precio del libro o uno de sus redondeos, se tapa
  aunque no vaya junto a una moneda («Friso total 4.358», «5.056», «4 358»). `_normal` escribe ahora los miles
  separados con punto («4 358» queda «4.358»), para que el separador se siga viendo al tapar. Un entero sin separador
  sigue la regla H13: solo junto a una moneda («Friso de 4358 unidades» queda).
- **Ratificado por el orquestador:** «14,49c/u», una cifra con decimales que es precio, se tapa aunque vaya pegada a
  letras. «USD 14 ,49» se queda como está.
- **H19, sin suplantación.** El esquema de antes reemplazaba «;» por «,» y «=» por «:».
  - **Lo que no se podía:** inyectar un campo. Un nombre «x; pedida_por=Ana <ana>» quedaba como un solo campo, no
    suplantaba a Ana, y la prueba lo confirma.
  - **El fallo:** el reemplazo no era inyectivo. «A;B <v>» y «A,B <v>» quedaban iguales. Para explotarlo, dos
    cuentas tendrían que compartir el login, que es único, pero se corrige igual.
  - **La corrección:** `quien_anotado` escapa ahora por ciento (`urllib.parse.quote(quien, safe="")`). Es inyectivo,
    no deja «;», «=» ni blancos, y no corta el nombre (antes `limpiar` lo cortaba a 80).
  - No hace falta columna ni migración: el campo sigue dentro de `ia_sesiones.pedido`.
  - Las pruebas cubren un nombre con «; pedida_por=…» al pedir y al decidir, y el par «A;B» / «A,B».

## Peldaño 1: el guion, su guía y la revisión de seguridad (2026-12-17)

Rama `feature/peldano-1` (desde `a6357b1a`). Lo corre Eugenio con su clave de la capa gratuita; nada de esto gasta ni
abre la red en las pruebas.

**El guion.** Rojo `6095c611`, verde `70d8e0e4` y guía `f3d3f72a`.
- `scripts/medicion_ia/peldano_1.py` tiene tres órdenes: `guardar-clave`, `correr --carpeta` y `borrar-clave`.
- `guardar-clave` guarda la clave con `ClaveDeIA` bajo `tesis-gemini-gratis`.
- `correr` envía COT-001 a 003 del banco de desarrollo con `ClienteUnoPorUno` + `TransporteHTTP` y `Corrida`. Envía 3
  por vez como mucho, con 13 s entre envíos, y queda en pausa ante un 429. Al terminar escribe `informe.md`.
- La guía es `docs/guias/peldano-1.md`.

**Revisión de seguridad: APROBADA CON OBSERVACIONES.** Los ataques del revisor (`ataque1.py` y `ataque2.py`, en el
scratchpad de la sesión) quedan como pruebas en `tests/unit/test_peldano_1.py`. Rojo y verde por bloque:

| Bloque | Rojo | Verde | Qué |
|---|---|---|---|
| P2, P8 (cosmético) | `2147ae1e` | `575ce79a` | Cambios en `tapar` (`seguridad/formatos_de_clave.py`): busca todos los formatos en el texto original y sustituye una sola vez, sin el «[clave tapada] tapada]» de antes, y la cabecera enmascarada conserva `AIza…`. La `AQ.` pegada a una palabra se tapa con `patron_al_tapar`; la detección conserva su borde |
| P1, P6 (destino) | `4fd54a23` | `24471390`, estilo `8f6a1852` | Una carpeta existente se usa solo si está vacía o tiene `peldano-1.marca`. `scripts/destinos.py` trae `destino_fuera_del_repo` (`DentroDelRepositorio`), que no mira si el destino existe |
| P3 | `7cc7e4ac` | `11ed98ba` | `ClienteUnoPorUno(separacion=…)` espera antes de anotar `enviando`. Por omisión es 0, así que los demás usos no cambian |
| P4, P5, P6, P7, P8 | `811c4ae4` | `527bf5aa` | P4: `CorridaEnCurso` no escribe el informe. P5: `HUELLAS` de los tres casos. P6: `abrir_sin_redirecciones` público. P7: aviso de `uv sync --extra ia` y `WinVaultKeyring` exigido en Windows. P8: `error.close()`. También la guía (paso 0, `AIza`/`AQ.`, historial y portapapeles) |

**Archivo sellado que no se tocó (P6):**
- `scripts/medir_auditoria_libro.py` está en `SELLOS` (`tests/unit/test_sellos_de_reglas.py`), así que no puede
  importar `destino_fuera_del_repo`.
- La regla queda copiada en `scripts/destinos.py` hasta el próximo re-congelado.
- Mientras tanto, `tests/unit/test_destinos.py` comprueba que las dos copias digan lo mismo.
- Archivos tocados en todo el lote: `seguridad/formatos_de_clave.py`, `asistente/proveedores/gemini.py`,
  `scripts/destinos.py` (nuevo), `scripts/medicion_ia/peldano_1.py`, `scripts/README.md`, `pyproject.toml`, las guías
  y las pruebas. Ninguno está en `archivos_del_auditor` ni en `SELLOS`, y `core/` no cambia.

**Diferidos:**
- **Los dos `cast` de `peldano_1.py`.**
  - `cast(Secretos, secretos)`: el `Protocol` `Secretos` de `asistente/clave.py` declara `InvalidTag`, `HashingError`
    y `SecretoCifrado` como atributos mutables, y mypy los trata como invariantes. El arreglo es declararlos de solo
    lectura.
  - `cast("list[Peticion]", …)`: `Corrida.correr` está tipada con `Peticion`, no con un `Protocol` que también
    cumpla `PeticionDeCaso`.
- **La hora del reinicio diario.** El mensaje y la guía dicen «después de las 4:00 a. m.» (medianoche del Pacífico en
  horario de invierno). Con el horario de verano del Pacífico son las 3:00 a. m.
- **`medir_auditoria_libro.py`** pasa a importar `scripts/destinos.py` en el próximo re-congelado de los sellos.

## Capacidad B, T10 sin la corrida real (2026-12-17)

Rama `feature/capacidad-b-t10` (desde el carril en `17ee900f`; trae el carril en `eb63c143`). Sin red, sin clave real y sin
ninguna llamada a Gemini: transportes falsos, el guionado y respuestas escritas a mano. El contrato real contra Google y las
respuestas grabadas son del peldaño 1, que corre Eugenio. `core/` no cambia.

| Bloque | Rojo | Verde | Qué |
|---|---|---|---|
| Gemini con funciones y la guarda de B | `679fc707` | `f87651e1` | Turno 1 y turno 2 de B con las funciones de Gemini; `SentidoDeCaso` y `PeticionDeSentido`; la guarda de `ProveedorGemini.turno` y de `ClienteUnoPorUno` |
| La revisora de la instalación y la hoja del aviso | `705ad4f6` | `204e2aa6` | `elegir_revisora` y `instalacion.revisora_de_sentido`; `hoja` en `AvisoDeSentido` (D8); `asistente/sentido/preparacion.py` |
| La medición de B | `8be6b01c` | `ed893cc3` | Punta a punta con `ClienteUnoPorUno` y un Gemini de mentira; `manifiesto_de_b`; `REVISORES["ia"]`, `ejecutar_ia`, k y pass^k |
| La pantalla | `f867d455` | `6f343e7a` | «Ver qué se enviaría» (RF-240), D7 y D8 |
| Hallazgo de la trazabilidad (ADR 18) | `a319f442` | `4c03ae94` | 409, 413 y 415 declarados en las dos rutas que reciben el libro |
| Trazabilidad | — | `64b4f6a2` | RF-233 y RF-240 con su fila en §8.0m; `RF_SIN_PRUEBA` vacía |

**Decisiones (2026-12-17), con su porqué:**
- **B con Gemini usa las funciones de Gemini, no la salida estructurada.** La salida estructurada es una sola herramienta (la de
  A) y B tiene dos (`avisar_sentido` y `terminar_revision`) y varias llamadas por turno. Con varias herramientas,
  `peticion_gemini` arma `tools.functionDeclarations` (con `parametersJsonSchema`, el esquema de Pydantic tal cual) y
  `toolConfig.functionCallingConfig.mode = "ANY"`. Con una herramienta el cuerpo de A no cambia (ni sus claves).
- **El tope de salida de B (RNF-34).** El cuerpo de B lleva `maxOutputTokens = TopesDeRevision().salida` (16.384); el de A sigue
  con los 4.096 de su lectura. No hizo falta tocar `ProveedorIA` (`base.py`, congelado): el tope sale del tipo de petición, en un
  solo lugar (`SALIDA_CON_FUNCIONES`). Residuo: si alguien arma el revisor con otro `topes.salida`, la cota y el cuerpo
  difieren; el producto y la medición usan el de fábrica.
- **El turno 2.** El turno del modelo se reenvía tal como llegó (`crudo`: sus partes sin editar, con la `thoughtSignature`
  donde vino) y sus llamadas tienen que ser las de esa respuesta. Después va una `functionResponse` por llamada, en su orden, con
  `output` o `error` y el `id` de la llamada si lo traía (si no, la llamada se nombra «llamada-n»). Gemini exige una respuesta
  por llamada; el revisor solo pide el turno 2 cuando procesó todas.
- **`historial_de_correccion`** (revisor) es la regla del bucle sin registro: la usa el bucle y la usa la guarda para rehacer
  el turno 2.
- **La guarda con D2 = «No».** Además de la lectura de A, sale solo la revisión de un caso construido:
  - `SentidoDeCaso` solo lo arma `preparar_sentido_de_caso` desde un `CasoConstruido` (la misma `preparar_vista` del
    producto). Lleva la llave del módulo y no se serializa.
  - `ProveedorGemini(..., sentido=...)` y `PeticionDeSentido` (para `ClienteUnoPorUno`) rehacen el cuerpo entero: el turno 1
    es la vista del caso; el turno 2, una respuesta que Google YA dio (la recibió el mismo adaptador, o está en el archivo del
    mismo cliente), con los resultados que da el validador. Una respuesta forjada (con texto de la empresa en sus
    argumentos) o unos resultados cambiados no salen.
- **La revisora de la instalación (punto 5).** `elegir_revisora`, como `elegir_lectora` de A: el preferido del administrador
  primero; el primero que B ofrece y, si ninguno, el primero que hay, para que la pantalla diga por qué no. Con D2 = «No»
  ningún proveedor de nube revisa un libro de la empresa, con o sin permiso; apagado, no se toca la clave. **Ratificar:** un
  modelo local (Ollama, en pausa por RS-8) sí se ofrecería si el administrador lo configurara: es lo que ya decía
  `disponibilidad_de_sentido` desde T4 y no se amplía el modo local.
- **D8.** La fila del aviso es la del presupuesto; su hoja la da la API (de la celda de la descripción de la partida), no la
  primera celda citada, que puede ser de la hoja del APU y daría una hoja equivocada.
- **RF-240.** La cota se muestra redondeada **hacia arriba** a centésimas (es un máximo), con el exacto al lado. La de la vista
  previa es la de la primera lectura; la pantalla dice que una corrección puede costar algo más sin pasar el tope por
  revisión.
- **La medición.** `REVISORES["ia"]` se mide con las grabaciones (`ejecutar_ia`), como «ia» de A; llamado con `ejecutar`, sale
  con 2 y lo dice. pass^k = los sembrados señalados en LAS k corridas sobre los sembrados, con el emparejamiento de `medir`
  (una duplicada avisada en su par cuenta). Una ronda con peticiones por enviar no se mide (`MedicionIncompleta`). La carga de
  «palabras_clave» sobre `tests/fixtures/sentido` es idéntica a la de antes salvo `sha256_metrica`.
- **`asistente/sentido/preparacion.py`** (nuevo): `preparar_vista` y `RevisionNegada` salen del servicio (que las reexporta)
  porque `casos_construidos` → servicio → disponibilidad → fábrica → gemini → `casos_construidos` era un ciclo (lo vio la
  guardia de ciclos de `test_arquitectura.py`).

**Archivos congelados y sellados.** Ninguno de `SELLOS` cambia. De `archivos_del_auditor` (`asistente/experimento/protocolo.json`)
no cambia ninguno: `base.py`, `claude.py`, `privacidad.py`, `orquestador.py`, `tarifas.py` y `precios_ia.json` quedan igual.

**[verificar] en el peldaño 1** (antes de grabar las respuestas de B): que Hydrogen acepta `parametersJsonSchema` con los
`$defs` y `anyOf` de Pydantic, el modo `ANY`, si trae `functionCall.id`, que la `thoughtSignature` se reenvía en su misma parte
y que las partes de texto del modelo se pueden reenviar tal cual; y si la firma cuenta como fichas de entrada (la cota del
turno 2 toma como mínimo la entrada y la salida del turno 1).

**Diferidos:**
- `Corrida` sigue tipada con `Peticion`; `PeticionDeSentido` y `PeticionDeCaso` la cumplen por sus campos (el `Protocol` es el
  diferido del peldaño 1).
- La orden de línea de `medir_sentido.py --revisor ia` no arma la ronda desde la carpeta de la corrida: hoy se mide desde
  Python (`ronda_de_sentido` + `ejecutar_ia`), como A. Se cablea con el peldaño, cuando haya grabaciones reales de B.
- D7: el alto del apartado (la mitad del panel) no cambia; se mide con una revisora real.
- Los peldaños 1 a 3 de B (contrato real, piloto si hace falta, corrida oficial) los corre Eugenio.

### T10 de B: las revisiones de seguridad y de diseño (2026-12-17)

Las dos revisiones de T10 dieron APROBADA CON OBSERVACIONES. Los ataques del revisor (`ataques.py` y `ataques2.py`, con transporte
falso y sin red) daban FUGA=SI en A1, A2, A3, A4 y A7. Cada escenario quedó como prueba en
`tests/unit/test_t10_revision_de_seguridad.py`, y en todos FUGA=no. La rama trae el carril en `fba6bd45`.

| Bloque | Rojo | Verde |
|---|---|---|
| Seguridad (G1 a G6) | `5b88a40f` | `d175ee89` |
| Diseño (E1 a E9) y el tope total en la vista previa | `a3de93a6` | `514813e3` |

**El principio (G1 y G2).** Con D2 = «No» la guarda no compara y luego envía lo del llamador. REHACE lo que se envía desde la
fuente de confianza (el `CasoConstruido`, con su huella, y la respuesta que Google ya dio) y envía SOLO lo rehecho.
- **Dónde vive.** La guarda está en `asistente/cotizaciones/guarda_de_casos.py` (nuevo). `gemini.py` pasaba de las 1.000 líneas
  y un archivo nuevo en `proveedores/` contaría como adaptador. Recibe el lector `turno_de_llamadas` como argumento, para no
  importar el adaptador.
- **G1.** `CasoConstruido`, `SentidoDeCaso`, `PeticionDeSentido` y `PeticionDeCaso` no se dejan cambiar (`_Congelado`). La
  guarda exige que los bytes del caso den su huella y rehace la vista con `preparar_vista` desde ellos. `SentidoDeCaso` guarda
  los nombres y los topes con que se armó.
- **G2.**
  - Solo se aceptan `Mensaje` de tipo exacto.
  - El turno del modelo se normaliza con `json.loads(a_json(...))` antes de compararlo con lo recibido, y lo normalizado es lo
    que se reenvía.
  - El cliente fija al crear el cuerpo rehecho de cada clave: comprueba que la clave de la petición es la de ese cuerpo, y
    `_enviar` envía ese. Así cerraron A3, A6 y B1, y la lectura de A va igual.
- **G3.** Una «respuesta» del archivo del cliente abre el turno 2 solo si antes están su trabajo «uno_por_uno/…» y su
  «enviando» de la misma clave. **Límite (precisado en G8):** esto solo evita que una línea suelta copiada por descuido abra
  el turno 2. Quien escribe en la carpeta de la corrida puede forjar las tres líneas (C2 de la segunda pasada) y ya está
  dentro del equipo; no se agrega HMAC.
- **G4.** `fichas_de_entrada` suma lo que se reenvía del turno del modelo, firma incluida (B2: la cota pasa de 11.955 a
  212.316 fichas, frente a los 212.139 bytes enviados). El cliente usa la cota rehecha si es mayor que la de la petición.
  **Archivo congelado tocado:** `asistente/proveedores/base.py`. Cambia solo el docstring de `fichas_de_entrada_cota` (ya no
  dice que `crudo` lo reenvía solo «armar»); la lógica no cambia. Entra en el re-congelado único.
- **G5.** Sin proveedor usable, la revisora no lleva ninguno. `envia_fuera_del_equipo` va aparte, para `/disponible`.
- **G6.** `manifiesto_de_b` sella `sha256_herramientas` (`a_json` de los dos esquemas) y `sha256_adaptador` (`gemini.py`).
  `ejecutar_ia` lanza `ManifiestoQueNoCuadra` si el manifiesto de la corrida pisa una huella del banco con otra.

**Diseño (E1 a E9).**
- La vista previa trae `tope_revision`, que el lector estricto exige.
- Una sola cifra («Costo de la primera lectura: hasta 0,02 USD.», con el exacto en el `title`), y el tope total en dinero.
- La decisión y su «Revisar el sentido» dentro de la región, junto a «Ocultar». Mientras está abierta, es el único principal.
- La región tiene título visible y se describe con el destino y el costo. El texto exacto va en su propia región, con rótulo
  visible.
- `scroll-padding-block-start` para que la cabecera fija no tape el foco.
- «Ver qué se enviaría» es secundario y dice «Preparando…» mientras pide.
- El destino sale en lenguaje llano y se decide por el dato de la disponibilidad.

**Los guiones del revisor.** `ataques.py` se corta ahora en A1, porque asignar ya lanza `AttributeError`. `ataques2.py` se corta
en B3, porque la revisora ya no trae proveedor. Las copias `ataques_adaptado.py` y `ataques2_adaptado.py`, en el mismo scratchpad,
siguen después del corte y dan FUGA=no en A1 a A7 y en B1, cero envíos en B3 y Gemini de fábrica no disponible.

### T10 de B: la segunda pasada de seguridad (G7 a G10) (2026-12-17)

La segunda pasada aprobó G1 a G6. Quedaban cuatro ajustes, que van en la rama `feature/capacidad-b-t10-g7`, salida del carril en
`f2b30821`. Rojo `89a2e966` y verde en el commit que sigue; los ataques son `ataques3.py` y `ataques4.py`.
- **G7 (C1 y C1b).** Con `object.__setattr__` sobre `datos` y `sha256` a la vez, salía la vista de un libro de fuera del banco
  sellado, porque la guarda comparaba la huella con la que trae el propio objeto. Ahora `cargar` anota en un registro privado
  de `casos_construidos` (`_HUELLAS`, un `WeakKeyDictionary`) la huella que comprobó contra el banco sellado o las fixtures,
  con su sufijo, y la guarda compara contra ese registro (`huella_comprobada`).
- **G8.** La nota de G3 dice ahora su alcance real, en la bitácora y en el docstring de `respuestas_de_un_cliente`: solo evita
  la línea suelta copiada por descuido. Sin HMAC.
- **G9.** `sha256_adaptador` es ahora un mapa con la huella de `gemini.py`, de `guarda_de_casos.py` y de `revisor.py`.
  `ManifiestoQueNoCuadra` no cambia.
- **G10 (C3) y C4.** `crear` recorre una sola vez lo que recibe y envía cada clave una sola vez. Antes, la misma clave dos
  veces en un mismo `crear` se enviaba dos veces y gastaba cuota diaria del peldaño 1. Una secuencia que cambia entre dos
  vueltas ya no cambia lo que sale.
