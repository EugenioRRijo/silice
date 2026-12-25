# La corrida con la API del modelo: funcional y con el gasto mínimo (A y B)

**Fecha:** 2026-12-02 (ronda 4 de la ola 6) · **Estado:** APROBADO por Eugenio el 2026-12-02 (los pasos finales con la API y el tope de 20 USD); la construcción sigue en la Etapa 3 · **Formato:** `ecc:cost-aware-llm-pipeline` y
`ecc:contract-first`, escrita con `ub-mode`

**Parte de:** [especificación A](2026-12-02-capacidad-a-design.md) (§3.13, T7, T11 y T12),
[especificación B](2026-12-02-capacidad-b-design.md) (§3.7, T7, T9 y T10), [ERS](../ERS.md) (RF-232, RF-233, RF-240,
RNF-32 y RNF-34) y [protocolo de evaluación](../tesis/2026-11-29-protocolo-evaluacion-ia.md) (§3.3, §3.6 y Anexo P).

**Pedido de Eugenio (2026-12-02):** «dejemos esto como paso final, y las pruebas de la api de gemini optimicemos al
maximo para que sea funcional y no desangrarme en dinero y cobro, usa ECC y ub».

## 1. Qué decide este diseño y qué no

**Decide** (A y B solo remiten aquí):
- el modelo y su configuración;
- la escalera del gasto;
- la clave de cada petición, el contrato de la grabación y la lista del manifiesto;
- el diario de envíos, los estados de un trabajo y la reanudación;
- la **única fórmula de la cota de costo** y quién cuenta sus fichas de entrada;
- el camino de la corrida (§3) y qué tarifa declara cada cliente (§5 y §6);
- cómo se suma lo gastado;
- los reintentos y las dos rondas de B;
- dónde viven las grabaciones;
- cuándo se afinan las instrucciones;
- el criterio del piloto.

**No decide los topes.** Los fija el ERS: RNF-32 (por lectura de A, el mes y la corrida) y RNF-34 (B). Este diseño
no los fija; los cita solo para calcular (§8) o para registrar decisiones de Eugenio (§10).

**Fechas:** nada de esto se construye antes de la Etapa 3 (enero a marzo de 2027, plan maestro). La API del modelo es
**el último paso**, a fines de marzo de 2027.

## 2. El modelo

> **Enmienda del 2026-12-21 (Eugenio: «haz el cambio si»):** el modelo pasa a ser **Gemini Helium (`gemini-helium`)**,
> con el mismo razonamiento `low`. Google lo publicó el 2026-12-18 como sucesor de Hydrogen, con capa gratuita, los
> mismos precios y los mismos límites (5 por minuto, 250.000 fichas por minuto y 20 por día, con cupo propio). El
> 2026-12-21, Hydrogen respondió 503 a las 6 peticiones del peldaño 1, que no recibió ninguna respuesta: no se pierde
> nada, porque las instrucciones aún no están congeladas. Cambiar ahora evita que Google redirija Hydrogen a mitad de la
> corrida oficial, como hizo con Argon el 2026-12-15. La tarifa nueva toca `asistente/precios_ia.json`, que está
> congelado: entra en el acta del séptimo re-congelado, junto con F9, antes del peldaño 3. Fuentes y datos:
> [bitácora del 2026-12-21](../bitacora/2026-12-21-modelo-helium.md). El texto de abajo queda como estaba el 2026-12-02.

- **Gemini 4 Hydrogen, con el razonamiento en `low`**, decidido por Eugenio el 2026-12-02, el mismo para A y B.
  - En el producto se usa en modo normal; en la medición, por el camino de la §3.
  - El identificador (`gemini-4-hydrogen`) y la tarifa se verifican en la documentación oficial el día del peldaño 1
    [verificar].
