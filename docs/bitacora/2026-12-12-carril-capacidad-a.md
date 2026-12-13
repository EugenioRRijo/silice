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

## Rojo esperado en la suite del carril

| Tras | Prueba en rojo | Mensaje | Se arregla con |
|---|---|---|---|
| T3 | `tests/unit/test_experimento_congelado_vigente.py::test_los_archivos_del_auditor_siguen_como_se_congelaron` | `assert ['auditor cambio desde el congelado'] == []` | El re-congelado con acta al final del carril |
| T6 | La misma, y ninguna otra | El mismo | El mismo |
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
