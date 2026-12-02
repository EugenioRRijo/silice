# Diseño: la cadena con IA de Sílice («del libro y las cotizaciones al reajuste sustentado»)

**Fecha:** 2026-11-29 · **Estado:** APROBADO por Eugenio el 2026-11-29 (las preguntas de la §12 siguen abiertas) · **Formato:** `superpowers:brainstorming` + `ecc:product-capability`
**Reemplaza** a [docs/planes/2026-11-29-product-brief-saas-ia.md](../planes/2026-11-29-product-brief-saas-ia.md) en todo lo que toca a la tesis. Del SaaS queda solo el horizonte de la §11.
**No cambia** el título ni los objetivos del anteproyecto v8.

---

## 1. Intención y por qué

- **Lo que pide la escuela:** que el sistema tenga una IA que **ahorre tiempo y esfuerzo**.
- **Lo que pide Eugenio:**
  - que la IA tenga un papel central y justificado, haciendo algo que una regla no puede;
  - que la tesis se distinga de los antecedentes, en especial de un TEG venezolano reciente con IA generativa que **arma** APU y empareja catálogos de proveedores, y que justifica su IA con una encuesta de opinión.
- **El problema de hoy:** Sílice es casi todo automatización. Calcula, reajusta, proyecta el riesgo y audita fórmulas, pero **cada módulo espera datos que una persona teclea a mano**: el perfil de cada plantilla de libro, cada observación de precio y la serie de índices de cada insumo. Ahí se van el tiempo y el esfuerzo.
- **La idea central:** la IA va **delante de cada módulo determinista**. Propone lo que hoy se teclea, y el módulo lo valida y lo calcula. La IA propone y explica, como manda el v8; el núcleo calcula.

**Frase para el jurado:**

> «La automatización calcula lo que ya tiene forma; la IA le da forma a lo que llega desordenado (libros con plantillas distintas, cotizaciones por foto o WhatsApp, descripciones libres de insumos), para que la automatización pueda actuar. Medimos lo que aporta la IA **aparte de** la automatización: la misma tarea en Excel, en Sílice sin IA y en Sílice con IA.»

## 2. La capacidad, en una frase

**El economista de la empresa** recibe un libro de presupuesto vial y las cotizaciones de los proveedores. **Hoy** tiene que transcribir y emparejar todo a mano antes de que Sílice pueda auditar y reajustar. **Con la cadena**, Sílice le entrega **propuestas ya armadas**: cómo leer el libro, qué partidas no tienen sentido, qué precios dicen las cotizaciones y qué índice mueve cada insumo. Él acepta o corrige, y obtiene **el reajuste sustentado y el riesgo de la obra** en menos tiempo y con menos esfuerzo.

## 3. La cadena

```
 Libro Excel vial ──► [C1 IA: propone el perfil] ──► lector determinista ──► APU estructurados
                                                                              │
                     [C2 IA: revisión de sentido] ◄───────────────────────────┤
                      + reglas de auditoría (hoy)  ──► hallazgos con cita      │
                                                                              ▼
 Cotizaciones ─────► [C3 IA: extrae observaciones] ──► estudio de mercado ──► precios con fuente
 (PDF, foto, texto)                                                           │
 Insumos ──────────► [C4 IA: propone serie por insumo] ──► mapa de series ───┤
                                                                              ▼
                                         core/ + reajuste (LCP) + riesgo (P50/P80): CÁLCULO
                                                                              │
                     [C5 IA: explica, con cita en cada cifra] ◄────────────────┘
```

