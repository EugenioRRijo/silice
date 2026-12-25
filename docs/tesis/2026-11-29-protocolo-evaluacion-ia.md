# Protocolo de evaluación de la IA de Sílice (A = cotizaciones, B = sentido de los APU)

> **Numeración por DR1 (Eugenio, 2026-12-02): seis capítulos.** Los resultados son el Capítulo V (antes decía
> «Capítulo IV») y las tablas del esqueleto de resultados pasan de 4.x a 5.x (tarea R0-01 de la
> [brecha de capítulos](2026-12-02-brecha-capitulos.md)). Las §4.x de este protocolo son sus propias secciones y no cambian.

> Para Eugenio, Nicolaz y el tutor. Aplica la §7 del [diseño de la cadena con IA](../especificaciones/2026-11-29-cadena-ia-design.md)
> con la decisión D1 del 2026-11-29 ([plan maestro](../planes/2026-11-29-plan-maestro-tesis.md), §2): **A = C3**, leer
> cotizaciones de proveedores y contrastarlas con MaPreX, se mide primero; **B = C2**, la revisión de sentido de los
> APU, después. Si el tiempo no alcanza, B pasa a exploratoria; A no.
>
> **Decisiones de arquitectura que da por hechas:** los ADR 13 a 18, aprobados por Eugenio el 2026-12-01
> ([arquitectura.md, §6](../arquitectura.md)). Sobre todo el ADR 13: **la IA propone y el núcleo decide**.
>
> **Estado:** borrador del 2026-11-29, corregido el 2026-12-01 tras la revisión de requisitos (tarjeta E0-02 de la [orquestación](../planes/2026-11-29-orquestacion-etapa0.md)).
> **Nada está medido.** El criterio de éxito y de fracaso está **en blanco** (§7) hasta que lo firmen el tutor y Eugenio.
> Los valores del [Anexo P](#anexo-p-propuesta-valores-para-el-criterio-y-tamaños-de-los-bancos) son una **propuesta**.
>
> **Nada de lo que produce entra al repositorio:** los bancos de evaluación, las claves selladas, las planillas
> marcadas, las salidas de las corridas, los nombres de los participantes y cualquier libro o cotización de la empresa
> se guardan en una carpeta fuera del proyecto (NORMAS §1). A la tesis van solo cifras agregadas.

## 0. Cómo se usa este protocolo (definir antes de medir)

El método es el del manual `ecc:eval-harness`: la tarea, las métricas, las líneas base y el criterio se escriben
**antes** de correr nada, igual que el criterio de fracaso sellado de la auditoría
([plan no circular](../planes/2026-11-23-plan-auditoria-no-circular.md), «Criterio de fracaso»).

| Paso | Qué queda fijo | Quién | Cuándo |
|---|---|---|---|
| 1. Definir | Este documento: tareas, métricas, líneas base, papeles, amenazas | Eugenio, con Claude | Etapa 0 (hasta 2026-12-16) |
| 2. Firmar | El criterio de la §7, con sus valores | El tutor y Eugenio | Antes de enero de 2027 (D7) |
| 3. Sellar | SHA-256 del protocolo firmado, del catálogo de errores, de las claves de los bancos de evaluación, de la línea base por reglas, de las instrucciones de la IA y del validador de la cita (ADR 16); etiqueta de git | Eugenio | Antes de la primera corrida de evaluación |
| 4. Medir | Parte I (bancos) y después Parte II (personas) | Ver §2 | Fase 4 del v8: abril y mayo de 2027, por la enmienda de fechas del 2026-12-02 (antes, ago-oct 2027) |
| 5. Informar | Lo que salga, tal cual, con la §8 si la IA pierde | Eugenio y Nicolaz | Capítulo V |

Desde el paso 3 no se cambia nada de lo sellado. Si algo se tiene que cambiar, se anota en la bitácora con fecha y
motivo y se informa en la tesis como desviación del protocolo.

## 1. Qué mide

| Parte | Pregunta | Qué se compara | Medidas principales |
|---|---|---|---|
| **I.A** Banco de A | ¿La IA lee las cotizaciones mejor que una regla? | IA frente al extractor por reglas | Exactitud por campo (sobre todo **moneda** y **tasa**), líneas inventadas, errores peligrosos, estabilidad entre corridas |
| **I.B** Banco de B | ¿La IA encuentra errores de sentido que las reglas no ven? | IA frente a (a) las reglas de hoy y (b) reglas por palabras clave | Detección de lo sembrado, falsos avisos, kappa con el experto |
| **II** Tres grupos con personas | ¿Cuánto tiempo, esfuerzo y errores ahorra cada capa? | Excel, Sílice sin IA y Sílice con IA, cada economista en las tres condiciones | Tiempo (cronómetro), esfuerzo (NASA-TLX), errores que quedan en el resultado, usabilidad (SUS) |

**Cómo se lee la Parte II** (diseño, §7.A): de Excel a Sílice sin IA, lo que aporta la automatización; de Sílice sin
IA a Sílice con IA, lo que aporta **la IA**.

**Qué no mide este protocolo.** El contraste de una observación ya leída con MaPreX lo hace el módulo determinista
(`aplicacion/mercado.py`, que trata `maprex` como una fuente más: [mercado.py:115](../../aplicacion/mercado.py)), no
la IA. Por eso la Parte I mide solo la **lectura** de la cotización; el contraste con MaPreX entra en el tiempo de la
Parte II. La calidad de la auditoría por reglas tiene su propio protocolo
([medición de la auditoría](2026-11-23-protocolo-medicion-auditoria.md)) y no se repite aquí.

## 2. Papeles

| Papel | Quién | Qué hace | Qué no puede hacer |
|---|---|---|---|
| Constructor del sistema | Eugenio | Construye Sílice, la línea base por reglas y las instrucciones de la IA; prepara los equipos | Sembrar, marcar la verdad, construir el banco de evaluación o conducir las sesiones de la Parte II (si no hay otra persona, la conduce él y se declara como límite) |
| Quien siembra | Nicolaz, el autor que no escribió las reglas (v8) | Fija el catálogo de tipos de error **antes** de leer las reglas y las instrucciones; construye los bancos de evaluación y siembra a ciegas | Ver las instrucciones de la IA, la línea base por reglas o sus salidas antes de sellar las claves |
| Experto externo | Por confirmar (D5, tope 2026-12-13) | Marca la verdad de referencia, a ciegas, sin ver lo que dijo ningún sistema | Participar en la Parte II o en la siembra |
| Participantes | Los 3 economistas de la empresa (los «tres (3) economistas» del v8, estudiados en su totalidad) | Hacen la tarea de la Parte II en las tres condiciones | Ver los bancos de la Parte I o las claves |
| Conductor de las sesiones | Una persona que no construyó Sílice (como en la prueba de comprensión de las alertas, [guion](2026-11-23-guion-prueba-con-usuarios.md)) | Lee las consignas, cronometra y entrega los cuestionarios | Ayudar en la tarea, salvo la «pista» reglada (§5.4) |
| Validadores de instrumentos | Los 3 expertos del v8 | Validan las tareas, las planillas y la versión en español del NASA-TLX | Participar en cualquier medición |
| Firma del criterio | El tutor (los umbrales los proponen Eugenio y Nicolaz; diseño de la cadena con IA, §7) | Firman la §7 | Cambiarla después del sello |

## 3. Parte I.A: banco de la capacidad A (cotizaciones)

### 3.1 La tarea

Dada **una cotización** de proveedor (texto tipo WhatsApp, PDF o imagen), devolver sus líneas. Por línea: `insumo`,
`unidad`, `precio`, `moneda` (`Bs` o `USD`), `tasa_declarada`, `fecha`, `validez_dias`, `proveedor`, `iva_incluido` y
`flete_aparte`. Es el esquema de verdad de la tarjeta E0-03 (orquestación, directriz 2 del encargo E0-03).

### 3.2 Los sistemas que se comparan

| Sistema | Qué es | De dónde sale |
|---|---|---|
| Línea base por reglas | `extraer_por_reglas(texto)`: expresiones regulares y palabras clave; las cifras se leen con `cifra_escrita` ([cifras.py:67](../../aplicacion/cifras.py)) y la que no se lee se descarta | En construcción (E0-03): `scripts/medicion_ia/linea_base_cotizaciones.py`, sin commit el 2026-12-01 |
| IA | El extractor con modelo de lenguaje y lectura de imágenes, con sus instrucciones congeladas. En el producto, por el adaptador de Gemini del puerto `ProveedorIA` (ADR 15) y con salida de esquema estricto (ADR 16) | Instrucciones: tarjeta E0-06 (bloqueada por D3); producto: Etapa 3. **Ojo:** el RF-90 del ERS dice hoy «dos implementaciones» (Claude y un modelo local, [ERS.md:1205](../ERS.md)); agregar Gemini (ADR 15) exige enmendarlo en la Etapa 2 |

**La línea base no lee PDF ni imágenes**: devuelve vacío y lo declara (encargo E0-03, directriz 3). Para que la
comparación sea justa, todo se informa **por formato**:
- **texto**: el subconjunto donde la regla compite, y donde se decide si la IA «supera a la regla»;
- **PDF e imagen**: lo que la regla no puede hacer; se informa aparte, como capacidad nueva, junto con el tiempo que
  ahorra frente a teclear (Parte II). No se suma al texto para inflar la ventaja.

**Cómo le llega cada archivo a la IA: igual que en el producto** (precisión del 2026-12-25, antes del sello). De un PDF que
trae su texto, Sílice saca ese texto en el equipo, envía **solo el texto** y comprueba contra él cada cita. De un PDF
escaneado o de una imagen envía el archivo, y la cita se comprueba contra la transcripción que hace el propio modelo. La
medición usa para eso la misma función que el producto. Hasta ese día enviaba todo PDF como archivo, un camino que Sílice
no usa cuando el PDF trae su texto ([ensayo en miniatura](../bitacora/2026-12-25-ensayo-en-miniatura.md), §3).

Qué subconjunto decide cada criterio queda en la §7.

### 3.3 Dos bancos que no se mezclan

| Banco | Quién lo construye | Para qué | ¿Cuenta en la tesis? |
|---|---|---|---|
| **Desarrollo** | Generado con semilla fija por `scripts/medicion_ia/banco_cotizaciones.py` (E0-03) | Escribir y afinar la línea base y las instrucciones de la IA | **No.** Lo escribió el mismo equipo que escribe las reglas: es circular |
| **Evaluación** | Nicolaz, con un catálogo de variaciones fijado antes (los formatos y las escrituras de la directriz 1 de E0-03: «$», «USD», «Bs», «Bs.S», «a tasa BCV», «a BCV del día», «tasa 36,5», «1.250,00» y «1,250.00», IVA, flete, validez, varias líneas) | La cifra de la tesis | **Sí.** Nadie lo ve antes del sello |

El repositorio ya separa así el experimento del asistente: `desarrollo` y `evaluacion` escriben en archivos distintos
y el informe rechaza las corridas que no son de evaluación
([evaluar_asistente.py:12-15](../../scripts/evaluar_asistente.py)).

Las cotizaciones son **construidas** (ficticias). Usar cotizaciones reales de proveedores depende de D2 (si pueden ir
a la nube) y del permiso de la empresa; queda como pregunta abierta ([Q3](#13-preguntas-abiertas)).

### 3.4 La verdad de referencia

1. Nicolaz anota la verdad de cada cotización al construirla, en la clave del banco.
2. El experto la marca **otra vez, a ciegas**, leyendo solo la cotización, sin ver la clave ni ninguna salida.
3. Donde no coinciden, decide el experto y el desacuerdo se cuenta y se informa (acuerdo por campo entre Nicolaz y el
   experto). Una escritura ambigua de verdad («precio a convenir») se marca «ilegible» y la respuesta correcta de un
   sistema es **no proponer nada**.

**Contra qué verdad sale cada cifra** (precisión del 2026-12-25, antes del sello). La orden que mide
(`peldano_3 medir`) compara siempre con la **clave sellada** de Nicolaz, en A y en B.
- *Sin experto externo*, esas son las cifras de la tesis, con el nombre que les da la §12.
- *Con experto externo*, se informan las dos: contra la clave sellada y contra la verdad conciliada (puntos 2 y 3; en B,
  la §4.4). La que se compara con la §7 es la segunda. Se calcula después de la corrida, con las mismas respuestas
  guardadas y la misma métrica del commit sellado. El programa que lo hace se escribe entonces, aparte, y no cambia nada
  de la carpeta sellada.

### 3.5 Métricas

**Unidad:** el campo de una línea, con la métrica `exactitud_por_campo` de E0-03
([linea_base_cotizaciones.py:411-423](../../scripts/medicion_ia/linea_base_cotizaciones.py)).

**Cómo se emparejan las líneas.** El insumo no es un campo que se acierte: es la **llave** del emparejamiento.
- El nombre del insumo se normaliza así: descomposición Unicode, sin acentos, en minúsculas, cada signo que no sea
  letra o dígito pasa a espacio y los espacios se juntan («Emulsión asfáltica RC-250» = «emulsion asfaltica rc 250»;
  [linea_base_cotizaciones.py:356-361](../../scripts/medicion_ia/linea_base_cotizaciones.py)).
- El signo de ordinal («º») y el de grado («°») son el mismo («Piedra picada Nº 1» = «Piedra picada N° 1»; precisión del
  2026-12-25, antes del sello). Una persona los lee igual, y en el
  [ensayo en miniatura](../bitacora/2026-12-25-ensayo-en-miniatura.md) (§3) el modelo devolvió uno por el otro. Vale para la
  regla y para la IA.
- Cada línea de la verdad se empareja con la **primera** propuesta libre que tenga **el mismo** insumo normalizado
  ([linea_base_cotizaciones.py:392-408](../../scripts/medicion_ia/linea_base_cotizaciones.py)). No hay sinónimos:
  «cemento gris» y «cemento Portland» no se emparejan, y la línea cuenta como omitida y como inventada (límite en la
  §12).
- Una línea de la verdad sin pareja falla en todos sus campos.
- Los precios y las tasas se comparan como cifras leídas con `cifra_escrita` («1.250,00» y «1250» valen igual; diseño
  §13, decisión 4). Una propuesta escrita «1,250.00» no se lee y cuenta como error: las instrucciones de la IA tienen
  que pedir la salida con coma decimal.

**Los campos críticos son tres: `precio`, `moneda` y `tasa_declarada`.** Los demás (`unidad`, `fecha`,
`validez_dias`, `proveedor`, `iva_incluido` y `flete_aparte`) se informan, pero no deciden.

| Medida | Cómo se calcula | Por qué |
|---|---|---|
| Exactitud por campo | aciertos / líneas de la verdad, por campo, por formato y en total | La medida principal; deciden los tres campos críticos |
| Línea completa correcta | líneas emparejadas con los tres campos críticos bien / líneas de la verdad | Una línea con la moneda mal no sirve aunque el resto esté bien |
| Líneas omitidas | líneas de la verdad sin pareja aceptada / líneas de la verdad. Una propuesta **rechazada por el validador** de la cita no entra al emparejamiento: su línea cuenta como **omitida**, no como error | Omitir obliga a teclear, pero no engaña. El validador está para eso: lo que rechaza la persona lo teclea, y no llega al cálculo |
| Líneas inventadas | líneas propuestas sin pareja en la verdad / líneas propuestas | Es el riesgo propio de un modelo de lenguaje |
| **Errores peligrosos** | **conteo** de campos críticos equivocados que **pasan** la validación de la cita (el precio aparece en el fragmento, pero es otro número del mismo fragmento, o la moneda está invertida); se informa también sobre las líneas propuestas | Son los que llegarían al cálculo si la persona no los ve; pesan más que una omisión. Solo para la IA (límite en la §12) |
| Rechazadas por la validación | propuestas cuyo precio no aparece literal en el fragmento citado (diseño §4, regla 2; ADR 16) | Se cuentan aparte: no son aciertos ni errores aceptados; en la exactitud por campo, su línea cuenta como omitida. Solo para la IA (límite en la §12) |
| Estabilidad (pass^k) | campos correctos en **las k corridas** / campos de la verdad | Un modelo de lenguaje no responde igual cada vez; la regla sí |
| Exactitud media (pass@1) | promedio de la exactitud de las k corridas | La que vería una persona en un uso cualquiera |
| Costo y tiempo | tokens, USD y segundos por cotización, del registro `ia_*` (ADR 14) | El costo sube con la calidad; se informa siempre junto a la exactitud |

**Discordancias.** Para cada campo crítico se informa la tabla de 2×2 por campo: los que acierta solo la IA, solo la
regla, los dos y ninguno. Es descriptiva: no se le aplica una prueba de hipótesis (§6).

### 3.6 Cómo se corre

- **k corridas** de la IA sobre el banco de evaluación, con el mismo modelo, la misma versión, la misma temperatura y
  las mismas instrucciones (k en el Anexo P). La regla se corre una vez: es determinista.
- Antes de la primera corrida se guarda un manifiesto con el SHA-256 del banco, de la clave, de la línea base, de las
  instrucciones, del validador de la cita (ADR 16) y el nombre exacto del modelo, igual que el manifiesto de la auditoría
  ([guion del día de medición](2026-11-25-guion-dia-de-medicion.md), §3).
- **Una sola tanda de evaluación.** No se repite para mejorar la cifra. Si una llamada falla por una causa técnica
  (tiempo de espera, caída del servicio), se repite **solo esa cotización**, se anota y se informa.
  - **Enmienda del 2026-12-24, RATIFICADA POR EUGENIO ese mismo día** («apruebo todo»), antes del sello y de la primera
    corrida de evaluación. La regla que ratificó dice: «Lo que el producto habría cortado a los 90 s cuenta como fallida
    y no se repite. Las fallas rápidas de Google se repiten una vez por día hasta el final de la ventana, sin detener la
    corrida, y lo que no responda cuenta como fallida.» Junto con ella supo que lo que quede sin respuesta se informa
    aparte, como falla del servicio de Google, y que un rechazo por la clave o por el formato de la petición detiene la
    corrida y se puede reanudar. El fondo: la medición aplica los topes de tiempo del producto (decisión de Eugenio del
    2026-12-23: en la corrida oficial el transporte espera hasta 300 s, y los topes se aplican después con lo que tardó
    Google), y el producto corta cada petición a los 90 s (RNF-32).
  - **Los detalles los fijó el orquestador para aplicar esa regla** (2026-12-24). Se pueden cambiar hasta el sello:
    - *Lo que el producto habría cortado* es la respuesta que llega con 90 s o más, el corte del transporte a los 300 s
      y el error de Google (también un 429, pero no un 400, 401 o 403) que llega con 90 s o más. Va como `fallida` por
      `tope_de_tiempo`. En B se aplica por turno.
    - *Una vez por día* es no antes de 24 horas desde que llegó la última falla de esa petición; *el final de la ventana*
      es la medianoche del 23 de enero de 2027. Cada falla se anota y se informa, con cuántas fueron y cuándo fue la
      última.
    - La que Google no contestó se cierra cuando ya no le queda otro día para repetirse y se informa en
      `fallas_del_servicio`, sin mezclarla con el tope de tiempo: cada lectura y cada revisión va en una sola casilla.
      Cuenta en contra de la cifra, nunca a favor: no se quita del denominador.
    - Un 429 que llega antes de los 90 s (el cupo de la capa gratuita agotado) no es una falla: la petición se envía
      cuando vuelve a haber cupo.
    - Si el equipo no tiene internet, no es una falla de Google: Sílice deja de enviar ese día, y la petición sale con la
      orden siguiente. Se reconoce porque la petición falla antes de los 90 s sin ningún código y la dirección de Google
      tampoco contesta.
    - La petición que nunca se envió, o que solo recibió un 429 rápido, no se cierra: mientras falte, no se mide. Por eso
      puede salir después del 23 de enero; `progreso.md` y el informe dicen cuántas salieron después de ese día.
    - Tras un 400, 401 o 403, al reanudar la petición se envía de nuevo y no cuenta como tope ni como falla.
    - Un corte a mitad de un envío (se apaga el equipo o se cierra la ventana) se cierra con lo que llegó, y lo que falta
      se decide otra vez con estas reglas. La que quedó en vuelo se reenvía; no se sabe cuánto habría tardado, así que
      se cuenta y se informa como límite. Si el equipo solo se suspende, el proceso sigue y la espera se mide entera: si
      pasa de los 90 s, la petición queda `fallida` por `tope_de_tiempo` y no se repite.
    Registro y fundamento: bitácoras del 2026-12-24, [el tope de 90 s](../bitacora/2026-12-24-revisiones-cadena.md) y
    [la repetición diaria](../bitacora/2026-12-24-repeticion-diaria-y-pillow.md).
- **Ninguna corrida llama a la API** hasta que Eugenio decida D3 (gasto) y D2 (si la cotización puede ir a la nube).
  Si D2 es «no», A se mide con un modelo local y esa calidad es la que se informa (diseño, §12, pregunta 2).
- **Nota del 2026-12-02, aprobada por Eugenio** («Los tres pasos finales con la API no esperan a D2. apruebo»). La
  regla de D2 protege los datos de la empresa. Las llamadas del
  [diseño de la corrida](../especificaciones/2026-12-02-corrida-api-design.md) (§3) usan solo casos construidos:
  la prueba gratuita (y, en el plan B, el piloto) con el banco de desarrollo, y la corrida oficial con el banco de
  evaluación ficticio. Por eso no esperan a D2, y Gemini se mide con casos construidos aunque D2 sea «no» (ADR 15;
  especificación A §3.10). Con D2 = «no», el producto usaría el modo local para las cotizaciones reales, y eso se
  informa como un límite de validez: la cifra es la de Gemini sobre casos construidos, no la del modelo que usaría
  la empresa. La regla de arriba sigue rigiendo para todo envío de datos de la empresa.

### 3.7 Las herramientas de medición

- **Qué son.** Los scripts de E0-03: `scripts/medicion_ia/banco_cotizaciones.py` (el banco de desarrollo),
  `scripts/medicion_ia/linea_base_cotizaciones.py` (la línea base y la métrica) y `scripts/medir_cotizaciones.py` (la
  corrida), en construcción y sin commit el 2026-12-01. Los de B, de E0-04, siguen el mismo patrón. Son herramientas
  locales, fuera del producto: guardan los resultados como JSON fuera del repositorio (`--salida`), imprimen con coma
  decimal y no llaman a ninguna IA, como `scripts/medir_inyeccion.py` (encargo E0-03 de la orquestación).
- **Cómo se construyen:** con **TDD** (la prueba en rojo antes del código) y con **ub-mode** al escribir y al auditar
  (requisito de Eugenio del 2026-12-01).
- **Cómo se comprueban:** las pruebas de la tarjeta, mientras se construye; las del impacto del cambio, al cerrarla; y
  la suite completa en las máquinas de GitHub, sin abrir el PR (regla 4 del
  [manual de orquestación](../manual_orquestacion.md), del 2026-12-01).
- **Antes del sello** se congela el SHA-256 de la línea base y de la métrica: un cambio en ellas después de ver el banco
  de evaluación es una desviación del protocolo (§0).

## 4. Parte I.B: banco de la capacidad B (sentido de los APU)

### 4.1 La tarea

Dado un APU (descripción, unidad, nombres de los insumos y rendimientos, **sin precios**: diseño §3, fila C2), señalar
si tiene un error de sentido y cuál, con la cita de sus celdas.

### 4.2 Los sistemas que se comparan

| Sistema | Qué es |
|---|---|
| (a) Reglas de hoy | La auditoría congelada en la etiqueta `reglas-congeladas-2026-11-24` ([ESTADO.md:63](../ESTADO.md)). **Es un piso de referencia, no un competidor** (ver abajo) |
| (b) Reglas por palabras clave | Un conjunto declarado y razonable («si dice concreto, debe llevar cemento»); tarjeta E0-04, ola 2 (aún no está en el árbol). **Es el competidor de la IA** |
| (c) IA | La revisión de sentido con instrucciones congeladas (E0-06) |

**Por qué (a) es solo un piso.** Las reglas de hoy revisan fórmulas, referencias, sumas y umbrales de la hoja de
cálculo; no se escribieron para juzgar el sentido de un APU. Compararlas con la IA en sentido sería presentar un hombre
de paja. Se corren para mostrar **cuánto de lo sembrado ya ven sin IA** (por ejemplo, un rendimiento que además rompe
un umbral vial), y ese número se informa, pero **no entra en el criterio** de la §7: la IA se compara con (b).

**Qué avisos de (a) cuentan.** Todos los hallazgos de la auditoría congelada, con la misma regla conservadora del
kappa por partida de la auditoría: un hallazgo cuenta para cada partida cuyas celdas cita, en el PRESUPUESTO o en su
hoja APU, y los que no caen en ninguna partida se informan aparte
([protocolo de la auditoría](2026-11-23-protocolo-medicion-auditoria.md), «Revisión por partida»). Para no acreditar
lo que el libro ya tenía, se descuentan los hallazgos del libro sin sembrar, como en la auditoría
(`scripts/hallazgos_previos.py`).

**La línea base (b) tiene que ser razonable, no un hombre de paja.** Sus reglas se publican en la tesis tal cual,
con su cobertura, y se congelan con su hash junto con las instrucciones de la IA.

### 4.3 La siembra a ciegas

1. **Catálogo antes que nada.** Nicolaz fija el catálogo de tipos de error de sentido **antes** de leer las reglas y
   las instrucciones de la IA. El punto de partida mínimo (encargo E0-04): un componente obligatorio que falta, un
   rendimiento fuera de rango, una unidad que no corresponde a la descripción y una partida duplicada con otra
   redacción. Lo que agregue del diagnóstico (Etapa 1) entra antes del sello (cómo cuenta, en la §4.5).
2. **Siembra.** Sobre libros **construidos** (los de `tests/fixtures/libros_empresa.py` sirven solo para el banco de
   desarrollo de E0-04; el de evaluación lo arma Nicolaz). Cada error se anota en la clave: libro, partida (fila del
   PRESUPUESTO), celdas, tipo del catálogo y qué cambió. La clave se sella con SHA-256 antes de correr nada.
3. **La herramienta.** El inyector de hoy no sirve para esto: sus operaciones son de celda de hoja de cálculo
   (`valor_fijo`, `referencia_desplazada`, `rango_recortado`, `signo`, `escala`, `formula_borrada`:
   [inyector_fallas.py:46-53](../../scripts/inyector_fallas.py)) y ninguna cambia el sentido de un APU. La siembra
   oficial de B es **a mano**, por Nicolaz, con la clave; el banco de desarrollo lo genera E0-04.
4. **Libros reales.** Solo con el permiso de la empresa para ampliar la lista blanca (diseño §12, pregunta 6), porque
   C2 envía al modelo los nombres de los insumos y sus rendimientos. Sin ese permiso, solo libros construidos.

### 4.4 La verdad de referencia

El experto revisa cada partida **a ciegas** y dice si tiene un error de sentido que un presupuestista corregiría (Sí o
No), con la misma planilla por partida que ya usa la auditoría (`medir_auditoria_libro.py revision`:
[protocolo de la auditoría](2026-11-23-protocolo-medicion-auditoria.md), «Revisión por partida»). Después, sin ver la
clave, marca cada aviso de cada sistema como Verdadero o Falso.

**Cómo se concilian la clave y el experto** (igual que en A, §3.4, punto 3):
1. La clave de Nicolaz dice qué partidas sembró y con qué tipo de error.
2. La revisión del experto dice qué partidas tienen error, sembrado o no.
3. Una partida sembrada que el experto marca «No» (la siembra no produjo un error que un presupuestista corregiría) se
   sale de la detección y se informa aparte. Una partida no sembrada que el experto marca «Sí» es un error real no
   sembrado. En los dos casos decide el experto, y el acuerdo entre la clave y el experto se informa.
4. La verdad del kappa es la revisión del experto; la de la detección, las partidas sembradas que el experto confirmó.

La orden que mide compara con la clave; la cifra contra esta verdad sale después de la corrida (§3.4).

**El kappa es inestable cuando hay pocas partidas con error.** Si casi todas las partidas están sanas, el kappa puede
salir bajo aunque el acuerdo bruto sea alto, y cambiar mucho con una sola partida. Por eso se informan siempre junto
al kappa la prevalencia (partidas con error / partidas revisadas) y el acuerdo bruto, y la siembra apunta a que al
menos una de cada cinco partidas tenga error (Anexo P).

### 4.5 Métricas

**Unidad:** la partida (su fila del PRESUPUESTO), no el aviso. Varios avisos sobre la misma partida y el mismo tipo
cuentan una vez, como la causa raíz de la auditoría.

| Medida | Cómo se calcula | Para cada sistema |
|---|---|---|
| Detección de lo sembrado | errores sembrados señalados / errores sembrados | (a), (b) y (c) |
| Falsos avisos | avisos marcados «Falso» por el experto / avisos emitidos | (a), (b) y (c) |
| Kappa experto–sistema | kappa de Cohen por partida, sanas incluidas (Cohen, 1960 [verificar], ver §10), con la función que ya usa la auditoría ([medir_partidas.py:262](../../scripts/medir_partidas.py)) | (a), (b) y (c) |
| Errores reales no sembrados | avisos que el experto marca «Verdadero» fuera de la clave | Se informan aparte: no son falsos avisos ni entran en la detección |
| Estabilidad (pass^k) | errores sembrados señalados en las k corridas / errores sembrados | (c) |
| Costo y tiempo | tokens, USD y segundos por libro | (c) |

Las cifras de (a) se informan como piso; el criterio compara (c) con (b) (§4.2 y §7.2).

**Lo que ni (b) ni (c) pueden señalar** (precisión del 2026-12-25, antes del sello). Las palabras clave y la IA reciben
los mismos campos de cada partida: su fila, su descripción, su unidad, su rendimiento y sus insumos (cada uno con su
código, su descripción, su unidad y su cantidad), y la celda de cada dato. No reciben los precios, la cantidad de obra
ni el código de la partida. Además, sus avisos solo pueden llevar uno de los cuatro tipos mínimos de la §4.3. Quedan
fuera de su alcance dos clases de error:
- el que se sembró en un dato que no reciben;
- el de un tipo que Nicolaz agregó al catálogo.

Contra la clave sellada (§3.4), los dos **cuentan en lo sembrado y salen como no detectados**, para (b) y para (c) por
igual: no se quitan del denominador. Su partida cuenta en el kappa como una con error, y un aviso de otro tipo sobre
ella cuenta como falso aviso. Con experto externo decide él, como en los demás casos (§4.4): si la partida tiene error y
si el aviso es verdadero; los que confirme tampoco se quitan. El informe pone los tipos agregados en una fila aparte, y
la tesis dice cuántos errores hubo de cada clase. De los cuatro tipos mínimos, la recepción de los bancos avisa antes
del sello si un error no quedó en ninguno de esos datos, y quien siembra decide si lo cambia.

**La IA ve los textos como salen del equipo.** Los campos son los mismos, pero en los textos que recibe la IA no van los
nombres de la empresa ni de la obra, y donde había una cifra igual a un precio del libro, escrita con decimales, con
separador de miles o junto a una moneda, dice «<cifra>», igual que en Sílice. Las palabras clave leen el texto del libro
tal como está.

**Los avisos de B son informativos** (diseño §13, decisión 3): no entran en los conteos, las severidades ni el
dictamen de la auditoría por reglas. Así la medición de las reglas sigue limpia.

### 4.6 Cómo se corre

Igual que la §3.6: manifiesto con hashes, k corridas de la IA, una sola tanda de evaluación y ninguna llamada a la API
antes de D3. Antes de la medición, un **piloto del kappa** con 2 presupuestos que no entran en la evaluación, como en la
auditoría; si sale bajo, se revisan las instrucciones de la planilla del experto, no las de la IA.

**Cuándo B pasa a exploratoria.** Según D1 (plan maestro, §2), A y B se miden por separado y en ese orden, y **B pasa
a exploratoria si el tiempo no alcanza**; A no. Exploratoria quiere decir que B se mide con este mismo protocolo si
llega a construirse, se informa así y no decide el aporte de la tesis. Que B pierda en su banco no la vuelve
exploratoria: es un hallazgo (§8). El plan maestro, §6, y el diseño, §10, lo dicen igual desde el 2026-12-01: primero
A y después B, y que una capacidad pierda no condiciona la construcción de la otra.

**T-B en la Parte II si B no se construye:** ver la §5.1.

## 5. Parte II: tres grupos con personas

### 5.1 La tarea

*Preparar el reajuste sustentado de un libro vial construido, con sus cotizaciones* (diseño §7.A). Se cronometra por
subtarea:

| Subtarea | Qué hace el economista | Termina cuando… |
|---|---|---|
| T-A | Lee las cotizaciones, registra cada precio y lo contrasta con MaPreX | Entrega la lista de precios con su fuente |
| T-B | Revisa el sentido de los APU del libro y señala los que no lo tienen | Entrega su lista de partidas señaladas (o dice que no hay) |
| T-R | Prepara el reajuste | Entrega el monto reajustado con su sustento |

**Si B no se construyó** (§4.6), T-B se hace igual: en X a mano, y en S y en S+IA con Sílice y sin B, así que para
T-B las dos condiciones de Sílice son la misma. Su tiempo y sus errores se informan, pero **no entran** en la lectura
del aporte de la IA ni en G1 a G3. Si conviene quitar T-B para acortar las sesiones lo decide Eugenio
([Q12](#13-preguntas-abiertas)).

#### Cómo se contrasta con MaPreX en cada condición

Para que T-A sea comparable, **el entregable es el mismo en las tres condiciones**: una planilla, fuera del producto,
con una fila por insumo cotizado y estas columnas: insumo, precio de la cotización, moneda, tasa declarada, precio de
referencia de MaPreX y diferencia en porcentaje. La planilla se llena a mano en las tres condiciones; lo que cambia es
cómo se llega a cada dato.

| Condición | De dónde sale el precio de la cotización | De dónde sale el precio de MaPreX |
|---|---|---|
| X | La persona lo lee y lo transcribe | Las listas de MaPreX en Excel o en papel, como hoy |
| S | La persona lo teclea como observación en «Estudio de mercado», con fuente `cotizacion` (las fuentes admitidas están en [mercado.py:115](../../aplicacion/mercado.py)) | La búsqueda de referencia de MaPreX que ya tiene el producto (`buscar_referencia`, [referencia.py:79](../../aplicacion/composicion/referencia.py)) |
| S+IA | A propone la observación desde la cotización; la persona la acepta, la edita o la rechaza | La misma búsqueda que en S |

**En S no hay un flujo dedicado** de «contrastar una cotización con MaPreX»: la persona registra la observación por un
lado y busca la referencia por otro. Se mide así, tal como está, y se declara. La búsqueda de referencia vive en la
composición del APU, no en el estudio de mercado: el 2026-11-29, ningún componente de
`frontend-desktop/src/paginas/mercado/` busca en MaPreX (la observación se anota en `AnotarObservacion.tsx`). Si en la
versión medida sigue así, la persona puede usar la búsqueda de la composición o las listas de MaPreX como en X; lo que
use se anota en la hoja de la sesión.

### 5.2 Las tres condiciones

| Condición | Cómo se hace |
|---|---|
| X: Excel | El libro en Excel, las cotizaciones como archivos y las listas de MaPreX, como hoy |
| S: Sílice sin IA | Sílice con el asistente **apagado** |
| S+IA: Sílice con IA | Sílice con el asistente encendido (A y, si existe, B) |

**Cómo se apaga la IA** (diseño §13, decisión 5): con el interruptor de Administración, la casilla «Activar el
asistente de IA (viene apagado)» ([Asistente.tsx:171](../../frontend-desktop/src/paginas/administracion/Asistente.tsx)).
Con el asistente apagado no se ofrece ningún proveedor ([fabrica.py:29-31](../../asistente/fabrica.py)). Antes de cada
sesión S, el conductor comprueba en la pantalla que la IA no propone nada y lo anota en la hoja de la sesión.

**En S+IA solo se usan A y, si existe, B.** El interruptor es **uno solo** para todo el asistente: al encenderlo para
S+IA quedan disponibles también las otras funciones de IA del producto, como armar con IA (UC-09: RF-32 y RF-90 a
RF-95; [ERS.md:1205](../ERS.md)) y la explicación del riesgo (`asistente/explicar_riesgo.py`). Si el economista las
usa, el tiempo de S+IA mediría otra IA. Por eso:
- **Consigna escrita para el conductor** (se lee al empezar cada sesión S+IA): «En esta sesión puede usar la lectura
  de cotizaciones [y la revisión de sentido]. No use “armar con IA”, la explicación del riesgo ni ninguna otra
  función del asistente. Si abre una por error, ciérrela y siga.»
- **Comprobación en el registro `ia_*`** ([registro.py:35-76](../../asistente/registro.py)), no en el de propuestas:
  `TipoPropuesta` todavía no tiene tipos de A ni de B ([propuestas.py:29-35](../../asistente/propuestas.py)) y «armar
  con IA» es una sesión, no una propuesta. Al terminar, el conductor (o Eugenio, después, sin el participante) lista
  las filas de `ia_sesiones` cuyo `inicio` cae dentro del horario de la sesión y, de cada una, las herramientas de
  `ia_llamadas`. Si aparece una sesión o una herramienta que no es de A (ni de B), se usó otra IA: se anota qué y por
  cuánto tiempo, y la sesión se informa aparte. Se marca la casilla de la hoja (§5.5).
  - Para que esto sirva, A y B tienen que dejar en `ia_sesiones` o en `ia_llamadas` una marca que las distinga de
    «armar con IA» (ADR 14, Etapa 3). Si la versión medida no la deja, la comprobación se hace solo con la consigna y se
    declara.
  - **La explicación del riesgo no escribe en el registro `ia_*`** (`asistente/explicar_riesgo.py` no lo usa): su uso
    solo se controla con la consigna y con la observación del conductor, y así se declara.
- **Si en la Etapa 3 el producto permite apagar la IA por capacidad,** la versión medida debe dejar activas **solo A y
  B**. Ese cambio necesita una enmienda del ERS que queda pendiente para la Etapa 2; este protocolo no la escribe.

**El cronómetro, el NASA-TLX y el SUS van fuera del producto**, en planillas, como el guion de usuarios. No se agrega
código de medición a las pantallas.

**La versión que se mide.** Una etiqueta de git propia de esta evaluación (nombre por decidir), instalada y recorrida
antes de la primera sesión y sin cambios hasta la última, como `medicion-v1` en el guion de usuarios. No es
`medicion-v1`: esa versión, del 2026-12-16 ([ESTADO.md:16](../ESTADO.md)), todavía no tiene A ni B, que se construyen
en la Etapa 3 (plan maestro, §6).

### 5.3 El orden cruzado

El v8 cruza el orden por presupuesto con dos condiciones; aquí son tres, así que se usa un **cuadrado latino de 3×3**
con tres presupuestos equivalentes (P1, P2 y P3). Cada economista hace las tres condiciones, una con cada presupuesto;
cada condición cae una vez en cada posición y una vez con cada presupuesto.

| Economista (por sorteo) | Sesión 1 | Sesión 2 | Sesión 3 |
|---|---|---|---|
| E1 | X con P1 | S con P2 | S+IA con P3 |
| E2 | S con P3 | S+IA con P1 | X con P2 |
| E3 | S+IA con P2 | X con P3 | S con P1 |

- El sorteo de quién es E1, E2 y E3 se hace el día de la primera sesión y se anota.
- Entre sesiones del mismo economista pasa al menos un día, para bajar la fatiga.
- **Práctica antes de medir:** cada economista hace una sesión de práctica con un cuarto libro (P0) en Sílice sin IA y
  con IA, que no se mide. Sin eso, la primera sesión con Sílice mediría aprendizaje del programa.

**Presupuestos equivalentes.** Nicolaz construye P0 a P3 con el mismo número de partidas, de cotizaciones (y su mezcla
de formatos) y de errores sembrados por tipo. El experto confirma la equivalencia antes del sello. El tamaño se fija
para que una sesión quepa en el tiempo máximo (Anexo P): un libro de tamaño real no cabe tres veces por persona.

### 5.4 Qué se mide en cada sesión

| Medida | Cómo | Cuándo |
|---|---|---|
| Tiempo | Cronómetro por subtarea (min:s), descontando las interrupciones ajenas, que se anotan | Durante la tarea |
| Errores que quedan en el resultado | Se coteja lo entregado con la clave: precios, monedas y tasas mal registrados (T-A); errores de sentido sembrados que no señaló y partidas sanas que señaló (T-B); diferencia del monto reajustado frente a la referencia (T-R) | Después de la sesión, por quien siembra, sin el participante |
| Esfuerzo | NASA-TLX (Hart y Staveland, 1988 [verificar], §10): exigencia mental, exigencia física, exigencia temporal, rendimiento, esfuerzo y frustración, de 0 a 100 en pasos de 5 [verificar en la fuente] | Al terminar cada condición |
| Usabilidad | SUS en español (Sevilla-Gonzalez et al., 2020, verificada en [referencias.md](referencias.md)), con el cálculo de Brooke del [guion de usuarios](2026-11-23-guion-prueba-con-usuarios.md) | Al terminar cada condición, también en Excel, como referencia |
| Uso de la IA | El rastro de propuestas pendientes, aceptadas, editadas y rechazadas, en el registro de propuestas que se reutiliza (ADR 14) | Solo en S+IA |

- **La referencia del reajuste** la prepara el experto con su propio método, a partir de la verdad de la clave, no
  Sílice: si la calculara Sílice, la medición sería circular. La tolerancia está en el Anexo P.
- **El rastro de la IA mide uso y esfuerzo, nunca calidad** (diseño §13, decisión 6): el economista sería juez y parte.
  Los estados son pendiente, aceptada, `editada` y rechazada, como en el código
  ([propuestas.py:38-42](../../asistente/propuestas.py)) y en el diseño.
- **Pista.** Como en el guion de usuarios: solo si la persona está trabada más de 2 minutos, y se anota exactamente qué
  se dijo. Una pista en una condición se informa junto a su tiempo.

### 5.5 Hoja de la sesión (una por economista y condición)

Participante: E__ (nunca el nombre) · Condición: X / S / S+IA · Presupuesto: P__ · Posición: 1 / 2 / 3 · Fecha: ____ ·
Conduce: ____ · IA comprobada apagada (solo S): Sí / No · Consigna de S+IA leída (solo S+IA): Sí / No · Solo se
usaron A y B, comprobado en `ia_sesiones` e `ia_llamadas` (solo S+IA): Sí / No / no se puede comprobar · Vio usar la
explicación del riesgo (solo S+IA, por observación): Sí / No · Si algo es Sí, qué se usó y cuánto: ____ ·
Para MaPreX usó: búsqueda de la composición / listas como en X / otra: ____

| Subtarea | Inicio | Fin | Interrupciones (min) | Tiempo neto (min:s) | Pistas (texto literal) | Observación |
|---|---|---|---|---|---|---|
| T-A | | | | | | |
| T-B | | | | | | |
| T-R | | | | | | |

**NASA-TLX** (marque una raya en cada escala; 0 = muy bajo, 100 = muy alto; en «rendimiento», 0 = perfecto y
100 = fracaso):

| Escala | Pregunta | 0 … 100 |
|---|---|---|
| Exigencia mental | ¿Cuánta actividad mental y de percepción le exigió la tarea? | |
| Exigencia física | ¿Cuánta actividad física le exigió? | |
| Exigencia temporal | ¿Cuánta presión de tiempo sintió? | |
| Rendimiento | ¿Qué tan bien logró lo que se le pidió? | |
| Esfuerzo | ¿Cuánto tuvo que esforzarse para lograr ese rendimiento? | |
| Frustración | ¿Qué tan inseguro, desanimado, irritado o estresado se sintió? | |

La redacción en español de esta tabla es una traducción de trabajo: **[verificar]** si hay una versión en español
publicada y validada; si no la hay, la validan los 3 expertos del v8 (diseño §12, pregunta 4). Si se usa la forma
sin ponderar (el promedio de las seis escalas) o la ponderada (15 comparaciones por pares [verificar en la fuente]) se decide en la §7.

## 6. Estadística

**Solo descriptiva.** Con 3 economistas no hay inferencia: no se aplican pruebas de hipótesis en ninguna parte.

- **Proporciones** (exactitud, detección, falsos avisos, estabilidad): cuentas, porcentaje con coma decimal e
  **intervalo de Wilson al 95 %** (Wilson, 1927 [verificar]), con la función que ya usan las mediciones de la auditoría
  ([metricas.py:83](../../asistente/experimento/metricas.py); su formato en
  [medir_auditoria_libro.py:330](../../scripts/medir_auditoria_libro.py)).
- **Acuerdo:** kappa de Cohen ([medir_auditoria_libro.py:299](../../scripts/medir_auditoria_libro.py)). La escala de
  Landis y Koch (1977) sigue **pendiente de verificar** ([referencias.md:762](referencias.md)).
- **Tiempo y NASA-TLX:** por condición, la mediana, el mínimo y el máximo; y por economista, la diferencia pareada
  (X − S y S − (S+IA)) en minutos y en porcentaje. Se muestran los tres economistas uno por uno, no solo el resumen.
- **Campos que no son independientes.** Los campos de una misma cotización comparten formato y dificultad, así que el
  intervalo de Wilson por campo es más estrecho de lo que debería. Se informa también la exactitud **por cotización** y
  se declara como límite. El repositorio tiene un remuestreo por tarea completa
  ([metricas.py:96](../../asistente/experimento/metricas.py)) que puede servir como análisis de sensibilidad, no como
  cifra principal.

## 7. Criterio de éxito y de fracaso (EN BLANCO: lo firman el tutor y Eugenio)

> Se llena y se firma **antes** de construir los bancos de evaluación. Después del sello no se cambia. Las propuestas
> para llenarlo están en el Anexo P y **no valen** hasta que se copien aquí y se firmen.

**Cómo se aplica cada umbral** (se firma una opción):
- [ ] al **valor puntual** de la medida, comparado con cuentas enteras y fracciones, sin redondear; el intervalo de
  Wilson al 95 % se informa al lado y no decide (es lo que hace el criterio sellado de la auditoría:
  [medir_auditoria_libro.py:375-376](../../scripts/medir_auditoria_libro.py));
- [ ] al **límite inferior** del intervalo de Wilson al 95 % (al superior, en los topes en porcentaje: A5 y B3; A4 es un conteo y se compara tal cual).

En las diferencias entre dos sistemas (A1, A2 y B2) se compara la diferencia de los valores puntuales; el intervalo de
cada sistema se informa por separado.

### 7.1 Capacidad A (cotizaciones)

| # | La IA cuenta como aporte si… | Subconjunto que decide (texto / todo el banco) | Valor firmado |
|---|---|---|---|
| A1 | su exactitud en **moneda** supera la de la regla por al menos ___ puntos; **respaldo si la regla ya está alta** (cuando la regla pasa de ___ %): no queda por debajo de la regla y llega al menos a ___ % | ______ | ______ |
| A2 | su exactitud en **tasa** supera la de la regla por al menos ___ puntos; **respaldo:** igual que A1, con la regla por encima de ___ % y un mínimo de ___ % | ______ | ______ |
| A3 | su exactitud en **precio** es de al menos ___ % | ______ | ______ |
| A4 | sus **errores peligrosos** no pasan de ___ (**conteo**, no porcentaje) en todo el banco de evaluación, de los cuales en moneda: ___ | ______ | ______ |
| A5 | sus **líneas inventadas** no pasan de ___ % | ______ | ______ |
| A6 | su **estabilidad** (pass^k) es de al menos ___ % en los campos críticos, con k = ___ | ______ | ______ |

**A fracasa si:** ________________________________________________________________ (cuáles de A1 a A6, o cuántos).

### 7.2 Capacidad B (sentido)

| # | La IA cuenta como aporte si… | Valor firmado |
|---|---|---|
| B1 | detecta al menos ___ % de lo sembrado | ______ |
| B2 | su detección supera a las reglas por palabras clave, (b), por al menos ___ puntos (las reglas de hoy, (a), son piso y no deciden: §4.2) | ______ |
| B3 | sus falsos avisos no pasan de ___ % | ______ |
| B4 | su kappa con el experto es de al menos ___ | ______ |

**B fracasa si:** ________________________________________________________________

### 7.3 Parte II (tres grupos)

| # | La IA cuenta como aporte en tiempo y esfuerzo si… | Valor firmado |
|---|---|---|
| G1 | la mediana del tiempo **por subtarea** baja de S a S+IA al menos ___ % en T-A y ___ % en T-R (y ___ % en T-B, solo si B existe) | ______ |
| G2 | la mediana del NASA-TLX baja de S a S+IA al menos ___ puntos | ______ |
| G3 | los errores que quedan en el resultado con S+IA no son más que con S (tolerancia: ___) | ______ |
| G4 | la tolerancia del monto reajustado frente a la referencia es ___ | ______ |
| G5 | el tiempo máximo por sesión es ___ min | ______ |

**Decisiones de método que también se firman:**
- k (número de corridas de la IA): ______
- NASA-TLX sin ponderar o ponderado: ______
- Tamaño mínimo de cada banco de evaluación: A ______ cotizaciones, con ______ líneas en texto como mínimo; B ______
  errores sembrados en ______ libros, con una prevalencia mínima de ______ partidas con error
- Qué pasa si falta un economista (se informa con 2 / se reemplaza por el plan B del guion de usuarios): ______

### 7.4 Firmas

| | Nombre | Firma | Fecha |
|---|---|---|---|
| Tutor | | | |
| Eugenio | | | |

SHA-256 de este documento firmado: ______________________ · Etiqueta de git: ______________________

## 8. Si la IA pierde

Se mide en **dos ejes**, pactados antes (plan maestro, §9): **acierto** (Parte I y los errores que quedan en la Parte
II) y **tiempo y esfuerzo** (tiempo y NASA-TLX de la Parte II).

| Acierto | Tiempo y esfuerzo | Qué se afirma en la tesis |
|---|---|---|
| Gana | Gana | Aporte de la IA en los dos ejes |
| Gana | No gana | Aporte en calidad; el ahorro no se demostró y se dice |
| No gana | Gana | **No es aporte:** es más rápida pero con más errores. Se informa como hallazgo y como riesgo |
| No gana | No gana | **Hallazgo:** con este banco, este modelo y esta fecha, la IA no supera a la regla. Se informa tal cual |

- **No se reinterpreta, no se repite la medición y no se cambian el criterio ni las instrucciones** después de abrir el
  banco de evaluación.
- Si A pierde, la tesis queda con la automatización (de X a S) y con la auditoría por reglas, que tienen su propia
  medición. Si B pierde, se informa como hallazgo, igual que A. B pasa a exploratoria solo si el tiempo no alcanza
  para medirla (D1; §4.6).
- Lo que falló va al capítulo de resultados y a trabajo futuro, con la tabla de discordancias (§3.5) para mostrar
  dónde perdió.

## 9. Amenazas a la validez

| Amenaza | Cómo aparece aquí | Qué se hace | Lo que queda y se declara |
|---|---|---|---|
| **Interna: presupuestos no equivalentes** | P1 a P3 pueden diferir en dificultad | Mismo tamaño y mezcla; el experto confirma la equivalencia; cuadrado latino | El efecto de cada presupuesto se muestra aparte |
| **Interna: orden y fatiga** | La tercera sesión rinde distinto que la primera | Cuadrado latino; al menos un día entre sesiones | Con 3 personas el orden no se equilibra del todo con el resto |
| **Sesgo de quien construyó el sistema** | Eugenio escribió Sílice, la línea base y las instrucciones de la IA, y quiere que gane | Banco de evaluación de Nicolaz; verdad del experto a ciegas; línea base congelada y publicada; conductor que no construyó Sílice | Si conduce Eugenio, se declara; la línea base por reglas la escribió el mismo equipo |
| **Sesgo del banco de desarrollo** | La línea base y las instrucciones se afinaron con un banco generado por el mismo equipo | Ese banco no cuenta; la cifra sale del banco de evaluación | El catálogo de variaciones de Nicolaz puede parecerse al generador |
| **Aprendizaje entre grupos** | Lo aprendido en S ayuda en S+IA, y al revés | Sesión de práctica P0; cuadrado latino; presupuestos distintos | Queda un arrastre que no se puede descontar con 3 personas |
| **Efecto de saberse observado** | Con cronómetro todos trabajan distinto que en su día | Las mismas condiciones de observación en las tres; el conductor no opina | Los tiempos no son los de un día normal; el diagnóstico de la Etapa 1 da la referencia de la empresa |
| **Novedad** | Lo nuevo (la IA) puede gustar o molestar por nuevo | Práctica P0; SUS también en Excel | Se declara |
| **Juez y parte** | El economista acepta las propuestas de la IA | La calidad se mide solo contra el experto; el rastro solo mide uso | — |
| **Constructo** | Cotizaciones y errores construidos no son los reales; un libro reducido no es uno de tamaño real | Variaciones sacadas del diagnóstico; el experto revisa que sean verosímiles | Se declara; con D2 y permiso, un subconjunto real fuera del repositorio |
| **Externa: una empresa** | 3 economistas de una empresa, un tipo de obra, un país | Se describe el contexto | Los resultados no se generalizan a otras empresas |
| **Externa: el modelo** | Otro modelo u otra versión puede dar otra cifra | Se anota el modelo exacto y la fecha | La cifra vale para ese modelo y esa fecha |

## 10. Referencias que usa este protocolo

De las referencias de este protocolo, solo la del SUS en español está verificada en el registro del repositorio (`docs/tesis/referencias.md`). Las demás se verifican antes de citarlas
en la tesis y se agregan a [referencias.md](referencias.md).

| Referencia | Estado |
|---|---|
| Sevilla-Gonzalez, M. del R., et al. (2020). Spanish version of the System Usability Scale… *JMIR Human Factors, 7*(4), e21161 | Verificada ([referencias.md:720](referencias.md)) |
| Landis, J. R., & Koch, G. G. (1977). *Biometrics, 33*(1), 159–174 | Pendiente: la escala del kappa ([referencias.md:762](referencias.md)) |
| Sauro, J., & Lewis, J. R. (2016). *Quantifying the user experience* (2.ª ed.) | Pendiente ([referencias.md:735](referencias.md)) |
| Hart, S. G., & Staveland, L. E. (1988). Development of NASA-TLX (Task Load Index): Results of empirical and theoretical research. En P. A. Hancock y N. Meshkati (Eds.), *Human mental workload* (pp. 139–183). North-Holland | **[verificar]**: no está en referencias.md |
| Hart, S. G. (2006). NASA-Task Load Index (NASA-TLX); 20 years later. *Proceedings of the Human Factors and Ergonomics Society Annual Meeting, 50*(9) | **[verificar]**: respalda la forma sin ponderar |
| Cohen, J. (1960). A coefficient of agreement for nominal scales. *Educational and Psychological Measurement, 20*(1) | **[verificar]**: se cita en el protocolo de la auditoría, pero no está en referencias.md |
| Wilson, E. B. (1927). Probable inference, the law of succession, and statistical inference. *Journal of the American Statistical Association, 22* | **[verificar]** |
| Brooke, J. (1996). SUS: A «quick and dirty» usability scale | **[verificar]**: se cita en el guion de usuarios, pero no está en referencias.md |
| Versión en español del NASA-TLX | **[verificar]**: no se sabe si hay una publicada y validada |
| pass@k (Chen et al., 2021) y pass^k (Yao et al., 2024) | **[verificar]**: aquí se usan como las define el manual `ecc:eval-harness` |

## 11. Lo que se guarda y lo que va a la tesis

- **Fuera del repositorio:** los bancos de evaluación y sus claves, las salidas de cada corrida con su manifiesto, las
  revisiones del experto, las hojas de sesión, los NASA-TLX, los SUS y el sorteo.
- **A la tesis:** las cifras agregadas, por formato y por condición, con sus intervalos; la tabla de discordancias; el
  resultado del criterio de la §7; las amenazas de la §9.
- **Pendiente en el [esqueleto del capítulo V](2026-11-23-esqueleto-capitulo-resultados.md):** la Tabla 5.6 tiene dos
  condiciones (tradicional y Sílice) y la Tabla 5.4 es la valoración por opinión de los economistas, que la v9 quita.
  Hay que agregar las tablas de la Parte I y pasar la 5.6 a tres condiciones. Este protocolo no lo cambia.

## 12. Límites que se declaran

- Con 3 economistas no hay inferencia estadística: todo es descriptivo.
- Los bancos son construidos; la cifra dice cómo lee la IA cotizaciones y APU **como los del catálogo**, no todos los
  que existen.
- La línea base por reglas no lee PDF ni imágenes; en esos formatos la comparación es contra teclear, no contra una
  regla. De un PDF que trae su texto (§3.2) la regla podría recibir ese mismo texto y no se le da: lo que la IA acierte
  ahí no se presenta como algo imposible para una regla.
- El modelo y su versión cambian con el tiempo; la cifra vale para el que se anotó.
- **Sin experto externo** (D5), se sigue el plan maestro, §9: siembra el autor que no escribió las reglas (Nicolaz) y
  se declara como límite. En ese caso:
  - la verdad de referencia de A y de B es la **clave de Nicolaz** (con la que ya compara la orden que mide, §3.4), sin
    la segunda marca a ciegas; no se informa el acuerdo clave–experto, y el kappa de B pasa a ser clave–sistema;
  - la **referencia del reajuste** de la Parte II la prepara Nicolaz en Excel, con su método y a partir de la verdad de
    la clave, sin usar Sílice;
  - los economistas **no** marcan la verdad: son los participantes de la Parte II;
  - sin nadie que marque los avisos a ciegas, un error real que nadie sembró y que un sistema señala **cuenta como
    falso aviso**: los falsos avisos de B salen inflados y la medida «errores reales no sembrados» (§4.5) no se informa.
  La afirmación baja a «concordancia con la clave del autor que sembró», y así se informa.
- **Errores peligrosos y rechazadas por la validación** (§3.5) dependen del validador de la cita (ADR 16), que se
  construye en la Etapa 3 junto con A (plan maestro, §6). No se definen para la regla, que no cita fragmentos: en esas dos medidas no
  hay comparación con la regla.
- **El modelo local como plan B de A no está definido.** Si D2 es «no» (§3.6), A tendría que correr en local, pero el
  modo local está en pausa (RS-8) y su parte del RF-90 está diferida ([ERS.md:1205](../ERS.md) y
  [ERS.md:1440](../ERS.md)). Si llega a hacer falta, se define antes del sello.
- **El cuadrado latino de 3×3 está saturado:** con 3 economistas, 3 condiciones y 3 presupuestos no quedan grados de
  libertad para separar la persona, el orden y el presupuesto. Solo el promedio por condición queda equilibrado; las
  diferencias por economista son descriptivas.
- **G1 a G3 con 3 personas.** G1 se mide por subtarea (T-A y T-R); con 3 valores, la mediana es uno de ellos. Los
  errores de G3 son conteos chicos (de 0 a 2 por persona y subtarea, según el tamaño del libro reducido): una sola
  persona puede mover el resultado.
- **El emparejamiento por insumo no admite sinónimos** (§3.5): un nombre escrito distinto cuenta como omitido y como
  inventado, para la regla y para la IA por igual. Si se acepta una lista de variantes por insumo en la clave, lo
  decide Eugenio antes del sello ([Q13](#13-preguntas-abiertas)).
- **El kappa de B depende de la prevalencia** (§4.4): con pocas partidas con error es inestable, y se informa junto
  con la prevalencia y el acuerdo bruto.
- **La comparación de B es contra palabras clave**, no contra las reglas de hoy, que solo son un piso (§4.2).
- **La detección de B se calcula también sobre errores que ni la IA ni las palabras clave podían señalar** (§4.5): los
  de un tipo que agregó Nicolaz y los que cayeron en un dato que B no recibe. Los dos sistemas los pierden por igual.
- **El mínimo por tipo del banco B** (Anexo P.4): 6 errores de cada tipo en 30 solo cabe si el catálogo tiene 5 tipos o
  menos; con más tipos, o crece el banco o algún tipo queda con menos casos, y su detección por tipo es solo
  ilustrativa.

## 13. Preguntas abiertas

Se numeran Q1, Q2… para no confundirlas con los presupuestos P0 a P3.

| # | Pregunta | Quién decide | Bloquea |
|---|---|---|---|
| Q1 | ¿Construye Nicolaz los bancos de evaluación de A y de B? | Eugenio y Nicolaz (D6) | §2, §3.3 y §4.3 |
| Q2 | ¿Quién conduce las sesiones de la Parte II? Tiene que ser alguien que no construyó Sílice; si conduce Eugenio, se declara como límite | Eugenio | §2 y §5 |
| Q3 | ¿Habrá un subconjunto de cotizaciones reales de proveedores, fuera del repositorio? | Eugenio, con D2 y el permiso de la empresa | §3.3 |
| Q4 | ¿Se aplica el SUS también en Excel, como referencia? | El tutor y Eugenio | §5.4 |
| Q5 | ¿Cuánto mide el libro reducido de la Parte II? (propuesta: unas 10 partidas, 8 cotizaciones y 90 minutos por sesión) | El tutor y Eugenio, después del piloto | §5.3 y G5 |
| Q6 | ¿Qué nombre lleva la etiqueta de git de la versión medida? (no puede ser `medicion-v1`) | Eugenio | §5.2 |
| Q7 | Sin experto externo, ¿se acepta el plan de la §12 (la clave de Nicolaz como verdad)? | El tutor y Eugenio (D5) | §3.4, §4.4 y §5.4 |
| Q8 | ¿La siembra de B es a mano, o se construye una herramienta de siembra de sentido aparte de E0-04? | Eugenio | §4.3 |
| Q9 | ¿Qué versión en español del NASA-TLX se usa y quién la valida? | Los 3 expertos del v8 | §5.4 y §5.5 |
| Q10 | ¿Cuándo se enmienda el esqueleto del capítulo V (Tabla 5.6 a tres condiciones; la 5.4 sale con la v9)? | Eugenio | §11 |
| Q11 | **Cerrada el 2026-12-02.** Con D1, B no depende de que A gane: el plan maestro §6 y el diseño §10 lo dicen así desde el 2026-12-01 | — | §4.6 |
| Q12 | Si B no se construye, ¿se quita T-B de la Parte II para acortar las sesiones? | El tutor y Eugenio | §5.1 |
| Q13 | ¿La clave de A admite una lista de variantes aceptadas por insumo para el emparejamiento? (cambia la métrica de E0-03) | Eugenio | §3.5 |
| Q14 | ¿La consigna de S+IA (§5.2) basta para que no se usen otras funciones de IA, o hay que pedir el apagado por capacidad en la enmienda del ERS? | Eugenio, en la Etapa 2 | §5.2 |

---

## Anexo P (PROPUESTA): valores para el criterio y tamaños de los bancos

> **Propuesta de Claude, del 2026-11-29. No vale hasta que el tutor y Eugenio la copien en la §7 y la firmen.** Cada
> valor dice de dónde sale; los que son de juicio lo dicen.

### P.0 Cómo se aplican los umbrales

**Propuesta: al valor puntual, con el intervalo de Wilson informado al lado.** Por qué:
- es la misma forma del criterio sellado de la auditoría, que compara cuentas enteras sin redondear
  ([medir_auditoria_libro.py:375-376](../../scripts/medir_auditoria_libro.py)); la IA no tendría una vara distinta de
  las reglas;
- exigir el límite inferior de Wilson pide bancos que no caben: con 72 líneas, un 90 % observado (65 de 72) tiene un
  límite inferior de 81,3 %; y para que un 95 % observado deje el límite inferior en 90 % o más hacen falta unas 140
  líneas (133 de 140 dan 90,0 %), todas en el subconjunto de texto;
- el intervalo no se esconde: va en cada tabla, y la tesis dice que una diferencia menor que el ancho del intervalo no
  se distingue del ruido.

### P.1 Capacidad A

| # | Valor propuesto | De dónde sale |
|---|---|---|
| A1 | Moneda, en el subconjunto de texto: la IA supera a la regla por **10 puntos o más**. **Respaldo** si la regla pasa de 85 %: la IA no queda por debajo de la regla y llega al **95 % o más**. En una fórmula: la IA cumple si su exactitud es al menos el menor entre «regla + 10 puntos» y «el mayor entre 95 % y la regla» | Juicio. Con las 120 líneas en texto del P.4, 108 de 120 aciertos (90 %) tienen un intervalo de Wilson al 95 % de 83,3 % a 94,2 %: menos de 10 puntos de diferencia quedan dentro del ruido (con 72 líneas, si el banco se queda en 40 cotizaciones, el intervalo es de 81,3 % a 95,2 %). El respaldo evita el techo: si la regla saca 92 %, «regla + 10» pediría 102 % |
| A2 | Tasa: lo mismo que A1, en texto | Igual que A1 |
| A3 | Precio: **95 % o más** en todo el banco | Juicio: un precio mal leído llega al estudio de mercado |
| A4 | Errores peligrosos: **0 en moneda y 2 o menos en total** en todo el banco de evaluación (conteo) | Juicio: son los que la persona puede no ver. **Potencia:** con 0 de 120 líneas, lo más que se puede afirmar es que la tasa real es menor de 3,1 % (límite superior de Wilson); con 0 de 180, menor de 2,1 %. Por eso el tope es un conteo, no un porcentaje que el banco no puede demostrar |
| A5 | Líneas inventadas: **5 % o menos** | Juicio |
| A6 | Estabilidad: **90 % o más** en los campos críticos, con **k = 3** | Juicio: k = 3 es el valor de referencia de la skill `ecc:eval-harness` (externa al repositorio) [verificar] |
| — | A fracasa si no cumple A1 **o** A4 | La moneda es el dolor del v8 y un error peligroso desacredita la propuesta |

### P.2 Capacidad B

B1, B3 y B4 son los valores del criterio de fracaso ya sellado (B2 es juicio propio) para la auditoría
([plan no circular](../planes/2026-11-23-plan-auditoria-no-circular.md)), para que la IA no tenga una vara más baja que
las reglas.

| # | Valor propuesto | De dónde sale |
|---|---|---|
| B1 | Detección: **50 % o más** | El umbral de fracaso de la auditoría |
| B2 | Supera a las palabras clave por **15 puntos o más** | Juicio: con unos 30 errores sembrados, el intervalo de Wilson de 50 % va de 33,2 % a 66,8 % |
| B3 | Falsos avisos: **40 % o menos** | El umbral de fracaso de la auditoría |
| B4 | Kappa con el experto: **0,4 o más** | El umbral de fracaso de la auditoría |
| — | B fracasa si no cumple B1, B3 o B4, o si no cumple B2 (supera a las palabras clave) | Las reglas de hoy son piso (§4.2) y no deciden |
| — | Prevalencia: **al menos 1 de cada 5 partidas** del banco con un error sembrado | Juicio: con menos, el kappa es inestable (§4.4) |

### P.3 Parte II

| # | Valor propuesto | De dónde sale |
|---|---|---|
| G1 | El tiempo baja **20 % o más** de S a S+IA en T-A y en T-R, cada una por separado | Juicio; el diagnóstico de la Etapa 1 (el tiempo real del contraste de cotizaciones) puede ajustarlo antes de firmar |
| G2 | El NASA-TLX baja **10 puntos o más** (escala de 0 a 100) | Juicio [verificar si hay una diferencia mínima publicada] |
| G3 | Con S+IA, la suma de **todos** los errores que quedan en el resultado (precio, moneda y tasa en T-A; sentido en T-B, si B existe; el monto fuera de la tolerancia de G4 en T-R, los mismos de la §5.4) no es mayor que con S, por persona y en total; y **ningún** error de moneda más que con S | Un ahorro de tiempo con más errores no es aporte (§8). La moneda se vigila además aparte porque es el error que más cambia una cifra |
| G4 | Monto reajustado dentro de **±0,5 %** de la referencia del experto | Juicio |
| G5 | **90 minutos** por sesión, con un libro reducido (unas 10 partidas y 8 cotizaciones) | Tres sesiones de tamaño real por persona no caben; el tamaño se confirma en el piloto |
| — | NASA-TLX **sin ponderar** | Es más corto y no pide las 15 comparaciones (Hart, 2006 [verificar]) |

### P.4 Tamaños de los bancos de evaluación

| Banco | Tamaño propuesto | Por qué |
|---|---|---|
| A | **60 cotizaciones o más**, unas 180 líneas: 40 en texto (unas **120 líneas en texto**), 10 en PDF y 10 en imagen | A1 y A2 deciden sobre el texto. Con 40 cotizaciones y 60 % en texto quedarían unas 72 líneas para decidir (65 de 72 aciertos, 90 %, dan de 81,3 % a 95,2 %); con 120 líneas en texto, 108 de 120 aciertos (90 %) tienen un intervalo de Wilson al 95 % de 83,3 % a 94,2 %. Si se queda en 40 cotizaciones (las de E0-03), se firma con el intervalo de 72 líneas. Por cotización: con 40, 36 de 40 aciertos (90 %) tienen un intervalo de Wilson al 95 % de 76,9 % a 96,0 % |
| B | **30 errores sembrados o más**, en 3 libros o más, con al menos 6 de cada tipo del catálogo | Con 30, el intervalo de 24 de 30 (80 %) va de 62,7 % a 90,5 %; con 12 sería de 46,8 % a 91,1 % para 9 de 12. **Límite:** 6 por tipo en 30 errores solo cabe con 5 tipos o menos; si el catálogo trae más, sube el total (6 por tipo) o baja el mínimo por tipo, y se firma en la §7.3 |

Los intervalos de este anexo se calcularon con la fórmula de Wilson al 95 %, la misma de
[metricas.py:83](../../asistente/experimento/metricas.py), sobre cifras supuestas: **no son resultados**.