- **Precios al 2026-12-02, de guías de terceros** (no se consultó la página oficial):
  - normal: 1,50 USD por millón de fichas de entrada y 7,50 por millón de salida [verificar];
  - por lotes: la mitad, 0,75 y 3,75 [verificar].
  - El razonamiento se cobra como salida. Una prueba de terceros de 160 llamadas lo estima en cerca del 17 % del costo
    en `low` y del 78 % en `high` ([emit-solution](https://emit-solution.com/en/blog/gemini-4-hydrogen-cost-per-task))
    [verificar].
- **Dos tarifas en `asistente/precios_ia.json`:**
  - `gemini-4-hydrogen`, la normal: la usan el producto, el tope mensual y, en la medición, `ClienteUnoPorUno`;
  - `gemini-4-hydrogen:lotes`: la usa `ClienteDeLotesGemini`.
  - Qué tarifa aplica lo declara cada cliente (§6), no la fase.
- **La forma de `precios_ia.json` cambia en T7 de A**, donde nace `Tarifa.cota`, y no en la tarea que gasta:
  - cada modelo lleva su propia fecha y su fuente (hoy son del archivo entero, `asistente/precios_ia.json:2-3`);
  - **cada modelo de nube trae los cuatro campos** (`entrada`, `salida`, `cache_lectura` y `cache_escritura`). Una
    tarifa de nube sin `cache_lectura` no se carga; solo `local` puede ir en cero. Hoy `Tarifa` deja la caché en cero
    por omisión (`asistente/proveedores/base.py:39`) y `asistente/tarifas.py:17` la acepta así, y eso haría la caché
    gratis sin aviso.
  - En T12 solo se escriben los valores verificados de Gemini.
- **Paso del uso de Gemini a `Uso`** (`asistente/proveedores/base.py:26-31`), en una sola función del adaptador
  [verificar los nombres de los campos]:
  - `entrada` = `promptTokenCount` − `cachedContentTokenCount`;
  - `cache_lectura` = `cachedContentTokenCount`;
  - `salida` = `candidatesTokenCount` + `thoughtsTokenCount`.
- **La temperatura y el nivel de razonamiento son constantes `Final` del adaptador** (`asistente/proveedores/gemini.py`,
  por crear en T12), que lee `peticion_gemini`.
  - No van en `ConfiguracionIA`: esa es la configuración de la instalación, la cambia el administrador, se guarda en
    `ia_config.json` y, si falla su lectura, vuelve a los valores por omisión sin avisar (`asistente/configuracion.py:45-47`).
    Así el producto podría enviar algo distinto de lo medido.
  - En `ConfiguracionIA` queda solo la elección del proveedor y del modelo.
  - La temperatura queda fija porque el protocolo §3.6 la exige igual en las k corridas. Su valor se elige en el
    peldaño 1, con la recomendación de Google para el modelo [verificar], y como entra al cuerpo, entra a la clave y al
    manifiesto.
- **Si `low` no pasa las pruebas de contrato del peldaño 1,** se sube a `medium` con el mismo modelo. Cambiar de
  modelo se anota con su razón en la bitácora y en `docs/ESTADO.md`.
- **Antigravity (`agy`) no sirve para la corrida.** La corrida tiene que dejar cada turno y su costo en las
  grabaciones y en el manifiesto, y eso lo hace solo el adaptador de Sílice.

## 3. La escalera del gasto

**Los peldaños 1 a 3 son todos «el último paso»** (T12 de A y T10 de B), seguidos y al final.
- Los peldaños 1 y 2 son **pruebas del adaptador con casos construidos del banco de desarrollo** (`tests/fixtures/`),
  no corridas del protocolo. El protocolo los permite: lo que no se ve antes del sello es el banco de evaluación (protocolo §3.3 y §4.1).
- La única corrida del protocolo es el peldaño 3.
- **APROBADO (Eugenio, 2026-12-02):** las llamadas a la API al final cumplen su «ese será el último paso que hagamos».

**D2 y la escalera. APROBADO (Eugenio, 2026-12-02: «Los tres pasos finales con la API no esperan a D2. apruebo»).** El protocolo §3.6 dice: «Ninguna corrida llama a la API hasta que
Eugenio decida D3 (gasto) y D2 (si la cotización puede ir a la nube)». D3 ya está decidido; D2 lo decide la empresa.
- **Lo aprobado:** la regla de D2 protege los datos de la empresa. Los peldaños 1 a 3 usan **solo casos construidos**
  (los bancos ficticios), así que no esperan a D2. Según el ADR 15 y la tabla de A §3.10 (fila «No», columna Gemini: «Solo casos
  construidos» (ADR 15)), Gemini se mide con casos construidos aunque D2 sea «no».
- **Con D2 = «no»**, el producto usaría el modo local para las cotizaciones reales (A §3.10), y eso se declara en el
  protocolo como un **límite de validez**: la cifra medida es la de Gemini sobre casos construidos, no la del modelo
  que la empresa usaría.
- **La opción descartada** (la del revisor de arquitectura, N-A4): el peldaño 3 de A espera a D2 y, con «no», A se mide con
  el modelo local (costo 0, sin lotes), como dice hoy el protocolo §3.6; la escalera de Gemini aplica entonces solo a B.
- El protocolo §3.6 lleva una nota fechada con lo aprobado, sin borrar la regla original.

**El camino principal cuesta 0 USD** (recomendación del 2026-12-02 a pedido de Eugenio: «la corrida oficial es tan
cara? me gustaria que fuese mas barata»):
- **La corrida oficial va en la capa gratuita**, en el proyecto sin facturación (§7). Es posible porque usa solo los
  bancos ficticios: la condición de la capa gratuita (Google puede usar lo que recibe) no toca ningún dato de la
  empresa.
- **Se reparte en varios días** según el límite diario de la capa gratuita [verificar en el peldaño 1 el límite y que
  `gemini-4-hydrogen` esté en la capa gratuita, y que sea el mismo modelo que el de pago]. Las grabaciones, el diario y
  la reanudación (§4) hacen que repartirla en días no cambie nada: sigue siendo **una sola tanda** (protocolo §3.6), con
  el mismo modelo, las mismas instrucciones y la misma temperatura.
- En este camino **el piloto pagado sobra y se quita**: quedan el peldaño 1 (contrato, gratis) y el peldaño 3
  (corrida oficial, gratis).
- **k = 3 y los tamaños de los bancos no cambian:** bajarlos debilitaría la cifra de la tesis.

**El plan B, solo si la capa gratuita no alcanza** (el modelo no está en ella o el límite diario no permite terminar
dentro de la Etapa 3), cosa que se sabe en el peldaño 1 sin gastar: el piloto y la corrida oficial pagados por lotes,
en el proyecto con facturación, con el tope de la corrida de RNF-32.

| Peldaño | Qué se hace | Con qué casos | Gasto | Se sube al siguiente si |
|---|---|---|---|---|
| 0 | El arnés entero con el proveedor guionado, el `ProveedorGrabado` y un cliente de mentira: T1 a T11 de A y T0 a T9 de B. El ensayo en seco es `preparar_lote` (§5) | Banco de desarrollo | 0 USD | La suite completa pasa |
| 1 | Pruebas de contrato del adaptador real en un **proyecto de Google sin facturación** (§7). **Aquí, y solo aquí, se afinan las instrucciones.** También se mide el límite diario y se decide entre el camino principal y el plan B | 2 o 3 casos del banco de desarrollo | 0 USD | Cada respuesta pasa el esquema estricto. Las instrucciones y la temperatura se congelan y su huella entra al manifiesto |
| 2 (solo en el plan B) | Un **piloto** por lotes en el proyecto con facturación | 5 cotizaciones y 1 libro del banco de desarrollo, con k = 1 | ≈ 0,13 USD (§8) | El criterio del piloto (§5) se cumple |
| 3 | **La corrida oficial**: en el camino principal, en la capa gratuita, petición por petición y repartida en días; en el plan B, por lotes | El banco de evaluación sellado, con k = 3 corridas (propuesta A6 del protocolo, Anexo P) | Camino principal: 0 USD. Plan B: la cota se imprime y Eugenio la confirma; el tope de la corrida de RNF-32 | — |

- **Afinar las instrucciones después del peldaño 1 cambia la clave (§4) y obliga a repetir el piloto.**
- **Afinarlas con el banco de evaluación rompe el protocolo.** Por eso se afinan solo en el peldaño 1.

## 4. Nunca pagar dos veces

**La clave de cada petición:**
- Es el SHA-256 del **cuerpo exacto** que se envía a Gemini, más el índice de la repetición r, de 1 a k.
- **El único canonizador es `a_json`**, que en T7 de A se muda a `asistente/proveedores/base.py` (solo biblioteca
  estándar). `asistente/privacidad.py:65` y `asistente/registro.py` (`_json`) la importan desde ahí y dejan de tener su
  copia. Se prohíbe una cuarta copia: si dos copias difirieran (por ejemplo, en `ensure_ascii`), cambiarían las claves y
  se pagaría de nuevo.
- El cuerpo trae todo lo que cambia la respuesta: el modelo, `generationConfig` (temperatura, tope de salida, nivel
  de razonamiento, esquema de salida), el sistema, los mensajes ya limpiados (por `envio.py` en A y
  `vista_para_sentido` en B) y las herramientas.
- **El turno 2 de B** (el de corrección, RNF-34) trae los mensajes del turno 1, así que su cuerpo y su clave son
  distintos.
- Lo arma el constructor inyectado: en T11, uno de mentira; en T12, `peticion_gemini` (§6).
- La tarifa no entra en la clave, porque no cambia la respuesta.
- Si cambian las instrucciones, cambian todas las claves y se vuelve a pagar. Es lo correcto, y por eso se congelan
  en el peldaño 1.
- La palabra **«lote» se reserva para el trabajo por lotes de Google**; las repeticiones son «corridas» (r).

**El contrato de la grabación** (`ecc:contract-first`, un solo formato):
- Cada respuesta es una línea JSON con `clave`, `r`, `respuesta_cruda` (la de Gemini, tal como llega) o
  `falla_tecnica`, el `uso`, el identificador de la `tarifa` que aplicó el cliente (§5) y el de la clave de Google
  con que se envió (§7). Su JSON Schema vive en `tests/fixtures/medicion_ia/grabacion.schema.json` (por crear en
  T11 de A) y toda grabación, real o de mentira, lo cumple.
- El archivo de resultados de un trabajo de Google se guarda crudo **antes** de analizarlo.
- **`ProveedorGrabado`** (`scripts/medicion_ia/corrida.py`, por crear en T11 de A) es el que reproduce:
  - calcula la clave de cada petición con el mismo constructor;
  - si la encuentra, devuelve el `Turno` que da el lector inyectado (en T11, uno de mentira; en T12,
    `turno_de_respuesta`);
  - si no la encuentra, anota la clave como **pendiente**, que es la entrada de la ronda siguiente.
  - Lee los resultados sin orden y por clave, y con k corridas por caso. `ProveedorGuionado` no sirve para esto,
    porque reproduce en orden y no mira la petición (`asistente/proveedores/guionado.py:51-53`); sigue siendo el de las
    pruebas de T1 a T10.

**El manifiesto** (protocolo §3.6; RF-232 y RF-233 remiten aquí). Es la única lista:
- el SHA-256 del banco, de la clave, de la línea base, de las instrucciones, del validador (en A,
  `asistente/cotizaciones/validacion.py` y `aplicacion/cifras.py`; en B, `asistente/sentido/validacion.py`), de las
  grabaciones y de `asistente/precios_ia.json`;
- el nombre exacto del modelo, el nivel de razonamiento y la temperatura.

**El diario de envíos** (`diario.jsonl`):
- Vive en la carpeta de la corrida, fuera del repositorio. Solo se le agregan líneas.
- **Antes** de crear un trabajo se anota `por_crear`, con sus claves, su cota, la tarifa del cliente y su `display_name`: el SHA-256 del
  contenido del lote **más el número de intento**, para que un reenvío no repita el nombre.
- Después se anota `creado`, con el nombre que da Google, y al recoger se anota `recogido`.
- **Crear un trabajo nunca se reintenta a ciegas.** Si se agota la espera, se lista por `display_name` antes de
  decidir.

**Los estados de un trabajo al reanudar** [verificar los nombres en la documentación de Google]:

| Estado del trabajo en Google | Qué se hace |
|---|---|
| Pendiente o en curso | Se espera y se recoge; sus claves no se reenvían |
| Con éxito y sin recoger | Se recoge; sus claves no se reenvían |
| Fallido, cancelado o vencido | Sus claves sin respuesta vuelven a enviarse, con el intento siguiente en el `display_name` |

**Lo demás:**
- **Reanudar** envía solo las claves sin respuesta grabada y sin trabajo vivo. Volver a medir es leer las
  grabaciones: 0 USD.
- **Una falla del modelo es un resultado.** Un rechazo, una respuesta fuera del esquema o `FinTurno.LIMITE` se graban
  y se miden como `fallida` o `incompleta` (RF-226; A §3.3). No se vuelven a pedir ni detienen la corrida. Por
  inferencia del protocolo: cuenta como omitida la propuesta rechazada (§3.5) y solo se repite ante una falla técnica
  (§3.6). Desde la enmienda del 2026-12-24 a la §3.6 del protocolo (pendiente de ratificación de Eugenio), solo se
  repite la falla técnica que llega antes de los 90 s; la que llega con 90 s o más es `fallida` por `tope_de_tiempo`.
- **El turno 2 de B no es un reintento**, es comportamiento del producto (RF-237: «un rechazo vuelve al modelo con su
  motivo»). La medición de B lo envía en una segunda ronda (§6).

**Las grabaciones:**
- Todas se escriben primero en la carpeta de la corrida, para que cuenten en lo gastado (§7).
- Las del **banco de desarrollo** (peldaños 1 y 2), que son ficticias, se copian después a
  `tests/fixtures/medicion_ia/grabaciones/` y pasan a ser casos del `ProveedorGrabado` y de las pruebas de contrato.
- Las del **banco de evaluación** (peldaño 3) **nunca** entran al repositorio.

## 5. La cota de costo: una sola fórmula

**Fórmula, por petición:**

> cota = fichas de entrada × tarifa de entrada + tope de salida × tarifa de salida

- **Las fichas de entrada las cuenta una sola función:** `fichas_de_entrada_cota(sistema, mensajes, herramientas,
  esquema_salida) -> int`, en `asistente/proveedores/base.py` (por crear en T7 de A), pura, sin red y neutral respecto
  del proveedor.
  - Cuenta los **bytes UTF-8 de `a_json` aplicado a todo lo que se envía**: el sistema, los textos, los resultados,
    los esquemas de las herramientas y el esquema de salida. Los bytes son una cota segura porque ninguna ficha ocupa
    menos de un byte.
  - Suma la cuenta fija por cada imagen o página de PDF que publica Google [verificar].
  - Prueba: un sistema más largo sube la cota.
- **Tope de salida:** el de cada capacidad, el de RNF-32 en A y el máximo por turno de RNF-34 en B
  [verificar que `maxOutputTokens` incluye el razonamiento; si no, se suma su tope].
- **La tarifa:** la que declara el cliente que envía la petición (§6): la normal en el producto y en
  `ClienteUnoPorUno`, y la de lotes en `ClienteDeLotesGemini`. La grabación y el diario guardan el identificador de
  la tarifa aplicada, y lo gastado y la cota usan ese identificador; ninguna fase elige la tarifa por su cuenta.
- **`countTokens` de Google** es solo informativo: el informe del piloto compara los bytes con lo que cuenta Google, y
  nunca se usa para decidir [verificar que no se cobra].

**Dónde vive:** `Tarifa.cota(fichas_entrada, tope_salida)`, en `asistente/proveedores/base.py` (por crear en T7 de A).
- Los tres usuarios (el tope por lectura de A, la vista previa de B en su T7 y `preparar_lote`) llaman
  `tarifa.cota(fichas_de_entrada_cota(...), tope)`. Ninguno cuenta por su cuenta.

**La cota de una corrida** es la suma de las cotas de sus peticiones, por k. La compara `preparar_lote`, que **es el
ensayo en seco**:
- arma las peticiones, sus claves y su cota, sin red;
- **incluye los turnos 2 de B que todavía no existen:** por cada libro y cada r, una cota del turno 2 con una entrada
  de a lo sumo la del turno 1, más el tope de salida del turno 1, más el texto máximo de los rechazos;
- se niega si lo gastado más la cota pasa el tope de la corrida (§7);
- con el banco de evaluación sellado imprime solo conteos, huellas y la cota, nunca el contenido.

**El criterio del piloto** (peldaño 2), que es el único control con dinero real:
- el **costo real** es el importe del informe de facturación del proyecto de Google, leído después de que se actualice
  [verificar el retraso];
- tiene que ser menor o igual que la cota, **y** no diferir del costo que calcula Sílice (con `Uso` y la tarifa de
  lotes) en más de 0,02 USD o el 10 %, lo que sea mayor;
- si no se cumple, se corrige `asistente/precios_ia.json` y se repite el piloto antes del peldaño 3. Así una tarifa
  de terceros equivocada no aprueba el piloto ni deja mal medido lo gastado.

## 6. Dónde vive cada pieza, las dos rondas de B y los reintentos

| Pieza | Capa | Tarea |
|---|---|---|
| `a_json`, `Tarifa.cota` y `fichas_de_entrada_cota`, puras | `asistente/proveedores/base.py` | T7 de A |
| `peticion_gemini(sistema, mensajes, herramientas) -> dict` y `turno_de_respuesta(dict) -> Turno`: funciones puras que comparten el modo normal y el de lotes, con las constantes de temperatura y razonamiento, así lo que se mide es lo que el producto envía | `asistente/proveedores/gemini.py` (por crear) | T12 de A |
| El `turno` del adaptador, que **nunca reintenta**: una lectura del producto con 503 termina `fallida` (RF-226; RNF-32: «sin reintento») | `asistente/proveedores/gemini.py` | T12 de A |
| **El cliente de lotes real** (`ClienteDeLotesGemini`), con el mismo transporte, la misma lectura de la clave y la misma clasificación de errores (400, 401, 403, 429 y 5xx) que `turno`; declara la tarifa `gemini-4-hydrogen:lotes` | `asistente/proveedores/gemini.py` | T12 de A |
| **El envío uno por uno de la capa gratuita** (`ClienteUnoPorUno`): cumple el mismo `Protocol` que el cliente de lotes, envía cada petición en modo normal con `peticion_gemini` y `turno_de_respuesta`, y se detiene sin error al llegar al límite diario; el día siguiente, la reanudación (§4) sigue con las claves pendientes. El diario, la clave y la grabación no cambian; declara la tarifa normal `gemini-4-hydrogen` | `asistente/proveedores/gemini.py` | T12 de A |
| `ClienteDeLotes`, un `Protocol` inyectable (crear, estado, resultados y listar), con uno de mentira para las pruebas | `scripts/medicion_ia/corrida.py` (por crear) | T11 de A |
| El conductor de la corrida: `preparar_lote`, `enviar_lote` con el diario y el cerrojo, `recoger_lote`, la reanudación, lo gastado (§7) y `ProveedorGrabado` (§4); rechaza antes de enviar las combinaciones de cliente y clave que no están permitidas (§7) | `scripts/medicion_ia/corrida.py` | T11 de A; B lo reutiliza en T9 |

**La dependencia de Gemini** se declara en T12 de A: el SDK `google-genai` (licencia Apache-2.0 [verificar]) o la
biblioteca estándar. Si es el SDK, va al extra `ia` de `pyproject.toml` y a `PAQUETES_DE_TERCEROS` de
`tests/unit/test_arquitectura_asistente.py` con un solo archivo permitido, `asistente/proveedores/gemini.py`. Como el
cliente real vive ahí, la guardia de terceros lo controla; `scripts/` lo usa por el `Protocol`.

**Las dos rondas de B** (el turno 2 depende de la respuesta del turno 1):
1. La ronda 1 envía los turnos 1 de cada libro y cada r.
2. Al recogerla, el mismo `RevisorIA` del producto (B, T5), corriendo sobre el `ProveedorGrabado`, valida cada
   respuesta y pide el turno 2 donde hubo rechazos; esas peticiones quedan como claves pendientes.
3. La ronda 2 envía solo esas claves. El conductor no arma el turno 2 por su cuenta: lo arma el revisor del producto.

**Los reintentos viven solo en el conductor:**
- Solo sobre las llamadas que se pueden repetir sin efecto: el estado, la descarga y la lista.
- Ante una falla pasajera (sin conexión, 429, 500 o 503), como máximo 2 reintentos, con una espera que crece.
- Crear un trabajo no se reintenta (§4).
- Una línea del resultado con una falla técnica deja su clave pendiente, y la clave vuelve en la ronda siguiente:
  eso es «se repite solo ese libro» (B T10; protocolo §3.6).
- Con un tope de 2 rondas por clave, después la corrida se detiene y lo informa. **En la corrida oficial no hay ese
  tope** (enmienda del 2026-12-24, abajo).
- **Se detiene de una vez** ante 400, 401 o 403, que son errores de transporte o de clave y no se arreglan esperando.
  Queda lista para reanudar cuando se corrija la causa.

> **Enmienda del 2026-12-24 (Eugenio: «apruebo todo»):** en la corrida oficial (peldaño 3) la falla técnica rápida se
> repite **una vez por día hasta el final de la ventana**, sin detener la corrida, y lo que no responda cuenta como
> fallida. Con el tope de 2 rondas, dos 503 de una misma petición en días distintos detenían toda la corrida, y el
> programa no tenía cómo reanudarla. Lo que sigue lo fijó el orquestador al construirla:
> - `Corrida` recibe `fallas`, las horas en que falló cada petición. Las da el archivo de envíos, con la hora en que
>   llegó cada falla, no la hora en que se recogió. Cuando solo quedan peticiones que fallaron hace menos de 24 horas,
>   `Corrida.correr` vuelve `FALLAS_POR_REPETIR` (no `EN_PAUSA`, que es el cupo) y lo demás sigue el mismo día: una
>   lectura de A que falla no frena a B, ni un turno 1 de B frena los turnos 2 de los otros libros.
> - Una petición se cierra cuando ya no le queda otro día (`ya_no_se_repite`, `scripts/medicion_ia/llevado.py`): cuenta
>   como `fallida` y va aparte en `fallas_del_servicio`.
> - Un trabajo uno por uno que un corte dejó a medias **se cierra con lo que llegó**, sin enviar nada; lo que falta
>   vuelve a quedar pendiente. El trabajo por lotes sigue la tabla del §4: se busca por su nombre y, si no existe, se
>   crea.
> - Los trabajos por lotes y el peldaño 1 conservan el tope de 2 rondas.
>
> Todos los detalles están en el protocolo (§3.6) y su registro, en la
> [bitácora](../bitacora/2026-12-24-repeticion-diaria-y-pillow.md).

**Capas:**
- La medición vive en `scripts/`, que ni la API ni `aplicacion/` pueden importar
  (`tests/unit/test_arquitectura.py:381` y `:584`).
- El adaptador y el cliente real viven en `asistente/proveedores/` (ADR 15).
- `core/` no cambia.

## 7. Lo gastado, los topes y la red

**Lo gastado es una función pura**, no un estado guardado:
- es el costo de las respuestas grabadas, con la tarifa que cada una guarda, más la cota de los trabajos vivos del
  diario;
- **suma solo lo enviado con la clave del proyecto con facturación** (`tesis-gemini-lotes`); lo de la capa gratuita
  no cuesta y no cuenta, aunque el informe lo muestre con la tarifa normal como referencia;
- se lee en **una sola carpeta de corrida**, común para A y B y para los peldaños que pagan;
- antes de cada trabajo se exige que lo gastado más la cota del trabajo no pase el tope de la corrida de RNF-32;
- **no hay rastreador en memoria** (ub-mode, «Subtract Before You Add»): con lo gastado calculado así, sobra.
- **A y B no corren al mismo tiempo, y eso es un control, no una regla escrita:** `enviar_lote` crea en la carpeta un
  cerrojo de creación exclusiva (`corrida.lock`) y se niega si ya existe. Dos procesos sobre la misma carpeta leerían
  el mismo gasto y los dos pasarían el tope (ub-mode: «If a concurrent writer would matter, do not share state»).
- **El tope se vuelve a comprobar con el cerrojo tomado:** `enviar_lote` toma el cerrojo y, ya con él, recalcula lo
  gastado más la cota antes de crear el trabajo; la cuenta de `preparar_lote` puede haber quedado vieja.
- **El cerrojo se suelta solo al terminar la corrida.** Si el proceso muere, queda puesto y se quita a mano, después
  de comprobar en el diario que no hay trabajos vivos.

**Los topes son los del ERS:**
- por lectura de A, por mes en el producto y el de la corrida: RNF-32;
- por revisión y por turno de B: RNF-34 (el de costo es por revisión, no por petición).

> **Enmienda del 2026-12-23 (Eugenio: «espere 300 segundos»):** en la corrida oficial (peldaño 3) el transporte espera
> hasta **300 s** cada respuesta (`PLAZO_DE_ESPERA`, `scripts/medicion_ia/peldano_3.py`). Google cuenta en el cupo del
> día también la petición que el cliente corta, y en el peldaño 1c el transporte cortó a los 90 s dos de tres lecturas
> ([bitácora del 2026-12-23](../bitacora/2026-12-23-peldano-1c.md)). Los topes de tiempo se aplican después, con lo
> que tardó Google, que el archivo de envíos guarda por clave (`recibida - enviada`, `latencias_de_google`): el
> `ProveedorGrabado` adelanta su reloj esa latencia en cada respuesta y se lo da al servicio de lectura y al revisor del
> producto, que deciden como siempre. En A, una lectura de 90 s o más cuenta como `fallida` (`tope_de_tiempo`, RNF-32);
> su respuesta queda grabada para un análisis secundario y no suma como correcta, y la medición dice cuántas pasaron el
> tope (`tope_de_tiempo` en `medicion_cotizaciones_ia.json`). En B, una revisión que llegó a los 120 s de RNF-34 no
> pide el turno de corrección, y `medicion_sentido_ia.json` dice cuántas revisiones pasaron un tope del producto: un
> turno de 90 s o más (que el producto habría cortado; precisión del 2026-12-24) o 120 s o más de revisión, medidos
> con lo que tardó Google, aunque la revisión termine bien (por ejemplo, dos turnos de 89,75 s). Desde la
> misma precisión, también cuenta como `fallida` por `tope_de_tiempo`, sin repetirse a las 24 h, la falla que llega con
> 90 s o más (el corte del transporte a los 300 s o un error de Google), y en B el turno de 90 s o más termina la
> revisión como lo haría el corte del producto ([bitácora del 2026-12-24](../bitacora/2026-12-24-revisiones-cadena.md)).
> Un 400, 401 o 403 no cuenta como tope aunque llegue con 90 s o más: detiene la corrida (§6) y, al reanudar, la
> petición se envía de nuevo.
> Es la práctica de los arneses de evaluación:
> medir la distribución completa y aplicar el umbral después. El producto no cambia: sigue cortando a los 90 s
> ([bitácora del 2026-12-23](../bitacora/2026-12-23-plazo-300.md)).
- **El tope de la corrida de RNF-32 cubre todo lo que la medición paga:** el peldaño 1 si se paga (plan B), el piloto
  y la corrida oficial.
- **El gasto de la corrida no cuenta para el tope mensual.** La medición no corre dentro de una instalación de la
  empresa, así que `gasto_del_mes` (`asistente/gasto.py`, por crear en T7 de A) no la ve. La protege el tope de la
  corrida.

**Dos proyectos de Google:**
- **sin facturación**, para el peldaño 1 y, en el camino principal, para la corrida oficial (capa gratuita). Un
  proyecto sin facturación no se puede cobrar [verificar]; el conductor registra igual el uso de cada respuesta, que no
  suma a lo gastado, y el informe de costo por libro (RF-242) lo muestra con la tarifa normal como referencia;
- **con facturación**, una alerta de presupuesto y, si la consola lo ofrece, un tope de gasto, solo para el plan B
  (el piloto y la corrida pagada) [verificar].
- **Plan B:** si el modelo no tiene capa gratuita, o si la API por lotes exige facturación, el peldaño 1 se paga en
  modo normal **por el mismo conductor**, con su diario y sus grabaciones en la carpeta de la corrida, para que cuente
  en lo gastado. Tiene su **propio tope** (el del peldaño 1 de RNF-32, todavía **propuesto**: un monto y un número máximo de
  llamadas; Eugenio solo ratificó el tope de la corrida) y se niega al alcanzarlo, porque ahí se afinan las instrucciones por prueba y error.
- **La alerta de Google avisa con retraso y no corta el gasto** [verificar]. Lo que de verdad limita es la cota previa.
- **En la capa gratuita, Google puede usar lo que recibe para mejorar sus productos** [verificar en sus términos]. Por
  eso ahí entran solo casos construidos.

**La clave de Google:**
- La crea Eugenio, una por proyecto, solo para la tesis, y la revoca al terminar.
- **Dos identificadores propios en el almacén de claves:** `asistente/clave.py` guarda una clave por identificador
  (servicio `silice-ia`, `asistente/clave.py:27` y `:178`), así que registrar una de Gemini con el identificador de la
  empresa borraría la de Claude. La medición usa `tesis-gemini-gratis` y `tesis-gemini-lotes`, cargados con
  `ClaveDeIA` desde un script local, y el conductor recibe por argumento cuál usar.
  **Combinaciones permitidas:** `ClienteUnoPorUno` con `tesis-gemini-gratis` (peldaño 1 y corrida oficial del camino
  principal), o con `tesis-gemini-lotes` solo en el peldaño 1 del plan B; `ClienteDeLotesGemini` solo con
  `tesis-gemini-lotes`. Cualquier otra se rechaza antes de enviar. En el producto, la T12 de A anota si
  hace falta una clave por proveedor.
- Ningún agente la ve, la pide ni la escribe.
- **Sílice todavía no la reconoce como secreto:**
  - `asistente/clave.py:29` (`_PATRON_CLAVE`) y `asistente/privacidad.py:31` (`MARCAS_DE_SECRETO`) solo reconocen
    el prefijo `sk-ant-` de la clave (`MARCAS_DE_SECRETO` reconoce además `-----BEGIN`).
  - En T6 de A se agrega el patrón de Google (`AIza…` [verificar el formato]) a los dos, y el enmascarado de
    `asistente/clave.py:101` deja de suponer `sk-ant-`.
  - Su prueba: una clave `AIza…` en un error queda enmascarada, y un texto que la contiene no se envía.

**Otros detalles de la petición:**
- **Lo fijo primero y lo variable al final.** Las instrucciones y el esquema van adelante, idénticos en todas las
  peticiones, para que Gemini pueda cobrar la parte repetida a precio de caché si aplica su caché implícita [verificar
  en el modo por lotes]. No se usa la caché explícita.
- **La salida estructurada** ya está decidida en A §2.3: el adaptador arma una `LlamadaHerramienta` desde la salida
  estructurada de Gemini.
- **Las imágenes van con la resolución por omisión.** El ahorro de bajarla son centavos y arriesga leer mal.

## 8. Cuánto debería costar

Son estimaciones, no la cota. Las fichas por petición son supuestos que el piloto mide; los precios son de lotes, de
terceros [verificar], y se verifican ese día. Los tamaños son los del banco de evaluación del protocolo (Anexo P.4) o,
si es mayor, los del banco de desarrollo.

| Capacidad | Peticiones | Esperado | Peor caso (con el tope de salida completo) |
|---|---|---|---|
| A | 60 cotizaciones (Anexo P.4) × 3 corridas = 180 | 3.000 fichas de entrada y 1.500 de salida: 180 × (3.000 × 0,75 + 1.500 × 3,75) / 1.000.000 ≈ **1,42 USD** | 3.000 de entrada y 4.096 de salida (RNF-32): ≈ **3,17 USD** |
| B | 7 libros (`scripts/medicion_ia/banco_sentido.py:108`; el Anexo P.4 pide 3 o más) × 3 corridas × 2 turnos = 42 turnos | 30.000 de entrada y 6.000 de salida por turno: 42 × (30.000 × 0,75 + 6.000 × 3,75) / 1.000.000 ≈ **1,89 USD** | 30.000 de entrada y 16.384 de salida por turno (RNF-34): ≈ **3,53 USD** |
| Piloto (peldaño 2) | 5 cotizaciones y 1 libro con 2 turnos | 5 × 0,007875 + 2 × 0,045 ≈ **0,13 USD** | — |

- **Por qué 6.000 es lo esperado en B y 16.384 el peor caso:** un libro con unos 20 avisos de evidencia corta y el
  razonamiento en `low` cabe en unas 6.000 fichas; RNF-34 fija 16.384 porque 100 avisos de hasta 500 caracteres no
  cabrían en 6.000. El esperado es optimista a propósito; el peor caso es el que acota.
- **Total esperado de la corrida oficial: unos 3,3 USD** (1,42 + 1,89); **con el piloto, unos 3,4 USD**.
- **Peor caso de la corrida oficial: unos 6,7 USD** (3,17 + 3,53), todavía por debajo del tope de la corrida de RNF-32.
- **La cota que imprime `preparar_lote` es mayor que ese peor caso**, porque cuenta la entrada en bytes (§5; en
  español, unos 4 bytes por ficha [verificar]). Con 3.000 fichas ≈ 12.000 bytes en A y 30.000 ≈ 120.000 bytes en B,
  y para el turno 2 de B una entrada de a lo sumo 120.000 bytes del turno 1 + las 16.384 fichas de su salida + unos
  10.000 bytes de rechazos (supuesto), en tarifa de lotes:
  - A: 180 × (12.000 × 0,75 + 4.096 × 3,75) / 1.000.000 ≈ **4,38 USD**;
  - B: 21 × [(120.000 × 0,75 + 16.384 × 3,75) + (146.384 × 0,75 + 16.384 × 3,75)] / 1.000.000 ≈ **6,78 USD**;
  - **cota de peor caso del plan B: unos 11,2 USD**, debajo del tope de la corrida y por encima de 8 USD.
- El peldaño 1 no cuesta nada (o lo que permita su propio tope con el plan B). La cota exacta la imprime
  `preparar_lote`.

## 9. Pruebas que se escriben primero (todas sin la API)

| Comportamiento | Tarea |
|---|---|
| `fichas_de_entrada_cota`: un sistema más largo sube la cota; cuenta el sistema, los mensajes, las herramientas y el esquema de salida | T7 de A |
| Una tarifa de nube sin `cache_lectura` no se carga; `local` sí puede ir en cero; cada modelo trae su fecha y su fuente | T7 de A |
| `a_json` es una sola: `privacidad` y `registro` la importan de `base.py` | T7 de A |
| Reanudar con todo grabado no envía nada; con la mitad grabada envía solo la otra mitad | T11 de A |
| Un corte entre `enviar_lote` y `recoger_lote`: reanudar no crea un trabajo nuevo y recoge el que estaba vivo | T11 de A |
| Si se agota la espera al crear un trabajo, se lista por `display_name` y no se crea otro | T11 de A |
| Cada estado de un trabajo (pendiente, en curso, con éxito, fallido, cancelado y vencido) da lo que dice la tabla de la §4; un reenvío lleva el intento siguiente en el `display_name` | T11 de A |
| Con el cerrojo de otra corrida en la carpeta, `enviar_lote` se niega | T11 de A |
| `ProveedorGrabado` encuentra dos claves desordenadas con k = 2 y anota como pendiente la que falta; toda grabación cumple el JSON Schema | T11 de A |
| `preparar_lote` se niega antes del trabajo que haría pasar el tope; la cota es la calculada a mano con una `Tarifa` de prueba; con el banco sellado no imprime contenido | T11 de A |
| Dos preparaciones que juntas pasan el tope: el segundo `enviar_lote` se niega al recalcular con el cerrojo tomado | T11 de A |
| Una grabación de `ClienteUnoPorUno` suma a la tarifa normal y una de `ClienteDeLotesGemini` a la de lotes; lo enviado con la clave del proyecto sin facturación no suma a lo gastado | T11 de A |
| El conductor rechaza `ClienteDeLotesGemini` con `tesis-gemini-gratis` y `ClienteUnoPorUno` con `tesis-gemini-lotes` fuera del peldaño 1 del plan B | T11 de A |
| Con una `Tarifa` de prueba, el peldaño 1 del plan B se niega en la llamada 31 y en la que haría pasar 1 USD (los valores propuestos de RNF-32) | T11 de A |
| Con un 503 en la consulta del estado, el conductor reintenta como máximo 2 veces; con un 401, ninguna, y se detiene | T11 de A |
| Una respuesta fuera del esquema se graba como resultado y la corrida sigue | T11 de A |
| El turno 1 y el turno 2 de B tienen claves distintas; las repeticiones r = 1, 2 y 3 también | T11 de A; T9 de B |
| La cota impresa de B incluye los turnos 2; la ronda 2 envía solo los turnos 2 que pidió el `RevisorIA` | T9 de B |
| La lectura del producto con un 503 no reintenta y termina `fallida` | T12 de A |
| `peticion_gemini` y `turno_de_respuesta` sobre las respuestas grabadas del peldaño 1; el paso a `Uso` suma el razonamiento a la salida y separa la caché | T12 de A |
| El análisis de una línea del archivo de resultados de un lote, sin red, sobre el ejemplo de la documentación de Google [verificar] | T12 de A |
| Una clave `AIza…` queda enmascarada y bloquea el envío | T6 de A |

## 10. Lo que queda abierto

- **Para Eugenio:**
  - (aprobado el 2026-12-02: los peldaños al final son «el último paso» y no esperan a D2; el tope de la corrida es
    20 USD, ratificado: «apruebo ese tope de 20»);
  - al llegar al peldaño 1, crear los dos proyectos y sus claves y poner la alerta;
  - en el plan B, antes del peldaño 3, confirmar la cota impresa;
  - **no bajar el tope de la corrida a 8 USD** mientras la cota cuente la entrada en bytes: la cota de peor caso del
    plan B es de unos 11,2 USD (§8). Con el camino principal (capa gratuita) la corrida cuesta 0 USD y el tope solo
    protege el plan B.
- **D2 sigue en manos de la empresa.** Con lo aprobado en la §3, la escalera no cambia con su respuesta.
- **Lo marcado [verificar]** se comprueba en la documentación oficial de Google en el peldaño 1, antes de gastar.