| # | Capacidad de IA | Lo que se teclea hoy | Módulo que ya existe y la recibe | Por qué una regla no alcanza | Técnica |
|---|---|---|---|---|---|
| **C1** | **Proponer el perfil del libro**: rótulos, columnas y nombres definidos de una plantilla nunca vista | Un perfil JSON por plantilla, escrito a mano | `adapters/hoja_empresa/perfil.py` y el lector | Los APU de la empresa tienen más de diez formas y cada empresa tiene las suyas; hay que entender qué significa cada rótulo | Modelo de lenguaje sobre una **muestra de rótulos y celdas, sin montos** |
| **C2** | **Revisión de sentido**: la descripción frente a los componentes del APU, rendimientos impropios del oficio, componentes que faltan, unidades que no corresponden | Nada: hoy no se revisa | La auditoría: hallazgos nuevos de clase «S», junto a los de las reglas | Habría que escribir una regla por cada tipo de partida | Modelo de lenguaje con la descripción, la unidad, los nombres de los insumos y sus rendimientos, **sin precios** |
| **C3** | **Extraer observaciones de las cotizaciones**: insumo, precio, moneda, **tasa declarada**, fecha, validez, proveedor y condiciones | Cada observación, tecleada | `aplicacion/mercado.py` | Las cotizaciones llegan por foto, PDF o texto de WhatsApp, sin formato fijo («$ a BCV del día, flete aparte») | Modelo de lenguaje con lectura de imágenes. La cotización es del proveedor, no de la empresa: ver la §4, regla 5 |
| **C4** | **Proponer la serie de cada insumo**: qué familia de índices del BCV o qué índice del asfalto lo mueve, y por qué | El mapa de series, insumo por insumo | `aplicacion/riesgo/mapa_guardado.py`, que alimenta el riesgo y el reajuste | Las descripciones de los insumos son libres y las series tienen nombres oficiales distintos | Embeddings locales para los candidatos; modelo de lenguaje para elegir y explicar |
| **C5** | **Explicar** el reajuste, el riesgo y los hallazgos en lenguaje del oficio | — | `asistente/explicar_riesgo.py` y la validación de citas | **Una plantilla podría hacerlo:** es apoyo, no la justificación de la IA | Modelo de lenguaje; cada cifra con cita (`asistente/validacion.py`) |

**El núcleo no cambia:** las reglas de auditoría, el FCAS, el reajuste de la LCP, el riesgo P50/P80 y `core/` siguen deterministas, tal como están.

## 4. Restricciones (fijas)

1. **La IA nunca escribe una cifra del cálculo.** Propone datos de entrada (C1, C3 y C4) o avisos y explicaciones (C2 y C5). Todo número que entra a un cálculo pasa por un módulo determinista y por la aceptación de una persona.
2. **Toda propuesta trae su cita:**
   - C1, las celdas de donde salió cada rótulo;
   - C2, las celdas del APU;
   - C3, el fragmento de la cotización;
   - C4, el nombre oficial de la serie.
   - **El precio que extrae C3 tiene que aparecer literalmente en el fragmento citado.** Si no aparece, la propuesta se rechaza (la misma regla de `validar_llamada` que «todo número trae su cita»).
3. **Nada entra sin aceptación.** Las propuestas quedan pendientes, igual que hoy en `asistente/orquestador.py` (RF-32), y la persona acepta, corrige o rechaza.
4. **`core/` no cambia** sin expediente y aval del tutor. El diseño no lo necesita.
5. **Los datos.**
   - Los libros y lo derivado de ellos nunca entran al repositorio (NORMAS §1).
   - Al modelo en la nube va solo lo que permite la lista blanca de `asistente/privacidad.py`: nunca precios, montos, totales, APU completos ni nombres de empresa, de obra o de usuarios.
   - **C2 necesita ampliar esa lista** con los nombres de los insumos de un APU y sus rendimientos, sin precios.
   - **C3 envía la cotización del proveedor** (texto o imagen), que sí trae precios. Es un documento del proveedor, no de la empresa, pero lo tiene que decidir Eugenio (pregunta 2).
6. **Cada capacidad funciona sin IA:**
   - C1, perfil escrito a mano;
   - C2, solo las reglas;
   - C3, teclear;
   - C4, mapa a mano.
   
   Si la IA no está, falla o no hay conexión, el sistema sigue funcionando. Esa misma alternativa es la línea base de la medición.
7. **El código está congelado hasta el 2026-12-16** (medición temprana). Antes de esa fecha solo se escriben documentos, protocolos y bancos de prueba construidos.
8. **TDD y la suite completa** al cerrar cada fase.
9. **Coma decimal y punto de miles** en toda entrada y salida.

## 5. Opciones consideradas

| Opción | A favor | En contra | Elegida |
|---|---|---|---|
| Todo con modelo en la nube (Claude por API) | La mejor calidad para leer imágenes y revisar sentido | Costo por uso, depende de internet y salen descripciones | No |
| Todo local (embeddings + Ollama) | No sale nada y no cuesta | Menor calidad en lectura de imágenes y en sentido; Ollama está en pausa (RS-8); no se conoce el equipo de la empresa | No |
| **Mixto, por paso** | Local donde alcanza (los candidatos de C4 y la equivalencia); nube con lista blanca donde hace falta entender (C1, C2, C3 y C5); cada paso con su alternativa por reglas | Hay que mantener dos caminos | **Sí** (decisión de Claude, porque Eugenio delegó el cómo) |

**Otra opción descartada (2026-11-29):** que la tesis pase a «armar desde el pliego, con códigos COVENIN». Cambiaría el título y los objetivos del v8. Queda como horizonte del SaaS (§11).

## 6. Contrato de implementación

**Actores:**
- el economista que revisa y reajusta (usuario principal, uno de los 3 de la empresa);
- el experto externo que marca la verdad de referencia para medir;
- el administrador que activa la IA y guarda la clave (ya existe en Administración).

**Pantallas:**
- C1: un paso nuevo en «Libros», al cargar una plantilla desconocida: «Sílice propone cómo leer este libro».
- C2: los hallazgos «S» aparecen en la pestaña de auditoría, en su propio apartado, como ya se hizo con las causas raíz.
- C3: «Estudio de mercado» recibe un botón «Leer cotización» (subir un archivo o pegar un texto).
- C4: en «Riesgo», el mapa de series viene propuesto en vez de vacío.
- C5: los textos de explicación junto a cada cifra.
- Cada pantalla nueva pasa antes por `disenar-desde-la-tarea` e `interfaz-silice`.

**Estados de una propuesta:**
1. Se crea como `pendiente`.
2. Desde ahí pasa a `aceptada`, `editada` o `rechazada` (los nombres que ya usan `asistente/propuestas.py:38-42` y el ERS, RF-92; corregido el 2026-11-29, antes decía «corregida»).
3. Una propuesta `aceptada` o `editada` entra al módulo determinista. Una `rechazada` queda registrada.
4. Cada transición deja su rastro: quién, cuándo, qué propuso la IA y qué quedó. Ese rastro es el dato de la medición.

**Datos (corregido el 2026-11-29: no se crea una tabla nueva):**
- Se **reutiliza** lo que ya existe: `TipoPropuesta` y `EstadoPropuesta` de `asistente/propuestas.py`, el registro `ia_*` de `asistente/registro.py` y el origen `ia:` / `TipoOrigen.IA` (enmienda S4 de `docs/arquitectura.md`).
- Se agrega a `TipoPropuesta` un tipo por capacidad (por ejemplo, la observación de precio o el hallazgo de sentido), con lo que cada uno necesite: capacidad, contenido, cita, estado, modelo, costo, tiempo y quién decidió. Si hace falta un campo nuevo, va en una migración aditiva de `migraciones/caso/`.
- Ningún cambio en las tablas de `core/`.

**Costo y observabilidad:**
- cada llamada registra tokens, costo y duración (ya lo hace `asistente/registro.py`);
- topes por sesión como en el orquestador (ahora 2 USD);
- un informe de costo por libro, que sirve para el precio de un SaaS futuro.

## 7. Cómo se demuestra (objetivo 4 del v8)

**A. La cadena completa, en tres grupos.** La tarea: *preparar el reajuste sustentado de un libro vial construido, con sus cotizaciones*.

| Grupo | Cómo se hace |
|---|---|
| A | En Excel, como hoy |
| B | Sílice **sin** IA |
| C | Sílice **con** IA |

- **Qué se mide:** tiempo por tarea (cronómetro), esfuerzo (**NASA-TLX**), errores que quedan en el resultado y facilidad de uso (SUS).
- **Qué se lee:**
  - de B a C, lo que aporta **la IA**;
  - de A a B, lo que aporta la automatización.

**B. Cada capacidad contra su alternativa por reglas** (con un banco construido y la verdad de referencia que marca el experto):

| Capacidad | Banco | Alternativa por reglas | Métrica |
|---|---|---|---|
| C1 | Plantillas construidas con formatos variados | Perfil genérico por rótulos conocidos | Porcentaje de libros que cuadran (totales iguales a los del libro); minutos por plantilla nueva |
| C2 | Errores de sentido sembrados **a mano** (corregido el 2026-11-29: `scripts/inyector_fallas.py:46-53` solo tiene operaciones de celda, ninguna de sentido) | (a) las reglas de hoy; (b) reglas por palabras clave («si dice concreto, debe llevar cemento») | Detección, falsos avisos y kappa con el experto |
| C3 | Cotizaciones construidas (fotos, PDF y texto) | Expresiones regulares | Exactitud por campo, sobre todo moneda y tasa |
| C4 | Insumos viales construidos, con su serie marcada por el experto | Coincidencia por palabras con los nombres de las series | Acierto en el primer candidato y entre los tres primeros |

**Criterio, firmado con el tutor ANTES de medir:**
- Una capacidad cuenta como aporte de IA solo si supera a su alternativa por reglas por el margen acordado.
- Si no lo supera, se reporta como hallazgo y no se presenta como aporte.
- Los umbrales concretos los proponen Eugenio y Nicolaz, y los firma el tutor.

## 8. Lo que no se construye

- Armar presupuestos desde el pliego, y los códigos COVENIN (horizonte §11).
- Que la IA calcule o escriba una cifra final.
- Entrenar un modelo propio (lo excluye el v8).
- La predicción de precios con IA: sigue como «estimación por reglas».
- El Isolation Forest como IA: pasa a llamarse «detección estadística de atípicos».
- Un catálogo compartido entre constructoras.

## 9. Frente a los antecedentes

| | Antecedente académico venezolano con IA | OPUS ai | PresconIA | **Sílice (esta cadena)** |
|---|---|---|---|---|
| Audita un libro ajeno | No (lo deja como futuro) | No | Indicio sin verificar | **Sí: reglas y sentido (C2)** |
| Lee plantillas de libro distintas | No | Lee concursos para armar | — | **C1** |
| Cotizaciones informales con tasa | Empareja catálogos ya listados | — | Precios de la web con fuente | **C3** |
| Reajuste LCP e índices BCV | No | «Ajustes de costos» sin explicar | Indicio | **Sí, con la serie propuesta (C4)** |
| Riesgo P50/P80 | No | No | No | **Sí** |
| Cada cifra con cita; la IA no calcula | No | Marca lo inferido | Fuente por precio | **Sí** |
| La IA medida contra reglas | No (encuesta de opinión) | No | No | **Sí (§7)** |

Las celdas de PresconIA y OPUS ai salen del estudio del 2026-10-22. Antes de citarlas hay que confirmarlas con `ecc:competitive-platform-analysis`.

## 10. Orden de construcción (lo detalla el plan)

> **Enmienda del 2026-11-29 (consejo sobre la calidad de la tesis, plan maestro aprobado):** este orden queda **reemplazado**.
> - **D1, decidida el 2026-11-29 por Eugenio: la IA de la tesis son A (C3, cotizaciones) y B (C2, sentido)**, medidas por separado y en ese orden ([plan maestro](../planes/2026-11-29-plan-maestro-tesis.md) §2). B pasa a exploratoria solo si el tiempo no alcanza. (Corregido el 2026-12-02: antes decía «una sola IA central, C3 o C2», que era la propuesta previa a D1.)
> - C1 queda como **exploratoria**. Que A o B pierdan frente a su regla es un hallazgo que se informa, no una condición para construir la otra.
> - **C4 y C5 pasan a «después de defender»:** C4, mientras el catálogo tenga solo tres series, lo iguala una regla.
>
> El orden de abajo se conserva como registro.

1. **Hasta el 2026-12-16 (código congelado):**
   - el protocolo de la §7 firmado;
   - los bancos construidos de C1 a C4;
   - las alternativas por reglas, como scripts de medición fuera del producto.
2. **Después del 2026-12-16:**
   - C4 (el más barato: embeddings locales y el mapa ya existe);
   - C2 (reutiliza el inyector y la pestaña de auditoría);
   - C3;
   - C1;
   - C5 al final.
3. **Medición de los tres grupos** en la fase de evaluación del v8: abril y mayo de 2027, por la enmienda de fechas del 2026-12-02 del plan maestro (antes, ago-oct 2027).

## 11. Horizonte después de defender (no es parte de la tesis)

- Sílice como SaaS: un monolito modular en un servidor, PostgreSQL con un esquema por empresa y C1 para sumar clientes sin escribir adaptadores.
- Armar desde el pliego y los códigos COVENIN automáticos.
- Conformidad entre la oferta y el pliego.
- Sustitución de materiales por escasez.
- Un vigía de decretos en Gaceta.

## 12. Preguntas abiertas (bloquean partes del plan)

1. **El gasto de API (T20):** el tope mensual para desarrollar y medir, y si los scripts de medición pueden llamar al modelo **antes** del 2026-12-16. El congelamiento es del producto, pero llamar a la API cuesta dinero, y sin esa llamada los bancos de C1 a C4 solo se pueden preparar, no correr.
2. **¿Puede salir a la nube el texto o la imagen de una cotización de proveedor?** Trae precios del proveedor, no de la empresa. Si la respuesta es no, C3 va solo en local y se mide con esa calidad.
3. **El experto externo** que marca la verdad de referencia (ya previsto en el plan de auditoría no circular): quién es y cuándo.
4. **Agregar el NASA-TLX** a los instrumentos del anteproyecto, validado por los expertos. Es un cambio en la metodología, no en el título ni en los objetivos.
5. **El catálogo de series de C4:** confirmar qué familias del BCV y qué índice internacional del asfalto se usan como opciones.
6. **El permiso de la empresa** para ampliar la lista blanca en C2 (los nombres de los insumos y sus rendimientos, sin precios).

## 13. Decisiones de Claude tras la revisión del constructor (2026-11-29; Eugenio las puede cambiar)

1. **Dónde vive C1.** El perfil de una plantilla es de la instalación, no del caso.
   - Las propuestas de C1 y los perfiles aceptados viven en `instalacion.db`, con su migración en `migraciones/instalacion/`, y se reutilizan en todos los casos.
   - Las propuestas de C2 a C4 viven en el caso.
2. **Qué ve el modelo en C1.**
   - Solo celdas de texto, con su coordenada y recortadas a 80 caracteres. Cada celda numérica o con fórmula se reemplaza por `<número>` o `<fórmula>`.
   - Los nombres de empresa, de obra y de usuarios que ya conoce la instalación se reemplazan antes del envío.
   - Queda un riesgo: un nombre que la instalación no conoce y que viene escrito en un rótulo. Por eso C1 entra en la pregunta 6 (el permiso de la empresa).
3. **Los hallazgos «S» de C2.**
   - Son informativos, en su propio apartado, y no entran en los conteos, las severidades ni el dictamen de las reglas. Así no se tocan los contratos ni las pruebas de la auditoría actual, y la medición de las reglas sigue limpia.
   - C2 corre bajo demanda («Revisar el sentido»), no en cada auditoría, para controlar el costo.
4. **La moneda y la tasa en C3.** Ya lo resuelve el código: `aplicacion/mercado.py` convierte con la tasa del BCV del día de la observación (decisiones D2b y D3; la D3 es de Eugenio, del 2026-10-27).
   - La tasa que declara la cotización se guarda como dato. Si contradice la oficial de esa fecha, aparece un aviso y nunca se usa para calcular.
   - El precio se compara **normalizado**: el número de la propuesta y el del fragmento se leen con la misma regla de cifras, así que «1.250,00» y «1250» son el mismo número. Una escritura como «1,25 mil» no se acepta y se teclea.
5. **Cómo se apaga la IA para el grupo B.** Con el interruptor que ya existe en Administración («Asistente de IA» activo o inactivo), puesto antes de cada sesión de medición.
   - El cronómetro, el NASA-TLX y el SUS van **fuera del producto**, en el protocolo y en planillas, como el guion de usuarios que ya existe.
   - No se agrega código de medición a las pantallas.
6. **Qué mide cada cosa.** La calidad de las propuestas se mide **solo** contra la verdad de referencia del experto. El rastro de aceptaciones, correcciones y rechazos mide el esfuerzo y el uso, nunca la calidad, porque el economista sería juez y parte.

## 14. Lo que queda para quien construye

- El texto de las instrucciones al modelo de cada capacidad.
- El esquema exacto de la tabla de propuestas.
- La forma de cada pantalla, dentro de la norma de interfaz.
- Cómo se generan los bancos construidos.
- El modelo concreto de cada paso, dentro del enfoque mixto.
- La estructura del registro de costos.
