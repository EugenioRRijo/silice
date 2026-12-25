# Especificación de Requerimientos de Software (IEEE 830)

**Sistema de generación y auditoría de Análisis de Precios Unitarios multidominio**

> Estado: **completo, pendiente de revisión del tutor (compuerta G0, [docs/metodologia.md §2.2](metodologia.md#22-compuertas))**.
> Redactado en la Sesión 0.1 de [PLAN_DESARROLLO.md](../PLAN_DESARROLLO.md). Criterio de cierre de esa
> sesión: al menos 20 RF numerados, cada uno con prioridad y trazabilidad al caso de uso que lo origina,
> y su matriz de trazabilidad (PLAN_DESARROLLO.md, Sesión 0.1, «Cierre»). Resultado original:
> **31 RF** (sección 3.2) y matriz de la sección 4.
> Este documento no reproduce datos que tienen fuente única: enlaza [NORMAS.md](../NORMAS.md),
> [docs/linea_base.md](linea_base.md) y [docs/metodologia.md](metodologia.md) (principio DRY,
> [metodologia.md §5](metodologia.md#5-dry)). Tras cruzar G0 quedan congelados los ocho casos de uso y
> sus requerimientos funcionales numerados.
> **Extensión posterior a G0 (Sesión P0.1, compuerta GP0, [PLAN_PROTOTIPO.md](../PLAN_PROTOTIPO.md)):**
> se agregan UC‑10 y UC‑11 y los RF‑33 a RF‑35, para un total de **34 RF**. El número **UC‑09** y el
> rango que arranca en **RF‑32** quedan vacantes/reservados: los reserva
> [PLAN_ASISTENTE.md](../PLAN_ASISTENTE.md) (Sesión A0.1, aún no ejecutada) para el asistente de
> presupuestos con IA; esta sesión continúa la numeración en UC‑10 y RF‑33 para no colisionar con esa
> reserva (enmendado en la Sesión U0.1, ver la nota siguiente).
> **Extensión del sprint de UI (Sesión U0.1, compuerta GU0, [PLAN_UI.md](../PLAN_UI.md)):** se
> agregan UC‑12, los RF‑36 a RF‑43 —para un total de **42 RF**— y el requisito no funcional
> RNF‑10. **La reserva de UC‑09 queda reducida a RF‑32 solamente:** RF‑33 a RF‑35 ya los tomó
> UC‑10/UC‑11, de modo que la reserva de un rango contiguo estaba rota antes de este sprint. Los
> demás requisitos de UC‑09 continuarán, al ejecutarse la Sesión A0.1 de
> [PLAN_ASISTENTE.md](../PLAN_ASISTENTE.md), a partir del siguiente al número más alto asignado (hoy
> RF‑64 (el siguiente número libre tras RF‑63; la reserva de UC‑09 sigue siendo RF‑32 vacante)); esta enmienda prevalece sobre la instrucción «numera desde RF‑32» de
> PLAN_ASISTENTE.md:78‑80, que queda desactualizada hasta que A0.1 la corrija.
> **Revisión C4 (2026‑09‑28, fase C4 de [PLAN_CIERRE.md](../PLAN_CIERRE.md)):** sin UC, RF, RNF,
> pantalla ni ruta nuevos. (1) Los criterios de §3.2 quedan sin estado ni nombres de prueba, que
> viven solo en [plan_pruebas.md §8](plan_pruebas.md#8-especificación-de-casos-trazabilidad-rf--prueba);
> RF‑16, RF‑20, RF‑21 y RF‑24 declaran su **alcance vigente**. (2) §3.1 declara la capa que realiza
> cada caso de uso. (3) UC‑01 3a se reordena al comportamiento ratificado en C3‑10. (4) Se agrega el
> flujo UC‑02 4a, que aclara lo ratificado en C3‑8. (5) UC‑04 2b se reformula según C2‑6. Además,
> G1 figura cruzada con salvedad (§2.5, RF‑04, RNF‑09) y RNF‑08 declara la carga de three.js.
> **Revisión C5 (2026‑09‑28, fase C5 de [PLAN_CIERRE.md](../PLAN_CIERRE.md)):** sin UC, RF, RNF,
> pantalla ni ruta nuevos; el código de C5 corrige hallazgos sobre flujos que ya existían.
> (1) UC‑01 6 dice cómo distribuye el proyectista y cuál es el plan por defecto (INV‑087).
> (2) UC‑01 3b declara su alcance vigente: el tipo «medido» no se registra ni se usa, y la
> propuesta sale de todo el histórico, sin atarla a la fecha del presupuesto (INV‑088). (3) RF‑21
> deja de declarar alcance vigente: la prueba de la lista vacía de R2 y R4 y la del presupuesto
> sin hallazgos existen (INV‑092). (4) §3.1 nombra el plan, el 409 del flujo 3b y el aviso del
> flujo 3a de UC‑07 (INV‑094).
> **Revisión C6 (2026‑09‑29, fase C6 de [PLAN_CIERRE.md](../PLAN_CIERRE.md)):** sin UC, RF, RNF
> ni pantalla nuevos; **dos rutas nuevas**, `POST /proyectos` y `POST /presupuestos/importar`, que
> autoriza la enmienda del 2026‑09‑29 (spec del cierre,
> §2 y §10), con el visto bueno del tutor **pendiente**: si se niega, los commits de C6 se revierten
> (ruling C6‑10). Los demás cambios agregan campos a rutas y pantallas que ya existían.
> (1) UC‑01 1: el proyecto se crea por la API (INV‑086). (2) UC‑02 2a, 2b y 3a: el alta de los
> desconocidos elegidos, los rechazados aparte y las altas que 3a deshace (INV‑090). (3) UC‑05 y
> RF‑24: la importación del archivo de un tercero existe y RF‑24 deja de declarar alcance vigente
> (INV‑076). (4) UC‑06 4a: la justificación se registra ligada al rendimiento (INV‑093). (5) UC‑07 5
> declara su alcance vigente: los atípicos entran al informe de la versión revalorada (INV‑099).
> (6) RF‑02 extiende la recarga a esos atípicos. (7) §3.1 nombra las rutas, los campos y el archivo
> de entrada nuevos.

> **Enmienda del sprint final (Sesión SF0, compuerta GSF0, [PLAN_SF.md](../PLAN_SF.md); spec
> [2026-10-04-sprint-final-prototipo-design.md](especificaciones/2026-10-04-sprint-final-prototipo-design.md) §4):**
> se agregan UC‑13 a UC‑16, los RF‑44 a RF‑63 —para un total de **62 RF** y **quince UC**— y los
> requisitos no funcionales RNF‑11 a RNF‑13; se agrega el actor **gerente** (§2.3). Se enmiendan:
> UC‑01 1 (la interfaz crea proyectos, RF‑63; hasta C6 solo los creaba la API, INV‑086) y su fuente
> de cantidades nueva; UC‑02, UC‑04, UC‑11 y UC‑12 (§2.2); §2.4 y §2.6 (DXF e IFC2x3 e IFC 4 como
> entradas de planos); RF‑37, RF‑39 y RF‑42 (once pantallas); y la reserva de UC‑09: sus requisitos nuevos empezarán en RF‑64 (el siguiente número libre tras RF‑63; la reserva de UC‑09 sigue siendo RF‑32 vacante).
> Los RF nuevos quedan **sin implementar** hasta su fase (columna «Incremento»); el estado de cada uno
> vive solo en [plan_pruebas.md §8](plan_pruebas.md#8-especificación-de-casos-trazabilidad-rf--prueba).

> **Enmienda S4.0 (2026‑10‑11):** la reserva de UC‑09 queda resuelta con RF‑32 y RF‑90 a RF‑95 (maestro §9); RF‑64 pertenece a S1. Se agregan además UC‑09 y RNF‑18; se enmienda RNF‑08 (§3.3). Los conteos los calcula la meta (`scripts/meta_silice.py`), que comprueba la **presencia** de cada número.

> **Enmienda de Sílice 0.6.0 (S1; spec [S1](especificaciones/2026-10-11-silice-s1-moneda-reajuste-design.md) §3):** se agregan **UC‑17** (base de precios de la empresa e índices del BCV) y **UC‑18** (reajuste de la obra ejecutada), **RF‑64 a RF‑71** y **RNF‑14**; se enmiendan UC‑01 (moneda al crear), UC‑02 y UC‑15 (§2.2). Las referencias «§» de esos casos de uso y requisitos son al spec S1. Los conteos los calcula la meta (`scripts/meta_silice.py`), que comprueba la **presencia** de cada número.

> **Enmienda de Sílice 0.6.0 (S5‑1 adelantado; spec
> [S5](especificaciones/2026-10-11-silice-s5-producto-instalador-design.md) §4; maestro RV‑3, RV‑4, RV‑5):** se
> agregan **RF‑96** (migraciones con respaldo y vuelta atrás, en dos bases; abrir un caso solo con `preparar_base`
> y desde la carpeta de casos) y **RNF‑20** (cero deriva de esquema en cada destino). UC‑24, RF‑97 a RF‑99 y RNF‑19
> los agrega S5‑0 en la 1.0.0; hasta entonces RF‑96 cita UC‑24 por adelantado. En la 0.6.0 se cumplen de RF‑96 los
> criterios (a) para la base del caso, (b), (c), (d) y (e), y (f) con la base de la instalación sin tablas; el resto
> llega con S3 (`instalacion.db` con tablas) y S5‑2. Los conteos los calcula la meta (maestro §6.1).

> **Enmienda de Sílice 0.7.0 (S2; spec [S2](especificaciones/2026-10-11-silice-s2-presupuesto-vivo-design.md) §3):** se agregan **UC‑19** (registrar una valuación de obra) y **UC‑20** (controlar el avance y recuperar un retraso), **RF‑72 a RF‑79**, **RNF‑15** y las reglas externas **R13** y **R14** (§3.4); se enmiendan UC‑15, UC‑16 y UC‑18 (§2.2). Las referencias «§» de esos casos de uso y requisitos son al spec S2. Los conteos los calcula la meta (`scripts/meta_silice.py`, `scripts/meta_silice_s2.py`), que comprueba la **presencia** de cada número.

> **Enmienda de Sílice 0.8.0 (S3‑0; spec
> [S3](especificaciones/2026-10-11-silice-s3-auditor-paquete-design.md) §3; maestro RV‑7 a RV‑16, RV‑20,
> RV‑23):** se agregan **UC‑21 a UC‑23** (cuentas y sesión, entregar el paquete auditado, revisar un
> paquete o un presupuesto externo), **RF‑80 a RF‑89** y **RF‑100** (deseable: anomalías en las
> variaciones de precio, fase opcional S3‑6) y los requisitos no funcionales **RNF‑16** (seguridad) y
> **RNF‑17** (usabilidad de quien revisa y de quien administra); los actores *administrador de la
> instalación* y *herramienta externa* y los tres roles *arma*, *revisa* y *administrador* (§2.3).
> Se enmiendan UC‑05, UC‑12, UC‑14 y UC‑15 (§2.2), RF‑37, RF‑42 y RF‑43 (cuatro secciones del menú,
> visibles según el rol) y, **una sola vez**, RNF‑08 (las únicas credenciales son las cuentas locales;
> la redacción final con todas sus excepciones se consolida en S5‑0). Los RF y RNF nuevos quedan
> **sin implementar** hasta su fase (columna «Incremento»).

| Campo | Valor |
|---|---|
| Versión | 1.4 (enmienda del sprint final SF0; la 1.3 es la revisión C6, la 1.2 la C5, la 1.1 la C4 y la 1.0, del 2026‑08‑29) |
| Fecha | 2026‑10‑04 |
| Autor | [tesista] |
| Revisor | [tutor académico] |

---

> **Enmienda de Sílice 1.0.0 (S5‑0; spec S5 §4 y §10.3):** se agregan UC‑24, RF‑97 a RF‑99 y RNF‑19; RNF‑07 aclara que el instalador de Windows es el camino de usuario; RNF‑08 queda con su redacción final (dos excepciones declaradas y three.js incrustado). RF‑96 y RNF‑20 llegaron con la 0.6.0. Los conteos los calcula la meta (maestro §6.1).

**Enmienda de la ruta, sesión 4 (arenera; plan [PLAN_SESION_4_ARENERA.md](planes/PLAN_SESION_4_ARENERA.md)):** se agregan UC‑28 y UC‑29, RF‑127 a RF‑136 y RNF‑25. La arenera empieza por el inventario («cuánto hay y cuánto queda» de cada material) y por el reporte de la báscula; el costo horario de maquinaria espera a tener fuente verificada.

**Enmienda de la ruta, sesión 4 (historial de auditorías; plan [PLAN_SESION_4_HISTORIAL.md](planes/PLAN_SESION_4_HISTORIAL.md)):** se agregan UC‑30, RF‑142 a RF‑146 y RNF‑28. Eugenio decide que cada auditoría de «Libro de la empresa» se guarda (resumen y hallazgos, nunca el libro ni el PDF); UC‑25 deja de decir «nada se guarda» y lo dice solo del archivo.

## 1. Introducción

### 1.1 Propósito
Definir los requerimientos funcionales y no funcionales del sistema para que el tutor, el jurado y el
equipo de desarrollo compartan una única descripción verificable de lo que se construye.

### 1.2 Alcance
Ver [NORMAS.md §1](../NORMAS.md#1-qué-es-este-proyecto). Incluye: derivación trazable de cantidades,
costeo con estructura venezolana, presupuesto y curva, verificación automática, normalización semántica,
detección de anomalías y predicción de precios. Excluye: gemelo digital en sentido estricto,
digitalización automática de planos, evaluación financiera del proyecto de inversión.

### 1.3 Definiciones, acrónimos y abreviaturas

| Término | Definición |
|---|---|
| APU | Análisis de Precios Unitarios: desglose de materiales, equipos y mano de obra por unidad de partida |
| FCAS | Factor de Costos Asociados al Salario (prestaciones); en la línea base, 600 % |
| Bono de alimentación | Cestaticket; monto diario por obrero |
| Rendimiento | Unidades de partida ejecutadas por día |
| BIM‑5D | Modelo paramétrico 3D con cómputo, costo y plan de trabajo asociados |
| IFC | Industry Foundation Classes, formato abierto de intercambio BIM |
| COVENIN 2000 | Codificación venezolana de partidas de construcción |
| ItemComputo | Cantidad de obra trazable (`core.contracts`) |
| Adaptador de dominio | Componente que lee la fuente propia de un dominio y devuelve ItemComputo |
| Línea base | Presupuesto auditado del caso de estudio, [docs/linea_base.md](linea_base.md) |
| LOD | *Level of Development*: grado de definición geométrica y de información de un elemento del modelo BIM (LOD 100 conceptual … LOD 500 verificado en obra). Determina si una cantidad puede extraerse del modelo o debe declararse por regla; es la pregunta que resuelve la compuerta G1 |
| AACE clase 3 | Clase de estimado de la *Association for the Advancement of Cost Engineering* (RP 18R‑97) para un proyecto definido entre el 10 % y el 40 %: exactitud esperada entre −20 % y +30 %. Marco de contraste del indicador 2 |
| MAPE | *Mean Absolute Percentage Error*: media de \|(real − estimado)/real\|, en porcentaje. Métrica principal del módulo predictivo por ser independiente de la escala del precio |
| RMSE | *Root Mean Squared Error*: raíz de la media de los errores al cuadrado, en la unidad monetaria; penaliza los errores grandes |
| R² | Coeficiente de determinación: proporción de la varianza del precio explicada por el modelo (1 = ajuste perfecto, 0 = equivale a predecir la media) |
| CBR | *Case‑Based Reasoning*, razonamiento basado en casos: se estima el precio de una partida nueva por analogía con las más parecidas del histórico, con validación dejando uno fuera. Alternativa prevista cuando hay entre 50 y 200 registros por dominio |
| Isolation Forest | Algoritmo de detección de anomalías no supervisado: aísla observaciones raras con árboles de particiones aleatorias. No requiere datos etiquetados; se usa sobre precios unitarios y rendimientos |
| sentence‑transformers | Biblioteca de modelos que convierten un texto en un vector semántico. Con el modelo multilingüe `paraphrase-multilingual-MiniLM-L12-v2` permite comparar descripciones de partidas por similitud del coseno sin entrenamiento previo |
| Sombra digital | Réplica digital que se alimenta del estado real de la obra pero no actúa sobre ella. El sistema es BIM‑5D y, a lo sumo, sombra digital: **no** es un gemelo digital, que exige realimentación bidireccional en tiempo real ([metodologia.md §9](metodologia.md#9-riesgos-que-gobiernan-las-compuertas)) |

### 1.4 Referencias
IEEE 830‑1998; ISO/IEC 25010; COVENIN 2000; AACE RP 18R‑97; Bases del anteproyecto
(`docs/fuentes/`); [NORMAS.md](../NORMAS.md); [docs/metodologia.md](metodologia.md).

### 1.5 Visión general del documento
La sección 2 describe el producto y sus casos de uso; la sección 3 enumera los requerimientos; la
sección 4 los traza a los casos de uso y a las pruebas.

---

## 2. Descripción general

### 2.1 Perspectiva del producto
Sistema de escritorio/servidor local: núcleo Python con base SQLite, API FastAPI e interfaz de React servida por la propia API (enmienda del 2026‑10‑21).
Recibe cantidades de obra de adaptadores de dominio (IFC, CSV, tablas) y listas de precios (CSV/Excel);
produce presupuesto, curva de inversión, informe de auditoría y exportación a Excel. Ver
[docs/arquitectura.md](arquitectura.md).

### 2.2 Funciones del producto (casos de uso)

| UC | Nombre | Incremento |
|---|---|---|
| UC‑01 | Elaborar presupuesto nuevo desde una fuente de cantidades | I0.5, I3.1 |
| UC‑02 | Actualizar masivamente los precios de un presupuesto existente | I1 |
| UC‑03 | Reutilizar partidas y desgloses de proyectos anteriores | I2 |
| UC‑04 | Recalcular ante cambio de alcance o dimensiones | I3.2 |
| UC‑05 | Auditar un presupuesto elaborado por un tercero | I4 |
| UC‑06 | Registrar y consultar rendimientos reales de obra ejecutada | I6.2 |
| UC‑07 | Contrastar el precio construido con el precio de mercado | I6.3 |
| UC‑08 | Generar escenarios de sensibilidad | F.1 |
| UC‑10 | Componer una partida | P0.1 (declarado), P1–P2 |
| UC‑11 | Editar una partida compuesta | P0.1 (declarado), P1–P2 |
| UC‑12 | Recorrer la aplicación guiado desde el Inicio | U0.1 (declarado), U1 |
| UC‑13 | Levantar el espacio y los metrajes | SF0 (declarado), SF1–SF2 |
| UC‑14 | Importar un plano a la hoja | SF0 (declarado), SF5 |
| UC‑15 | Editar la hoja del proyecto | SF0 (declarado), SF3 |
| UC‑16 | Analizar el punto de equilibrio | SF0 (declarado), SF3 |
| UC‑17 | Mantener la base de precios de la empresa y los índices del BCV | S1‑2, S1‑3 (Sílice 0.6.0) |
| UC‑18 | Reajustar los precios de la obra ejecutada | S1‑4 (Sílice 0.6.0) |
| UC‑19 | Registrar una valuación de obra | S2‑1 (Sílice 0.7.0) |
| UC‑20 | Controlar el avance y recuperar un retraso | S2‑2, S2‑3 (Sílice 0.7.0) |
| UC‑09 | Armar el presupuesto con el asistente de IA | S4.2 a S4.3 (Sílice 0.9.0) |

**Enmienda S4.0 (2026‑10‑11):** UC‑09 queda definido en §2.2 y sus requisitos son RF‑32 y RF‑90 a RF‑95 (RF‑64 pertenece a S1). Lo que sigue es la historia de la reserva. UC‑09 queda vacante en este documento: [PLAN_ASISTENTE.md](../PLAN_ASISTENTE.md) (Sesión A0.1, aún no
ejecutada) lo reserva para «Generar presupuesto asistido desde las necesidades del usuario». UC‑10 y
UC‑11 se declararon en la Sesión P0.1 del sprint del prototipo AREN.IA (hoy Sílice)
([PLAN_PROTOTIPO.md](../PLAN_PROTOTIPO.md)); su implementación en `aplicacion/composicion.py` (antes `ui/composicion.py`) y
la pantalla de composición corresponde a las Fases P1 y P2 de ese plan
(`docs/bitacora/2026-09-16-sprint-prototipo.md`); ver RF‑33 a RF‑35 (§3.2). Esta sección no lleva estado: la prueba o el caso manual de cada paso y de cada flujo alternativo de **los quince** casos de uso,
y los pasos y flujos que el sistema no realiza, con su registro en el inventario, están en [plan_pruebas.md §8.1](plan_pruebas.md#8-especificación-de-casos-trazabilidad-rf--prueba) (INV‑032, INV‑033).

Los tipos citados en los flujos (`ItemComputo`, `ComposicionAPU`, `ResultadoAPU`, `Presupuesto`,
`Hallazgo`, `Rendimiento`) son los de [NORMAS.md §5](../NORMAS.md#5-contratos-de-interfaz-corecontracts),
implementados en `core/contracts/`.

#### UC‑01 — Elaborar presupuesto nuevo desde una fuente de cantidades

- **Actor principal:** proyectista / estimador. **Actor secundario:** administrador del catálogo.
- **Precondiciones:** el catálogo tiene partidas, insumos y una lista de precios vigente; existe una
  fuente de cantidades (IFC, CSV o tabla) de un dominio con adaptador registrado.
- **Flujo principal**
  1. El proyectista crea el proyecto y selecciona la fuente de cantidades y su dominio. El proyecto
     se crea por la API (`POST /proyectos`, desde C6, INV‑086): nombre único y no vacío; descripción
     y dominio opcionales, y el dominio, si se indica, es uno de `Dominio`. Ese dominio es
     informativo: nada lo compara después con el de la fuente. Desde el sprint final la interfaz
     también crea proyectos, con la misma regla de nombre (RF‑63, herramienta Proyecto); hasta
     entonces solo los creaba la API.
  2. El sistema invoca `AdaptadorDominio.extraer(fuente)` y obtiene una lista de `ItemComputo`, cada uno
     con `origen_id` y `origen_tipo`.
  3. El sistema asocia cada ítem a su partida del catálogo y recupera su `ComposicionAPU` y el
     rendimiento vigente.
  4. El motor de costos calcula el `ResultadoAPU` de cada partida con los `ParametrosCosto` del proyecto.
  5. El sistema arma el `Presupuesto`: una `PartidaPresupuestada` por ítem, con su total, y el total general.
  6. El proyectista distribuye las partidas en períodos; el sistema genera la curva de inversión y
     comprueba que el acumulado final iguale el total. Mientras el proyectista no distribuya, el
     sistema usa un plan por defecto de una partida por día; el proyectista lo reparte en la
     pantalla de elaboración o en el campo `plan` de `POST /presupuestos`, y un plan en que alguna
     partida no sume exactamente 1 se rechaza sin elaborar ni guardar (implementado en C5, INV‑087).
  7. El sistema ejecuta la verificación (UC‑05) y emite el informe de auditoría sin que se le solicite.
  8. El proyectista exporta presupuesto y curva a XLSX.
- **Flujos alternativos**
  - *2a. Fuente ilegible o de otro dominio:* el sistema rechaza la carga, no crea el presupuesto e indica
    el archivo y el elemento o fila que falló.
  - *2b. La fuente de cantidades es la hoja de metrajes (UC‑13):* el sistema toma las cantidades
    derivadas del espacio del proyecto como `ItemComputo` de origen REGLA y sigue en el paso 3; la
    hoja es una fuente de cantidades más y el flujo no cambia.
  - *3a. Ítem sin partida en el catálogo:* el sistema elabora el presupuesto sin él: el ítem queda
    pendiente, no suma al total y el informe lo declara. Después propone, para cada pendiente, las
    partidas más similares del catálogo (UC‑03); si el proyectista acepta una, el ítem pasa a esa
    partida y el presupuesto se vuelve a elaborar; si no acepta ninguna, el ítem sigue pendiente.
    (Orden vigente desde C3, dictamen C3‑10: la interfaz elabora primero y propone después.)
  - *3b. Partida sin rendimiento vigente:* el sistema propone el del histórico con su dispersión (UC‑06) y exige declarar
    si es estimado o medido. **Alcance vigente** (C5, INV‑088; dictamen C5‑4, pendiente de ratificación; INV‑100): vigente
    es un rendimiento estimado de fecha no posterior a la del presupuesto, el único que usa la elaboración. Declarado
    **estimado**, el propuesto se registra a la fecha del presupuesto, con su procedencia en las condiciones, y el
    presupuesto se vuelve a elaborar. En la pantalla, declarado **medido** no se registra ni se usa, y el sistema lo
    explica: usarlo tal cual exigiría cambiar la política del catálogo en `core/`, que el cierre no autoriza. La propuesta
    sale de todo el histórico de la partida (RF‑26), sin atarla a la fecha del presupuesto, así que en un presupuesto con
    fecha pasada puede proponer un rendimiento posterior a esa fecha (INV‑100). Si la partida no tiene ningún rendimiento
    que proponer, el sistema remite a «Componer una partida», donde se vuelve a declarar la composición con su rendimiento
    y sus condiciones (UC‑11, sin precarga: la precarga exige un rendimiento vigente). Por la API, `POST /presupuestos`
    responde 409 sin guardar nada, con la propuesta por partida (`null` si no hay ninguna); el tipo se declara registrando
    el rendimiento (UC‑06) y el presupuesto se vuelve a enviar. Un medido registrado así queda en el histórico, pero no
    desbloquea la elaboración. La falta de una lista de precios vigente no es este flujo: se informa como tal.
  - *6a. Sin plan de trabajo:* el presupuesto se emite sin curva y el informe registra que R2 no es aplicable.
  - *7a. Hallazgos de severidad `CRITICO`:* el presupuesto se emite igualmente, con esos hallazgos al frente
    del informe. La verificación audita, no bloquea.
- **Postcondiciones:** presupuesto persistido con referencia a la lista de precios que lo valoró; curva
  cerrada al 100 %; informe de auditoría persistido; toda cantidad conserva su origen.

#### UC‑02 — Actualizar masivamente los precios de un presupuesto existente

- **Actor principal:** administrador del catálogo. **Actor secundario:** proyectista.
- **Precondiciones:** existe un presupuesto valorado con una lista de precios; se dispone del archivo
  CSV/XLSX con la lista nueva.
- **Flujo principal**
  1. El administrador carga el archivo e indica su fecha de vigencia y su moneda.
  2. El sistema valida columnas, tipos y unidades, y convierte todo importe a `Decimal`.
  3. El sistema identifica los insumos cuyo precio difiere del vigente y las partidas donde participan.
  4. El sistema recalcula los APU afectados y produce una versión nueva del presupuesto, sin editar
     ninguna composición. La versión nueva se elabora **sin plan de trabajo**: `actualizar_precios`
     no recibe el plan guardado, ni por la pantalla ni por la API (UC‑01 6a), así que su informe
     declara R2 y R7 no aplicables (INFO). Vale también para un presupuesto importado (UC‑05): la
     versión revalorada no conserva la curva del tercero ni los hallazgos de curva y plan que
     traía su informe (R2 y R7); el informe del archivo importado, que no se modifica, sí los
     conserva (INV‑120).
  5. El sistema persiste un registro de cambio por insumo: precio anterior, precio nuevo, variación e
     incidencia por partida.
  6. El sistema muestra el informe comparativo por partida y total, en valor absoluto y porcentual.
  7. El usuario acepta la versión nueva o la descarta.
- **Flujos alternativos**
  - *2a. Insumos desconocidos en el archivo:* el sistema los lista y ofrece darlos de alta o ignorarlos; los
    ignorados no intervienen en el recálculo. Desde C6 (INV‑090), desconocida es la fila cuyo tipo y
    descripción (normalizada) no están en el catálogo con ninguna unidad. Al subir el archivo, la
    pantalla los lista a la vista, sin escribir nada, y los ofrece en «Dar de alta» sin ninguno
    elegido: el alta es solo por selección explícita, antes de revalorar (ruling C6‑7). Cada
    elegido se crea con un código nuevo de su tipo (`MAT‑NNN`, `EQU‑NNN`, `MO‑NNN`; solo los
    materiales guardan unidad) y su precio entra **solo** en la lista nueva. Un equipo o una mano
    de obra dado de alta con unidad en el archivo (por ejemplo, «dia») no la guarda: en la lista
    siguiente esa misma fila se reporta como rechazada por unidad (2b) y su precio no entra
    (INV‑121). Las filas elegidas del
    mismo insumo dan una sola alta; si sus precios difieren, el sistema lo rechaza sin escribir
    nada. **Límite declarado:** dos filas de material con la misma descripción desconocida y
    unidades distintas se ofrecen las dos, y si se eligen ambas nacen dos homónimos con distinta
    unidad, el caso que 2b evita para los insumos ya catalogados. Por la API no hay vista previa: el
    cliente elige en la misma carga (§3.1).
  - *2b. Unidad no equivalente a la del catálogo* (`unidades_equivalentes`): la fila se rechaza y se
    reporta; las demás se procesan. Desde C6, esa fila no se ofrece para el alta y se reporta
    aparte de los ignorados de 2a.
  - *3a. Ningún precio cambió:* no se crea versión nueva y se informa. En «Actualizar precios», las
    altas elegidas en 2a tampoco se guardan: se deshacen con la transacción y el aviso las nombra.
    Un alta no es un cambio de precio (el insumo nuevo solo tiene precio en la lista nueva), así que
    elegir altas en un archivo sin cambios de precio lleva a este flujo. Por la API, la carga
    (`POST /listas-precios`) ya confirmó la lista y sus altas, y el 409 de la revaloración no las
    deshace.
  - *4a. El presupuesto tiene ítems pendientes (UC‑01, flujo 3a):* la versión nueva los conserva y su
    informe los vuelve a declarar. Siguen pendientes aunque la lista nueva traiga su partida: valorarlos
    es UC‑01, no UC‑02 (aclaración de C4; comportamiento ratificado en el dictamen C3‑8).
  - *7a. El usuario descarta la versión:* se marca como descartada, pero el registro de cambios se conserva
    porque alimenta el histórico del módulo predictivo.
  - *Enmienda SF (spec §4.1):* sin cambios en su pantalla. La cotización de la hoja del proyecto
    (RF‑56, UC‑15) es un camino propio que conserva el plan y la curva; una lista global nueva
    cargada por este caso no pisa una cotización vigente del proyecto, que se aplica sobre ella.
- **Postcondiciones:** versión nueva asociada a su lista de precios; histórico de cambios persistido; el
  presupuesto anterior sigue siendo reconstruible a su fecha.

#### UC‑03 — Reutilizar partidas y desgloses de proyectos anteriores

- **Actor principal:** proyectista. **Actor secundario:** administrador del catálogo.
- **Precondiciones:** el catálogo contiene partidas de proyectos anteriores; el modelo de similitud está
  disponible localmente.
- **Flujo principal**
  1. El proyectista escribe la descripción de la partida en texto libre.
  2. El sistema calcula su vector semántico y devuelve las tres partidas del catálogo con mayor similitud
     del coseno, cada una con su puntaje.
  3. El proyectista selecciona una.
  4. El sistema precarga su `ComposicionAPU` y su rendimiento, conservando la referencia a la partida de
     origen y el puntaje que la propuso.
  5. El proyectista ajusta cantidades o insumos y el sistema recalcula el precio unitario.
- **Flujos alternativos**
  - *2a. Ningún candidato supera el umbral de similitud declarado:* el sistema no propone nada y ofrece
    crear la partida desde cero.
  - *2b. Catálogo vacío (primer proyecto):* la propuesta se omite sin error.
  - *4a. El desglose recuperado usa insumos sin precio en la lista vigente:* se señalan y la partida queda
    incompleta hasta que se coticen.
- **Postcondiciones:** partida creada con trazabilidad a la partida de origen; el puntaje de similitud
  queda registrado como justificación de la reutilización.

#### UC‑04 — Recalcular ante cambio de alcance o dimensiones

- **Actor principal:** proyectista.
- **Precondiciones:** existe un presupuesto cuyas cantidades provienen de reglas paramétricas
  (`origen_tipo = REGLA`) o de un modelo IFC.
- **Flujo principal**
  1. El proyectista modifica un parámetro dimensional (ancho, altura, espesor) o el conteo de elementos.
  2. El sistema vuelve a evaluar las reglas afectadas y produce `ItemComputo` nuevos con la expresión y
     los parámetros que los generaron.
  3. El sistema recalcula las partidas afectadas y el total.
  4. El sistema regenera la curva y vuelve a ejecutar la verificación.
  5. El sistema muestra el diferencial contra la versión anterior: cantidad, precio unitario y total por
     partida.
- **Flujos alternativos**
  - *1a. El parámetro no participa en ninguna regla:* no hay recálculo y se informa.
  - *2a. La fuente es un modelo IFC y no reglas:* el sistema exige reimportar el modelo (UC‑01, paso 2) y
    empareja por `origen_id` (GlobalId) para conservar la correspondencia de las partidas.
  - *2b. Una regla produce una cantidad negativa o nula* (por ejemplo, relleno negativo): se rechaza el
    objeto entero (`origen_id`), no solo esa cantidad, y todos sus ítems conservan su valor anterior,
    para que un objeto nunca mezcle dimensiones viejas y nuevas; el rechazo se informa en el resultado
    del recálculo. La auditoría emite un hallazgo de R5 solo cuando el objeto rechazado es el relleno,
    que conservado deja de cuadrar con su balance; si es otro objeto, el relleno se rebalancea con las
    cantidades conservadas y R5 cuadra (INV‑073; dictamen C2‑6).
  - *Enmienda SF (spec §4.1):* para los proyectos con espacio, el recálculo ante un cambio de
    dimensiones lo realiza la hoja del proyecto (UC‑15, RF‑52); RF‑20 (el diferencial) sigue sin
    implementarse y la hoja recalcula completo.
- **Postcondiciones:** versión nueva trazable, con la expresión que produjo cada cantidad; el diferencial
  queda registrado.

#### UC‑05 — Auditar un presupuesto elaborado por un tercero

- **Actor principal:** auditor.
- **Precondiciones:** hay un presupuesto propio del sistema, o un archivo tabular de un tercero con
  cantidades, unidades, APU y plan de trabajo. Desde C6 (INV‑076), ese archivo es un libro XLSX con
  las hojas `Datos`, `Presupuesto`, `APU`, `Insumos` y, opcional, `Curva`, cuyo formato fija
  `core/budget/importacion.py` y detalla el [manual técnico](manual_tecnico.md); el proyecto donde
  se guarda ya existe (UC‑01 1).
- **Flujo principal**
  1. El auditor selecciona el presupuesto o importa el archivo del tercero. La importación es por
     la API (`POST /presupuestos/importar`), sin pantalla (ruling C6‑3). Se rechaza **sin escribir
     nada**, nombrando el archivo y, si corresponde, la hoja y la fila, si el archivo está mal
     formado o no es un libro legible, si un código de partida del archivo ya está en el catálogo,
     si el proyecto ya tiene un presupuesto con ese código o si la moneda del archivo no es la de
     la lista vigente a su fecha (comparación exacta).
  2. El sistema construye el `Presupuesto` en memoria conservando las unidades escritas por el autor.
     El presupuesto importado se **valora con el motor** sobre los APU y los parámetros del propio
     archivo: el formato no trae los precios unitarios ni los totales del autor, así que un error
     aritmético en ellos no se audita de forma directa (solo asoma por R2 o R7 frente a su curva).
     El formato tampoco trae `origen_tipo`: un renglón con regla es `REGLA` y uno sin ella,
     `MANUAL` (flujo 2b).
  3. El sistema ejecuta las siete reglas R1–R7
     ([NORMAS.md §7](../NORMAS.md#7-siete-reglas-de-verificación-coreverification-sesión-i4)).
  4. Cada regla devuelve `Hallazgo` con severidad, descripción, impacto cuantificado y los `origen_id`
     involucrados.
  5. El sistema ordena los hallazgos por severidad descendente y emite el informe de auditoría.
  6. El auditor exporta el informe.
- **Flujos alternativos**
  - *2a. El archivo no trae plan de trabajo:* R2 y R7 se declaran no aplicables en el informe; las demás
    reglas se ejecutan igual.
  - *2b. Las cantidades no declaran regla ni origen:* R1 emite un hallazgo de trazabilidad ausente en vez
    de comparar contra una expresión inexistente.
  - *3a. Una regla no puede evaluarse por falta de datos:* se registra como hallazgo INFO "regla no
    evaluable" y la ejecución continúa; ninguna regla aborta el informe.
  - *5a. No hay hallazgos:* el informe se emite igualmente, declarando las siete reglas evaluadas y sin
    hallazgos.
- **Postcondiciones:** informe persistido y asociado al presupuesto; el presupuesto auditado no se
  modifica en ningún caso. Si se importó el archivo de un tercero: sus APU quedan en el catálogo con
  las condiciones «importado de <archivo> (presupuesto de un tercero, UC-05)», así que aparecen en
  UC‑03, en el histórico de rendimientos de UC‑06, entre las partidas de «Cargar cómputo» (antes «Elaborar un presupuesto»)
  y en el recuento por dominio con que la ayuda 4 de «Componer una partida» elige la técnica
  (compuerta G2);
  y la lista «Importada: <archivo>», que copia la vigente a la fecha del presupuesto, pasa a ser la
  **vigente desde esa fecha** para todo el caso (la que muestra el marco de las pantallas, RF‑39, y
  la que valora y referencia lo que se elabore o componga después, y la que copia la próxima lista
  que se cargue). Los importes no cambian, porque la copia es exacta, pero la procedencia de los
  datos propios posteriores apunta al archivo del tercero. **Limitación declarada** (N‑2 y N‑7 de
  la revisión de C6): excluir las listas importadas de la vigencia exige cambiar `core/`, fuera de
  C6. Revalorar el presupuesto importado (UC‑02) elabora la versión nueva sin plan de trabajo, así
  que no conserva la curva del tercero ni los hallazgos R2 y R7 de su informe (UC‑02, paso 4); el
  informe del archivo importado sí los conserva.

#### UC‑06 — Registrar y consultar rendimientos reales de obra ejecutada

- **Actor principal:** residente de obra (registro). **Actor secundario:** proyectista (consulta).
- **Precondiciones:** la partida existe en el catálogo y la ejecución es identificable (obra, tramo, fecha).
- **Flujo principal**
  1. El residente registra el rendimiento observado: partida, valor, condiciones, fecha y referencia a la
     ejecución.
  2. El sistema lo persiste como `TipoRendimiento.MEDIDO`, exigiendo esa referencia.
  3. Al crear o revisar un APU, el sistema propone el rendimiento del histórico de la partida y muestra su
     dispersión: número de observaciones, media, mínimo y máximo.
  4. Si el proyectista introduce un valor que se aparta del comportamiento observado, el sistema lo
     advierte sin impedir el registro.
  5. El sistema nunca mezcla estimados con medidos: cada APU declara de cuál procede su rendimiento.
- **Flujos alternativos**
  - *1a. Falta la referencia a la ejecución:* el registro se rechaza; un rendimiento medido sin ejecución
    no es auditable.
  - *3a. No hay histórico para la partida:* el sistema propone el rendimiento estimado del catálogo y lo
    rotula como tal.
  - *4a. El proyectista acepta la advertencia:* se registra su justificación junto al APU. Desde C6
    (INV‑093), la justificación es opcional y se registra **ligada al rendimiento que registra ese
    guardado**, no a la composición: tabla `justificacion_rendimiento`, con el texto de la
    advertencia aceptada y la fecha, a lo sumo una por rendimiento. En «Componer una partida», el
    campo aparece solo con la advertencia por rango de RF‑27 (el aviso del detector de anomalías no
    lo hace aparecer); sin texto se guarda igual y se informa, porque RF‑27 no impide; si el
    guardado no registra un rendimiento nuevo, la justificación no se registra y se avisa. Por la
    API viaja solo en la misma petición que registra el rendimiento (campo `justificacion` de
    `POST /partidas/{codigo}/rendimientos`) y acompaña a la advertencia de la respuesta (el rango y,
    con el extra `ml`, el veredicto del detector): sin advertencia se ignora y la respuesta la trae
    nula; con advertencia, una justificación en blanco es 422 y no se registra nada. Ninguna ruta
    ni pantalla la lee después: solo la devuelven la respuesta de ese `POST` y el aviso del guardado
    en la pantalla.
- **Postcondiciones:** histórico de rendimientos ampliado; todo APU es trazable al tipo y a la fuente de
  su rendimiento.

#### UC‑07 — Contrastar el precio construido con el precio de mercado

- **Actor principal:** auditor. **Actor secundario:** proyectista.
- **Precondiciones:** hay histórico de precios y de APU acumulado, y el conteo de registros por dominio
  está hecho (compuerta G2, [NORMAS.md §8.1](../NORMAS.md#8-compuertas-y-criterios-de-degradación)).
- **Flujo principal**
  1. El usuario selecciona una partida o un presupuesto completo.
  2. El sistema determina la técnica que corresponde al conteo de registros del dominio.
  3. El sistema estima el precio de referencia y reporta MAPE, RMSE y R² de la técnica empleada.
  4. El sistema contrasta el precio construido con el estimado y expresa la desviación en porcentaje.
  5. El sistema marca como atípicos los precios que se apartan del histórico y los incorpora al informe
     de auditoría. **Alcance vigente** (C6, INV‑099; ruling C6‑6): solo en el informe de la versión
     revalorada (UC‑02). «Actualizar precios» y `POST /presupuestos/{codigo}/actualizacion` pasan
     al núcleo el detector de `ml.anomaly`, que evalúa el histórico de variaciones de precio de
     **todos** los insumos (la ayuda 2 de «Componer una partida», en cambio, mira el del insumo).
     Cada cambio de la lista nueva que el detector marca y que usa alguna partida del presupuesto
     entra como hallazgo `ATIPICO` de severidad ADVERTENCIA, que cita los códigos de esas partidas
     (no `origen_id` de ítems de cómputo); queda persistido y se declara otra vez al recargar. El
     informe de un presupuesto elaborado (UC‑01) o importado (UC‑05), y el que muestra «Componer una
     partida», no los traen. Sin el extra `ml` (sin `scikit-learn`) o con menos de 8 variaciones en
     el histórico (`MINIMO_OBSERVACIONES`), no se marca ninguno, y el informe no dice que no se
     evaluaron. `ATIPICO` no es una de las siete reglas: no cuenta en «Reglas evaluadas» y, por su
     severidad, no cambia el veredicto.
- **Flujos alternativos**
  - *2a. Menos de 50 registros:* se emplea el sistema de reglas con análisis de sensibilidad y el
    resultado se rotula como limitación declarada.
  - *3a. Partida nueva sin análogas en el histórico:* no se estima y se informa que el contraste no es posible. **Alcance vigente**
    (C5, INV‑094): el sistema detecta 3a como partida sin PU anterior, porque la estimación por reglas parte de él; no busca análogas.
  - *4a. La desviación excede el rango de la clase 3 de AACE:* se emite un hallazgo de severidad
    ADVERTENCIA.
- **Postcondiciones:** estimación, métricas y desviación quedan registradas junto al presupuesto, con la
  técnica empleada declarada.

#### UC‑08 — Generar escenarios de sensibilidad

- **Actor principal:** proyectista.
- **Precondiciones:** existe un presupuesto base calculado.
- **Flujo principal**
  1. El proyectista define un escenario variando `ParametrosCosto` (FCAS, bono, administración, utilidad)
     o un conjunto de precios de insumos.
  2. El sistema recalcula el presupuesto completo con esos valores, sin alterar el base.
  3. El sistema muestra el total del escenario y su variación respecto del base, por partida y en conjunto.
  4. El proyectista compara varios escenarios en una tabla y la exporta.
- **Flujos alternativos**
  - *1a. Parámetro fuera de rango* (negativo, o depreciación fuera de (0, 1]): se rechaza por las
    invariantes de los contratos y el escenario no se crea.
  - *2a. El escenario altera precios de insumos:* se usa el mecanismo de UC‑02, pero sin persistir la
    lista como vigente.
  - *4a. El proyectista promueve un escenario a presupuesto:* se crea una versión nueva que registra el
    escenario del que proviene.
- **Postcondiciones:** escenarios guardados con sus parámetros; el presupuesto base permanece inalterado.

#### UC‑10 — Componer una partida

- **Actor principal:** proyectista / estimador.
- **Precondiciones:** el catálogo tiene insumos disponibles; hay una referencia de precios de mercado
  cargada (p. ej. MaPreX) para el buscador de apoyo; la partida no tiene composición previa.
- **Flujo principal**
  1. El proyectista declara el código, la descripción y la unidad de la partida.
  2. El proyectista arma la tabla de materiales: insumo, unidad, cantidad de consumo por unidad de
     partida y precio.
  3. El proyectista arma la tabla de equipos: insumo, cantidad, precio y factor de depreciación.
  4. El proyectista arma la tabla de mano de obra: insumo, cantidad, sueldo o precio por unidad
     instalada, y la modalidad de cada línea (jornal o destajo).
  5. El proyectista declara el rendimiento de la partida (unidades de partida por día) junto con sus
     condiciones.
  6. El sistema calcula el `ResultadoAPU` con `calcular_apu` sobre la composición en memoria y muestra
     el desglose y el precio unitario en vivo, sin necesidad de guardar.
  7. El proyectista guarda la composición.
  8. El sistema la persiste asociada a su rendimiento declarado y a sus condiciones.
- **Flujos alternativos**
  - *2a/3a/4a. Fila vacía en alguna tabla:* se descarta sin error.
  - *2b/3b/4b. El proyectista usa el buscador de la referencia de mercado:* el sistema propone
    descripción, unidad, precio y, para equipos, el factor de depreciación; el precio sugerido queda
    editable por quien presupuesta, porque la referencia de mercado no es verdad.
  - *5a. El rendimiento no se declara, o se declara sin sus condiciones:* el sistema no persiste la
    composición; el paso 7 queda bloqueado.
  - *7a. La partida ya existe con composición:* el sistema no crea una segunda composición; ofrece
    editar la existente (UC‑11).
- **Postcondiciones:** la partida queda persistida con su composición, su rendimiento y sus
  condiciones declaradas; el precio unitario es reproducible evaluando `calcular_apu` sobre lo
  guardado.

#### UC‑11 — Editar una partida compuesta

- **Actor principal:** proyectista / estimador.
- **Precondiciones:** la partida existe en el catálogo y tiene una composición y un rendimiento
  vigente.
- **Flujo principal**
  1. El proyectista abre la partida existente; el sistema precarga sus tres tablas de insumos y su
     rendimiento vigente con sus condiciones.
  2. El proyectista modifica insumos, cantidades, precios o la modalidad de alguna línea de mano de
     obra.
  3. El proyectista declara un rendimiento nuevo con sus condiciones.
  4. El sistema recalcula el desglose y el precio unitario en vivo sobre la composición modificada.
  5. El proyectista guarda.
  6. El sistema reemplaza la composición vigente: borra las líneas anteriores, registra el
     rendimiento nuevo y conserva el rendimiento anterior en el histórico de la partida.
- **Flujos alternativos**
  - *3a. El proyectista no declara un rendimiento nuevo con sus condiciones:* el sistema no permite
    guardar (misma regla que UC‑10, paso 5).
  - *6a. La partida no existe en el catálogo:* el sistema rechaza el reemplazo; ese caso es UC‑10, no
    UC‑11.
  - *Enmienda SF (spec §4.1):* este caso sigue siendo el único camino para cambiar una composición
    **del catálogo**. La hoja del proyecto (UC‑15) edita una copia de la composición en la versión
    (DA‑SF‑7) y ofrece «promover al catálogo» por este caso.
- **Postcondiciones:** la composición vigente es la nueva; el rendimiento anterior queda en el
  histórico de la partida, distinguible del nuevo; ningún otro presupuesto ya emitido que reutilizó
  esta partida se altera retroactivamente.

#### UC‑12 — Recorrer la aplicación guiado desde el Inicio

- **Actor principal:** usuario nuevo / evaluador. **Actor secundario:** proyectista / estimador.
- **Precondiciones:** la aplicación está instalada y arrancada; el usuario no recibió explicación
  previa del sistema.
- **Flujo principal**
  1. El usuario abre la aplicación; el sistema muestra la pantalla de Inicio (RF‑36).
  2. El sistema muestra en la barra lateral, en solo lectura, el caso abierto y su estado (RF‑39) (barra superior desde SF4, RF‑60).
  3. El usuario confirma el archivo del caso o abre otro; el sistema lo fija para toda la sesión y
     ninguna otra pantalla vuelve a pedirlo (RF‑38).
  4. El usuario elige uno de los tres recorridos declarados (RF‑37).
  5. En cada pantalla del recorrido, el sistema indica en qué paso está y ofrece el paso siguiente
     (RF‑41) (barra superior desde SF4, RF‑60); el menú agrupa las pantallas por oficio y en el orden del trabajo (RF‑42).
  6. El usuario completa el último paso y obtiene el resultado del recorrido (por ejemplo, el
     presupuesto en Excel con su hoja de auditoría).
- **Flujos alternativos**
  - *1a. Modo entrega activo:* el menú omite la sección Investigación; ninguna pantalla de Trabajo
    queda inaccesible (RF‑43).
  - *3a. El caso no existe o no tiene partidas:* el sistema lo declara y ofrece cargar el caso de
    demostración; nunca ofrece reiniciar la base (RF‑40).
  - *3b. El archivo no se puede leer como base de datos:* el sistema lo informa con un mensaje, sin
    traza, y el usuario abre otro.
  - *5a. El usuario abre una pantalla que no pertenece al recorrido activo:* el sistema no muestra
    paso siguiente en ella (RF‑41).
  - *5b. El recorrido llega a la hoja del proyecto:* desde el sprint final los recorridos guiados
    incluyen la pantalla «Hoja del proyecto» (UC‑15), que forma parte de la sección Trabajo
    (RF‑37, RF‑42 y RF‑43).
- **Postcondiciones:** el usuario llegó al resultado del recorrido; la base solo cambió por las
  acciones que el propio usuario ejecutó (la siembra del paso 3a, guardar, elaborar).

#### UC‑13 — Levantar el espacio y los metrajes

- **Actor principal:** proyectista / estimador.
- **Precondiciones:** hay un proyecto abierto (UC‑01 1, RF‑63); el catálogo tiene las partidas de las
  especialidades cuyas cantidades se van a derivar; hay una lista de precios vigente.
- **Flujo principal**
  1. El proyectista declara en la hoja los ambientes del proyecto, con sus dimensiones.
  2. Declara las fuentes (por ejemplo, la acometida de agua, el tablero eléctrico o el rack) y los
     circuitos, y coloca los puntos de cada especialidad (puntos de agua, de datos, tomacorrientes,
     luminarias) dentro de su ambiente (RF‑44).
  3. Para cada punto declara su origen de medida —por ejemplo, plano acotado, medido en sitio o
     supuesto declarado— con la referencia que ese tipo exige (RF‑44).
  4. El sistema propone un recorrido para cada punto; el proyectista lo acepta o lo reemplaza declarando
     sus vértices (RF‑45).
  5. El sistema une los segmentos coincidentes, parte los solapes colineales y guarda los segmentos
     derivados, con sobrescritura opcional de diámetro y de empotrado (RF‑46).
  6. El sistema aplica las reglas de cantidades de la especialidad —agua (RF‑47), datos (RF‑48) o
     electricidad (RF‑49)— y produce los `ItemComputo` derivados, con la regla y los parámetros que los
     produjeron (RF‑03).
  7. El sistema audita el espacio con R8, R9 y R10 (RF‑61) y muestra los hallazgos junto a la fila que
     tocan.
  8. El proyectista guarda el levantamiento como parte de una versión del presupuesto (UC‑15, RF‑53).
- **Flujos alternativos**
  - *13a. Fila sin origen de medida:* se acepta en la versión; R8 la marca ERROR (RF‑44, RF‑61).
  - *13b. Punto fuera de su ambiente:* se acepta en la versión; R9 lo marca (RF‑61).
  - *4a. El usuario no declara vértices:* rige el recorrido propuesto y así se registra.
  - *6a. Regla sin fuente normativa verificada:* la cantidad se produce con el supuesto declarado y el
    informe lo registra.
- **Postcondiciones:** el espacio, sus orígenes de medida y las cantidades derivadas quedan en la hoja
  del borrador; toda cantidad derivada conserva `origen_id`, `origen_tipo` y su regla; nada se persiste
  hasta que el proyectista guarda (UC‑15).

#### UC‑14 — Importar un plano a la hoja

- **Actor principal:** proyectista / estimador.
- **Precondiciones:** hay un proyecto abierto; se dispone de un plano en DXF que sigue la convención de
  capas del sistema, o de un modelo IFC (IFC2x3 o IFC 4) con espacios, terminales y tableros.
- **Flujo principal**
  1. El proyectista elige el archivo (herramienta «Importar plano»).
  2. El sistema valida el archivo: tamaño, formato y, en el DXF, la unidad de dibujo (`$INSUNITS`).
  3. El sistema lee las entidades de la convención —en el DXF, por capa; en el IFC, `IfcSpace`,
     terminales y tableros— y las convierte en ambientes, fuentes y puntos de la hoja, cada una con su
     identificador de origen (el *handle* del DXF o el `GlobalId` del IFC) (RF‑50, RF‑51).
  4. El sistema produce el informe de importación (qué se importó, qué se omitió y por qué).
  5. El proyectista revisa el resultado en la hoja y completa lo que el plano no trae (por ejemplo,
     las alturas) como en UC‑13.
- **Flujos alternativos**
  - *14a. DXF sin `$INSUNITS`:* el sistema se detiene y pide la unidad; no importa nada mientras no se
    declare.
  - *14b. Entidades fuera de la convención:* van al informe de importación, no a la hoja.
  - *14c. Reimportar el mismo plano:* el sistema empareja por *handle* o `GlobalId` (como UC‑04 2a),
    actualiza las filas que cambiaron, agrega las nuevas y marca las filas que desaparecieron.
  - *14d. Archivo malformado o mayor de 20 MB:* se rechaza con un mensaje, sin *traceback* y sin
    escribir nada (RNF‑12).
  - *3a. IFC generado programáticamente:* el resultado hereda la salvedad de RNF‑09 y el informe la
    declara.
- **Postcondiciones:** las filas importadas están en la hoja del borrador con su identificador de
  origen y el informe de importación está disponible; ningún archivo subido sale de su carpeta
  (RNF‑12); el proyecto no cambia en la base hasta que se guarda una versión (UC‑15).

#### UC‑15 — Editar la hoja del proyecto

- **Actor principal:** proyectista / estimador.
- **Precondiciones:** existe **cualquier** presupuesto guardado del proyecto, con o sin espacio (el
  de la clínica, TI‑001 o uno importado por UC‑05).
- **Flujo principal**
  1. El proyectista abre el presupuesto en la pantalla «Hoja del proyecto».
  2. Edita las celdas de entrada de la pestaña que corresponda (metrajes, APU, cantidades, plan,
     precios, parámetros; spec §9.2). Las celdas calculadas están bloqueadas.
  3. El sistema recalcula y audita en el borrador, sin persistir: totales, curva, punto de equilibrio y
     columna Estado (RF‑52, RF‑55).
  4. El proyectista declara la fuente del cambio y su nombre como responsable, y guarda.
  5. El sistema crea una versión nueva con su informe, la instantánea de sus composiciones y de su
     espacio, y un `RegistroCambio` por cada celda cambiada (RF‑53).
- **Flujos alternativos**
  - *15a. Guardar sin fuente o sin responsable:* se rechaza y no se crea la versión (RF‑53).
  - *15b. Plan con una partida que no suma 1:* se rechaza (como UC‑01 6).
  - *15c. Salir con ediciones sin guardar:* el sistema avisa.
  - *15d. Restaurar una versión anterior N:* el sistema crea una versión nueva copia de N, con su
    `RegistroCambio`; N sigue existiendo (RF‑54).
  - *15e. Versión sin instantánea de composiciones (anterior a SF‑E6, o importada de UC‑05):* al
    abrirla, la hoja crea la instantánea desde el catálogo vigente y lo registra; si una partida no
    tiene composición en el catálogo, su APU queda en solo lectura.
  - *2a. El proyectista registra una cotización:* la cotización lleva su fuente, tiene alcance del
    proyecto y prevalece sobre la lista global para ese insumo hasta que se retire (RF‑56).
  - *2b. El proyectista cambia un parámetro del proyecto (por ejemplo, el FCAS):* se recalculan todos
    los APU de la versión y el cambio queda en el registro (RF‑57).
  - *5a. Exportar:* el proyectista exporta la hoja a Excel con fórmulas vivas, trazabilidad y auditoría
    (RF‑59).
- **Postcondiciones:** la versión anterior sigue cargando idéntica; la versión nueva conserva el plan y
  la curva salvo que el usuario los editara; cada cambio guardado tiene fuente, responsable y fecha;
  el historial solo crece.

#### UC‑16 — Analizar el punto de equilibrio

- **Actor principal:** proyectista / estimador, gerente.
- **Precondiciones:** existe un presupuesto guardado.
- **Flujo principal**
  1. El actor abre la pestaña «Punto de equilibrio» de la hoja del proyecto.
  2. El sistema calcula el punto de equilibrio con la definición del caso TI‑001: costos variables
     (CV) como la suma de cantidad por costo directo de cada partida, costos fijos (CF) como CV por
     la administración de los parámetros de la versión, margen m = (V − CV) / V con V el total del
     contrato, y PE = CF / m (RF‑58).
  3. El sistema ubica el PE en la curva: el primer período cuyo acumulado lo alcanza y la fracción
     de ese período.
  4. El actor cambia cualquier entrada de la hoja (UC‑15) y el punto de equilibrio se recalcula en el
     borrador.
- **Flujos alternativos**
  - *16a. Sin plan de trabajo:* se informa el PE sin ubicación en la curva.
  - *16b. Margen ≤ 0:* no existe punto de equilibrio y el sistema lo declara.
  - *16c. PE > V:* el sistema declara que no se alcanza dentro del contrato.
  - *2a. V = 0:* el análisis no es aplicable.
- **Postcondiciones:** el actor conoce el PE, su ubicación o la razón por la que no existe; el análisis
  no modifica el presupuesto.

#### UC‑17 — Mantener la base de precios de la empresa y los índices del BCV

- **Actor principal:** administrador del catálogo. **Secundario:** proyectista. Desde S3, rol
  *administrador* (valor por defecto de la pregunta P2 del spec maestro §10.3).
- **Precondiciones:** catálogo con insumos; archivos del BCV ya descargados en el equipo; lista de referencia
  MaPreX cargada (S1‑0, tarea 0.4).
- **Flujo principal**
  1. El administrador elige uno o varios archivos del BCV y declara la **fuente** (dirección de la página del
     BCV de donde los bajó) y la **fecha de descarga**.
  2. El sistema lee cada archivo **sin conexión**, valida formato, fuente y fechas (§7.2) y muestra el
     informe de importación sin escribir nada: series, fechas, filas leídas, rechazadas y provisionales.
  3. El administrador confirma; el sistema guarda los valores con la huella SHA‑256 del archivo.
  4. El administrador carga la lista de su empresa (CSV o XLSX: las cuatro columnas de UC‑02 y, opcionales,
     `fecha`, `fuente` y `referencia` por fila), declara la empresa (nombre y RIF, como texto hasta S3; RV‑6),
     moneda, fecha y fuente de la lista y la **lista base** que completa los insumos que la empresa no cotiza.
  5. El sistema crea la lista de empresa (§6.2) y audita sus precios con R11 y R12 a la fecha de evaluación
     declarada; muestra cada hallazgo con el dinero que representa.
- **Flujos alternativos**
  - *2a. Formato no reconocido:* se rechaza el archivo con un mensaje que nombra la etiqueta o la hoja que
    faltó, sin *traceback* y sin escribir nada.
  - *2b. Fecha fuera del período del archivo, repetida o posterior a la fecha de descarga:* la fila se
    rechaza y se reporta; las demás se procesan.
  - *2c. Archivo ya importado (misma huella):* se informa y no se escribe nada.
  - *2d. Valor revisado (un INPC provisional que cambió):* se guarda como una importación nueva; los estudios
    de reajuste anteriores siguen citando la importación que usaron.
  - *2e. Nombre de archivo fuera de los patrones conocidos* (el BCV usa nombres irregulares algunos años): se
    importa si el formato valida, con ADVERTENCIA en el informe.
  - *2f. Índice de insumos de la construcción con formato aún no documentado:* se carga la serie desde el CSV
    canónico de §7.3, con su fuente declarada.
  - *4a. Insumos desconocidos o unidad no equivalente:* como UC‑02 2a y 2b.
  - *4b. Moneda distinta de Bs o USD:* se rechaza la lista.
  - *5a. Insumo sin referencia MaPreX:* R11 no lo contrasta y lo cuenta en su hallazgo INFO «no contrastable».
- **Postcondiciones:** series con su importación y huella; lista de empresa inmutable, fuera de
  `lista_vigente`, con origen por precio; informe de R11 y R12 a la fecha de evaluación.

#### UC‑18 — Reajustar los precios de la obra ejecutada

- **Actor principal:** proyectista (quien arma). **Secundario:** gerente / administrador que revisa. Desde
  S3, rol *arma* (pregunta P2 del spec maestro §10.3, ratificada por Eugenio el 2026‑10‑11).
- **Precondiciones:** versión del contrato guardada; cláusula de reajuste declarada (§8.1); índices
  importados (UC‑17); para la comprobación directa, una versión revalorada por UC‑02 por período.
- **Flujo principal**
  1. El usuario abre la versión del contrato y su cláusula de reajuste.
  2. Declara, por período, las cantidades ejecutadas por partida con su **fuente** (número y fecha del acta o
     de la valuación). En la 0.6.0 las escribe a mano; desde la 0.7.0 el sistema las toma de las valuaciones
     **registradas** y no anuladas de S2, asignando cada valuación al período de la cláusula que contiene su
     fecha *hasta*, y el estudio cita cada valuación (§8.6, RV‑11, RV‑18).
  3. El sistema calcula la **escalatoria** de cada período con las restricciones de §8.2.
  4. El usuario elige, por período, la versión revalorada por UC‑02 que sirve de **comprobación directa**.
  5. El sistema muestra, por período y en total, los dos montos lado a lado, su diferencia, y cada monto en
     las dos monedas con la tasa de la fecha de cierre del período.
  6. El usuario guarda el estudio (fuente y responsable obligatorios) y lo exporta a Excel. El estudio lleva su
     **monto reconocido** por período: el del mecanismo de la cláusula; con `ambos`, el del mecanismo que la
     cláusula declara **pagadero** (`mecanismo_pagadero`, §8.1) y, si no lo declara, la escalatoria, con la
     comprobación como referencia (S1‑R20).
- **Flujos alternativos**
  - *3a. Período dentro del primer año (contrato de más de un año):* reajuste cero, con la nota «precios
    fijos el primer año (art. 134, a cotejar)».
  - *3b. Período que cruza el aniversario:* se rechaza y se pide partirlo; el sistema no prorratea.
  - *3c. Falta el índice de un mes:* ese período no se calcula y se declara; no se extrapola.
  - *3d. Índice provisional:* se calcula y se marca «provisional».
  - *3e. Excepción del primer año por ruptura del equilibrio económico:* el usuario la declara con
    justificación y fuente; el período se calcula y se marca «excepción declarada».
  - *3f. Lo ejecutado acumulado supera lo presupuestado de una partida:* **se guarda**, con un aviso en el
    estudio, y el reajuste se calcula sobre `min(Q, q)` (la parte que no excede lo presupuestado, §8.2); desde
    la 0.7.0 la valuación que lo produce ya lleva el ERROR de R13 (S2). Se alinea con R13 y con S2‑R8 (RV‑11);
    las variaciones de obra son de S2.
  - *4a. Sin versión revalorada para el período:* la comprobación directa queda «no disponible» y se muestra
    solo la escalatoria.
  - *5a. Proyecto en USD con índices en Bs:* ADVERTENCIA visible (§8.4).
  - *6a. La suma de reajustes supera el 10 % del monto original:* nota informativa sobre la opinión de la
    Comisión de Contrataciones, marcada INDICIO (artículo sin confirmar).
  - *6b. El último período del estudio es un mes que aún no cierra:* se guarda con estado **«parcial al corte»**
    y su fecha de corte; al cerrar el mes se guarda un estudio nuevo que lo **reemplaza** (fila nueva que cita al
    parcial; el parcial se conserva, solo‑agregar) (S1‑R21).
- **Postcondiciones:** estudio guardado con sus entradas, la importación de cada índice usado, sus
  resultados y su registro; la versión del contrato no cambia.

#### UC‑19 — Registrar una valuación de obra

- **Actor principal:** residente de obra (ERS §2.3; registra lo ejecutado). **Secundarios:** proyectista;
  administrador que revisa. El **inspector** no es usuario: su nombre es la fuente de la valuación.
- **Precondiciones:** versión del contrato guardada; **línea base de control** declarada (versión, perspectiva,
  calendario; RF‑72).
- **Flujo principal:** 1) el actor abre «Control de obra»; 2) escribe la valuación (número, período desde/hasta,
  fecha, inspector) y sus líneas (partida, cantidad del período, fecha de medición opcional), o la importa de
  Excel; 3) declara fuente y responsable; 4) el sistema la guarda **sin modificar ninguna anterior**, con su
  fecha de registro visible, corre R13 y R14 y emite el informe de control (principio 7); desde ese momento la
  valuación **cuenta**, sin otro paso (RV‑18, decidida por Eugenio el 2026‑10‑11: sin conformación); 5) el
  sistema calcula al corte (fecha *hasta*) el valor ganado, las alertas y la reproyección (UC‑20, pasos 1–3) con
  las valuaciones **registradas no anuladas**.
- **Flujos alternativos:** *2a* Excel malformado o columnas faltantes: se rechaza con mensaje y fila, sin
  *traceback*, sin escribir nada; *2b* cantidad negativa o no numérica: se rechaza la entrada (una corrección es
  una anulación, 4c); *4a* sin inspector o sin número: se guarda y R14 la marca ERROR; *4b* acumulado de una
  partida mayor que lo presupuestado o partida que el presupuesto no tiene: se guarda y R13 la marca ERROR, con el
  monto como impacto; el sistema ofrece registrar la **variación de obra** por la hoja (UC‑15, versión nueva con
  la cantidad cambiada) y declararla nueva línea base (RF‑72); *4c* anular una valuación: fila de anulación con
  fuente y responsable; la anulada se conserva y deja de contar; *4d* período solapado con otra valuación: R14
  ERROR; *4e* el cliente aún no aprobó la valuación: cuenta igual desde su registro; si no la aprueba, se anula
  (4c) y sale del valor ganado y de lo ejecutado que recibe S1 (riesgo aceptado, S2‑R14).
- **Postcondiciones:** valuación inmutable con su fuente y su fecha de registro; informe de control emitido;
  ningún presupuesto cambia.

#### UC‑20 — Controlar el avance y recuperar un retraso

- **Actor principal:** proyectista (quien arma). **Secundarios:** gerente y administrador que revisa (consultan).
- **Precondiciones:** línea base de control vigente (no invalidada por un cambio de moneda, RF‑72) y al menos
  una valuación registrada no anulada.
- **Flujo principal:** 1) el sistema calcula al corte PV, EV, AC y sus índices (RF‑75) y separa el desvío
  (RF‑76); 2) evalúa las alertas (RF‑77); 3) reproyecta término, costo final y PE (RF‑77) — pasos 1 a 3
  **siempre**, sin que se pidan; 4) a pedido, calcula las opciones de recuperación con su costo (RF‑78); 5) el
  usuario elige una, declara fuente y responsable; 6) el sistema crea una versión nueva con el plan de la opción,
  su curva y su informe, guarda la decisión con la foto de los indicadores y reproyecta (RF‑79).
- **Flujos alternativos:** *1a* PV = 0 (corte antes de todo trabajo planificado): SPI «no aplica»; *1b* AC = 0:
  CPI «no aplica»; *1c* sin precios del corte (S1) para una partida: separación «no disponible» para ella;
  *1d* un costo real en otra moneda sin tasa aplicable (más de 7 días sin tasa, S1‑R2): el AC de ese costo queda
  «no disponible» y se declara con la lista de esos costos; AC y lo que depende de él (CV, CPI, consumo, EAC, VAC,
  PE proyectado) quedan «no disponible»; PV, EV, SV, SPI, precio y el término se calculan (REQ‑25); *3a* partida
  detenida (PV > 0, EV = 0): se reproyecta al ritmo global con ADVERTENCIA; *3b* SPI global = 0: término «no
  proyectable»; *4a* ninguna opción alcanza el término objetivo: se muestra la mejor y el retraso que queda; *4b*
  sin partidas por empezar: «partidas en paralelo» no aplica; *4c* partida sin mano de obra a jornal (solo destajo
  o sin mano de obra): «más cuadrillas» y «horas extra» dan «no aplica» tipado para ella (§4.6); *5a* el usuario
  no elige: nada cambia salvo lo de los pasos 1–3; *6a* sin fuente o responsable: se rechaza (como UC‑15a).
- **Postcondiciones:** la **línea base no cambia** (S2‑R3); la versión de la decisión es la vigente de la hoja.
#### UC‑09 — Armar el presupuesto con el asistente de IA

> Enmienda S4.0 (2026‑10‑11, spec [S4](especificaciones/2026-10-11-silice-s4-asistente-ia-design.md) §3.1): las referencias «§» de este caso de uso y de RF‑32, RF‑90 a RF‑95 y RNF‑18 son al spec S4.

- **Actor principal:** **quien arma** (proyectista o estimador; rol de S3)
- **Actores secundarios:** el **proveedor de IA** (sistema externo en modo nube, proceso local en modo local); el **administrador de la instalación**, que activa el asistente, registra la clave de IA de la empresa (solo desde el propio equipo, RV‑15) y fija el tope de costo
- **Precondiciones:** sesión iniciada con rol *quien arma* (S3); proyecto abierto en la hoja (UC‑15) en una versión que no esté en solo lectura; al menos un proveedor **disponible** (§5.3)
- **Disparador:** el usuario escribe su pedido en lenguaje natural («baño de 2 × 1,5 m con lavamanos, poceta y ducha; oficina contigua con 4 puntos de datos»)

**Flujo principal.**
1. El usuario abre el panel del asistente en la hoja, elige el proveedor (o queda el de la instalación) y ve la
   **vista previa de lo que se enviará** (§8.2) y la **estimación de costo** (§8.4).
2. Escribe el pedido y pulsa *Proponer*. El sistema abre una **sesión del asistente** (registro en `ia_*`, §5.5).
3. El modelo consulta el borrador y busca partidas con las herramientas de lectura (§6).
4. El modelo propone ambientes, fuentes, puntos, recorridos y partidas con las herramientas de propuesta. Cada
   llamada se **valida** (esquema Pydantic, validación semántica y construcción del modelo espacial, §7) antes de
   quedar como **propuesta pendiente**; una llamada inválida se devuelve al modelo con el motivo.
5. El sistema muestra las propuestas pendientes como un **diff del borrador**, y el resultado que tendrían: presupuesto,
   informe de auditoría completo y Estado por fila, calculados por el sistema sobre un borrador hipotético.
6. El usuario **acepta, edita o rechaza** cada propuesta. Las aceptadas entran al borrador con **origen «propuesta de
   IA»** (§5.4). El borrador se recalcula y se audita (RF‑52): el informe se genera siempre (NORMAS §2.7).
7. El usuario guarda la versión por el camino de siempre (UC‑15, RF‑53): `guardar_version` exige **fuente** (el
   sistema la prellena: «propuesta de IA, sesión N, proveedor y modelo») y **responsable** (el usuario que inició
   sesión). La IA nunca es responsable.

**Flujos alternos.**

| # | Condición | Comportamiento |
|---|---|---|
| 9a | modo nube sin conexión, sin clave de IA o con la clave de IA rechazada | el sistema lo dice con un mensaje claro y ofrece el modo local si está disponible; nunca reintenta en silencio con otro proveedor (RS4‑5) |
| 9b | modo local: el servicio de Ollama no responde o el modelo no está instalado | mensaje con lo que falta; el asistente queda inactivo; la hoja sigue funcionando a mano |
| 9c | una llamada no pasa la validación (§7) | no toca el borrador; el motivo vuelve al modelo como error de la herramienta; tras **3** rechazos seguidos de la misma herramienta la sesión se detiene y lo informa |
| 9d | una necesidad sin partida en el catálogo | el modelo la declara con `declarar_sin_partida`; queda en el informe de la sesión como pendiente (UC‑03 / RF‑16); **no se inventa** una partida |
| 9e | el proveedor rechaza el pedido (`refusal` en Claude) | se informa con la categoría si existe; las propuestas ya validadas se conservan |
| 9f | se alcanza el tope de turnos, de llamadas o de costo de la sesión (§8.4) | la sesión se detiene y conserva las propuestas válidas; el usuario puede abrir otra |
| 9g | el modelo pregunta (`preguntar_al_usuario`) | la pregunta se muestra como texto ajeno (`texto_seguro()`, RV‑14) con el rótulo «pregunta generada por la IA: no escriba contraseñas, claves ni precios»; el turno espera la respuesta, que pasa el filtro de secretos de §8.7 y entra al registro como parte del pedido (sus cifras se pueden citar, §7.3) |
| 9h | el usuario rechaza todo o cancela | el borrador queda idéntico al de antes de la sesión; el registro de la sesión se conserva |
| 9i | la versión abierta está en solo lectura (UC‑15e) | el asistente no se abre; se explica por qué |
| 9j | respuesta cortada por el límite de salida (`max_tokens`) o turno mal formado | el turno se descarta entero (no se aplican llamadas a medias) y se informa |

**Postcondiciones.** Nada se persiste en el presupuesto sin la confirmación y el guardado del usuario. Toda fila
aceptada cita su origen «propuesta de IA». El registro de la sesión (pedido, turnos, llamadas, validaciones,
decisiones, proveedor, modelo, uso y costo) queda guardado aunque no se guarde la versión.

#### UC existentes que se enmiendan

| UC | Enmienda |
|---|---|
| UC‑01 | Paso 1: al crear el proyecto (RF‑63) se **elige** la moneda (Bs o USD), sin valor por defecto en la interfaz. La API y `elaborar` conservan `"USD"` por defecto (líneas base intactas) |
| UC‑02 | Sin cambios de flujo. Su versión revalorada es la entrada de la comprobación directa (UC‑18). Revalorar con una lista de otra moneda se rechaza (SL‑E1) |
| UC‑15 | La pestaña Parámetros muestra y cambia la moneda (RF‑64); la pestaña Precios agrega moneda original, fecha del precio, tasa con fecha y fuente, erosión en dos monedas y el Estado de R11 y R12 |
| UC‑15 (S2) | Una variación de obra es una edición de cantidad (objeto `cantidad`) con su acta como fuente; el exceso que R13 marca se resuelve por esta vía (RF‑72) |
| UC‑16 (S2) | El punto de equilibrio de la versión se complementa con el PE proyectado de UC‑20 (RF‑77) |
| UC‑18 (S2) | Desde la 0.7.0 lo ejecutado por período viene de las valuaciones registradas no anuladas (RF‑72; RV‑11, RV‑18); en la 0.6.0 se escribe a mano; el paso 3f deja de rechazar el exceso sobre lo presupuestado y lo marca como R13 |

#### UC‑21 — Iniciar sesión y administrar cuentas y claves

- **Actor principal:** cualquier usuario (entrar); administrador de la instalación (administrar).
- **Precondiciones:** instalación con al menos un administrador, o código de instalación vigente (21a).
- **Flujo principal**
  1. El usuario abre Sílice; la pantalla de acceso pide usuario y contraseña. Si el cliente no es el propio equipo,
     muestra el aviso «Conexión sin cifrar» (§5.6).
  2. El sistema verifica la contraseña (Argon2), crea una **ficha de sesión nueva**, lee los roles de la base y
     muestra el menú que esos roles permiten.
  3. El administrador abre Administración: da de alta una persona con sus roles y una contraseña temporal, o cambia
     roles, desactiva, desbloquea o restablece una cuenta.
  4. El sistema registra cada acción en `evento_acceso` (sin secretos) y, al cambiar roles, desactivar o restablecer
     una cuenta, **cierra todas sus sesiones abiertas**.
  5. El usuario cierra sesión; la ficha queda cerrada.
- **Flujos alternativos**
  - *21a. Primera vez:* no hay usuarios; se crea el primer administrador con el código de instalación (§5.5).
  - *21b. Contraseña errónea o usuario inexistente:* «Usuario o contraseña incorrectos», el mismo mensaje y el mismo
    contador en los dos casos.
  - *21c. Cuenta bloqueada por intentos:* mensaje de §5.4; el mismo para un usuario inexistente.
  - *21d. Sesión expirada:* vuelve al acceso **conservando el borrador** para el mismo usuario.
  - *21e. Contraseña temporal:* obliga a cambiarla; al cambiarla se emite una ficha nueva.
  - *21f. El administrador desactiva, desbloquea o restablece una cuenta.*
  - *21g. El administrador genera, retira o revoca la clave de firma de la empresa* (solo desde el propio equipo).
  - *21h. Registra o revoca la clave pública de otra empresa,* con su huella comprobada (§7.3).
  - *21i. Muchos fallos seguidos desde cualquier pestaña:* freno global con espera progresiva (§5.4).
  - *21j. Operación sensible pedida desde otro equipo de la red* (firmar, generar o exportar la clave de firma,
    crear claves de API): se rechaza con «Esta operación solo se hace en el equipo donde está instalado Sílice».
- **Postcondiciones:** sesión vigente con usuario y roles leídos de la base; todo intento y toda acción de
  administración en `evento_acceso`; ningún secreto en claro en la base, en el registro ni en los mensajes.

#### UC‑22 — Entregar el paquete auditado

- **Actor principal:** quien arma. Para firmar hace falta la contraseña de la clave, que conoce **solo** el
  administrador (maestro §4.1, P1, ratificada por Eugenio el 2026‑10‑11): en una empresa pequeña es la misma
  persona con los dos roles, o el administrador la teclea.
- **Precondiciones:** versión guardada y sellada; clave de firma de la empresa activa (si no, 22a); cliente en el
  propio equipo para firmar (22e).
- **Flujo principal**
  1. Quien arma abre la pantalla **Entregar paquete** (sección Trabajo) y elige el proyecto y la
     versión.
  2. El sistema verifica la cadena del proyecto (22c) y muestra el resumen: total, hallazgos por severidad, cadena,
     empresa emisora y anexos que viajarán (espacio, reajuste, control, IA).
  3. El usuario elige, si quiere, el **destinatario** (una empresa registrada o un nombre) y escribe la contraseña
     de la clave.
  4. El sistema genera en memoria `presupuesto.json`, `informe.json`, `cadena.json` y los anexos, el manifiesto con
     su `paquete_id` y su `huella_anexos`, y la firma con separación de dominio (§8.1).
  5. El usuario descarga el `.silice`; el sistema guarda su SHA‑256, su `paquete_id`, la versión y el usuario en
     `evento_acceso`.
- **Flujos alternativos**
  - *22a. Sin clave de empresa:* se ofrece exportar **sin firma**, declarado en el paquete.
  - *22b. Contraseña de la clave errónea:* mensaje, no se escribe nada.
  - *22c. La cadena del proyecto está rota:* se rechaza la entrega y se dice en qué versión.
  - *22d. La versión tiene hallazgos ERROR:* se avisa y se entrega igual (el informe viaja).
  - *22e. Firma pedida desde otro equipo de la red:* se rechaza con el mensaje de 21j; se puede exportar sin firma.
  - *22f. El paquete excedería los límites de §8.4:* se rechaza con el motivo; no se genera un paquete que el
    revisor rechazaría.
- **Postcondiciones:** un `.silice` descargado; su SHA‑256 y su `paquete_id` en `evento_acceso`; la base del caso no
  cambia.

#### UC‑23 — Revisar un paquete o un presupuesto externo

- **Actor principal:** quien revisa. **Secundario:** herramienta externa (23e).
- **Precondiciones:** sesión con rol *revisa*, o clave de API vigente (23e).
- **Flujo principal**
  1. Quien revisa sube el `.silice` (o un Excel con el formato UC‑05, 23d).
  2. El sistema lo abre con límites (§8.4), verifica formato, integridad, autenticidad, cadena y anterioridad, y
     muestra el estado con el banner de versión (§8.3).
  3. El sistema reaudita en memoria con sus propias reglas y los anexos (§9, paso 3).
  4. Muestra la **diferencia entre versiones** y su costo frente a la entrega anterior o frente a su base de precios
     (§9, paso 4).
  5. Muestra quién cambió qué y, si quien revisa es también quien armó (usuario emisor o responsable de algún
     eslabón de la cadena del paquete), lo indica (§9, paso 5).
  6. Quien revisa registra su dictamen; el sistema lo guarda atado al SHA‑256 del archivo y con el estado de
     verificación de ese momento.
- **Flujos alternativos**
  - *23a. Sin firma o empresa no registrada:* **no verificado**, se audita igual.
  - *23b. Alterado (huella o firma no cuadran):* banner rojo, se audita igual para mostrar qué cambió.
  - *23c. El paquete es anterior a uno ya recibido o reescribe su historia* (§6.4).
  - *23d. Presupuesto externo en Excel (formato UC‑05):* solo se reaudita; «no contrastable» lo que no se puede
    verificar.
  - *23e. La herramienta externa manda el presupuesto por la API* y recibe el informe.
  - *23f. Formato o versión del paquete desconocidos:* se rechaza con mensaje.
  - *23g. El destinatario es otra empresa:* aviso ámbar «Este paquete se emitió para *X*».
  - *23h. El mismo archivo ya se recibió (mismo SHA‑256):* se abre el registro existente, no se duplica.
- **Postcondiciones:** `paq_recibido` con el SHA‑256 del archivo, su `paquete_id`, su estado y su cadena;
  `paq_dictamen` si se dictaminó, con quién revisó y si coincide con quien armó; nada escrito en el catálogo ni en las versiones del caso.

**UC existentes que se enmiendan por S3 (Sílice 0.8.0).**

**UC‑05** (el auditor puede auditar en memoria, sin persistir, desde la vista de revisión; la importación
persistente sigue igual); **UC‑14** (la importación del plano corre la auditoría de archivo DXF, el IDS del IFC y las
reglas R15 y R16); **UC‑15** (el responsable es el usuario de la sesión, no una caja de texto); **UC‑12** (los
recorridos se filtran por rol).

#### UC‑24 — Instalar, actualizar y operar Sílice en un equipo

- **Actor principal:** administrador de la instalación (S3). **Secundarios:** quien arma y quien revisa, que solo
  usan el acceso directo o el navegador.
- **Precondiciones:** Windows 10 22H2 u 11, x64; una cuenta de usuario (no hace falta que sea administradora); el
  instalador con su `SHA256SUMS` y la firma de este (§10.4).
- **Flujo principal**
  1. El administrador comprueba la huella del instalador contra `SHA256SUMS` y la firma de `SHA256SUMS` con la clave
     del proyecto (§10.4), ejecuta el asistente y elige los componentes (§7.2).
  2. El asistente copia el programa en `{app}` sin internet, crea los accesos directos y ejecuta
     `operacion migrar`: crea (o respalda y migra) `instalacion.db` y cada caso de `datos\casos\` (§6).
  3. El administrador abre «Sílice»: el lanzador prepara las bases, arranca en `127.0.0.1` y abre el navegador.
     Como no hay usuarios, deja el código de instalación en la carpeta de datos y en la consola.
  4. El administrador crea el primer administrador con ese código (UC‑21 de S3) y entra.
  5. Quien arma (o el administrador) elige un caso de la **lista** de `datos\casos\` o sube uno; si el caso no está
     en `head`, se migra con respaldo previo (§6.4 y §6.6).
  6. Opcional: el administrador activa la red local desde el equipo servidor, eligiendo la interfaz (§8.2), y la
     API (§8.3).
  7. Para actualizar, ejecuta el instalador de la versión siguiente: detiene Sílice, reemplaza el programa,
     respalda y migra las dos bases.
  8. Para parar, cierra la ventana de Sílice o usa «Detener Sílice».
- **Flujos alternativos**
  - *1a. La huella o la firma no coinciden:* no se instala; el manual dice a quién avisar.
  - *2a. Espacio en disco insuficiente:* el asistente lo dice antes de copiar.
  - *2b. Ya hay un Sílice en marcha:* el asistente lo detiene (`PrepareToInstall`) antes de copiar.
  - *3a. Ya hay un Sílice en marcha:* el acceso directo abre el navegador y no arranca otro.
  - *3b. El puerto está ocupado por otro programa:* mensaje con el puerto y cómo cambiarlo.
  - *3c. Base de la 0.5.0 con columnas que no cuadran (anterior a P2 o alterada a mano), no adoptable:* no se toca y
    se explica.
  - *3d. Base de una versión más nueva que el programa (bajó de versión):* no arranca y ofrece restaurar el respaldo
    previo.
  - *3e. La IP de la red local elegida ya no existe (la red cambió):* arranca solo en `127.0.0.1` y lo avisa.
  - *3f. Hay un túnel local conocido en ejecución (`cloudflared`, `ngrok`):* arranca y avisa que el túnel anula el
    filtro de IP y la regla de «solo desde este equipo» (§10.4).
  - *5a. Ruta UNC, absoluta o con `..`:* se rechaza sin crear ningún archivo.
  - *5b. Función de similitud sin su módulo:* la pantalla dice cuál módulo falta (RF‑97 g).
  - *6a. Activar la red local sin poder elevar permisos:* queda apagada y se explica.
  - *7a. Una migración falla:* las bases se restauran del juego de respaldo, Sílice no arranca y explica qué hacer.
  - *7b. Restaurar un juego de respaldo que trae `instalacion.db`:* Sílice lista los eventos de seguridad perdidos y
    exige que el administrador los revise antes de las operaciones sensibles (§6.5).
  - *8a. Desinstalar:* los datos quedan y el asistente dice dónde.
- **Postcondiciones:** programa en `{app}`; datos en `%LOCALAPPDATA%\Silice` con `instalacion.db` y los casos en
  `head` y un juego de respaldo por cada migración; red local y API en el estado configurado (apagadas por defecto);
  ninguna conexión saliente salvo el asistente en modo nube activado por el administrador; tras desinstalar, los
  datos y los respaldos siguen ahí.

> **Enmienda a UC‑12 y UC‑21 (Sílice 1.0.0):** los recorridos de UC‑12 parten del acceso directo, no de la terminal; el primer administrador de UC‑21 se crea con el código de instalación que el arranque deja en la carpeta de datos (spec S5 §4.1 y §8.1).

### 2.3 Características de los usuarios

| Actor | Descripción | UC principales |
|---|---|---|
| Proyectista / estimador | elabora y actualiza presupuestos | UC‑01, 02, 03, 04, 08, 10, 11, 13, 14, 15, 16 |
| Auditor | revisa presupuestos de terceros | UC‑05, 07 |
| Residente de obra | registra rendimientos medidos | UC‑06 |
| Administrador del catálogo | mantiene partidas, insumos y listas de precios | UC‑02, 03 |
| Gerente | decide sobre el presupuesto de un proyecto —no lo edita— y consulta el punto de equilibrio y los totales de la hoja | UC‑16 |
| Usuario nuevo / evaluador | abre la aplicación por primera vez —tribunal, tutor o presupuestista recién llegado— y necesita orientarse sin formación previa | UC‑12 |
| Administrador de la instalación | crea cuentas y les da roles; administra la clave de firma de la empresa, la empresa propia, las empresas registradas, la red local y las claves de la API; rol *administrador* | UC‑21 |
| Quien revisa | recibe el paquete de otra empresa o de otra área (administrador del contrato, cliente, ente contratante, auditor, gerente): lo verifica, lo reaudita, compara y dictamina; rol *revisa* | UC‑23 |
| Herramienta externa | un plugin o programa que llama a la API de Sílice con su **clave de API** y recibe el informe; sin rol | UC‑23 |

### 2.4 Restricciones
- Todo monto y cantidad en `Decimal` (NORMAS.md §2).
- El núcleo no depende de ningún dominio; los dominios entran por `AdaptadorDominio` (NORMAS.md §5).
- Procesamiento sobre IFC (IFC2x3 e IFC 4) y DXF, no sobre formatos nativos de modelado
  (independencia tecnológica). IFC y DXF son entradas de planos (UC‑14, RF‑50 y RF‑51); el DXF
  exige la convención de capas del sistema. No se leen planos en PDF ni escaneados.
- Codificación de partidas COVENIN 2000; estructura de costos según la Convención Colectiva vigente.
- Ejecución local en Windows/Linux con Python ≥ 3.12.

### 2.5 Suposiciones y dependencias
- Disponibilidad de la línea base auditada (existe) y de un modelo IFC de prueba: existe
  `data/samples/tanquilla.ifc`, generado programáticamente por `scripts/generar_tanquilla_ifc.py`, y
  la compuerta G1 se cruzó **con salvedad**: el adaptador civil IFC reproduce exacto el cálculo manual
  contra ese modelo, no contra un export de un modelador BIM
  ([bitácora de F.1](bitacora/2026-08-31-F1-api-3d.md)); falta la prueba con exports de al menos dos
  modeladores (RNF‑09).
- Volumen de registros históricos suficiente para el módulo predictivo (compuerta G2, NORMAS.md §8.1).
- Autorización de uso académico de una base de precios de referencia, o catálogo reducido propio.

### 2.6 Requisitos futuros
Sombra digital (avance real de obra vs curva planificada); multimoneda con factor de actualización;
reconocimiento de planos en PDF o escaneados (la importación de DXF e IFC ya no es futura: UC‑14).

---

## 3. Requisitos específicos

### 3.1 Interfaces externas
- **Usuario:** interfaz web local (React, servida por la API en `/app/`; enmienda del 2026‑10‑21) con una pantalla de Inicio que lleva al usuario por
  recorridos guiados (UC‑12). No todos los casos de uso tienen pantalla: la tabla siguiente declara la
  capa que realiza cada uno (INV‑030). UC‑09 queda vacante (sección 2.2).
- **Software:** API REST (FastAPI) con esquema OpenAPI en `docs/api.json`.

| UC | Interfaz (pantalla del menú) | API REST | Solo biblioteca o script |
|---|---|---|---|
| UC‑01 | «Cargar cómputo» de Archivos y planos (rediseño F4, Tarea 12; antes la pantalla «Elaborar un presupuesto»): extrae, valora con la lista de la carpeta, propone el rendimiento que falta (flujo 3b) y las partidas de los pendientes, y lleva las partidas al borrador de la obra; desde F4 no muestra el plan de trabajo ni el informe ni descarga el Excel de lo elaborado (bajas 15 a 18) y el bloque de cantidades de «Componer una partida»; la interfaz no guarda el presupuesto; desde el sprint final lo guarda la hoja del proyecto (UC‑15) | `POST /proyectos` (paso 1, desde C6: nombre único y no vacío, `descripcion` y `dominio` opcionales, el dominio uno de `Dominio`; 201, o 422 sin crear nada; desde el sprint final la interfaz también crea proyectos, RF‑63), `POST /computos/{dominio}` y `POST /presupuestos` (elabora con el `plan` del proyectista, audita y guarda; sin rendimiento vigente, 409 con la propuesta, flujo 3b); `GET /presupuestos/{codigo}/excel` | — |
| UC‑02 | «Actualizar precios» (al subir el archivo lista los desconocidos y ofrece «Dar de alta», ninguno elegido, flujo 2a; revalora, guarda la versión y ofrece descartarla; avisa aparte de los dados de alta, los ignorados de 2a y los rechazados de 2b) e «Histórico de precios», desde F4 una pestaña de Mercado de la obra (Tarea 13; antes una pantalla suelta) | `POST /listas-precios` (desde C6, el campo repetible `dar_de_alta` con descripciones del archivo, que eligen por identidad normalizada; la respuesta trae `dados_de_alta`, `ignorados` de 2a, `rechazados` de 2b y `desconocidos`, los dos últimos juntos; un alta de algo que no es desconocido del archivo, o dos filas elegidas del mismo insumo con precios distintos, es 422 sin escribir), `POST /presupuestos/{codigo}/actualizacion`, `GET /cambios-precio`; descartar una versión no tiene ruta. Por la API no hay vista previa del flujo 2a: el cliente elige en la misma carga a partir de su archivo y de `GET /insumos`, porque cargar para ver los desconocidos y volver a cargar deja dos listas. El nombre de la lista debe ser único: `…/actualizacion` la busca por nombre | — |
| UC‑03 | «Buscar parecidas» de «Agregar partida» en el Presupuesto de la obra (rediseño F4, Tarea 9; antes la pantalla «Partidas similares», solo lectura); ayuda de similares en «Componer una partida»; propuestas de los pendientes en «Cargar cómputo» (antes «Elaborar un presupuesto») | propuestas de los pendientes en la respuesta de `POST /presupuestos` | — |
| UC‑04 | ninguna | ninguna | `adapters/civil/recalculo.py` (`recalcular`, `emparejar`), ejercido solo por las pruebas |
| UC‑05 | el informe se muestra al elaborar, al componer y al revalorar; no hay pantalla de auditoría de un presupuesto ajeno ni de importación (ruling C6‑3) | `POST /presupuestos/importar` (desde C6, RF‑24: multipart con `archivo` XLSX y `proyecto`; 201; 404 si el proyecto no existe; 422 si el archivo no es un libro legible o está mal formado, con archivo, hoja y fila, si un código de partida ya está en el catálogo, si el código de presupuesto se repite en el proyecto o si la moneda no es la de la lista vigente, comparada exacta; si falla, no deja nada escrito), `GET /presupuestos/{codigo}/informe` y la hoja de auditoría de `…/excel` | — |
| UC‑06 | «Componer una partida» propone el rendimiento del histórico, advierte al apartarse y, desde C6, registra la justificación de la advertencia por rango (flujo 4a); «Cargar cómputo» (antes «Elaborar un presupuesto») lo propone en el flujo 3b de UC‑01; ninguna de las dos registra medidos | `POST /ejecuciones`, `GET /ejecuciones`, `GET /partidas/{codigo}/rendimientos`, `POST /partidas/{codigo}/rendimientos` (desde C6, el campo `justificacion`, flujo 4a: se registra solo con advertencia, ligada al rendimiento de la misma petición; con advertencia y en blanco, 422 sin registrar nada; la respuesta la devuelve y ninguna ruta la lee después) | — |
| UC‑07 | «Componer una partida» contrasta el precio con la estimación por reglas (clase 3 de AACE); para una partida nueva, avisa que el contraste no es posible (flujo 3a); desde C6, «Actualizar precios» incorpora los precios atípicos de la lista nueva al informe de la versión revalorada (paso 5, con su alcance vigente) | `POST /presupuestos/{codigo}/actualizacion` (desde C6, paso 5: los atípicos de la lista nueva entran como `ATIPICO` ADVERTENCIA al informe de la versión nueva, que sirve `GET /presupuestos/{codigo_nuevo}/informe`; con el extra `ml` y al menos 8 variaciones en el histórico) | `scripts/generar_resultados_ml.py` escribe `docs/resultados_ml.md` |
| UC‑08 | «Escenarios de sensibilidad» | `POST /presupuestos/{codigo}/escenarios` | — |
| UC‑10, UC‑11 | «Componer una partida» | ninguna | — |
| UC‑12 | «Inicio» y el marco común de las pantallas (interfaz de React; antes `ui/app.py`) | ninguna | — |
| UC‑13, UC‑15, UC‑16 | «Hoja del proyecto» (pestañas Espacio y metrajes, APU, Presupuesto, Plan y curva, Punto de equilibrio, Precios, Parámetros, Auditoría y Trazabilidad) | ninguna: la API conserva sus rutas | — |
| UC‑17, UC‑18 | páginas «Índices», «Precios de la empresa» y «Reajuste» (Sílice 0.6.0) | ninguna | `adapters/bcv` (importación sin conexión) |
| UC‑14 | herramienta «Importar plano» de la barra superior (RF‑60) | ninguna | — |
- **Archivos de entrada:** IFC (IFC2x3 e IFC 4) y DXF de planos (UC‑14), IFC 4 (dominio civil), CSV de topología (telecom), registro de activos
  (industrial), alcance funcional (sistemas), listas de precios CSV/XLSX y, desde C6, el
  presupuesto de un tercero (UC‑05): un XLSX con las hojas `Datos`, `Presupuesto`, `APU`, `Insumos`
  y `Curva` (opcional), cuyo formato detalla el [manual técnico](manual_tecnico.md); el sistema lo
  valora con su motor sobre los APU del archivo.
- **Archivos de salida:** presupuesto y curva en XLSX, informe de auditoría.

### 3.2 Requisitos funcionales

Cada RF es una afirmación comprobable, con prioridad (Esencial / Deseable / Opcional), el UC que lo
origina, el incremento que lo implementa y un criterio de aceptación.
Numeración: RF‑01 a RF‑03 se conservan como se escribieron en el esqueleto (son los tres requisitos
transversales del núcleo); de RF‑04 en adelante los requisitos van agrupados por caso de uso en orden
ascendente de UC. Los números no se reutilizan: si un RF se retira, su número queda vacante.
**RF‑32 queda vacante**: [PLAN_ASISTENTE.md](../PLAN_ASISTENTE.md) (Sesión A0.1, aún no ejecutada)
lo reserva para UC‑09. Los RF de UC‑10 y UC‑11 (Sesión P0.1 de
[PLAN_PROTOTIPO.md](../PLAN_PROTOTIPO.md)) continuaron en RF‑33, y los de UC‑12 (Sesión U0.1 de
[PLAN_UI.md](../PLAN_UI.md)) en RF‑36. La reserva es **de RF‑32 solamente**: los demás requisitos
de UC‑09 tomarán, al ejecutarse A0.1, la numeración a partir del siguiente al número más alto
asignado (RF‑64 (el siguiente número libre tras RF‑63; la reserva de UC‑09 sigue siendo RF‑32 vacante)). Esta enmienda prevalece sobre la instrucción «numera desde RF‑32» de
[PLAN_ASISTENTE.md](../PLAN_ASISTENTE.md):78‑80, que queda desactualizada hasta que la Sesión A0.1
la corrija.

**Enmienda S4.0 (2026‑10‑11):** la reserva de UC‑09 queda resuelta con RF‑32 y RF‑90 a RF‑95 (maestro §9); RF‑64 pertenece a S1.

| RF | Enunciado | Prioridad | UC | Incremento | Criterio de aceptación |
|---|---|---|---|---|---|
| RF‑01 | El sistema calculará el precio unitario de una partida a partir de su composición y los parámetros de costo según la fórmula de NORMAS.md §4 | Esencial | UC‑01 | I0.3 | Los cinco precios unitarios de la línea base se reproducen con ± 0,01; los materiales no se dividen entre el rendimiento y la administración y la utilidad se aplican en cascada |
| RF‑02 | El sistema generará siempre el informe de auditoría al producir o cargar un presupuesto | Esencial | UC‑05 | I4 | Todo presupuesto elaborado o recargado trae su informe; sobre el presupuesto de prueba se detectan 7 de 7 inconsistencias, y el informe recargado declara los ítems pendientes del documento emitido y, en una versión revalorada, los precios atípicos que declaró su revaloración (UC‑07 5) |
| RF‑03 | Toda cantidad de obra conservará `origen_id`, `origen_tipo` y, si aplica, la regla que la produjo | Esencial | UC‑01, 04 | I0.1 | Ningún `ItemComputo` sin `origen_id`; un ítem de origen REGLA sin expresión se rechaza; los ítems que derivan de una regla llevan su expresión y sus parámetros, y todo hallazgo de partida referencia un origen trazable |
| RF‑04 | El sistema obtendrá las cantidades de obra invocando `AdaptadorDominio.extraer(fuente)`, sin que el núcleo conozca el dominio ni el formato de la fuente | Esencial | UC‑01 | I0.1, I3.1 | Ningún adaptador importa de `core` fuera de `core.contracts`; todo `ItemComputo` extraído trae `origen_id` y `origen_tipo`; el adaptador IFC usa el GlobalId como `origen_id` y reproduce el cálculo manual de la tanquilla (compuerta G1, cruzada con salvedad: sección 2.5) |
| RF‑05 | El sistema persistirá partidas, insumos, composiciones y rendimientos en SQLite; `scripts/seed.py` cargará la línea base en la base de datos, de modo que el presupuesto se reproduzca completo desde ella | Esencial | UC‑01 | I0.4 | Los cinco APU recuperados de la base dan los mismos precios unitarios que el fixture |
| RF‑06 | El sistema construirá el presupuesto asociando cada `ItemComputo` a su `ComposicionAPU`, calculando su `ResultadoAPU` y emitiendo una `PartidaPresupuestada` por ítem, con total por partida y total general | Esencial | UC‑01 | I0.5 | El presupuesto de la línea base corregida se reproduce partida por partida desde el catálogo persistido |
| RF‑07 | El sistema generará la curva de inversión de modo que su acumulado final sea exactamente igual al total del presupuesto | Esencial | UC‑01 | I0.5 | `total_curva == total` sin tolerancia (la curva del caso didáctico de la línea base, [NORMAS.md §1](../NORMAS.md#1-qué-es-este-proyecto), cerraba en 99,30 %) |
| RF‑08 | El sistema exportará presupuesto y curva a XLSX, redondeando a dos decimales solo en la celda presentada y nunca en el cálculo | Deseable | UC‑01 | I0.5 | El libro se escribe completo, con sus cuatro hojas, y sus totales coinciden con los del presupuesto en memoria |
| RF‑09 | El sistema admitirá un dominio nuevo agregando un adaptador bajo `adapters/` que solo importe `core.contracts`, sin modificar `core/` | Esencial | UC‑01 | I5 | `git diff --stat core/` vacío tras I5; ningún adaptador importa de `core` fuera de `core.contracts`, y los adaptadores telecom, industrial y sistemas extraen sus muestras (indicador 4) |
| RF‑10 | El sistema cargará una lista de precios en CSV o XLSX, la validará (columnas, tipos y unidades) e identificará los insumos cuyo precio difiere del vigente y las partidas donde participan | Esencial | UC‑02 | I1 | La lista de prueba identifica exactamente los insumos modificados; los importes se leen como `Decimal` exacto y una fila con unidad no equivalente se rechaza sin detener las demás |
| RF‑11 | El sistema recalculará todos los APU afectados por la lista nueva y producirá una versión nueva del presupuesto sin editar ninguna composición | Esencial | UC‑02 | I1 | Las composiciones quedan idénticas y los precios unitarios cambian solo en las partidas afectadas |
| RF‑12 | El sistema persistirá cada cambio de precio con insumo, precio anterior, precio nuevo, variación porcentual, incidencia por partida y fecha | Esencial | UC‑02 | I1 | Un registro por insumo modificado, con su incidencia por partida, recuperable tras cerrar la sesión |
| RF‑13 | El sistema emitirá un informe comparativo entre la versión anterior y la nueva, por partida y total, en variación absoluta y porcentual | Esencial | UC‑02 | I1 | La suma de las variaciones por partida iguala la variación del total |
| RF‑14 | El sistema reconstruirá cualquier presupuesto con los precios vigentes en la fecha en que fue elaborado | Esencial | UC‑02 | I1 | La reconstrucción a la fecha original es idéntica al presupuesto emitido (RNF‑02) |
| RF‑15 | El sistema devolverá, para una descripción en texto libre, las tres partidas del catálogo más similares con su puntaje de similitud del coseno | Esencial | UC‑03 | I2 | A lo sumo tres propuestas, en orden descendente de puntaje, ninguna bajo `UMBRAL_POR_DEFECTO` |
| RF‑16 | Al aceptar una propuesta, el sistema precargará su composición y su rendimiento, conservando la referencia a la partida de origen y el puntaje que la propuso | Esencial | UC‑03 | I2 | La propuesta aceptada muestra su desglose, su rendimiento, el código de la partida de origen y el puntaje, y la partida nueva se persiste con esa referencia. **Alcance vigente:** la precarga existe; la persistencia de la referencia al origen y al puntaje no existe, y su alcance es la decisión D5 del tutor ([dossier_g0.md](dossier_g0.md#d5-flujo-de-creación-de-partidas-rf16-y-familia)); UC‑10 persiste partidas compuestas, sin esa referencia |
| RF‑17 | El sistema reconocerá al menos el 80 % de las partidas de un presupuesto conocido al normalizar sus descripciones | Esencial | UC‑03 | I2 | ≥ 80 % de la línea base parafraseada reconocida en el primer puesto |
| RF‑18 | El sistema derivará las cantidades del dominio civil de reglas paramétricas declaradas, registrando en cada `ItemComputo` la expresión evaluada y los parámetros usados | Esencial | UC‑04 | I3.2 | Con a = 0,80, h = 0,80, e = 0,10 el concreto da 0,224 m3 y el encofrado 4,48 m2, y ambos ítems traen `regla` y `parametros` |
| RF‑19 | Al modificar un parámetro dimensional o el conteo de elementos, el sistema reevaluará las reglas afectadas y recalculará cantidades, precios y curva sin intervención manual | Esencial | UC‑04 | I3.2 | Cambiar el ancho de la tanquilla altera solo las cantidades que dependen de él, y el recálculo se propaga a precios, curva y auditoría; se cumplen los flujos 1a, 2a y 2b de UC‑04 |
| RF‑20 | El sistema presentará el diferencial entre la versión anterior y la recalculada: cantidad, precio unitario y total por partida | Deseable | UC‑04 | I3.2 | Criterio previsto: la suma de los diferenciales por partida iguala la diferencia de totales. **Alcance vigente: no implementado**, declarado en limitaciones (INV‑011, fase C1 del cierre; decisión del 2026‑09‑23) |
| RF‑21 | El sistema ejecutará las siete reglas R1–R7 sobre cualquier `Presupuesto` y devolverá `Hallazgo` con severidad, descripción, impacto cuantificado y los `origen_id` involucrados | Esencial | UC‑05 | I4 | Cada regla detecta su inconsistencia con hallazgos completos (severidad, descripción, impacto y `origen_id`) y devuelve una lista vacía cuando el presupuesto cumple |
| RF‑22 | El sistema detectará las siete inconsistencias de la línea base sobre el presupuesto de prueba que las reproduce | Esencial | UC‑05 | I4 | 7 de 7 hallazgos sobre el presupuesto de prueba, uno por regla (indicador 1) |
| RF‑23 | El sistema ordenará el informe por severidad descendente y no modificará el presupuesto auditado; una regla que no pueda evaluarse se reportará como hallazgo INFO sin interrumpir a las demás | Esencial | UC‑05 | I4 | El presupuesto auditado es idéntico antes y después, el informe sale ordenado por severidad descendente y una regla sin datos da un hallazgo INFO sin abortar el informe |
| RF‑24 | El sistema importará un presupuesto de un tercero en formato tabular, conservando las unidades originales escritas por su autor, para poder auditarlo | Esencial | UC‑05 | I4 | La unidad escrita por el autor del archivo importado («mts») llega intacta a la regla R3 |
| RF‑25 | El sistema registrará rendimientos medidos con partida, valor, condiciones, fecha y referencia a la ejecución, y rechazará un rendimiento medido sin esa referencia | Esencial | UC‑06 | I6.2 | Un rendimiento medido sin referencia a una `Ejecucion` registrada se rechaza; con ella queda trazado por clave foránea |
| RF‑26 | Al componer un APU, el sistema propondrá el rendimiento del histórico de la partida con su dispersión (número de observaciones, media, mínimo y máximo) | Esencial | UC‑06 | I6.2 | Dispersión con número de observaciones, media, mínimo, máximo y desglose estimado‑medido; la propuesta prefiere el medido más reciente y declara siempre el tipo |
| RF‑27 | El sistema advertirá cuando el rendimiento introducido se aparte del comportamiento observado, sin impedir el registro | Esencial | UC‑06 | I6.1, I6.2 | Desviado → atípico, coherente → no, histórico corto → sin veredicto; un valor fuera del rango observado se registra igual, con la advertencia |
| RF‑28 | El sistema estimará el precio de mercado de una partida con la técnica que corresponda al conteo de registros del dominio y reportará MAPE, RMSE y R² de la técnica empleada | Esencial | UC‑07 | I6.3 | `docs/resultados_ml.md` con MAPE, RMSE, R² y la técnica que dicta el conteo de la compuerta G2 (indicador 5) |
| RF‑29 | El sistema contrastará el precio construido con el estimado, expresará la desviación en porcentaje y marcará como atípicos los precios que se aparten del histórico | Esencial | UC‑07 | I6.1, I6.3 | La desviación se expresa en porcentaje, fuera del rango de la clase 3 de AACE produce un `Hallazgo` ADVERTENCIA, y los precios que se apartan del histórico de variaciones se marcan como atípicos |
| RF‑30 | El sistema generará escenarios variando `ParametrosCosto` o precios de insumos y recalculará el presupuesto completo sin alterar el presupuesto base | Deseable | UC‑08 | F.1 | El presupuesto base y las composiciones quedan intactos, cada partida del escenario coincide con `calcular_apu` (el motor como verdad de terreno), nada se persiste y un parámetro fuera de rango se rechaza (flujo 1a) |
| RF‑31 | El sistema comparará varios escenarios entre sí y con el presupuesto base en una tabla exportable | Opcional | UC‑08 | F.1 | La tabla trae el base y una fila por escenario con total y variación absoluta y porcentual, con detalle por partida, y se exporta; en la interfaz, la página «Escenarios de sensibilidad» |
| RF‑33 | El sistema no persistirá una composición cuyo rendimiento no haya sido declarado explícitamente junto con sus condiciones | Esencial | UC‑10, 11 | P1.2, P2.2 | Sin condiciones del rendimiento, o sin rendimiento, no se persiste nada, ni por los dos caminos del catálogo (cargar y reemplazar) ni desde la pantalla; el botón «Guardar composicion» nace deshabilitado sin condiciones |
| RF‑34 | La modalidad de la mano de obra se declara por línea: jornal o destajo | Esencial | UC‑10, 11 | P1.1, P2.2 | Jornal y destajo conviven en una misma partida, se persisten, se leen y se exportan; una línea sin modalidad es jornal |
| RF‑35 | El precio sugerido desde la referencia de mercado es editable por quien presupuesta | Esencial | UC‑10 | P2.3 | El precio sugerido queda en un campo editable y `core.costing.calcular_apu` refleja el precio editado, no el sugerido |
| RF‑36 | La interfaz abrirá en la pantalla de Inicio, cualquiera que sea el orden del resto del menú | Esencial | UC‑12 | U1 | El Inicio es la página por defecto por identidad, no por posición, y la ruta vacía que Streamlit da a la página por defecto se traduce a `inicio` |
| RF‑37 | Los recorridos guiados se declararán una sola vez, en un módulo sin Streamlit ni base de datos, y el destino de cada paso será la ruta de una página registrada | Esencial | UC‑12 | U1 | Una sola declaración de recorridos, sin Streamlit ni base de datos; todo `paso.pagina` es la ruta de una página visible **para el rol de la sesión**, con y sin modo entrega (S3 filtra los pasos que el rol no ve); desde el sprint final los recorridos incluyen la pantalla «Hoja del proyecto» |
| RF‑38 | El archivo de la base se fijará una vez por sesión y todas las pantallas operarán sobre ese mismo caso; ninguna pantalla distinta del Inicio pedirá la ruta | Esencial | UC‑12 | U1 | Resolución sesión → entorno → constante, `RUTA_BASE_POR_DEFECTO` definida una sola vez en `ui/`, y ninguna página salvo el Inicio pide la ruta |
| RF‑39 | El sistema mostrará en toda pantalla, en solo lectura, el caso abierto y su estado: existencia del archivo, número de partidas, número de insumos y si hay lista de precios vigente | Esencial | UC‑12 | U1 | El estado es correcto sobre una base inexistente, vacía, sembrada e ilegible, sin traza, y el marco lo pinta en cada una de las once pantallas (diez hasta el sprint final, más la «Hoja del proyecto») |
| RF‑40 | Cuando el caso abierto no exista o no contenga partidas, el Inicio lo declarará y ofrecerá cargar el caso de demostración, sin exponer nunca la opción de reiniciar la base | Esencial | UC‑12 | U1 | Estado vacío, siembra, y ningún botón de sembrar con partidas; el literal del flag de reinicio no aparece en ningún archivo de `ui/` |
| RF‑41 | Cada pantalla del recorrido activo mostrará su paso siguiente y la posición del usuario en el recorrido, tomados de la declaración única de recorridos; una pantalla que no pertenezca a ningún recorrido no mostrará ninguno de los dos | Deseable | UC‑12 | U1 | `paso_siguiente` y la posición del recorrido salen de la declaración única; el botón «Siguiente» lleva a su destino y una pantalla fuera del recorrido no lo muestra |
| RF‑42 | El menú presentará cada pantalla con el nombre de su oficio, agrupada en cuatro secciones —Trabajo, Revisión, Investigación y Administración— en el orden del trabajo real, **visibles según el rol de la cuenta** (S3); el código del caso de uso permanecerá visible como subtítulo; desde el sprint final la «Hoja del proyecto» forma parte de la sección Trabajo | Deseable | UC‑12 | U1 | Secciones y orden sin Streamlit, con las once pantallas; ningún título lleva código de UC; el subtítulo «Caso de uso …» aparece en las cinco pantallas que tienen uno |
| RF‑43 | Con el modo entrega activo, ninguna pantalla de Trabajo **que el rol de la cuenta permita** quedará inaccesible | Esencial | UC‑12 | U1 | La sección Trabajo es idéntica con y sin modo entrega, y ningún paso de un recorrido sale de Trabajo; el modo entrega solo oculta Investigación |
| RF‑44 | La hoja de metrajes registrará ambientes, fuentes, puntos, recorridos y orígenes de medida (spec §6.2) | Esencial | UC‑13 | SF1 | Cada tipo de origen exige su referencia (spec §6.3); faltando una, la fila se acepta en la versión y R8 la marca ERROR *La hoja edita orígenes, ambientes, fuentes, puntos y vértices declarados; los circuitos y las sobrescrituras de segmento se conservan pero no se editan.* **Alcance vigente: parcial.** No editable en la hoja (circuitos, sobrescrituras de segmento y orden de la cadena solo se declaran al importar un plano o por la API); limitación vigente. |
| RF‑45 | El sistema propondrá un recorrido para cada punto (spec §6.4) y el usuario lo reemplazará declarando vértices | Esencial | UC‑13 | SF1 | Las longitudes del recorrido propuesto del baño de OF‑001 igualan la memoria de cálculo; un recorrido declarado sustituye al propuesto |
| RF‑46 | La geometría unirá los segmentos coincidentes, partirá los solapes colineales y guardará los segmentos derivados con sobrescritura opcional de diámetro y de empotrado (spec §6.5) | Esencial | UC‑13 | SF1 | Los solapes parciales de la memoria de cálculo dan la longitud unida esperada a ± 0,001 m *La sobrescritura de diámetro y de empotrado se guarda y se aplica.* **Alcance vigente: parcial.** No editable en la hoja (circuitos, sobrescrituras de segmento y orden de la cadena solo se declaran al importar un plano o por la API); limitación vigente. |
| RF‑47 | El sistema aplicará reglas de cantidades de **agua** (agua fría y drenaje), con fuente o supuesto declarado (spec §7.1) | Esencial | UC‑13 | SF1 | Las cantidades del baño de OF‑001 igualan la memoria de cálculo |
| RF‑48 | El sistema aplicará reglas de cantidades de **datos** (spec §7.2) | Esencial | UC‑13 | SF2 | Las cantidades de datos de OF‑001 igualan la memoria de cálculo |
| RF‑49 | El sistema aplicará reglas de cantidades de **electricidad**, con recorrido por circuito y orden de la cadena propuesto por vecino más cercano y editable (spec §7.3) | Esencial | UC‑13 | SF2 | Las cantidades eléctricas de OF‑001 igualan la memoria de cálculo *El orden de la cadena se declara en el modelo y se aplica.* **Alcance vigente: parcial.** No editable en la hoja (circuitos, sobrescrituras de segmento y orden de la cadena solo se declaran al importar un plano o por la API); limitación vigente. |
| RF‑50 | El sistema importará DXF con la convención de capas de spec §6.6.1, se detendrá si falta `$INSUNITS`, emitirá un informe de importación y reimportará por *handle*. La convención admite como atributos opcionales de los bloques de punto `ID`, `CATEGORIA`, `LLAVE`, `SUPERFICIE` y `AMBIENTE` (extensión RS‑16, pendiente de ratificar por Eugenio). Un circuito importado lleva conductores y puntos máximos supuestos y R8 lo advierte hasta que se declaren (RS‑17). La altura pendiente se reconoce por la marca `altura=pendiente` y el alto provisional de 2,5 m: un alto real de 2,5 m con la marca puesta sigue en ADVERTENCIA hasta `cargar_alturas` (falso positivo conocido, RS‑15). Rechaza el archivo de más de 20 MB o con más entidades que el tope (`MAX_ENTIDADES_DXF`) | Deseable | UC‑14 | SF5 | El DXF de OF‑001, con alturas cargadas, da las mismas cantidades derivadas que la hoja manual |
| RF‑51 | El sistema importará espacios, terminales y tableros desde IFC, con informe de importación y reimportación por `GlobalId` | Deseable | UC‑14 | SF5 | El IFC de prueba da las filas esperadas; hereda la salvedad de RNF‑09 si el archivo es programático. **Alcance vigente:** el IFC no trae fuentes ni circuitos, de modo que las filas importadas quedan sin ellos hasta que se declaren; y no infiere el drenaje (RS‑19) |
| RF‑52 | La hoja del proyecto editará las celdas de entrada de spec §9.2 y recalculará y auditará en el borrador sin persistir | Esencial | UC‑15 | SF3 | Una edición cambia totales, curva, PE y columna Estado sin crear versión |
| RF‑53 | Guardar creará una versión nueva con su informe, la instantánea de sus composiciones y de su espacio, y un `RegistroCambio` por celda cambiada; exigirá fuente del cambio y responsable | Esencial | UC‑15 | SF3 | Sin fuente o sin responsable se rechaza; la versión anterior sigue cargando idéntica. **Alcance vigente:** una fuente y un responsable por guardado, no por celda (H‑2); cada `RegistroCambio` hereda los del guardado |
| RF‑54 | Restaurar una versión N creará una versión nueva copia de N, con su `RegistroCambio`; el historial solo crece | Esencial | UC‑15 | SF3 | Tras restaurar, la versión nueva es igual a N y N sigue existiendo |
| RF‑55 | La columna Estado de cada fila mostrará el peor hallazgo que la toca y enlazará a su detalle | Esencial | UC‑15 | SF3 | Un error sembrado en una fila marca esa fila y ninguna otra |
| RF‑56 | Cada precio mostrará lista, referencia, fecha, moneda original y tasa con su fecha; una cotización se registrará con su fuente, con alcance del proyecto, y prevalecerá sobre la lista global para ese insumo hasta que se retire | Esencial | UC‑15, UC‑02, UC‑07 | SF3 | La cotización cambia solo ese insumo en ese proyecto; la versión resultante conserva el plan y la curva; una actualización global posterior por UC‑02 no la pisa |
| RF‑57 | Los parámetros del proyecto serán editables (los de `ParametrosCosto`: FCAS, administración, utilidad y los demás que ya define el contrato), con fuente | Esencial | UC‑15 | SF3 | Cambiar el FCAS recalcula todos los APU de la versión y queda en el registro |
| RF‑58 | El sistema calculará el punto de equilibrio y lo ubicará en la curva, con los casos límite de spec §9.4 | Esencial | UC‑16 | SF3 | TI‑001 da 28 586,76 USD en el Día 6 (literal de la bitácora); cada caso límite da su salida declarada |
| RF‑59 | El sistema exportará la hoja del proyecto a Excel con fórmulas vivas, hojas de la hoja, trazabilidad y auditoría (spec §9.5) | Esencial | UC‑15 | SF3 | Las fórmulas evaluadas dan los totales del sistema dentro de la tolerancia de spec §9.5 |
| RF‑60 | La interfaz tendrá una barra superior con navegación arriba y las herramientas de spec §10 | Esencial | todos | SF4 | AppTest: navegación arriba, modo entrega oculta Investigación, cada herramienta lleva a su acción |
| RF‑61 | El sistema ejecutará las reglas de auditoría R8, R9 y R10 (spec §8.2) | Esencial | UC‑13, UC‑15 | SF1–SF2 | Un error sembrado por condición, con valores frontera, se detecta *Hecho en SF2: R8, R9 y R10 con fronteras exactas; R10 da ADVERTENCIA mientras sus tres límites sean supuestos declarados; el máximo de puntos por circuito, aunque lo declare el usuario, también baja a ADVERTENCIA mientras el límite base sea supuesto. Limitación: R10 evalúa solo tramos de drenaje que declaran su pendiente (el recorrido propuesto de §6.4 no la trae), por lo que esa condición no se dispara con recorridos propuestos.* **Alcance vigente:** R10 no propone pendiente propia; sus tres límites (pendiente mínima, enlace máximo y máximo de puntos por circuito) son supuestos declarados y por eso bajan a ADVERTENCIA (RS‑11) |
| RF‑62 | Los hallazgos de reglas que no están en las siete se conservarán al recargar, revalorar, simular escenarios, importar y en la API (spec §8.4) | Esencial | UC‑05, UC‑15 | SF1 | El informe recargado de una versión con hoja es idéntico al emitido |
| RF‑63 | La interfaz creará proyectos con nombre único y no vacío | Esencial | UC‑01 | SF4 | Nombre vacío o repetido se rechaza con mensaje |
| RF‑64 | La moneda del proyecto (Bs o USD) se elige al crearlo; cambiarla crea una versión nueva **convertida** (motivo `conversion`), con la tasa fechada y su fuente, el bono de alimentación convertido, el plan conservado y un `RegistroCambio` (objeto `moneda`); la versión anterior no cambia | Esencial | UC‑01, UC‑15 | S1‑1 | total convertido = total ÷ tasa (de Bs a USD) o × tasa (de USD a Bs) a ± 0,01 en la presentación, para la clínica y TI‑001; la versión de origen recarga idéntica; sin tasa, sin fecha o sin fuente se rechaza. Desde la 0.7.0: si el proyecto tiene una línea base de control declarada (S2), la conversión la deja **invalidada** y hay que declararla de nuevo sobre la versión convertida (RV‑11; la prueba la escribe S2) |
| RF‑65 | Cada precio tiene moneda original, precio original, fecha, y, si se convirtió, tasa con su fecha y su fuente (§5.1); una versión solo se valora con una lista de **su** moneda | Esencial | UC‑15, UC‑17 | S1‑1 | la pestaña Precios muestra los seis datos por insumo; guardar una versión en Bs con una lista en USD se rechaza; las bases anteriores muestran el origen heredado de la lista |
| RF‑66 | La erosión de cada precio (§5.3) se muestra en Bs y en USD a una fecha de evaluación declarada, por insumo y por versión | Esencial | UC‑15, UC‑17 | S1‑1 | la memoria `s1_conversion.md` (§9.1) se reproduce con 28 dígitos y a ± 0,01 en la presentación |
| RF‑67 | La lista de una empresa es una lista de alcance `empresa`: copia de una lista base declarada con los precios propios (fecha, moneda y fuente por precio), inmutable, fuera de `lista_vigente`, usable para valorar una versión | Esencial | UC‑17 | S1‑3 | `lista_vigente` no la devuelve; un precio propio prevalece sobre el de la base; cada precio dice si es propio o heredado; la lista de una empresa no cambia la valoración de otra ni la de ningún proyecto que no la referencie |
| RF‑68 | Reglas **R11** (precio fuera de rango frente a MaPreX) y **R12** (precio vencido o sin trazabilidad de tasa) con la severidad de §6.3, el impacto en dinero y la fecha de evaluación en cada hallazgo | Esencial | UC‑17, UC‑15 | S1‑3 | conjunto **exacto** de hallazgos de la memoria `s1_precios_empresa.md` (regla, severidad, insumo, impacto a ± 0,01) a la fecha de evaluación que fija la memoria, con sus fronteras exactas (§9.1); reevaluar a otra fecha no reescribe ninguna fila guardada |
| RF‑69 | Importación sin conexión de la tasa (.xls trimestral), el INPC (.xls mensual) y el índice de insumos de la construcción, con validación de formato, fuente y fecha, informe previo, huella SHA‑256 e importaciones idempotentes | Esencial | UC‑17 | S1‑2 | el archivo real versionado de un trimestre da sus N hojas como N valores de compra y de venta del USD, y la primera, la última y una del medio dan los valores **transcritos a mano** en `FUENTE.md` (§9.3; incluye 858,02 / 860,18 Bs con fecha valor 01‑10‑2026); cada caso negativo de la fila RF‑69 de §9.2 se rechaza con su mensaje; reimportar la misma huella no escribe nada |
| RF‑70 | Reajuste por **fórmula escalatoria** (§8.3) con las restricciones del art. 134 de §8.2 («a cotejar») y la cláusula declarada (§8.1) | Esencial | UC‑18 | S1‑4 | la memoria `s1_reajuste.md` (estructura `declarada`) da 15 300,00 Bs en el período del ejemplo; la memoria `s1_reajuste_por_partida.md` (estructura `por_partida`, dos partidas) da K_A = 1,175, K_B = 1,185 y 10 298,34 Bs (§9.1.2); cada frontera de §9.2 da su salida declarada |
| RF‑71 | **Comprobación directa** (con la versión revalorada por UC‑02) lado a lado con la escalatoria, por período y total, en las dos monedas; el estudio se guarda con fuente y responsable y se exporta por `hojas_extra`. Con `ambos`, el monto reconocido es el del mecanismo pagadero de la cláusula, o la escalatoria si no lo declara; el estudio de un mes en curso se guarda «parcial al corte» y se reemplaza al cerrar el mes (§8.5). Desde la 0.7.0, lo ejecutado de cada período sale de las valuaciones registradas no anuladas de S2, citadas, asignadas por su fecha *hasta* (§8.6) | Esencial | UC‑18 | S1‑4 (0.7.0 para el último criterio) | la memoria da 16 000,00 Bs y una diferencia de −700,00 Bs; 18,00 y 18,82 USD a la tasa del ejemplo; la memoria por partida da 11 680,00 Bs y −1 381,66 Bs; el estudio recargado es idéntico al guardado; con la memoria `s1_reajuste.md` y `mecanismo` = `ambos`, el reconocido es 16 000,00 Bs si `mecanismo_pagadero` = `comprobacion` y 15 300,00 Bs (la escalatoria) si la cláusula no lo declara; un estudio guardado antes del cierre de su mes queda «parcial al corte» y el del cierre lo reemplaza sin borrarlo; lo ejecutado por encima de lo presupuestado se guarda con aviso y se reajusta sobre `min(Q, q)` (3f). **Criterio del puente (0.7.0, lo entrega RF‑72 de S2):** una valuación registrada con *hasta* = último día del mes cae en ese período y una con *hasta* = primer día del mes siguiente cae en el siguiente; una anulada no cuenta; el estudio cita el número de cada valuación usada |
| RF‑72 | El sistema registrará la **línea base de control** (versión, perspectiva *costo* o *precio*, fecha desde, fuente, responsable) y su **calendario** (fecha de inicio, días hábiles por período, feriados), y valuaciones con número, período, fecha, inspector y líneas por partida, que **cuentan desde su registro**, sin conformación (RV‑18; S2‑R14); las valuaciones no se editan ni se borran: se anulan con fuente, y la anulación es la única forma de sacarlas del cálculo. Entregará a S1 **lo ejecutado por período** (`ejecutado_por_periodo`, RV‑11): las valuaciones registradas no anuladas, cada una asignada entera al período mensual de la cláusula que contiene su fecha *hasta*, con la cantidad del período y la **cantidad reajustable** `min(Q acumulado al cierre, q) − min(Q acumulado al cierre anterior, q)`, con aviso cuando difieren. Un cambio de moneda del proyecto posterior a la línea base de control la **invalida** | Esencial | UC‑19 | S2‑1 | OB‑S2 se registra completa; editar o borrar una valuación no es posible por ninguna función de `core`; anular deja la anulada en la base y fuera del cálculo; cantidad negativa → `ValueError`; OB‑S2 entrega para noviembre de 2026 A 90 y B 60 (V‑01 y V‑02, registradas); una valuación anulada no entra; con una valuación registrada más de B 150 en noviembre, B entrega cantidad 210, reajustable 200 y el aviso, y R13 da ERROR; una valuación del 2026‑11‑30 al 2026‑12‑04 va entera a diciembre; tras convertir la moneda del proyecto, `instantanea_control` rechaza con «línea base invalidada: declárela de nuevo» |
| RF‑73 | El sistema importará valuaciones y costos reales desde un XLSX con las hojas y columnas de §6.2, con informe de importación; un archivo malformado se rechaza entero | Esencial (decisión H‑D5; cae solo si Eugenio lo acepta, REQ‑21) | UC‑19 | S2‑1 | el XLSX de OB‑S2 da las mismas valuaciones que la entrada a mano; cada malformación de §7.2 (fila RF‑73) da su mensaje sin *traceback* y sin escribir |
| RF‑74 | Al registrar, importar o anular, el sistema ejecutará **R13 y R14** (§3.4) sobre las valuaciones no anuladas y emitirá el informe de control | Esencial | UC‑19 | S2‑1 | la valuación sembrada V‑S de §7.1 da **exactamente** los seis hallazgos de §7.1 (regla, severidad, impacto); cada frontera de §7.3; R13 sobre una valuación de SIS‑001 (presupuesto de sistemas) da su conjunto exacto (ARQ‑H3) |
| RF‑75 | El sistema calculará al corte PV, EV, AC, SV, CV, SPI, CPI, BAC, EAC (dos métodos), VAC y la fecha estimada de término (dos métodos) con las fórmulas de §4.2, en la moneda del proyecto, con las valuaciones registradas no anuladas; los costos reales se convierten con la tasa de su fecha (S1) y, sin tasa aplicable, su AC queda «no disponible» y se declara | Esencial | UC‑20 | S2‑2 | OB‑S2 da los valores de §7.1 a ± 0,01 (montos) y ± 0,0001 (índices); las fechas, exactas; un costo real en Bs con más de 7 días sin tasa: AC, CV, CPI, consumo y EAC «no disponible» con ese costo listado, y PV, EV, SPI iguales a los de §7.1 (REQ‑25) |
| RF‑76 | El sistema hará la **separación del desvío de control** en **plazo** (SV), **precio** y **consumo** (§4.3; término cruzado en el consumo), con el método y la fuente del precio del corte (S1), y la identidad CV = precio + consumo será **exacta**. Es distinta de la «diferencia entre versiones» de S3 (RV‑10) | Esencial | UC‑20 | S2‑2 | OB‑S2: precio −60,00, consumo −20,00, CV −80,00; la identidad con `Decimal` da diferencia cero en OB‑S2 y en el generador de RNF‑15 |
| RF‑77 | Al registrar o anular una valuación, el sistema evaluará las **alertas** AL‑1 a AL‑6 con sus umbrales declarados (§4.5) y **reproyectará** plan, término, costo final y PE (§4.4, §4.7), sin que se pida | Esencial | UC‑19, UC‑20 | S2‑2 | OB‑S2: las alertas exactas de §7.1 en sus dos escenarios (sin reajuste y con el reajuste reconocido); término reproyectado 2026‑12‑02; plan reproyectado de §7.1; cada frontera de umbral de §7.3 |
| RF‑78 | A pedido, el sistema calculará las opciones **más cuadrillas, horas extra, partidas en paralelo y aceptar el retraso** (§4.6) desde el rendimiento y la cuadrilla del APU de cada partida, con su término, costo directo adicional, costo indirecto, EAC y PE, y la lista de supuestos usados con su naturaleza (fuente o supuesto declarado) | Esencial | UC‑20 | S2‑3 | OB‑S2: los cuatro resultados de §7.1 con el PE' de sus dos escenarios; horas extra nunca superan los límites de la LOTTT (§4.6.2); cada supuesto aparece en la salida; una partida de TI‑001 y una de SIS‑001 sin mano de obra a jornal (§4.6) dan «no aplica» tipado en cuadrillas y horas extra, sin división entre cero (ARQ‑H3) |
| RF‑79 | Elegir una opción creará una **versión nueva** (motivo `recuperacion`) con el plan de la opción, su curva y su informe, un `RegistroCambio` por fracción del plan que cambió y una `DecisionRecuperacion` con la foto de indicadores, opción y supuestos; fuente y responsable obligatorios; la línea base no cambia | Esencial | UC‑20 | S2‑3 | tras elegir «más cuadrillas» en OB‑S2: R2 y R7 sin hallazgos, la curva cierra en el total, los registros de §7.1, la decisión recarga idéntica y el SPI al mismo corte sigue en 0,80 |
| RF‑96 | **Migraciones con respaldo y vuelta atrás, en dos bases.** El esquema se versiona con Alembic en dos destinos, cada uno con su `alembic_version` y su lista `METADATAS` explícita: la **instalación** (`seguridad`) y el **caso** (`core.models`, `METADATA_ESPACIO`, `paquete`, `asistente`). La revisión base del caso es el esquema de la 0.5.0 y cada cambio posterior trae su revisión, desde la 0.6.0. Antes de aplicar cualquier revisión pendiente se respaldan **juntas** la instalación y los casos que se migran, en un juego con una sola ficha; si la migración falla, la base no queda modificada. Las bases de la 0.5.0 se adoptan. Un caso se abre solo con `preparar_base` y desde `datos\casos\`. *Enmienda del 2026-11-28 (rama `feature/front-b1`):* una base nueva se migra a `head` en un archivo aparte de su misma carpeta (`<nombre>.<azar>.naciendo`, que la lista de casos no ve) y se publica de una vez al terminar sin pisar otra (`publicar_sin_pisar`), así que quien lee la ruta a la vez la ve inexistente o entera, nunca a medio migrar; dos peticiones a la vez la crean una sola vez (cerrojo `_naciendo` en `_clasificar_y_crear`: la segunda espera y la encuentra al día); si crearla falla no queda nada en la carpeta, y una base que ya existe sigue el camino de siempre (código: `operacion/base_datos.py`, `_crear`, `publicar_sin_pisar`, `_clasificar_y_crear`, `SUFIJO_NACIMIENTO`; pruebas: `tests/integration/test_preparar_base.py`, `test_una_base_nueva_nunca_se_ve_a_medio_migrar`, `test_un_archivo_vacio_tampoco_se_ve_a_medio_migrar`, `test_si_crear_falla_no_queda_nada_en_la_carpeta`, `test_dos_peticiones_a_la_vez_crean_la_base_una_sola_vez`, `test_una_base_al_dia_no_se_vuelve_a_crear`) | Esencial | UC‑24 (S5‑0) | S5‑1 (0.6.0) | (a) una base vacía, una base de la 0.5.0 sin `alembic_version` y la base de prueba de cada versión 0.6.0…0.9.0 (generada en su compuerta con el código de su etiqueta) llegan a `head` y sus presupuestos recargan con el total literal, la huella del informe y las filas por tabla de su ficha; lo mismo para `instalacion.db` desde la 0.8.0; (b) cada base del juego de respaldo pasa `PRAGMA integrity_check` y su huella está en la ficha; (c) con un fallo inyectado en una revisión, la huella SHA‑256 de cada base tras el intento es igual a la de antes; (d) una base con revisión desconocida o no adoptable no se modifica (huella igual) y el mensaje dice qué hacer; (e) una ruta UNC, absoluta o con `..` se rechaza sin crear archivo, y `estado_caso` no emite DDL; (f) restaurar un juego con `instalacion.db` lista los eventos de seguridad perdidos y deja pendiente la revisión del administrador |
| RF‑97 | **Instalador para Windows.** Un `Silice-<versión>.exe` (básico) y un `Silice-<versión>-completo.exe` (con el módulo de similitud) instalan sin internet ni permisos de administrador: Python autónomo, dependencias y código según el manifiesto; crean el acceso directo «Sílice» que arranca y abre el navegador y «Detener Sílice»; la actualización detiene Sílice, reemplaza el programa y migra con respaldo; la desinstalación borra el programa y **conserva los datos** | Esencial (básico); Deseable (completo) | UC‑24 | S5‑3 (1.0.0) | prueba de humo de §11.2: (a) instalación silenciosa en una ruta con espacios y acentos; (b) salud `200` ≤ 60 s; (c) solo `127.0.0.1` escuchando y nada en `0.0.0.0` ni en `::`; (d) nada escrito en la carpeta del programa (inventario igual antes y después); (e) actualización con un juego de respaldo y las dos bases en `head`; (f) desinstalación sin carpeta de programa y con la carpeta de datos intacta; (g) sin el módulo de similitud, la pantalla de similares lo dice con su nombre; (h) `{app}\codigo` contiene exactamente lo del manifiesto: ni `tests/fixtures/` completo ni carpeta `ui/` ni `.streamlit/` |
| RF‑98 | **Operación segura por defecto.** Arranque y parada con una sola instancia; red local **apagada**, activable solo desde el equipo servidor con elevación, escuchando en la **IP explícita** de la interfaz elegida (nunca `0.0.0.0`) con regla de cortafuegos limitada a esa IP, a la subred local y al perfil Privado; API **apagada**, en la misma dirección, con clave en **todas** sus rutas salvo `/salud`, `TrustedHostMiddleware` y filtro de redes privadas (defensa adicional; el control es la clave); las operaciones sensibles solo desde el propio equipo y el aviso «sin cifrar» en la pantalla de acceso para clientes remotos (§8.2); registro de errores rotativo **sin secretos**; **ninguna conexión saliente salvo el asistente en modo nube activado por el administrador** (excepción de RNF‑08) | Esencial | UC‑24 | S5‑2 (1.0.0) | pruebas de §12: configuración por defecto; ninguna configuración produce `0.0.0.0` en la orden de Uvicorn (antes, también la de Streamlit); con la API activa, `401` sin clave en cada ruta del esquema, `403` desde una IP pública simulada y `400` con un `Host` ajeno; una operación sensible pedida desde una IP remota se rechaza; un registro con secretos sembrados no contiene ninguno; prueba de humo **con el asistente apagado**: **0** conexiones salientes desde el arranque hasta la parada (cortafuegos de salida, muestreo de conexiones, proxy testigo y navegador sin interfaz, §11.2) |
| RF‑99 | **Versión y registro de cambios.** Una sola fuente de la versión (`pyproject.toml`); la API, la pantalla «Acerca de» y el instalador la leen de ahí; «Acerca de» muestra además las revisiones de los dos esquemas, la carpeta de datos y los módulos instalados; `CHANGELOG.md` con una sección por versión; una etiqueta anotada por versión | Esencial | UC‑24 | S5‑0, S5‑2, S5‑4 (1.0.0) | `scripts/meta_silice.py --version <x>` (RV‑17): versión de `pyproject` = la de la API = la del instalador; sección del `CHANGELOG` para la versión en curso con fecha; en un *push* de etiqueta, la etiqueta (`v` + SemVer) coincide con `pyproject` normalizado (PEP 440) o la CI falla |
| RF‑80 | Cuentas locales con roles *arma*, *revisa* y *administrador de la instalación* (uno o varios por cuenta) y la matriz de §5.1; contraseñas con Argon2; el primer administrador se crea solo con el **código de instalación** de un solo uso, de al menos 100 bits | Esencial | UC‑21 | S3‑1 | sin código o con código usado se rechaza; el código tiene 20 caracteres base32; ninguna contraseña aparece en la base, en el registro de accesos ni en los mensajes; cada página y cada acción de la matriz rechaza un rol que no le corresponde aunque se llegue por URL |
| RF‑81 | Sesión propia (cookie de `/v1/sesion` de la API; antes, sesión de Streamlit): expira por inactividad (30 min) y por antigüedad (12 h); ficha nueva al entrar y al cambiar la contraseña; todas las sesiones de una cuenta se cierran al restablecerla, desactivarla o cambiar sus roles; roles leídos de la base en cada petición; bloqueo tras 5 intentos fallidos seguidos durante 15 min, con el mismo contador y mensaje para usuarios inexistentes; freno global con espera progresiva; cierre de sesión; varios usuarios a la vez sin mezclar estado | Esencial | UC‑21 | S3‑1 | reloj inyectado: 29:59 sigue, 30:00 expira; 4 fallos no bloquean, el 5.º sí, con un login existente y con uno inexistente; cambiar los roles en la base cambia el menú en la petición siguiente; dos sesiones de la API con usuarios distintos no comparten borrador ni caso; prueba de concurrencia de §13.4 |
| RF‑82 | El responsable de todo `RegistroCambio`, de todo eslabón y de **todo campo `responsable`** de las tablas de S1 y S2 (`importacion_indice`, `moneda_proyecto`, `clausula_reajuste`, `estudio_reajuste`, `linea_base_control`, `valuacion`, `anulacion_valuacion`, `costo_real`, `decision_recuperacion`) es el **usuario autenticado**, congelado como `Nombre <login>` en el momento del cambio; la caja «Responsable» desaparece de la hoja y de las pantallas de S1 y S2 | Esencial | UC‑15, UC‑21 | S3‑1 | guardar, restaurar, cotizar, convertir, decidir una recuperación, crear la primera versión, asegurar la instantánea, importar índices, registrar valuaciones, anulaciones y costos reales registran al usuario de la sesión; una prueba recorre los metadatos y lista **toda** columna `responsable`: cada una tiene su prueba, y una columna nueva sin prueba hace fallar la lista; ningún camino de `ui/` pasa `"sistema"`; desactivar una cuenta no cambia sus registros |
| RF‑83 | Registro encadenado: cada versión nueva, que nace en el embudo `guardar_presupuesto`, se sella **al confirmar la transacción que la crea** (evento `before_commit`, §6.2) y en esa misma transacción, con un eslabón SHA‑256 que encadena su contenido, sus `RegistroCambio`, sus anexos y el eslabón anterior (§6); el sellado es una invariante de **todo** `MOTIVOS_VERSION` (incluidos `conversion` de S1 y `recuperacion` de S2) y del motivo vacío (versión sin origen); las versiones anteriores se sellan una vez de forma **retroactiva** y declarada; el sistema verifica la cadena | Esencial | UC‑15, UC‑22 | S3‑2 | una prueba recorre la tupla `MOTIVOS_VERSION` y el motivo vacío, y crea una versión de cada uno; otra enumera a **todos** los llamadores del embudo (§1.2) y falla si aparece uno nuevo sin prueba; cambiar un byte de una partida, de un registro, de un anexo o de un eslabón en la base rompe la cadena **en esa versión** y lo dice; una versión posterior al génesis sin eslabón es un error de cadena; confirmar una versión sin usuario se rechaza; guardar y recargar no cambia ninguna huella |
| RF‑84 | Clave de firma de la empresa Ed25519 generada en el equipo, con la privada **cifrada con su propia contraseña** por `seguridad/secretos.py` (Argon2id → AES‑GCM, maestro §4.4); huella corta legible (§7.2); registro de claves públicas de otras empresas con la comprobación de su huella; retiro (se destruye la privada) y revocación; separación de dominio en todo lo que se firma | Esencial | UC‑21 | S3‑3 | la privada nunca aparece sin cifrar en disco ni en el paquete; contraseña de clave errónea da `InvalidTag` y un mensaje sin traza; una contraseña de la lista corta de comunes se rechaza; la huella es la misma en las dos instalaciones; al retirar, la privada deja de existir en la base; una clave revocada deja de verificar |
| RF‑85 | Exportar el paquete auditado (§8): documento canónico (con moneda del proyecto y `precio_origen`), informe, cadena, anexos (`espacio`, `reajuste`, `control`, `ia`), manifiesto con `paquete_id`, `destinatario` opcional y `huella_anexos`, y firma; **sin Excel**; el emisor guarda el SHA‑256 de cada paquete exportado; firmar solo desde el propio equipo | Esencial | UC‑22 | S3‑3 | el paquete exportado se verifica como «Verificado» en otra base con la clave registrada; sin clave se exporta «sin firma» y así se declara; la cadena rota impide exportar; el SHA‑256 del archivo descargado está en `evento_acceso`; una firma pedida desde una IP que no es de bucle local se rechaza |
| RF‑86 | Importar y verificar un paquete: límites leídos con tope (§8.4), integridad (huellas del manifiesto), autenticidad (firma de una empresa registrada y no revocada, con separación de dominio), cadena, posición respecto de paquetes ya recibidos y banner de versión; **siempre** se reaudita con las reglas propias | Esencial | UC‑23 | S3‑4 | cada caso de §13.3 da su estado declarado, con las fronteras exactas de §8.4; un paquete no verificado se audita igual; ninguna entrada del ZIP sale de su carpeta ni excede los límites; el banner dice la versión y la última recibida |
| RF‑87 | Vista de revisión: estado de verificación, reauditoría con los anexos (R11–R14 recomputadas, R12 a la fecha de emisión), **diferencia entre versiones** y su costo (desvío por cantidad y por precio) frente a la entrega anterior y frente a la base de precios del revisor, Excel regenerado desde `presupuesto.json`, dictamen atado al SHA‑256 del archivo y aviso cuando quien revisa es quien armó (maestro §4.1, P2) | Esencial | UC‑23 | S3‑4 | con el par de presupuestos de la memoria de diferencias (§13.1) la vista da los montos de la memoria; R11–R14 del paquete de prueba dan el conjunto exacto de su memoria; el dictamen queda con usuario, fecha, SHA‑256 del archivo, estado de verificación y `revisor_armo`; con un paquete de la empresa propia, un revisor que es el usuario emisor o el `usuario` de un eslabón ve el aviso y su dictamen queda con `revisor_armo` = sí; otro revisor de la misma empresa, o un paquete de una empresa ajena, no lo ve |
| RF‑88 | APU de otras herramientas: Excel con el formato UC‑05 (plantilla descargable) auditado en memoria desde la vista de revisión, y ruta `POST /v1/auditorias` con **clave de API** que recibe el documento canónico (§6.1) y devuelve el informe; cuerpo limitado por un middleware; `TrustedHostMiddleware` | Esencial | UC‑23, UC‑05 | S3‑4 | Excel con partidas del catálogo se audita sin el rechazo de `importacion.py:208`; sin clave o con clave revocada, 401 sin auditar; cuerpo de 20 MiB pasa y de 20 MiB + 1 B da 413 sin leerlo entero; con clave, el informe coincide con el de la vista |
| RF‑89 | Auditoría de planos: auditoría de archivo DXF, requisitos IDS del IFC con `ifctester`, R15 (coherencia geométrica, `shapely`, severidad por condición), R16 (contraste entre dos fuentes, con el costo de la diferencia) y evaluación por **errores sembrados** con el protocolo de §13.5 | Esencial | UC‑14 | S3‑5 | cada error del catálogo sembrado se detecta con la regla o el ítem de informe declarados; cada fila de R15 y R16 cumple sus fronteras (§11.3, §11.4); OF‑001 limpio da el conjunto exacto escrito en S3‑0; la tasa de detección y las falsas alarmas cumplen la meta del protocolo: 100 % de lo detectable y 0 falsas alarmas (ratificada por Eugenio el 2026‑10‑11, pregunta P8 del maestro §10.3) |
| RF‑100 | Anomalías en variaciones de precio: sobre la serie fechada de precios de un insumo (listas de la empresa de S1, RF‑67, y listas MaPreX, cada precio con su fecha), llevada a USD con la tasa de cada precio (RF‑65) y reducida a variaciones entre puntos consecutivos, el sistema marca las variaciones atípicas como **ADVERTENCIA** (`CODIGO_ATIPICO`), **nunca ERROR**, reutilizando el detector existente `ml.anomaly.precios_atipicos` (Isolation Forest, `SEMILLA` = 42, `UMBRAL_ATIPICO` = −0,05, se abstiene con menos de `MINIMO_OBSERVACIONES` = 8 variaciones) | Deseable | UC‑17, UC‑23 | S3‑6 (construido en Sílice 1.1.0, ruta sesión 1) | serie sembrada de 10 precios (9 variaciones) con **un** atípico sembrado → el conjunto exacto de hallazgos es ese único punto, con severidad ADVERTENCIA; serie de 10 precios **sin** atípico → conjunto vacío; serie de 8 precios (7 variaciones) → abstención (vacío); ningún hallazgo de RF‑100 es ERROR ni bloquea guardar, exportar o firmar; sin el extra `ml` no hay hallazgo ni traza |
| RF‑32 | El asistente recibe un pedido en lenguaje natural sobre el proyecto abierto y responde **solo con propuestas** sobre el borrador de la hoja, mediante las herramientas de §6 | Esencial | UC‑09 | S4.2 (Sílice 0.9.0) | con el proveedor guionado (§10.1), un pedido produce propuestas pendientes y **ningún cambio** en el borrador hasta que el usuario acepta |
| RF‑90 | Una interfaz común de proveedor (`ProveedorIA`, §5.3) con dos implementaciones, Claude (API de Anthropic, uso de herramientas) y un modelo local por Ollama; elección por instalación y por sesión; si el proveedor elegido no está disponible, se ofrece el otro sin cambiar de proveedor a mitad de una sesión | Esencial | UC‑09 | S4.2 (Sílice 0.9.0) | **(a)** la interfaz común y el adaptador de Claude pasan las pruebas de contrato sobre respuestas grabadas; **(b)** el adaptador local pasa las **mismas** pruebas de contrato y, sin conexión, se ofrece el local (9a). Si la prueba exploratoria de S4.0 (§8.6) declara el modo local «solo para pruebas» o el orden de caída (§11) lo retira, (b) se enmienda con ruling registrado; no se da por cumplido en silencio. **Enmienda 1.1.0:** (b) queda **diferido** por decisión de Eugenio (RS-8, 2026-10-18: modo local en pausa) |
| RF‑91 | Cada llamada del modelo se valida antes de tocar el borrador: esquema Pydantic estricto, validación semántica y construcción del modelo espacial (§7); todo dato numérico de entrada trae **cita literal** del pedido o **supuesto declarado**; no existe campo de precio, total ni cantidad derivada | Esencial | UC‑09 | S4.1 (Sílice 0.9.0) | cada causa de rechazo de §7.4 tiene su prueba con el caso frontera; un número sin cita no entra |
| RF‑92 | Las propuestas quedan pendientes, el usuario las acepta, edita o rechaza una por una, y las aceptadas entran al borrador con **origen «propuesta de IA»**; el borrador se audita siempre con R1–R7 y las reglas externas que la tabla del maestro asigna a la hoja (RV‑9); guardar exige fuente y responsable humano | Esencial | UC‑09, UC‑15 | S4.1, S4.3 (Sílice 0.9.0) | una propuesta rechazada deja el borrador igual (comparación exacta); una aceptada aparece con su origen en la hoja, en el Estado y en el Excel; la versión guardada lleva el `RegistroCambio` con la fuente de la sesión |
| RF‑93 | Registro de cada sesión del asistente (`ia_*`): pedido, turnos, llamadas con su resultado de validación, decisiones del usuario, proveedor, modelo que respondió, uso de tokens y costo estimado | Esencial | UC‑09 | S4.2 (Sílice 0.9.0) | una sesión guionada deja exactamente las filas esperadas, en orden; la clave de IA de la empresa nunca aparece (RNF‑18) |
| RF‑94 | Privacidad y costo: vista previa de lo que se enviará, minimización (§8.1), modo local sin envío fuera del equipo, clave de IA de cada empresa protegida (§8.3), defensas ante texto ajeno (§8.7) y **tope de costo por sesión** (§8.4) | Esencial | UC‑09 | S4.2, S4.3 (Sílice 0.9.0) | la instantánea de lo enviado para el borrador de prueba coincide con la lista blanca de §8.1; con el proveedor guionado y precios de prueba, la sesión se detiene (9f) en el turno exacto en que el costo acumulado alcanza el tope, calculado a mano, y conserva las propuestas válidas; RNF‑18 |
| RF‑95 | El experimento de §9: banco de tareas de referencia congelado, corrida reproducible con los dos proveedores y cálculo de las métricas, que genera `docs/resultados_asistente.md` | Esencial | — (tesis, OE‑H2) | S4.0, S4.4 (Sílice 0.9.0) | el script de métricas, con corridas de prueba hechas a mano, da las cifras calculadas a mano (oráculo independiente, §10.1). **Enmienda 1.1.0:** cumplido en parte (ver la enmienda 1.1.0) |

Los criterios de esta tabla son afirmaciones comprobables y no llevan estado. **La prueba que
demuestra cada criterio y su estado (verde, parcial, sin prueba o no implementado) viven una sola vez,
en [plan_pruebas.md §8](plan_pruebas.md#8-especificación-de-casos-trazabilidad-rf--prueba), y la prueba
o el caso manual de cada paso de cada caso de uso, en su §8.1** (INV‑032; la regla de fuentes únicas
es [metodologia.md §5](metodologia.md#5-dry)). Solo RF‑16 y RF‑20 declaran aquí su
**alcance vigente**, porque su criterio no se cumple entero; en los dos lo fija una decisión
registrada (D5 y la limitación de C1). RF‑21 lo declaró hasta la fase C5, en que la prueba que le
faltaba entró con INV‑092, y RF‑24 hasta la fase C6, en que la importación del archivo de un
tercero entró con INV‑076 (`POST /presupuestos/importar`, UC‑05 1 y 2).

Cobertura por caso de uso (mínimos exigidos por el criterio de cierre entre paréntesis):

| UC | RF | Cantidad |
|---|---|---|
| UC‑01 | RF‑01, RF‑03, RF‑04, RF‑05, RF‑06, RF‑07, RF‑08, RF‑09 | 8 (≥ 4) |
| UC‑02 | RF‑10, RF‑11, RF‑12, RF‑13, RF‑14 | 5 (≥ 4) |
| UC‑03 | RF‑15, RF‑16, RF‑17 | 3 (≥ 2) |
| UC‑04 | RF‑03, RF‑18, RF‑19, RF‑20 | 4 (≥ 3) |
| UC‑05 | RF‑02, RF‑21, RF‑22, RF‑23, RF‑24 | 5 (≥ 3) |
| UC‑06 | RF‑25, RF‑26, RF‑27 | 3 (≥ 3) |
| UC‑07 | RF‑28, RF‑29 | 2 (≥ 2) |
| UC‑08 | RF‑30, RF‑31 | 2 (≥ 2) |
| UC‑10 | RF‑33, RF‑34, RF‑35 | 3 (sin mínimo declarado; UC nuevo, Sesión P0.1) |
| UC‑11 | RF‑33, RF‑34 | 2 (sin mínimo declarado; UC nuevo, Sesión P0.1) |
| UC‑12 | RF‑36, RF‑37, RF‑38, RF‑39, RF‑40, RF‑41, RF‑42, RF‑43 | 8 (sin mínimo declarado; UC nuevo, Sesión U0.1) |
| UC‑13 | RF‑44, RF‑45, RF‑46, RF‑47, RF‑48, RF‑49, RF‑61 | 7 (sin mínimo declarado; UC nuevo, Sesión SF0) |
| UC‑14 | RF‑50, RF‑51 | 2 (sin mínimo declarado; UC nuevo, Sesión SF0) |
| UC‑15 | RF‑52, RF‑53, RF‑54, RF‑55, RF‑56, RF‑57, RF‑59, RF‑61, RF‑62 | 9 (sin mínimo declarado; UC nuevo, Sesión SF0) |
| UC‑16 | RF‑58 | 1 (sin mínimo declarado; UC nuevo, Sesión SF0) |
| UC‑17 | RF‑65, RF‑66, RF‑67, RF‑68, RF‑69 | S1 (Sílice 0.6.0; la meta cuenta) |
| UC‑18 | RF‑70, RF‑71 | S1 (Sílice 0.6.0; la meta cuenta) |
| UC‑19 | RF‑72, RF‑73, RF‑74, RF‑77 | S2 (Sílice 0.7.0; la meta cuenta) |
| UC‑20 | RF‑75, RF‑76, RF‑77, RF‑78, RF‑79 | S2 (Sílice 0.7.0; la meta cuenta) |
| UC‑21 | Iniciar sesión y administrar cuentas y claves | S3‑0 (declarado), S3‑1, S3‑3 |
| UC‑22 | Entregar el paquete auditado | S3‑0 (declarado), S3‑3 |
| UC‑23 | Revisar un paquete o un presupuesto externo | S3‑0 (declarado), S3‑4 |
| UC‑09 | RF‑32, RF‑90, RF‑91, RF‑92, RF‑93, RF‑94, RF‑95 | S4 (Sílice 0.9.0; la meta cuenta) |
| Transversales | RF‑60 (todos los UC); RF‑63 y RF‑64 (UC‑01); RF‑64, RF‑65, RF‑66 y RF‑68 (también UC‑15); RF‑62 (también UC‑05); RF‑56 (también UC‑02 y UC‑07) | — |
| **Total** | RF‑01 … RF‑31, RF‑33 … RF‑63 y, desde Sílice 0.6.0, RF‑64 … RF‑71 y RF‑96 y, desde Sílice 0.7.0, RF‑72 … RF‑79 (RF‑32 vacante — reservado a UC‑09; RF‑03 traza a dos UC; RF‑33 y RF‑34 trazan a UC‑10 y UC‑11; RF‑56, RF‑61 y RF‑62 trazan a más de un UC) | **62** hasta el sprint final; desde Sílice 0.6.0 los cuenta la meta |

### 3.3 Requisitos no funcionales (ISO/IEC 25010)

| Característica | RNF | Métrica | Meta |
|---|---|---|---|
| Adecuación funcional | RNF‑01 exactitud del presupuesto frente a la línea base corregida | desviación % | dentro de clase 3 AACE |
| Fiabilidad | RNF‑02 reproducibilidad: el mismo presupuesto se reconstruye a la fecha de su lista de precios | comparación exacta | 100 % |
| Eficiencia de desempeño | RNF‑03 tiempo de recálculo masivo tras cambiar la lista de precios, medido en el equipo de desarrollo con SQLite local y sin exportación | segundos para N partidas | < 5 s con N ≤ 100 partidas |
| Usabilidad | RNF‑04 el informe de auditoría se entiende sin formación previa | juicio de expertos (Likert) | ≥ 4/5 |
| Mantenibilidad | RNF‑05 agregar un dominio no modifica `core/` | `git diff --stat core/`, `test_arquitectura.py` | vacío / verde |
| Mantenibilidad | RNF‑06 cobertura de pruebas del núcleo | pytest‑cov | ≥ 80 % |
| Portabilidad | RNF‑07 instalación con `uv sync` en Windows y Linux. Desde la 1.0.0 el camino de usuario es el instalador de Windows (RF‑97); `uv sync` sigue siendo el camino de desarrollo y el de Linux. | pasos manuales | 0 |
| Seguridad | RNF‑08 ejecución local: el sistema funciona sin conexión a internet; sus únicas credenciales son las cuentas locales de la instalación (S3), que no dependen de ningún servicio externo; los datos residen en archivos SQLite del equipo servidor (la base de la instalación y las de los casos). | credenciales versionadas, 0; conexiones fuera del equipo durante la operación, 0, con dos excepciones declaradas: (1) en el camino de desarrollo, la descarga inicial del modelo de `sentence-transformers` (I2), que se cachea localmente (el instalador completo lo trae incluido y corre con `HF_HUB_OFFLINE=1`); (2) el asistente de IA en modo nube, apagado por defecto, que solo activa el administrador de la instalación al registrar la clave de IA de la empresa y que envía al proveedor solo lo de la lista blanca de S4. La excepción de three.js se retiró: primero se sirvió desde el propio sistema y, desde el 2026-10-19, el Visor 3D que lo usaba ya no existe (retirado 2026-10-19, decisión de Eugenio; el retiro es definitivo desde el 2026‑10‑21, ver la enmienda de retiro al final; pendiente de avisar al tutor por escrito). | 0 y 0, con dos excepciones declaradas |
| Compatibilidad | RNF‑09 entrada IFC 4 de cualquier modelador | archivos de ≥ 2 herramientas (p. ej. Revit y Bonsai) | cantidades extraídas iguales al cálculo manual en ambos; la compuerta G1 (I3.1) se cruzó con salvedad sobre un modelo generado programáticamente (sección 2.5); faltan los exports de dos modeladores, y la alternativa declarada es la entrada tabular |
| Usabilidad | RNF‑10 capacidad de aprendizaje de la interfaz: una persona que nunca vio la aplicación llega sola del Inicio a un presupuesto en Excel con su hoja de auditoría | caso con persona CP‑07 ([guion_prueba_arenia.md](guion_prueba_arenia.md)) y bloque B del anexo A de [dossier_g0.md](dossier_g0.md) | en cada uno de los dos escenarios de CP‑07 (CP‑07 pasa solo si pasan ambos): sin ayuda, ≤ 20 min, bloque B ≥ 4,0 y ningún ítem < 3 |
| Eficiencia de desempeño | RNF‑11 en `aplicacion.hoja`, sin interfaz, desde aplicar una edición hasta tener presupuesto, informe y punto de equilibrio (sin persistir) para un proyecto de 500 puntos | mediana de cinco corridas tras una de calentamiento, con `scripts/medir_rnf11.py` (se crea en SF3) y un generador determinista versionado (`scripts/generar_hoja_prueba.py`, ya en SF0) | ≤ 2 s. El veredicto se toma en el equipo de desarrollo, como RNF‑03; la CI ejecuta el script en Linux y Windows y **registra** la cifra sin romper la corrida; todo se anota en plan_pruebas §10 |
| Seguridad | RNF‑12 ningún texto exportado se interpreta como fórmula (prefijos `=`, `+`, `-`, `@`, tabulador, retorno de carro) y un número negativo sigue siendo número; ningún archivo subido sale de su carpeta (`..\`, `../`, ruta absoluta, nombres reservados de Windows); un DXF o IFC de más de 20 MB, malformado o con más entidades o elementos que el tope (`MAX_ENTIDADES_DXF`, `MAX_ELEMENTOS_IFC`) se rechaza con un mensaje | pruebas por caso | 0 casos que se evalúen como fórmula o escapen de su carpeta; 100 % de los rechazos con mensaje y sin *traceback* |
| Usabilidad | RNF‑13 capacidad de uso de la hoja: en las condiciones de CP‑07, con el **mismo número y perfil** de participantes que CP‑07 pero **personas distintas**, cada caso de CP‑08 a CP‑11 se completa sin ayuda | guion de pruebas con personas, en la fase Med; consigna, paradas y criterio fijados antes de medir | ≤ 15 min por todos los participantes, bloque B ≥ 4,0 y ningún ítem < 3; veredicto por caso. El costo en participantes se suma al plan de Med |
| Fiabilidad | RNF‑14 reproducible y sin conexión: importar, convertir, auditar con R11/R12 y reajustar no hacen ninguna llamada de red; el mismo estudio de reajuste, con las mismas importaciones citadas, da el mismo resultado aunque después se importe una revisión de los índices | suite bajo la guardia de red única de `tests/conftest.py` (solo 127.0.0.1 y ::1) y recálculo del estudio tras importar una revisión | cero intentos de conexión a otro destino, guardia activa verificada por la meta; diferencia 0 exacta |
| Eficiencia de desempeño | RNF‑15 en `aplicacion.control`, sin interfaz, desde registrar una valuación hasta tener informe de control, indicadores, alertas y reproyección, y desde pedir las opciones hasta tener las cuatro, para una obra de 500 partidas, 52 períodos semanales y 26 valuaciones | mediana de cinco corridas tras una de calentamiento, con `scripts/medir_rnf15.py` y un generador determinista versionado (`scripts/generar_obra_control.py`) | ≤ 2 s en cada uno de los dos trabajos. El veredicto se toma en el equipo de desarrollo, como RNF‑03 y RNF‑11; la CI ejecuta el script en Linux y Windows y **registra** la cifra sin romper la corrida; la meta comprueba que el script corrió y dejó su cifra: sin cifra es FALLA, no OK (PRU‑H21) |
| Seguridad (confidencialidad) | RNF‑18 **(a)** En modo local, cero conexiones fuera del equipo: el anfitrión de Ollama debe ser de bucle local, comprobado por la **IP resuelta** (`127.0.0.0/8` o `::1`), no por el nombre; si no lo es, se trata como modo nube y se avisa. Se exige una **versión mínima** de Ollama, fijada en S4.0 (no tiene autenticación y ha tenido vulnerabilidades, SEG‑18). **(b)** En modo nube, solo viaja lo de la lista blanca de §8.1. **(c)** La clave de IA de la empresa nunca aparece en la base, en el registro `ia_*`, en los registros de la aplicación, en `st.session_state`, en el Excel ni en el paquete (incluido `anexos/ia.json`), y la pantalla nunca la muestra completa. **(d)** Ninguna prueba de la CI abre la red | pruebas por caso (§10.1): la guardia única de red de `tests/conftest.py` (RV‑17); búsqueda de la clave de prueba en todos esos destinos tras una sesión; instantánea de lo enviado; anfitrión cuyo nombre resuelve a una IP no local → tratado como nube | cero apariciones de la clave de IA; cero conexiones en la CI |
| Portabilidad | RNF‑19 Instalabilidad: artefactos comprimidos (los `.exe`) del instalador básico ≤ 150 MB y del completo ≤ 650 MB (1 MB = 10⁶ bytes); instalado, el básico ≤ 900 MB. Se instala sin internet y sin administrador en Windows 10 22H2 y 11 x64, en una ruta con espacios y caracteres no ASCII. Del acceso directo a la salud 200: ≤ 60 s en la CI y ≤ 20 s en el equipo de desarrollo. Actualizar conserva el 100 % de los datos de las dos bases | tamaño de los artefactos de la CI (falla si se pasa); prueba de humo; arranque medido (mediana de cinco, con fecha y los cinco valores en plan_pruebas §10); instalación en una cuenta estándar, a mano | cumplir los tres límites |
| Mantenibilidad | RNF‑20 cero deriva de esquema en cada destino: una base llevada a `head` por las migraciones es igual a la creada con `create_all` de sus `METADATAS`, la autogeneración de Alembic contra ella no propone cambios, toda `MetaData` con tablas está en la lista de su destino y cada revisión baja y vuelve a subir | `tests/integration/test_migraciones.py` en Linux y Windows en cada PR | deriva 0 en los dos destinos, desde la 0.6.0 |
| Seguridad | RNF‑16 Contraseñas de cuenta solo como Argon2 (parámetros por defecto de `argon2-cffi`, con semáforo); clave privada solo cifrada con `seguridad/secretos.py`; ningún secreto en registros, mensajes ni paquete; el 100 % de las alteraciones de §13.3 detectadas; ninguna página, acción ni ruta nueva accesible sin sesión, rol o clave; operaciones sensibles solo desde el propio equipo; límites del ZIP, del JSON y de la API (§8.4); texto ajeno siempre por `texto_seguro()`; mensajes sin traza | pruebas de §13.3 y §13.4; revisión por el encargo de seguridad con la tabla de amenazas (§12) | todas las pruebas de §13.3 y §13.4 del spec S3 en verde |
| Usabilidad | RNF‑17 En las condiciones de CP‑07, con personas que no son el autor: (a) quien revisa abre un paquete y dice su estado de verificación y quién lo emitió, sin ayuda, en ≤ 5 min; (b) encuentra las diferencias sembradas de CP‑R1 en ≤ 20 min; (c) quien administra registra la clave de otra empresa comprobando su huella por teléfono en ≤ 10 min; bloque B ≥ 4,0, ningún ítem < 3 | guion en Med, con consigna, paradas y criterio fijados antes de medir. El **indicador del administrador** (horizonte §6.1) no se reduce a RNF‑17: se mide con su propio protocolo de dos condiciones (§13.5 a) | bloque B ≥ 4,0 y ningún ítem < 3, en los tiempos de la medición |

### 3.4 Reglas de negocio
Fórmula de cálculo: [NORMAS.md §4](../NORMAS.md#4-especificación-del-cálculo-y-línea-base).
Reglas de verificación R1–R7: [NORMAS.md §7](../NORMAS.md#7-siete-reglas-de-verificación-coreverification-sesión-i4).
Criterios de degradación del módulo predictivo: [NORMAS.md §8.1](../NORMAS.md#8-compuertas-y-criterios-de-degradación).

#### Reglas nuevas R13 y R14 (Sílice 0.7.0, S2)

En `core/verification/valuaciones.py`; implementan `ReglaVerificacion` (contrato sin cambios), se construyen con
la **instantánea de control** (línea base, calendario, plan de la línea base, valuaciones no anuladas hasta el
corte: las mismas que cuentan para el valor ganado) y entran por
`reglas=` como R8–R12; **no** entran en `REGLAS` (el 7 de 7 y las huellas de RNF‑04 no se mueven). Sus hallazgos
citan en `origen_ids` la clave de la línea (`valuacion:<número>:<código>`) **y** el `origen_id` del ítem de la
partida, para que el informe atribuya la partida (C5.1).

**Contextos** (tabla única de reglas externas del maestro, RV‑9). R13–R14, con la instantánea de control como
entrada, corren: en la hoja y en «Control de obra» (corte = el que el usuario elige, por defecto la fecha *hasta*
de la última valuación); en la reauditoría del paquete de S3 §9, desde `anexos/control.json` (corte = el
declarado en el anexo); en `POST /v1/auditorias` y en el experimento de S4, según lo que fije esa tabla. Toda
reevaluación es **en memoria** y nunca reescribe filas guardadas (no cambia `huella_contenido`).

| Regla | Condición | Severidad | Impacto |
|---|---|---|---|
| **R13 Valuación dentro del presupuesto** | (a) acumulado no anulado de una partida > cantidad de la línea base | ERROR | exceso × unitario base |
| | (b) partida valuada que la línea base no tiene | ERROR | sin unitario: no se cuantifica y se declara |
| | (c) partida presupuestada que el plan de la línea base no programa en ningún período | ADVERTENCIA | — |
| **R14 Fuente y fechas de la valuación** | (a) falta número, inspector o fecha | ERROR | — |
| | (b) *desde* > *hasta*; o fecha de la valuación anterior a *hasta*; o *hasta* posterior al corte; o *desde* anterior al inicio del calendario | ERROR | — |
| | (c) período solapado con otra valuación no anulada; o número repetido | ERROR | — |
| | (d) fecha de medición de una línea fuera de [*desde*, *hasta*] | ERROR | — |
| | (e) números no consecutivos cuando siguen el patrón prefijo + número (`V-01`, `V-03`) | ADVERTENCIA | — |
| | (f) hueco de días hábiles entre dos valuaciones consecutivas | INFO | — |

R13 compara con la **línea base vigente al corte**: una variación registrada (versión nueva con la cantidad y
declarada línea base) es lo que la hace pasar. La igualdad exacta pasa (`≤`); no hay tolerancia de medición
(§11, pregunta 6). R13 sirve igual a un presupuesto de cualquier dominio: se prueba también sobre SIS‑001
(ARQ‑H3). En R14(f), un hueco es al menos un día hábil sin cubrir entre el *hasta* de una valuación y el *desde*
de la siguiente: de viernes a lunes no hay hueco.

---

## 4. Matriz de trazabilidad

La matriz traza cada caso de uso a sus requisitos, al incremento que los implementó y al indicador de la tesis. **Las pruebas que demuestran cada
RF, con su estado, están solo en [plan_pruebas.md §8](plan_pruebas.md#8-especificación-de-casos-trazabilidad-rf--prueba); la prueba o el caso
manual de cada paso y de cada flujo alternativo de los quince casos de uso, en su §8.1** (INV‑032, INV‑033). La columna «Incremento» registra solo
los incrementos del desarrollo, con el mismo criterio que la de §3.2; las fases del cierre (C1 a C5) que corrigieron un caso de uso no se anotan
aquí: cada corrección está en su fila del [inventario del cierre](auditoria/2026-09-inventario.md) y en la fila del paso en plan_pruebas §8.1.

| UC | RF | Incremento | Indicador de la tesis |
|---|---|---|---|
| UC‑01 | RF‑01, RF‑03, RF‑04, RF‑05, RF‑06, RF‑07, RF‑08, RF‑63, RF‑64 | I0.1, I0.3, I0.4, I0.5, I3.1, SF4, S1‑1 | 2, 3 |
| UC‑01 (transversal) | RF‑09 | I0.1, I5 | 4 |
| UC‑02 | RF‑10, RF‑11, RF‑12, RF‑13, RF‑14 | I0.4, I1 | 3 |
| UC‑03 | RF‑15, RF‑16, RF‑17 | I2 | 3 |
| UC‑04 | RF‑03, RF‑18, RF‑19, RF‑20 | I0.1, I3.2 | 2 |
| UC‑05 | RF‑02, RF‑21, RF‑22, RF‑23, RF‑24 | I4 | 1 |
| UC‑06 | RF‑25, RF‑26, RF‑27 | I0.1, I6.1, I6.2 | 2 |
| UC‑07 | RF‑28, RF‑29 | I6.1, I6.3 | 5 |
| UC‑08 | RF‑30, RF‑31 | cierre UC‑08 (2026‑08‑31) | 2 (apoyo) |
| UC‑10 | RF‑33, RF‑34, RF‑35 | P0.1 (declarado), P1–P4 ([PLAN_PROTOTIPO.md](../PLAN_PROTOTIPO.md)) | prototipo de entrega AREN.IA (hoy Sílice), fuera de los cinco indicadores de [docs/metodologia.md §8](metodologia.md#8-indicadores-de-la-tesis) |
| UC‑11 | RF‑33, RF‑34 | P0.1 (declarado), P1.2, P2.2 | prototipo de entrega AREN.IA (hoy Sílice), fuera de los cinco indicadores de [docs/metodologia.md §8](metodologia.md#8-indicadores-de-la-tesis) |
| UC‑10, UC‑11, UC‑17 (autocompletado guiado) | RF‑167, RF‑168 (y RNF‑29) | AC1–AC4 ([PLAN_AUTOCOMPLETADO.md](planes/PLAN_AUTOCOMPLETADO.md), 2026‑11‑05) | usabilidad del prototipo, fuera de los cinco indicadores |
| UC‑12, UC‑21 (ayuda y primera vez) | RF‑160, RF‑185 a RF‑189 (y RNF‑30) | F7 A1–A4 ([PLAN_TANDA_DETALLES.md](planes/PLAN_TANDA_DETALLES.md), Fase 2, 2026‑11‑06) | usabilidad del prototipo, fuera de los cinco indicadores |
| UC‑10, UC‑25 y los tramos viales (presupuesto vial revisado en local) | RF‑170 a RF‑179 | F5 vial, tareas 1 a 6 ([diseño 2026‑11‑03](especificaciones/2026-11-03-presupuesto-vial-real-design.md), 2026‑11‑06) | fuera de los cinco indicadores; `core/` sin cambios (evidencia del indicador 4) |
| UC‑10, UC‑15, UC‑16, UC‑17, UC‑25 y los tramos viales (prueba de punta a punta) | RF‑190 a RF‑195 (y RF‑177 y RF‑178 enmendados) | líneas vial, plan y precios, y front y textos de la prueba de punta a punta (bitácoras del 2026‑11‑13; provisional, por ratificar) | fuera de los cinco indicadores; `core/` sin cambios (evidencia del indicador 4) |
| UC‑12 | RF‑36, RF‑37, RF‑38, RF‑39, RF‑40, RF‑41, RF‑42, RF‑43 | U0.1 (declarado), U1 ([PLAN_UI.md](../PLAN_UI.md)) | fuera de los cinco indicadores de [docs/metodologia.md §8](metodologia.md#8-indicadores-de-la-tesis); aporta la medición de usabilidad de [calidad_iso25010.md §4](calidad_iso25010.md) |
| UC‑13 | RF‑44, RF‑45, RF‑46, RF‑47, RF‑48, RF‑49, RF‑61 | SF0 (declarado), SF1–SF2 ([PLAN_SF.md](../PLAN_SF.md)) | prototipo de entrega AREN.IA (hoy Sílice), fuera de los cinco indicadores de [docs/metodologia.md §8](metodologia.md#8-indicadores-de-la-tesis); la ausencia de cambios en `core/` al agregar datos y electricidad es evidencia del indicador 4 |
| UC‑14 | RF‑50, RF‑51 | SF0 (declarado), SF5 | prototipo de entrega AREN.IA (hoy Sílice), fuera de los cinco indicadores |
| UC‑15 | RF‑52, RF‑53, RF‑54, RF‑55, RF‑56, RF‑57, RF‑59, RF‑61, RF‑62, RF‑64, RF‑65, RF‑66, RF‑68, RF‑141 | SF0 (declarado), SF1, SF3, S1‑1, S1‑3, ruta S1 (1.1.0) | prototipo de entrega AREN.IA (hoy Sílice), fuera de los cinco indicadores |
| UC‑16 | RF‑58 | SF0 (declarado), SF3 | prototipo de entrega AREN.IA (hoy Sílice), fuera de los cinco indicadores |
| UC‑17 | RF‑65, RF‑66, RF‑67, RF‑68, RF‑69 | S1‑1 a S1‑3 (Sílice 0.6.0) | Sílice 0.6.0, fuera de los cinco indicadores |
| UC‑18 | RF‑70, RF‑71 | S1‑4 (Sílice 0.6.0) | Sílice 0.6.0, fuera de los cinco indicadores |
| UC‑19 | RF‑72, RF‑73, RF‑74, RF‑77 | S2‑1, S2‑2 (Sílice 0.7.0) | Sílice 0.7.0, fuera de los cinco indicadores |
| UC‑20 | RF‑75, RF‑76, RF‑77, RF‑78, RF‑79 | S2‑2, S2‑3 (Sílice 0.7.0) | Sílice 0.7.0, fuera de los cinco indicadores |
| UC‑09 | RF‑32, RF‑90, RF‑91, RF‑92, RF‑93, RF‑94, RF‑95 | S4.0 a S4.4 (Sílice 0.9.0) | Sílice 0.9.0, OE‑H2 (experimento del asistente), fuera de los cinco indicadores |
| Transversal | RF‑60 | SF4 | prototipo de entrega AREN.IA (hoy Sílice), fuera de los cinco indicadores |
| UC‑21 | RF‑80, RF‑81, RF‑82, RF‑84 | S3‑0 (declarado), S3‑1, S3‑3 | fuera de los cinco indicadores (seguridad de la entrega, S3) |
| UC‑22 | RF‑83, RF‑84, RF‑85 | S3‑0 (declarado), S3‑2, S3‑3 | fuera de los cinco indicadores (seguridad de la entrega, S3) |
| UC‑23 | RF‑86, RF‑87, RF‑88, RF‑89, RF‑100, RF‑141 | S3‑0 (declarado), S3‑4, S3‑5, S3‑6, ruta S1 (1.1.0) | indicador del administrador (horizonte §6.1) |
| UC‑24 (ventana de escritorio, provisional) | RF‑180, RF‑181, RF‑182, RF‑183, RF‑184 | F5 ventana V0–V3 (`feature/f5-ventana`, 2026‑11‑06) | fuera de los cinco indicadores de [docs/metodologia.md §8](metodologia.md#8-indicadores-de-la-tesis) |
| UC‑26 | RF‑111, RF‑112, RF‑113, RF‑114, RF‑115, RF‑116, RF‑117, RF‑118 | ruta S2 (Sílice 1.2.0) | 1 (errores detectados, ahora ubicados sobre la hoja) |
| UC‑28 | RF‑127, RF‑128, RF‑129, RF‑135, RF‑136 | Sesión 4 de la ruta (Sílice 1.4.0) | fuera de los cinco indicadores (gestor de producción) |
| UC‑29 | RF‑130, RF‑131, RF‑132, RF‑133, RF‑134, RNF‑25 | Sesión 4 de la ruta (Sílice 1.4.0) | fuera de los cinco indicadores (gestor de producción) |
| UC‑30 | RF‑142, RF‑143, RF‑144, RF‑145, RF‑146, RNF‑28 | Sesión 4 de la ruta (historial; Sílice 1.2.0) | indicador 1 (errores detectados), como UC‑25 |
| UC‑21 (registro con código) | RF‑215, RF‑216, RF‑217 | C9a, C9 y G4 (rama `feature/front-b1`, 2026‑11‑26 a 2026‑11‑27; sin fusionar) | fuera de los cinco indicadores (seguridad de la entrega) |
| Transversal, UC‑01 y UC‑22 (notificaciones y fecha de entrega) | RF‑218, RF‑219, RF‑220, RF‑222 | C11, C11b y G5 (rama `feature/front-b1`; sin fusionar) | usabilidad del prototipo, fuera de los cinco indicadores |
| UC‑21 y UC‑30 (actividad por persona) | RF‑221 | C10 y C10b (rama `feature/front-b1`; sin fusionar) | fuera de los cinco indicadores |
| UC‑25, UC‑26 y UC‑30 (Auditar un libro y Qué hacer) | RF‑223, RF‑224 | B2 y T7 (rama `feature/front-b1`; sin fusionar) | presentación del indicador 1 (errores detectados); las reglas y lo que detectan no cambian (etiqueta `reglas-congeladas-2026-11-24`) |
| UC‑11 y UC‑15 («Quitar» con un rechazo sin resolver) | RF‑225 | B1 (rama `feature/front-b1`, 2026‑11‑28; sin fusionar) | fuera de los cinco indicadores (integridad de lo editado) |
| UC‑31, UC‑32 (cadena con IA, propuesta) | RF‑226 a RF‑233 y RF‑236 a RF‑242 (y RNF‑31 a RNF‑37) | Etapa 3 del [plan maestro](planes/2026-11-29-plan-maestro-tesis.md) (enero a marzo de 2027): tareas T1 a T12 de A y T0 a T10 de B; propuesto, sin construir | aporte de la IA (objetivo 4 del v8), medido con el [protocolo de evaluación](tesis/2026-11-29-protocolo-evaluacion-ia.md) |

Correspondencia RNF → verificación: RNF‑01 y RNF‑02 se comprueban en UC‑01 y UC‑02 (RF‑06, RF‑14);
RNF‑03 en UC‑02 (RF‑11), con `scripts/medir_rnf03.py`; RNF‑04 con el juicio de expertos sobre el
informe de UC‑05, en la fase Med de [PLAN_CIERRE.md](../PLAN_CIERRE.md); RNF‑05 con RF‑09; RNF‑06 y
RNF‑07 en la integración continua; RNF‑08 por inspección del repositorio y de las dependencias;
RNF‑09 en la compuerta G1 (RF‑04); RNF‑10 con el caso con persona CP‑07, en la compuerta GU1b
(fase Med) de [PLAN_UI.md](../PLAN_UI.md); RNF‑11 en UC‑15 (RF‑52), con `scripts/medir_rnf11.py`
(SF3); RNF‑12 en UC‑14 y UC‑15 (RF‑50, RF‑51 y RF‑59), por pruebas por caso; RNF‑13 en UC‑13 a
UC‑16, con los casos con personas CP‑08 a CP‑11 de la fase Med; RNF‑14 en UC‑17 y UC‑18 (RF‑69, RF‑71), con la guardia de red única de la suite; RNF‑16 en UC‑21 a UC‑23 (RF‑80 a RF‑89), con las pruebas de seguridad de S3 (§13.3 y §13.4 del spec) y la revisión del encargo de seguridad; RNF‑17 en UC‑23, con los casos con personas CP‑R1 y CP‑R2 de la fase Med; RNF‑18 en UC‑09 (RF‑94), con las pruebas por caso de S4 y la misma guardia. RNF‑04 y RNF‑10 son requisitos
distintos, con mediciones distintas; RNF‑22 y RNF‑23 en UC‑26 (RF‑112 a RF‑118), con el trabajo `interfaz` de la CI y la verificación manual en el navegador (plan_pruebas §9). El resultado de cada verificación está en [plan_pruebas.md §9](plan_pruebas.md#9-trazabilidad-rnf--verificación). RNF‑31 a RNF‑37 (cadena con IA, propuesta) se verifican como dice su criterio de aceptación en la enmienda del 2026‑12‑02, al final de este documento.

La columna "Indicador" enlaza con [docs/metodologia.md §8](metodologia.md#8-indicadores-de-la-tesis) y
con la matriz de [docs/tesis/esqueleto_tesis.md](tesis/esqueleto_tesis.md).

---

## Enmienda Sílice 1.5 (2026-10-13): libros de presupuesto de la empresa

Aprobada por Eugenio el 2026-10-13 ([spec 1.5](especificaciones/2026-10-13-silice-1.5-fusion-design.md),
[plan](../PLAN_SILICE_150.md), [bitácora](bitacora/2026-10-13-silice-150.md)). Enmienda **RF‑88/UC‑05**: además
del formato neutro, Sílice lee el libro de la empresa tal como es.

#### UC‑25 — Auditar y devolver el libro de presupuesto de la empresa

- **Actor principal:** quien arma o quien revisa (acción `LEER_PROYECTO`). **Secundario:** el administrador que
  importó las tasas del BCV y la lista de precios de la empresa.
- **Precondiciones:** un libro `.xlsx` de la empresa con la plantilla de su perfil (`adapters/hoja_empresa/perfiles/`);
  opcionalmente el PDF que se entregó y una versión anterior del libro.
- **Flujo principal**
  1. El usuario sube el libro en «Libro de la empresa» (o lo envía a `POST /v1/libros/auditoria`).
  2. Sílice comprueba el archivo (tamaño, ZIP, macros, celdas) y lo lee por rótulos y nombres definidos.
  3. Recalcula cada APU con el motor del núcleo, sin cambiarlo, y compara el P.U. con el escrito (F1).
  4. Aplica las reglas del libro L1‑L9, las del núcleo R1‑R7, y L10 o L11 si hay PDF.
  5. Muestra el resumen (total del libro frente al de Sílice), los hallazgos sobre la vista calcada, las alertas de
     precio en USD y Bs y la trazabilidad.
  6. El usuario descarga el libro devuelto: mismo aspecto, APU de forma uniforme, valores de Sílice, y las hojas
     AUDITORÍA, TRAZABILIDAD y ALERTAS USD‑Bs.
  7. Sílice guarda el resumen y los hallazgos de la auditoría en el historial de la instalación (UC‑30, RF‑142); el libro no.
- **Flujos alternativos**
  - *2a. Archivo rechazado* (macros, extensión, tamaño, combinadas o dimensiones desmedidas): mensaje claro; no se
    lee nada.
  - *2b. Libro que no se puede interpretar* (sin PRESUPUESTO, FCAS menor que 1): mensaje claro.
  - *1a. Solo un PDF simple* (sin Excel): Sílice aplica L10 y muestra los hallazgos, sin devolución; la revisión también queda en el historial, con el tipo `pdf`.
  - *5a. La instalación no tiene la tasa del BCV de la fecha:* las alertas en Bs dicen «no contrastable».
  - *7a. No se pudo guardar el historial:* el informe se muestra igual, con el aviso «No se pudo guardar el historial» (RF‑144).
- **Postcondiciones:** el libro y el PDF no se guardan, ni en la base ni en disco (F‑D9, RNF‑28); el resumen y los
  hallazgos de la auditoría sí quedan en el historial de la instalación (enmienda del historial, RF‑142 a RF‑144);
  el libro devuelto lleva el SHA‑256 del recibido.

| RF | Requisito | Fuente |
|---|---|---|
| RF‑101 | Leer el libro de la empresa por rótulos y nombres definidos, con la celda de origen de todo dato | F‑D3, F‑D6 |
| RF‑102 | Rechazar archivos peligrosos o desmedidos antes de leerlos | F‑D10 |
| RF‑103 | Recalcular cada APU con el motor del núcleo sin cambiarlo e informar F1 | F‑D1, §3 |
| RF‑104 | Reglas del libro L1‑L9 | §3 |
| RF‑105 | Reglas de PDF: L10 (PDF simple) y L11 (libro frente al PDF entregado) | §3 |
| RF‑106 | Alertas de precio en USD y Bs, con tasa BCV de la instalación y umbral configurable | §4, F‑D8 |
| RF‑107 | Libro calcado: mismo aspecto, APU uniformes, nombres definidos, sin `INDIRECT` ni `#REF!`, valores de Sílice | F‑D4, F‑D5 |
| RF‑108 | Hojas AUDITORÍA (hallazgos, reglas evaluadas y no evaluadas, cambios del calcado), TRAZABILIDAD y ALERTAS | §1, F‑D7 |
| RF‑109 | Página «Libro de la empresa» y rutas `/v1/libros` (auditoría, devolución, PDF) con clave de API | §5 |
| RF‑110 | Ningún libro real-confidencial se versiona; anonimizador para derivar casos | V‑D3, NORMAS §1 |

| RNF | Requisito |
|---|---|
| RNF‑21 | Límites de recursos al leer libros y PDF ajenos: tamaño, entradas, celdas combinadas, dimensión, presupuesto de celdas y de tiempo del evaluador, páginas del PDF (revisión de seguridad V5) |

Trazabilidad: UC‑25 → RF‑101 … RF‑110, RNF‑21 → Sílice 1.5 (sesiones V1‑V5) → indicadores 1 (errores
detectados) y del administrador (horizonte §6.1). Pruebas: en la auditoría final (regla del 2026-10-12, **derogada el
2026-10-18**: ver la enmienda 1.1.0 abajo); la aceptación local es `scripts/fusion_verificar.py`.

## Enmienda Sílice 1.1.0 (2026-10-18): ruta por sesiones, sesión 1

Origen: [ruta por sesiones](planes/RUTA_SESIONES.md) (decisiones RS-x de Eugenio) y
[plan de la sesión 1](planes/PLAN_SESION_1_ASISTENTE.md).

- **Pruebas obligatorias (RS-2).** Queda derogada la regla del 2026-10-12 («pruebas en la auditoría final»):
  todo trabajo nuevo se construye con TDD, `pytest -W error` y cero omitidas.
- **RF-100** se construye en esta versión (`ml/anomaly/series.py`, `ui/atipicos.py`, pestaña Precios de la hoja y
  lista de la empresa), con el oráculo a mano `tests/fixtures/memorias/atipicos_s3.md`.
- **RF-90 (b), modo local con Ollama: diferido (RS-8).** Eugenio lo pone en pausa: el código existente no se retira,
  no recibe trabajo nuevo y su criterio (b) no se da por cumplido.
- **RF-95, experimento: cumplido en parte.** Hechos: el banco y el protocolo congelados y la medición controlada del
  auditor (`docs/resultados_asistente_controlado.json`: E1 0/24, E2 24/24, E3 0/24, E4 24/24, E5 0/24, E6 0/24,
  E7 24/24, E8 2/2), más las pruebas del comparador, las métricas, las mutaciones, la corrida y el congelado.
  Pendiente: la corrida real (`evaluar_asistente.py corrida --conjunto evaluacion`), **en pausa por RS-10** (Eugenio no
  autoriza el gasto por ahora); con RS-8, correrla solo con Claude es un apartamiento del protocolo, a ratificar.
- **E3 y E5 (RS-9, opción A de Eugenio).** La hipótesis previa del protocolo los daba por detectables (E3 por R9 y
  R10, E5 por R10) y la medición controlada da 0/24 en ambos. El diagnóstico descarta un defecto de la medición: E3
  mueve un punto 0,05 m **dentro** de su ambiente y E5 quita la fuente o el circuito de un punto, y ninguna regla
  exige ni puede ver eso. El protocolo **no se modifica**; el resultado se informa como **hipótesis previa
  falsada** y límite del método, junto a E1 y E6: el auditor verifica la coherencia interna del espacio y sus
  límites normativos, no que la posición, la fuente o el circuito de un punto sean los que el cliente pidió.
- **RF-141 (nuevo, RS-11), regla R17 «Conexión de cada punto».**

  | RF | Requisito | Prioridad | UC | Incremento | Criterio de aceptación |
  |---|---|---|---|---|---|
  | RF‑141 | Todo punto que según su especialidad exige fuente (agua fría, drenaje, datos) o circuito (tomacorriente, iluminación) y no la tiene da un hallazgo **ADVERTENCIA** (`R17`, nunca ERROR) que nombra el punto y lo que le falta, en la hoja, al guardar, en el resultado hipotético del asistente y en la reauditoría; el usuario decide si corrige | Esencial | UC‑15, UC‑23 | Sílice 1.1.0 (ruta, sesión 1) | casos a mano con el conjunto exacto de hallazgos (`tests/unit/test_espacio_conexion.py`); sobre el banco de evaluación del experimento, R17 detecta los 24/24 mutantes E5 y da 0 avisos en las 12 referencias (`tests/unit/test_experimento_r17.py`); `congelado.verificar()` sigue en `[]` (`tests/unit/test_experimento_congelado_vigente.py`; el experimento no mide R17) |

- **Numeración reservada para la ruta** (para que las sesiones en paralelo no choquen): sesión 2 UC-26, RF-111 a
  RF-118, RNF-22 y RNF-23; sesión 3 UC-27, RF-119 a RF-126, RNF-24; sesión 4 UC-28 y UC-29, RF-127 a RF-136, RNF-25;
  sesión 5 RF-137 a RF-140, RNF-26 y RNF-27; la sesión 1 usa RF-141; el historial de auditorías de la sesión 4 toma UC-30, RF-142 a RF-146 y RNF-28; la migración de Streamlit (plan 2b) toma RF-147 a RF-155 (ruling T1, 2026-10-19: el historial conserva RF-142 a RF-146).

## Enmienda Sílice 1.2.0 (2026-10-18): interfaz nueva y visor de solo lectura

Ruta por sesiones, sesión 2 ([RUTA_SESIONES.md](planes/RUTA_SESIONES.md) §5; decisiones RS‑1 a RS‑7 de Eugenio y
rulings RT‑1 a RT‑9), [plan de la sesión](planes/PLAN_SESION_2_VISUAL.md) (rulings RS2‑1 a RS2‑15). Criterio de
diseño: IBM Carbon, SAP Fiori e IBCS (RS‑6), registrado en `frontend-desktop/PRODUCT.md` y `DESIGN.md`. La interfaz
la interfaz de Streamlit era entonces la principal (RT‑4; superado el 2026‑10‑21: la interfaz es React sobre la API, ver la enmienda de retiro al final). **Esta enmienda modifica dos requisitos anteriores:** RF‑98 (la API exige
clave en toda ruta salvo `/salud`; desde la 1.2.0 tampoco la llevan `/v1/sesion`, que se protege con la contraseña,
el freno y el bloqueo de UC‑21, ni `/app`, que es estático y sin secretos) y RF‑109 (las rutas `/v1/libros` aceptan
la clave de API **o** la sesión del navegador con un rol que arma o revisa; con la cabecera `X-Silice-Clave` se
comportan como en la 1.5). Todo lo demás se conserva.

#### UC‑26 — Auditar un libro en el visor

- **Actor principal:** el ingeniero de costos que audita (rol arma o revisa; acción `LEER_PROYECTO`).
- **Precondiciones:** la API de la instalación está encendida (`[api] activa = true`) y la persona tiene cuenta;
  un libro `.xlsx` de la empresa (la plantilla de UC‑25).
- **Flujo principal**
  1. La persona abre `/app/` en el navegador de su PC o de otra de la red local y entra con su cuenta.
  2. Suelta el libro y la fecha de devolución (hoy, por omisión).
  3. Sílice responde la réplica visual del libro (`POST /v1/libros/replica`) y su auditoría
     (`POST /v1/libros/auditoria`, UC‑25).
  4. La hoja se ve como en Excel (hojas, anchos, altos, combinadas, ocultas, formatos), sin poder editarse, con un
     halo de severidad e ícono sobre la celda de cada hallazgo y la franja de indicadores (libro frente a Sílice).
  5. Al tocar un hallazgo de la lista, la hoja va a su celda; al tocar una celda marcada, la lista resalta su hallazgo.
- **Flujos alternativos**
  - *1a. Credenciales malas o cuenta bloqueada:* 401 o 423 con el mensaje de UC‑21, sin sesión.
  - *1b. La cuenta debe cambiar su contraseña:* 403 sin cookie; se le indica hacerlo en la interfaz clásica.
  - *1c. Freno global de intentos fallidos (RS2‑11):* 429 con `Retry-After`; la pantalla dice cuántos segundos esperar.
    El intento frenado no prueba la contraseña ni suma fallo a la cuenta.
  - *2a. Archivo rechazado o libro no interpretable:* el mensaje de UC‑25 (2a, 2b), sin réplica. La pantalla no
    envía un archivo que no sea `.xlsx`.
  - *4a. Un hallazgo sin celda ubicable* (la celda no es una referencia A1, su hoja no existe en el libro o está
    oculta): aparece en la lista, en el grupo «Sin celda en el libro».
  - *4b. Un hallazgo en una fila o columna oculta:* queda en la lista y no se dibuja halo, porque la celda no se ve.
  - *Sesión vencida* (30 min de inactividad o 12 h): ante el primer 401 la pantalla vuelve a la entrada con el aviso
    «Su sesión venció»; el libro abierto se conserva en memoria y reaparece al volver a entrar con la misma cuenta
    (con otra cuenta se descarta).
- **Postcondiciones:** el libro no se guarda ni se modifica y la réplica no escribe nada (F‑D9). La auditoría deja
  su resumen y sus hallazgos en el historial (UC‑25, UC‑30). La base de la instalación guarda además la ficha de
  sesión y el registro de accesos (UC‑21).

| RF | Requisito | Prioridad | UC | Incremento | Criterio de aceptación |
|---|---|---|---|---|---|
| RF‑111 | Réplica visual del libro (`POST /v1/libros/replica`): hojas en orden y visibilidad, anchos, altos, combinadas, filas y columnas ocultas, paneles fijos y, por celda con valor o estilo propio, el valor guardado como texto decimal exacto (campo `mostrado`), la fórmula, el código de formato de número y el estilo, con coordenadas de Excel (base 1). Las celdas cubiertas por una combinada no se listan salvo que traigan valor o borde propio (RS2‑10). Un libro de más de 200 000 celdas se rechaza con 422 | Esencial | UC‑26 | Sílice 1.2.0 (ruta, sesión 2) | El libro del oráculo (`tests/fixtures/replica/`, escrito a mano) reproduce su tabla celda por celda en Python (`test_replica_oraculo.py`), en la API (`test_api_replica_oraculo.py`) y en la conversión del front (`aUniver.test.ts`); un libro de 200 001 celdas da 422 (`test_visual_libro.py`) |
| RF‑112 | La interfaz nueva se sirve en `/app` como archivos estáticos sin secretos, con CSP `default-src 'self'`, sin `unsafe-eval`; excepciones declaradas: `style-src 'unsafe-inline'` (Univer inyecta estilos) e `img-src data: blob:`; más `nosniff` y `Referrer-Policy: no-referrer` | Esencial | UC‑26 | Sílice 1.2.0 (ruta, sesión 2) | Pruebas de `/app` (`test_api_interfaz.py`): CSP exacta, sin clave en el HTML, 404 claro si no está compilada |
| RF‑113 | Acceso del navegador por cuenta: `POST/GET/DELETE /v1/sesion` con cookie `HttpOnly` y `SameSite=Strict`, sin `Secure` (la red local va por HTTP; límite declarado, se revisa en la sesión 5; RS2‑6); token anti‑CSRF recalculable desde la cookie (RS2‑4) en `X-Silice-CSRF` y `Origin` propio en toda escritura con cookie; rol con `LEER_PROYECTO` (arma o revisa) en las rutas de libros (RS2‑5); la clave de API sigue para integraciones. Las credenciales pasan por el control de UC‑21: 401 mala, 423 bloqueada, 403 si debe cambiar la contraseña (sin cookie), 429 con `Retry-After` si el freno global lo pide, sin dormir el hilo y sin contar fallo (RS2‑11); el 422 no repite lo enviado. Sesión: 30 min de inactividad o 12 h | Esencial | UC‑26 | Sílice 1.2.0 (ruta, sesión 2) | `test_api_sesion_web.py`: sin cookie 401; sin CSRF u `Origin` ajeno o ausente 403; administrador sin arma ni revisa 403; 429 con `Retry-After` y sin intento contado; con clave, igual que en la 1.5 |
| RF‑114 | Visor de solo lectura en lienzo (Univer, solo Apache‑2.0) con el aspecto de RF‑111: los números se muestran con el código de formato de Excel de la celda y los separadores de es‑VE (RS2‑14) | Esencial | UC‑26 | Sílice 1.2.0 (ruta, sesión 2) | No se puede editar ninguna celda (verificación manual: sin barras ni menú contextual, doble clic sin efecto); la conversión a coordenadas, estilos y formatos del lienzo está en un solo módulo con prueba (`aUniver.test.ts`, `formatoNumero.test.ts`): `1738.407` con `#,##0.00` se ve `1.738,41` |
| RF‑115 | Halo de severidad con ícono y texto accesible sobre la celda de cada hallazgo, alineado al desplazar, acercar y cambiar de hoja; la celda de una fila o columna oculta no lleva halo | Esencial | UC‑26 | Sílice 1.2.0 (ruta, sesión 2) | `halos.test.ts`, `CapaHalos.test.tsx`, `Visor.test.tsx`; verificación manual a 1366×768 (desplazar, acercar, cambiar de hoja), con capturas en la bitácora |
| RF‑116 | Indicadores Fiori (valor, meta, Δ, Δ%) calculados por la API con `Decimal` (campo `indicadores`: «Subtotal sin IVA», «IVA» y «Total general», los presentes en los dos totales). Actual = total del libro; meta = total de Sílice. Son presentación (RS2‑12, NORMAS §2.3): actual, meta, Δ y Δ% van en centésimas con redondeo al par, calculados desde los valores exactos, que siguen en `totales_libro` y `totales_silice`; un Δ de menos de medio centavo es «sin variación» (Δ `0.00` y Δ% `0.00`, sin signo); Δ% es nulo si la meta es cero o no cabe en la precisión. (**Superado por la decisión V-16 de Eugenio (2026-10-21): libro menor = favorable.** Para el libro contra Sílice, `delta = actual − meta`: negativo (libro menor que Sílice) es favorable (verde), positivo (libro mayor) es desfavorable (rojo) y cero es neutro. Riesgo aceptado y declarado: un libro que omite costos puede salir en verde.) Texto anterior, conservado por trazabilidad: sentido «exactitud» (RS2‑13, a ratificar por Eugenio): la meta es el valor correcto de Sílice, así que toda desviación del libro, por encima o por debajo, es desfavorable (rojo) y «sin variación» es neutro (gris); el color nunca depende del signo y la flecha, con su texto accesible, dice si el libro declara más o menos que Sílice. El valor exacto de los totales del libro y de Sílice está siempre en el tooltip accesible de cada indicador | Esencial | UC‑26 | Sílice 1.2.0 (ruta, sesión 2) | `indicadores_de` y las rutas (`tests/unit/test_api_libros_replica.py`, `tests/integration/test_api_libros.py`): libro limpio sin variación, sobreprecio sembrado y libro bajo el costo de Sílice (ambos desfavorables), meta cero con Δ% nulo, redondeo al par, ruido menor que medio centavo sin variación, montos sin notación científica; `semanticaIbcs` con sentido «exactitud» y el tooltip con el exacto (`frontend-desktop/src/indicadores/ibcs.test.ts`, `IndicadorFiori.test.tsx`) |
| RF‑117 | El instalador lleva la interfaz compilada y el flujo de la CI la compila con Node 22 antes de construir | Esencial | UC‑26 | Sílice 1.2.0 (ruta, sesión 2) | `test_instalador_interfaz.py` y `test_manifiesto.py`: el manifiesto declara el `dist` y la construcción falla con mensaje claro si falta o está vacío; el instalador básico sigue ≤ 150 MB (RNF‑19, medido por `instalador.yml`) |
| RF‑118 | Lista de hallazgos filtrable por severidad y sincronizada con la hoja (tocar uno lleva la hoja a su celda; tocar una celda marcada resalta su hallazgo); los hallazgos sin celda ubicable se listan aparte en «Sin celda en el libro» | Esencial | UC‑26 | Sílice 1.2.0 (ruta, sesión 2) | `ListaHallazgos.test.tsx` (filtro, texto de severidad, salto a la celda, teclado), `halos.test.ts` (`sinCelda`), `Visor.test.tsx` |

| RNF | Requisito | Verificación |
|---|---|---|
| RNF‑22 | Sin red externa ni secretos en el navegador: CSP sin `unsafe-eval` ni anfitriones externos; fuentes IBM Plex alojadas; ninguna URL se consulta a otro anfitrión (el `dist` solo contiene los textos y espacios de nombres de la lista blanca de `scripts/verificar_dist.mjs`, que ninguna rutina pide a la red); nada en `localStorage` ni `sessionStorage` (el token anti‑CSRF solo vive en memoria); sin telemetría; ningún script de instalación de npm (`.npmrc` con `ignore-scripts=true`, RS2‑15: el de Carbon envía telemetría a IBM); dependencias de producción con licencias permisivas (MIT, Apache‑2.0, BSD, ISC, 0BSD, OFL‑1.1, BlueOak‑1.0.0, CC0‑1.0, Python‑2.0, MIT‑0; MPL‑2.0 y CC‑BY‑4.0 solo de desarrollo) y sin `@univerjs-pro` | Trabajo `interfaz` de la CI: `npm run licencias`, `npm run dist`; `test_api_interfaz.py`; `Entrar.test.tsx` |
| RNF‑23 | Usabilidad y accesibilidad: WCAG 2.1 AA (texto 4,5:1, gráficos 3:1, el color nunca solo, teclado); 1366×768 sin desplazamiento horizontal de la página; `prefers-reduced-motion` respetado; sin animación propia (solo las transiciones de estado de Carbon, ≤ 110 ms, anuladas con `prefers-reduced-motion`); `dist` ≤ 15 000 000 bytes sin comprimir | Tamaño: `npm run dist` (automático). Resto: revisión manual con la lista de `DESIGN.md` y el detector de impeccable, capturas a 1366×768 y 1920×1080 en la bitácora; sin prueba automática de contraste ni de teclado |

Trazabilidad: UC‑26 → RF‑111 … RF‑118, RNF‑22, RNF‑23 → ruta sesión 2 (Sílice 1.2.0) → indicador 1 (errores
detectados, ahora ubicados sobre la hoja). Pruebas por requisito: [plan_pruebas.md §8.0f](plan_pruebas.md).

#### UC‑28 — Saber cuánto hay y cuánto queda de cada material de la arenera

- **Actor principal:** quien arma o el administrador (acción `OPERAR_ARENERA`). **Secundario:** quien pesa en la
  báscula de salida.
- **Precondiciones:** los materiales están registrados con su unidad de venta (`m3` o `t`), su existencia mínima y,
  si se venden en m³ y se pesan en t, su densidad aparente (dato de la empresa; no hay valor por defecto).
- **Flujo principal**
  1. El usuario registra una entrada de producción, un despacho o un conteo físico de un material.
  2. Sílice guarda el movimiento con su fecha, su origen (manual o báscula) y quién lo registró.
  3. El tablero muestra por material la existencia a una fecha (Σ entradas − Σ despachos ± ajustes) frente a la
     mínima, con la alerta «queda poco» cuando la existencia es menor o igual que la mínima.
- **Flujos alternativos**
  - *1a. Conteo distinto de lo registrado:* se guarda el ajuste (diferencia con signo); si no hay diferencia, no se
    guarda nada.
  - *1b. Despacho que deja la existencia negativa:* se registra igual (el camión salió) y el tablero lo marca
    «falta registrar producción o conteo».
  - *1c. Cantidad cero o negativa, o código repetido:* mensaje claro; no se guarda.
- **Postcondiciones:** los movimientos quedan en la base de la instalación; ningún cálculo usa una cifra sin fuente.

#### UC‑29 — Importar el reporte de la báscula

- **Actor principal:** quien arma o el administrador (acción `OPERAR_ARENERA`).
- **Precondiciones:** un reporte `.xlsx` o `.csv` de la báscula de salida y los materiales ya registrados.
- **Flujo principal**
  1. El usuario sube el reporte e indica la fecha de referencia (hoy) y, si el encabezado no la trae, la unidad
     del peso (kg o t).
  2. Sílice comprueba el archivo, detecta las columnas (ticket, fecha, placa, cliente, material, bruto, tara,
     neto) y la unidad del peso.
  3. Valida cada pesaje: lo coherente se registra como despacho; lo dudoso va a la bandeja «Pesajes sospechosos».
  4. Muestra cuántos se registraron, cuántos ya estaban y cuántos esperan revisión.
  5. El usuario resuelve (con los valores corregidos) o descarta cada pesaje sospechoso.
- **Flujos alternativos**
  - *2a. Archivo rechazado* (macros, extensión, tamaño, filas o columnas desmedidas): mensaje claro; no se lee nada.
  - *2b. Faltan columnas o la unidad del peso:* se pide el mapeo o la unidad; no se importa nada.
  - *3a. Reimportar el mismo reporte:* no se duplica nada.
- **Postcondiciones:** los despachos y la bandeja quedan en la base de la instalación; el reporte original no se
  guarda.

| RF | Requisito |
|---|---|
| RF‑127 | Materiales de la arenera: código, nombre, unidad de venta (`m3` o `t`), densidad aparente (dato de la empresa, sin valor por defecto) y existencia mínima |
| RF‑128 | Movimientos de producción (entrada), despacho y ajuste por conteo; existencia = Σ entradas − Σ despachos ± ajustes, por material y fecha |
| RF‑129 | Tablero «cuánto hay y cuánto queda» con la alerta «queda poco» (existencia ≤ mínima) y la señal de existencia negativa |
| RF‑130 | Importar reportes de báscula `.xlsx` y `.csv` con detección de columnas, del separador decimal y de la unidad del peso; sin unidad no se importa |
| RF‑131 | Validar cada pesaje (tara ≥ bruto, neto ≠ bruto − tara, fecha futura o ilegible, número ambiguo, ticket repetido, material desconocido o sin densidad) y enviar lo dudoso a la bandeja «Pesajes sospechosos» |
| RF‑132 | Reimportar el mismo reporte no duplica despachos ni sospechosos |
| RF‑133 | Resolver (con valores corregidos) o descartar un pesaje sospechoso, con quién y cuándo |
| RF‑134 | Rutas `/v1/produccion/*` con clave de API; las cantidades viajan como texto |
| RF‑135 | Pantalla «Existencias de la arenera» con permiso por rol (acción `OPERAR_ARENERA`) |
| RF‑136 | Registro de constantes con el estado de su fuente; los reportes reales de báscula nunca se versionan |

| RNF | Requisito |
|---|---|
| RNF‑25 | Límites de recursos al leer reportes de báscula ajenos: 20 MiB, 100 000 filas, 60 columnas, solo lectura |

Trazabilidad: UC‑28 → RF‑127 … RF‑129, RF‑135 y RF‑136; UC‑29 → RF‑130 … RF‑134, RNF‑25 → Sílice 1.4.0 (sesión 4 de
la [ruta](planes/RUTA_SESIONES.md)). Fuera de los cinco indicadores de la tesis. Pruebas: oráculo a mano en
`tests/fixtures/bascula/ORACULO.md` y `tests/unit/test_produccion_inventario.py`.

## Enmienda Sílice 1.2.0 (2026-10-18): historial de auditorías de «Libro de la empresa»

Sesión 4 de la [ruta](planes/RUTA_SESIONES.md), [plan del historial](planes/PLAN_SESION_4_HISTORIAL.md). Decisión de
Eugenio (2026-10-18): **cada auditoría se guarda**; se guarda el resumen y los hallazgos, **nunca el libro ni el PDF**.
Cambia la regla F‑D9 de la 1.5 («no hay tablas nuevas»): hay una, `auditoria_libro`, en la base de la instalación.

#### UC‑30 — Consultar el historial de auditorías

- **Actor principal:** quien arma o quien revisa (acción `LEER_PROYECTO`) o una integración con clave de API.
- **Precondiciones:** se corrió al menos una auditoría de UC‑25 (de un libro o de un PDF simple).
- **Flujo principal**
  1. El usuario abre el historial (el Inicio muestra las últimas cinco; la pantalla «Historial de auditorías» muestra
     la lista completa).
  2. Sílice responde las auditorías de la instalación, la más reciente primero, con su archivo, su fecha y hora, su
     tipo (`libro` o `pdf`) y su cuenta de errores y de advertencias.
  3. Al elegir una, muestra su resumen (quién, cuándo, huella SHA‑256, fecha y totales del libro y de Sílice, conteos
     por severidad) y sus hallazgos, en solo lectura.
- **Flujos alternativos**
  - *2a. Aún no hay auditorías:* la lista llega vacía y se dice cómo empezar.
  - *3a. La auditoría no existe:* mensaje claro (404).
  - *3b. La auditoría tuvo más de 500 hallazgos:* se muestran los primeros 500 y el aviso de que se recortó; los
    conteos son los de todos.
- **Postcondiciones:** solo lectura. Para volver a trabajar sobre el libro hay que subirlo otra vez: no se conserva.

| RF | Requisito | Criterio de aceptación |
|---|---|---|
| RF‑142 | Cada auditoría correcta de «Libro de la empresa» (libro o PDF simple) guarda **una fila nueva** en `auditoria_libro` de `instalacion.db`, sin deduplicar por SHA‑256 (repetirla es un hecho): usuario, fecha y hora, tipo, nombre y SHA‑256 del archivo, fecha del libro, total del libro y total de Sílice (texto decimal exacto; nulos en un PDF) y conteos por severidad (`errores`, `advertencias`, `informativos`, `atipicos`) | `tests/integration/test_historial_auditorias.py`: la fila guardada coincide con la escrita a mano, repetir deja dos filas, un PDF va sin totales ni fecha del libro |
| RF‑143 | Los hallazgos se guardan **compactos** (regla, hoja, celda, severidad y mensaje, y nada más), a lo sumo 500 por auditoría; pasado el tope se guardan los primeros 500, `recortado` es verdadero y los conteos siguen siendo los de todos | 503 hallazgos dan 500 guardados, `recortado` y 503 en el conteo; con exactamente 500 no se recorta |
| RF‑144 | Un fallo al guardar el historial **no tumba la auditoría**: el informe se responde igual, el fallo queda en el registro del servidor y la pantalla avisa «No se pudo guardar el historial» | Con el guardado forzado a fallar, `POST /v1/libros/auditoria` y `/pdf` responden 200 con el informe y el registro lleva el fallo (pruebas de la tarea que aplica el parche de [PLAN_SESION_4_HISTORIAL.md](planes/PLAN_SESION_4_HISTORIAL.md)) |
| RF‑145 | `GET /v1/auditorias-libro?limite=N` (1 a 100, 20 por omisión) responde la lista de `{id, archivo, fecha, tipo, errores, advertencias}`, la más reciente primero, con la fecha en ISO con hora; clave de API o cuenta que arma o revisa | `tests/integration/test_api_auditorias_libro.py`: claves literales, orden, límites, 422 fuera de rango, 401 sin credenciales, 403 al administrador solo |
| RF‑146 | `GET /v1/auditorias-libro/{id}` responde el resumen completo y los hallazgos compactos; los montos como texto; 404 si no existe | Igual archivo de pruebas: detalle exacto de una auditoría sembrada, nulos de un PDF y 404 |

| RNF | Requisito |
|---|---|
| RNF‑28 | **Nunca se conserva el libro ni el PDF** auditados: ni sus bytes, ni una copia temporal; de ellos solo queda el nombre del archivo (sin ruta) y su SHA‑256. La tabla no tiene columna binaria y el mensaje de cada hallazgo se corta a 500 caracteres |

Trazabilidad: UC‑25 → RF‑142 … RF‑144 y RNF‑28 (el guardado de cada auditoría); UC‑30 → RF‑142 … RF‑146 y
RNF‑28 → Sílice 1.2.0 (sesión 4 de la ruta). Pruebas: `tests/integration/test_migracion_auditoria_libro.py`,
`tests/integration/test_historial_auditorias.py`, `tests/integration/test_api_auditorias_libro.py` y
`tests/unit/test_documentos_historial_auditorias.py`. Modelo de datos: [modelo_datos.md §10](modelo_datos.md).

## Enmienda Sílice 1.5 (2026-10-21): retiro definitivo de Streamlit y del Visor 3D

**Ruling de Eugenio: retiro definitivo de Streamlit y del Visor 3D; Eugenio informa que el tutor lo avalaría; no consta por escrito; falta avisarle.**
Plan: [PLAN_RETIRO_STREAMLIT.md](planes/PLAN_RETIRO_STREAMLIT.md). La enmienda cambia solo la tecnología y la superficie donde se
miden o se realizan los requisitos; **no agrega requisitos ni cambia ninguna cifra o umbral**.

> **Estado provisional de UC‑12 y UC‑21 (2026-10-21):** el paso de «Primera vez» (21a: emitir el código de instalación y crear el primer
> administrador con él) lo daba la pantalla de acceso de Streamlit y la interfaz React aún no lo tiene. Es una deuda **bloqueante para el
> instalador**, pendiente de Eugenio (flujo de bienvenida). Detalle: `docs/bitacora/2026-10-21-retiro-streamlit-cierre.md` §8.

| Requisito | Antes | Ahora |
|---|---|---|
| RT‑4 (ruling) | «Streamlit sigue siendo la principal» | la interfaz es React sobre la API, servida por el mismo proceso Uvicorn en `/app/`; Streamlit no existe en el producto ni en las dependencias |
| RF‑81 | sesión propia en Streamlit | la misma sesión (30 min de inactividad, 12 h de antigüedad, bloqueo tras 5 intentos) en la cookie de `/v1/sesion`; la verificación pasa de AppTest a la API |
| RNF‑08 | Visor 3D retirado el 2026‑10‑19 (pendiente de ratificar) | retiro definitivo del Visor 3D; las excepciones declaradas de RNF‑08 no cambian |
| RNF‑11 | medido en `ui.hoja` | medido en `aplicacion.hoja`, mismo escenario y mismo umbral (≤ 2 s) |
| RNF‑15 | medido en `ui.control` | medido en `aplicacion.control`, mismo escenario y mismo umbral (≤ 2 s) |
| RF‑97 (h) | el manifiesto excluía la carpeta `ui/` y `.streamlit/` | texto de criterio de aceptación ajustado por el retiro (sin cambiar cifras ni umbrales): ya no hay `ui/` ni `.streamlit/` que excluir; el manifiesto sigue siendo exacto |
| RF‑98 (criterio) | la prueba por defecto también cubría la orden de Streamlit | texto de criterio de aceptación ajustado por el retiro (sin cambiar cifras ni umbrales): la orden de Uvicorn es la única que se comprueba |
| RF‑98 («API apagada») | red local apagada y API apagada, activable por separado | **PENDIENTE DE DECISIÓN (Eugenio / tutor):** con un solo proceso Uvicorn que sirve API y front, ya no existe una «API apagada»; este documento no fija su texto nuevo |
| RF‑81 (criterio) | la verificación de la sesión se hacía con AppTest | texto de criterio de aceptación ajustado por el retiro (sin cambiar cifras ni umbrales): la verificación pasa a las pruebas de la API |
| Protocolo del experimento (RS‑9) | la guardia del congelado estaba rota por el retiro de `ui/composicion.py` y `ui/hoja.py` (pendiente de Eugenio, opciones A/B/C) | re‑congelado a propósito el 2026‑10‑21, opción A; solo cambian las rutas del auditor; el banco queda intacto (`docs/bitacora/2026-10-21-recongelado-del-experimento.md`) |

Lectura del resto del documento: las menciones de Streamlit, `ui/`, `AppTest` y «pantalla» en UC‑12, RF‑36 a RF‑43, RF‑60, RF‑82,
RF‑97, RF‑98, RF‑100 y los criterios que de ellas dependen describen la interfaz anterior y se leen sobre la interfaz de React
(véase el plan de la migración, [PLAN_SESION_2B_MIGRACION.md](planes/PLAN_SESION_2B_MIGRACION.md)). Su criterio de aceptación con `AppTest` ya no existe; el homólogo en React de los recorridos
guiados y de algunas funciones de `ui.libros` **no está comprobado** (ver `docs/bitacora/2026-10-21-retiro-f3-triaje.md` §7b y
`docs/bitacora/2026-10-21-retiro-streamlit-cierre.md`). El asistente de IA de la Hoja queda sin interfaz (deuda registrada).

## Enmienda (2026-11-05): autocompletado guiado de campos

Pedido de Eugenio del 2026-10-21; diseño [2026-10-21-autocompletado-de-campos-design.md](especificaciones/2026-10-21-autocompletado-de-campos-design.md)
§12.4 y plan [PLAN_AUTOCOMPLETADO.md](planes/PLAN_AUTOCOMPLETADO.md). Los números provisionales del diseño (RF-A, RF-B,
RNF-A) siguen el ruling del orquestador que recoge el diseño de bienvenida (§12): asistente RF-156 a RF-159, bienvenida
RF-160 a RF-166 y RNF-30, autocompletado RNF-29; los RF del autocompletado van a continuación.

| ID | Requisito | Prioridad | Caso de uso | Criterio de aceptación |
|---|---|---|---|---|
| RF-167 | Los campos que piden un dato que la persona no tiene por qué saber de memoria (código de partida, insumo, unidad, moneda, proveedor, serie de índices, versión) ofrecen una búsqueda con autocompletado sobre el catálogo de la carpeta, la referencia MaPreX o la lista de la versión, con la fuente, la fecha y la moneda de cada resultado a la vista; el precio sugerido queda editable, sale de la lista con que arma la carpeta a la fecha de la composición, no se copia en otra moneda y nunca pisa lo que la persona tecleó | Esencial | UC-10, UC-11, UC-17 | pruebas de `paginas/componer/EleccionDeInsumos.test.tsx`, `AutocompletadoDeInsumos.test.tsx`, `tests/unit/test_aplicacion_consulta_precios.py` y `test_consulta_unidades_y_proveedores.py` |
| RF-168 | Al elegir una partida existente en Componer, su cabecera se rellena y no se edita; un código escrito sin elegir ni confirmar no se guarda; en una valuación de Control solo se admiten partidas del contrato | Esencial | UC-10, UC-17 | pruebas de `paginas/componer` y `paginas/control/partidasDelContrato.test.ts`, `tests/unit/test_api_control.py` |
| RNF-29 | La búsqueda con autocompletado es operable solo con el teclado y por lector de pantalla (combobox ARIA 1.2, región viva), con tres tamaños de letra y sin desplazamiento horizontal a 1366×768 y 1056 px | Esencial | — | pruebas de `comun/CampoConBusqueda*.test.tsx` y `SeleccionMultipleConBusqueda`; medición en navegador pendiente con una persona (diseño §4.3) |

Enmienda a UC-10 paso 1 y flujos 2b, 3b y 4b: el buscador va integrado en la celda de cada insumo. La matriz de
trazabilidad (§4) tiene su fila «autocompletado guiado».

## Enmienda (2026-11-06): ventana de escritorio propia (F5 ventana)

**PROVISIONAL:** las decisiones que la sostienen son recomendaciones del orquestador del 2026-11-06, pendientes de
ratificar por Eugenio (diseño [2026-11-03-ventana-de-escritorio-design.md](especificaciones/2026-11-03-ventana-de-escritorio-design.md)
§10). Verificación previa: `docs/bitacora/2026-11-06-ventana-v0.md`. Numeración del ruling del orquestador para las
fases en paralelo del 2026-11-06 (F5 ventana: RF-180 a RF-184); los números que la ruta reservó a la sesión 5
(RF-137 a RF-140, RNF-26 y RNF-27) **no se usan** y quedan libres.

| ID | Requisito | Prioridad | Caso de uso | Criterio de aceptación |
|---|---|---|---|---|
| RF-180 | El acceso directo «Sílice» abre la interfaz de `/app/` en una ventana propia de Windows, con el título «Sílice», el ícono de Sílice y su propio botón en la barra de tareas (identificador de aplicación `EugenioRijo.Silice`, el mismo en la ventana y en el acceso); la ventana usa WebView2, abre maximizada, no baja de 1056 px de ancho y deja seleccionar texto y ampliar con Ctrl + rueda; (2026-11-07) conserva entre arranques el tamaño de letra y el zoom de la Hoja, porque el perfil de WebView2 vive en `<datos>\perfil_ventana` | Deseable | UC-24 | `tests/unit/test_ventana.py`, `tests/unit/test_lanzador.py` (ventana con WebView2; `test_la_ventana_guarda_su_perfil_en_la_carpeta_de_datos_de_esta_instalacion`), `tests/unit/test_operacion_config.py` (`carpeta_perfil_ventana`), `tests/unit/test_icono_silice.py`; prueba de Eugenio en su equipo (V5: cambiar la letra, cerrar, abrir y verla igual) |
| RF-181 | Cerrar la ventana detiene Sílice: termina Uvicorn y borra `estado\servidor.json`, sin procesos huérfanos; si Uvicorn termina con la ventana abierta, la ventana muestra «Sílice se detuvo» y cómo seguir, y no queda colgada; la consola minimizada sigue mostrando el código de instalación y cerrarla también detiene Sílice | Deseable | UC-24 | `tests/unit/test_lanzador.py` y `tests/unit/test_ventana.py`; en la CI, la humo con la ventana (V4, pendiente); en V5, el Administrador de tareas sin `python.exe` tras cerrar |
| RF-182 | Si el equipo no puede mostrar la ventana (no es Windows, WebView2 no está según la clave `pv` del runtime, falta pywebview, el motor no es WebView2, pywebview falla o la interfaz no carga en 60 s; eran 30 hasta el 2026-12-24) o si `silice.toml` pide `[interfaz] abrir_en = "navegador"`, Sílice abre el navegador como antes y deja un AVISO en la consola y en el registro con el motivo; `arrancar --sin-ventana` fuerza el navegador sin aviso y `--sin-navegador` no presenta nada | Esencial | UC-24 | `tests/unit/test_ventana.py` (WebView2 por registro, motor, plazo), `tests/unit/test_lanzador.py` (respaldo y avisos), `tests/unit/test_ajustes.py` (`abrir_en`) |
| RF-183 | Una segunda ejecución con Sílice en marcha no lanza otra instancia ni otra ventana: trae al frente la ventana del lanzador vivo; si la instancia viva no tiene ventana, abre el navegador como antes | Deseable | UC-24 | `tests/unit/test_lanzador.py` (segunda ejecución) y `tests/unit/test_ventana.py` (`traer_al_frente`); V5 |
| RF-184 | La ventana no amplía la superficie de ataque: misma página, mismo origen, misma CSP y misma cookie que en el navegador; ninguna función de Python expuesta a la página (`js_api` es un `PuenteCerrado` sin ningún atributo, para que la búsqueda por `getattr` de pywebview no recorra los atributos de `None`), sin herramientas de desarrollo ni puerto de depuración y sin acceso a archivos locales desde la página. Riesgo residual aceptado: pywebview sigue inyectando `window.pywebview` y atendiendo sus mensajes internos (mover la ventana, su estado compartido, eventos del DOM), que no llegan a Sílice; solo los puede mandar un guion que ya corre en la página, y la CSP `script-src 'self'` limita ese guion al de Sílice. (2026-11-07, decisión de Eugenio) El perfil de WebView2 no es privado: vive en `<datos>\perfil_ventana` y guarda solo lo que la página deja en `localStorage` (tamaño de letra y zoom de la Hoja) y la caché del navegador, junto a las bases que ya están en esa carpeta; la sesión no queda en él porque `silice_sesion` no lleva `Max-Age` ni `Expires`. El entorno de Uvicorn no hereda ninguna variable `WEBVIEW2_*` y, si el lanzador ve pedido el puerto de depuración, lo avisa; la capa `escritorio` cabe en el tope de RNF-19 | Esencial | UC-24 | `tests/unit/test_ventana.py` (ajustes de pywebview; el puente cerrado contra `js_bridge_call` e `inject_pywebview` reales de pywebview 6.2.1; la cookie sin vencimiento), `tests/unit/test_lanzador.py` (entorno y aviso), `tests/unit/test_manifiesto.py` (versiones fijas); tamaño contra RNF-19 en la CI; la humo por CDP (V4, pendiente) |

Enmienda a RF-97: el acceso directo «Sílice» abre la ventana propia (RF-180) y el navegador queda de respaldo (RF-182);
los cinco accesos llevan el ícono de Sílice, no el de Python. Enmienda a los rulings RT-3 y RT-5 de la ruta
(`docs/planes/RUTA_SESIONES.md` §2, misma fecha y mismo carácter provisional): pywebview en vez de Tauri v2; puerto fijo
y sin clave por IPC (la cubre RT-9).

Corrección del 2026-11-07 (árbitro único de F5, F7 y F8, `docs/bitacora/arbitrajes/fases-f5-f7-f8-claude-xhigh.md`,
V1 y MENOR de F5 ventana): RF-180 y RF-184 cambian de texto. El modo privado borraba `localStorage` en cada arranque y
el tamaño de letra y el zoom de la Hoja volvían a «Normal»; Eugenio decidió guardar el perfil en la carpeta de datos
(ratificado en el diseño, §10). `js_api` pasa de `None` a un objeto sin atributos; el riesgo que queda se escribe en
RF-184.

## Enmienda (2026-11-06): F7, la ayuda dentro de Sílice y la primera vez

Fase 2 del [plan de la tanda de detalles](planes/PLAN_TANDA_DETALLES.md) y §2.6 de la
[especificación del rediseño del marco](especificaciones/2026-10-26-rediseno-marco-obras-design.md). Numeración del ruling del
orquestador para las fases en paralelo: F7 usa RF-185 a RF-189. **RF-160 y RNF-30** los reservó el diseño de la bienvenida
([2026-10-21-bienvenida-casos-proyectos-design.md](especificaciones/2026-10-21-bienvenida-casos-proyectos-design.md) §14), pero
nunca se escribieron aquí aunque la bienvenida ya está construida; se registran ahora con el texto de ese diseño. RF-161 a RF-166
siguen reservados por ese diseño y sin escribir: no son de F7. Los textos de la ayuda viven en un solo catálogo,
`frontend-desktop/src/comun/ayuda/textos.ts` y `empiezaAqui.ts`.

| ID | Requisito | Prioridad | Caso de uso | Criterio de aceptación |
|---|---|---|---|---|
| RF-160 | Una instalación sin cuentas emite al arrancar un código de instalación de un solo uso, y la interfaz permite canjearlo, solo desde el propio equipo, para crear el primer administrador, con el mismo freno y el mismo bloqueo que el acceso; el código no se registra ni se devuelve | Esencial | UC-21 | cinco intentos errados bloquean quince minutos y dos canjes simultáneos crean una sola cuenta: `tests/unit/test_api_primer_arranque.py` (`test_cinco_codigos_errados_bloquean_quince_minutos_incluso_al_correcto`, `test_dos_reclamos_simultaneos_por_la_api_dejan_una_sola_cuenta`), `test_cuentas_carrera_reclamo.py`, `test_aplicacion_primer_arranque.py` y `test_api_lifespan_primer_arranque.py`; la pantalla, `bienvenida/Bienvenida.test.tsx` y `App.bienvenida.test.tsx` |
| RF-185 | Cada pantalla de las secciones de la obra, de las herramientas de Producción, Auditoría y Precios y de Pendientes lleva un «¿Qué es esto?» plegado (el mismo componente de las pestañas del Presupuesto) que dice para qué sirve y enlaza su guía y los términos del glosario que usa; el Presupuesto lo lleva por pestaña y una pantalla que la cuenta no puede usar no lo ofrece | Esencial | UC-12 | `paginas/ayuda/catalogo.test.ts` (cobertura de las 16 pantallas de la obra y las 13 de los espacios) y `AyudaDeLaPantalla.test.tsx` |
| RF-186 | La Ayuda de la Cuenta trae cuatro guías por tarea en español llano (montar un presupuesto, enviarlo a aprobación, actualizar precios, auditar un libro), con quién las hace y pasos que nombran cada control con su texto exacto | Esencial | UC-12 | `catalogo.test.ts`: todo texto entre comillas angulares de la ayuda existe tal cual en el código del front o de `aplicacion/`; `paginas/acerca/Acerca.test.tsx` |
| RF-187 | La Ayuda trae un glosario en orden alfabético de los términos que la interfaz usa sin explicar (al menos APU, FCAS, valor ganado, reajuste, línea base y lista para armar), con definiciones fieles a cómo los usa Sílice y sin normas ni cifras que el programa no aplique | Esencial | UC-12 | `catalogo.test.ts` (términos, orden y la guardia del FCAS) |
| RF-188 | La Vista general muestra «Empiece aquí» la primera vez, según el papel y derivado de los datos, sin guardar nada en el navegador: a quien administra mientras su cuenta sea la única activa, a quien arma o solo revisa mientras no vea ninguna obra; un dato que no se pudo leer no lo abre | Esencial | UC-12, UC-21 | `paginas/ayuda/empiezaAqui.test.ts` y el bloque «Empiece aquí» de `paginas/inicio/VistaGeneral.test.tsx` |
| RF-189 | Cada parte de la Ayuda (cada guía, cada término, «Empiece aquí») se puede enlazar con `?tema=`, y el enlace lleva el foco a esa parte; los enlaces de la ayuda preguntan antes de salir con cambios sin guardar, y la ayuda se lee aunque falle la lectura de la versión del programa | Deseable | UC-12 | `Acerca.test.tsx` |
| RNF-30 | La ayuda se entiende sin formación previa | Deseable | — | se mide con RNF-10 (caso con persona de la fase Med); pendiente |

Enmienda a UC-12: además del recorrido guiado, la ayuda de cada pantalla, las guías, el glosario y «Empiece aquí» orientan a
quien empieza. La matriz de trazabilidad (§4) tiene su fila «ayuda y primera vez».

## Enmienda F5 vial (2026-11-06): lecciones del presupuesto vial revisado en local

Diseño [2026-11-03-presupuesto-vial-real-design.md](especificaciones/2026-11-03-presupuesto-vial-real-design.md), construido
con las **decisiones provisionales del 2026-11-06** (recomendaciones del orquestador a las preguntas de su §10, pendientes de
que Eugenio las ratifique; están anotadas en el diseño). Nada de esto toca `core/`: el alias de tonelada y litro en el núcleo
(punto 5A) sigue en el PR #100, a la espera del tutor. Numeración reservada para esta enmienda: RF-170 a RF-179.

| ID | Requisito | Prioridad | Caso de uso | Criterio de aceptación |
|---|---|---|---|---|
| RF-170 | El catálogo vial tiene las partidas de movilización de equipos (viaje), limpieza de la superficie (m²), transporte del fresado medido suelto (m³), señalización y control de tránsito (día), captafaros (unidad) y demarcación de superficie (m²), con código provisional correlativo; las geométricas se derivan del tramo solo si el tramo declara su dato (limpieza de un riego, esponjamiento del fresado sin valor por defecto, área y número de cada elemento, captafaros declarados), y un tramo de antes deriva lo mismo que antes | Esencial | tramos viales | `tests/unit/test_vial_partidas_f5.py` |
| RF-171 | El fresado puede medirse en m² (con su espesor) y la colocación de la carpeta en t, cada variante con su código; VR1 mide también la colocación en t y VR7 la casa por su código | Deseable | tramos viales | `tests/unit/test_vial_partidas_f5.py` |
| RF-172 | Un tramo declara si su obra mide el transporte de la mezcla en t·km o en t por banda de distancia; por banda, deriva la partida en t y VR4 compara toneladas (ERROR), la distancia del tramo frente a la banda «mínimo-máximo» de la partida (ADVERTENCIA si cae fuera) y declara INFO si la partida no dice su banda o el tramo no dice su distancia | Esencial | tramos viales | `tests/unit/test_vial_banda_f5.py`, `tests/integration/test_migracion_vial_transporte.py` |
| RF-173 | El desperdicio de un material va dentro de la cantidad (neta × (1 + porcentaje)), exacto y sin tocar el contrato del núcleo; la cantidad neta y el porcentaje quedan en una traza del caso que solo se muestra mientras la cantidad guardada siga siendo la que resultó | Esencial | UC-10, UC-11 | `tests/unit/test_aplicacion_desperdicio.py`, `tests/integration/test_migracion_apu_desperdicio.py` |
| RF-174 | Componer acepta un porcentaje de desperdicio por material; el servidor calcula la cantidad, la evalúa, la guarda y dice «0,52 (0,50 + 4 %)»; la precarga devuelve la neta y el porcentaje, y una fila sin desperdicio viaja igual que antes | Esencial | UC-10, UC-11 | `tests/unit/test_api_composicion.py` (desperdicio), `paginas/componer/Desperdicio.test.tsx` |
| RF-175 | Un libro con un APU por hoja y solo valores se lee con un perfil hermano (`apu_por_hoja`), la misma guardia y el mismo modelo, por rótulos y sin perder renglones sin número; su composición pasa al núcleo con el desperdicio dentro de la cantidad | Esencial | UC-25 | `tests/unit/test_hoja_empresa_apu_por_hoja.py` |
| RF-176 | Cada hoja de ese libro se recalcula y se compara con su precio impreso (hasta un centavo no hay hallazgo; si la diferencia se explica por el redondeo por renglón, INFO que lo dice; si no, ERROR); el financiamiento o el bono por renglón distintos de cero la hacen no evaluable y un impuesto dentro del APU es ADVERTENCIA | Esencial | UC-25 | `tests/unit/test_fusion_apu_por_hoja.py` |
| RF-177 | Con el libro de presupuesto, cada renglón se enlaza con su hoja de APU por el número; las diferencias de precio unitario y de cantidad y los renglones u hojas sin pareja son hallazgos con su `HOJA!CELDA`; las unidades que el perfil traduce y la banda de distancia leída de la descripción quedan dichas (INFO); el perfil de un libro real vive en la carpeta de datos de la instalación y gana al del paquete; si la hoja del presupuesto parece de otra obra (de dos o más renglones enlazados, menos de la mitad con la cantidad de su APU), AH11 lo advierte (E2E-2, 2026-11-13) | Esencial | UC-25 | `tests/unit/test_fusion_apu_por_hoja.py`, `tests/unit/test_api_libros_replica.py` (apu por hoja) |
| RF-178 | La pantalla de auditar recibe el libro de APU y, opcional, el de presupuesto, deja elegir el perfil de la lista de la instalación y del paquete (con la hoja del presupuesto que lee cada uno, sin rutas del disco; E2E-2, 2026-11-13), y muestra el precio de cada hoja (impreso y de Sílice, presentados por el servidor), los hallazgos con su celda, el perfil y la hoja usados, el aviso de otra obra y el desperdicio; nada se guarda | Esencial | UC-25 | `paginas/auditoria/AuditarApuPorHoja.test.tsx`, `tests/unit/test_api_libros_replica.py` (apu por hoja) |

**Añadido el 2026-11-07** (correcciones del árbitro único de F5, F7 y F8, `docs/bitacora/arbitrajes/fases-f5-f7-f8-claude-xhigh.md`,
F5 vial P1, P3, P4 y P9):

| ID | Requisito | Prioridad | Caso de uso | Criterio de aceptación |
|---|---|---|---|---|
| RF-179 | Un libro con un APU por hoja hostil o con valores imposibles no tumba el servidor: se leen solo las hojas del prefijo del perfil y la del presupuesto, cada fila hasta su última celda real (una hoja que declara una dimensión enorme no se materializa); un rendimiento que no es mayor que cero, una cantidad, un precio, un desperdicio o un porcentaje negativos y un coeficiente de depreciación fuera de (0; 1] hacen la hoja no interpretable (422) con su `HOJA!CELDA`; dos hojas con el mismo número de renglón son una ADVERTENCIA (AH10) y el presupuesto se enlaza con la primera; las cifras de la banda de distancia se leen con coma decimal y punto de miles, y una que no sigue la regla no se adivina | Esencial | UC-25 | `tests/unit/test_fusion_apu_por_hoja.py` (hojas huecas, número repetido, banda con miles), `tests/unit/test_hoja_empresa_apu_por_hoja.py` (valores que el núcleo no admite), `tests/unit/test_api_libros_replica.py` (422 con la celda) |

La matriz de trazabilidad (§4) tiene su fila «presupuesto vial revisado en local».

## Enmienda (2026-11-13): prueba de punta a punta, hecha en local con un presupuesto vial real

**PROVISIONAL, POR RATIFICAR:** la prueba de punta a punta, hecha en local con un presupuesto vial real (su informe vive
solo en el equipo de Eugenio, nunca en el repositorio), dejó defectos que se corrigieron en tres líneas; cada decisión se simuló con datos ficticios y
espera que Eugenio la ratifique. Bitácoras: [vial](bitacora/2026-11-13-e2e-vial.md),
[plan y precios](bitacora/2026-11-13-e2e-precios.md) y [front y textos](bitacora/2026-11-13-e2e-front.md). Nada de esto
toca `core/`. Numeración: el siguiente al más alto asignado (RF-189); RF-161 a RF-166 siguen reservados por el diseño de la
bienvenida. El selector del perfil del libro y AH11 no tienen fila nueva: enmendaron RF-177 y RF-178 (E2E-2). RF-192
enmienda RF-172.

| ID | Requisito | Prioridad | Caso de uso | Criterio de aceptación |
|---|---|---|---|---|
| RF-190 | Por cada partida que derivan los tramos, si el presupuesto la trae con origen «tramo:» y también con otro origen (escrita a mano o traída de otro cómputo), VR8 da una ADVERTENCIA con la cantidad de cada origen, sus orígenes y la suma, también si el renglón a mano se agregó después de llevar los tramos; con unidades distintas no suma; una partida que viene solo de los tramos o solo de otro origen, o que los tramos no derivan, no da aviso (código: `adapters/vial/reglas.py`, `_vr8` dentro de `auditar_vial`). 2026-11-13, provisional, por ratificar (vial D1) | Esencial | tramos viales | `tests/unit/test_vial_duplicado_vr8.py`, `tests/integration/test_api_vial_llevar.py` (llevar, agregar el renglón a mano y la auditoría trae VR8) |
| RF-191 | La imprimación o el riego de adherencia de un tramo puede declarar `suministro` (su APU ya trae el ligante): no se deriva el ligante y la dosis es opcional; si se escribe, VR3 sigue midiendo el residual, y un ligante aparte en el presupuesto es VR7. La demarcación de tipo `captafaros` (número obligatorio, `lineas` vacía o 1) deriva solo las unidades, sin línea ni pintura. El CSV lee la columna opcional `suministro` (`sí` o `no`; vacía es «no») y un CSV o un tramo guardado de antes se lee y deriva igual. Llevar sigue siendo todo o nada, y su 404 dice cómo declararlo cuando falta el APU de un ligante o de la línea o la pintura de una línea con captafaros (código: `adapters/vial/modelo.py`, `derivacion.py`, `tabular.py`; `aplicacion/vial.py`; `aplicacion/hoja_vial.py`, `pistas_de_lo_que_falta`; `api/esquemas_vial.py`). 2026-11-13, provisional, por ratificar (vial D2) | Esencial | tramos viales | `tests/unit/test_vial_suministro_captafaros.py`, `tests/integration/test_api_vial_llevar.py` (el 404 con la pista del ligante), `tests/unit/test_vial_partidas_f5.py` |
| RF-192 | Enmienda RF-172: si el renglón no declara su banda de distancia, VR4 la lee de la descripción del APU de la partida con el `patron_banda` del perfil `apu_por_hoja` (el local de la instalación, si lo hay) y la misma lectura que el AH9, que lee también «mayores de» y «más de»; la banda declarada en el renglón sigue mandando; el mensaje dice de dónde salió la banda, cita la descripción que no la dice, advierte una cifra mal escrita o una banda al revés y, sin lector, no culpa a la descripción (código: `aplicacion/cifras.py`, `leer_banda`; `aplicacion/vial.py`, `lector_de_banda`; `adapters/vial/reglas.py`, `ReglasViales(lector_de_banda=…)`; `adapters/hoja_empresa/perfiles/apu_por_hoja.json`). 2026-11-13, provisional, por ratificar (vial D3) | Deseable | tramos viales, UC-25 | `tests/unit/test_vial_banda_descripcion.py`, `tests/unit/test_vial_banda_f5.py` (el mensaje sin lector) |
| RF-193 | Al guardar la primera versión sin plan elegido, el plan por rendimientos se arma en la primera unidad que cabe en la matriz de 500 períodos: días, semanas de 5 días hábiles o meses de 20; si no es por días, el mensaje de guardado lo dice y remite a «Plan y equilibrio»; si ni en meses cabe, 422 con la salida (crear el plan allí y asignar más cuadrillas a las partidas largas); una obra que cabe por días guarda el mismo plan que antes (código: `aplicacion/plan_rendimientos.py`, `plan_que_cabe`; `aplicacion/hoja_guardado.py`, `_con_plan_que_cabe`; `aplicacion/hoja.py` sin cambios). 2026-11-13, provisional, por ratificar (precios D-2) | Esencial | UC-15, UC-16 | `tests/unit/test_plan_rendimientos.py` (`test_la_primera_version_de_una_obra_de_600_dias_se_guarda_por_semanas_y_lo_dice`, `test_si_tampoco_cabe_en_semanas_va_por_meses_de_20_dias_habiles`, `test_si_ni_en_meses_cabe_lo_dice_con_la_salida`, `test_la_primera_version_de_la_vivienda_por_el_servicio_sigue_por_dias_sin_aviso`) |
| RF-194 | La lista para armar de una carpeta se puede crear también desde una lista de la empresa en la moneda de la carpeta: se copia tal cual, sin tasa del BCV, como lista global; una lista en otra moneda o que no es de empresa se rechaza (409) y la petición sin `lista_id` es 422. `GET /v1/carpeta` dice las listas de la empresa que sirven; Componer las ofrece en «Sin lista de precios para armar» («Usar la lista de la empresa «…»») y «Precios de la empresa», al crear la lista, «Usarla como lista para armar», solo a quien tiene `editar_hoja` (código: `aplicacion/listas_para_armar.py`, `_desde_empresa` y `listas_de_empresa_para_armar`; `api/rutas/carpeta.py`; `paginas/componer/AvisoSinLista.tsx`; `paginas/precios_empresa/index.tsx`). 2026-11-13, provisional, por ratificar (precios D-7) | Esencial | UC-10, UC-17 | `tests/unit/test_listas_para_armar.py`, `tests/unit/test_api_carpeta.py` (201 en USD sin tasa, 409, 422), `paginas/componer/Moneda.test.tsx`, `paginas/precios_empresa/PreciosEmpresa.test.tsx` (el botón solo con permiso de armar) |
| RF-195 | Al elegir el archivo de una lista de la empresa, Sílice lo revisa sin escribir (`POST /v1/precios-empresa/listas/revision`): cuántas filas reconoce el catálogo, los insumos nuevos (con su tipo, su unidad y su precio en es-VE) y el aviso de cada fila con una descripción conocida y otra unidad; los nuevos se dan de alta en el catálogo solo si la persona marca «Dar de alta en el catálogo los insumos nuevos al crear la lista»; los de otra unidad nunca; dos filas del mismo insumo nuevo con precios distintos son 422 y no se escribe nada; la respuesta de crear dice lo dado de alta, lo de otra unidad y el número de la lista; una fila sin fecha o sin fuente toma las de la lista (código: `aplicacion/precios_empresa.py`, `revisar_archivo` y `crear_lista(..., dar_de_alta)`; `api/rutas/precios_empresa.py`; `paginas/precios_empresa/index.tsx` y `logica.ts`). 2026-11-13, provisional, por ratificar (precios D-8 y D-11) | Esencial | UC-17 | `tests/unit/test_precios_empresa_altas.py`, `tests/unit/test_api_precios_empresa.py`, `paginas/precios_empresa/PreciosEmpresa.test.tsx` y `logica.test.ts` |
| RF-213 | El presupuesto del borrador vivo de la Hoja sale en PDF (`GET /v1/hoja/borradores/{id}/pdf`, «Descargar PDF» junto a «Descargar Excel»): encabezado con la obra, la versión (o «Borrador sin guardar», y los cambios sin guardar si los hay), la fecha del presupuesto, la de emisión, la moneda y el resumen de la auditoría; cada partida con número, código, descripción, unidad, cantidad, precio unitario y total; el subtotal, el IVA y el total con IVA de `aplicacion/impuestos.py`; y un APU por página con sus grupos (materiales, equipos, mano de obra), su subtotal por unidad de partida, los parámetros y el cierre hasta el precio unitario. Con `?partida=` sale solo el APU de esa partida (404 si no tiene uno valorado). Las cifras son las del servidor, con coma decimal y punto de miles; el texto de la persona no se interpreta; carta, letra Vera incrustada, encabezado de la tabla en cada página y «Página n de N». El acceso es el del Excel (una cuenta con `LEER_PROYECTO`, su borrador; la clave de API, 403) y no escribe nada. Si algún renglón tiene frente (RF-211), las partidas salen por frente, con el subtotal de cada uno (los de `vistas/frentes`) y los renglones sin frente al final; `?agrupar=ninguno`, en una sola lista; sin frentes, un solo grupo como antes (ronda 1 del árbitro de la ola 2, hallazgo 8) (código: `aplicacion/presupuesto_pdf.py`; `api/rutas/hoja_exportar.py`; `paginas/hoja/BotonPdf.tsx`, `logicaPdf.ts`). 2026-11-13, provisional, por ratificar (ola 2, línea 4, D-PDF-1 a D-PDF-4) | Esencial | UC-15 | `tests/unit/test_presupuesto_pdf.py`, `tests/unit/test_api_hoja_pdf.py`, `tests/integration/test_api_hoja_libro.py` (el PDF por frente), `paginas/hoja/BotonPdf.test.tsx` |
| RF-214 | Un índice mensual en bolívares ya importado (UC-17) se expresa en USD para el reajuste de un contrato en dólares: el valor de cada mes es el índice ÷ el promedio de la tasa del BCV (venta por omisión, o compra) de cada día del mes, con la tasa aplicable de cada día (S1-R1) y el tope de 7 días (S1-R2); un mes con un día sin tasa no se expresa y se dice cuáles faltan. `POST /v1/indices/en-usd/ver` muestra la serie nueva (`<código>-USD` o `-USD-COMPRA`, unidad `indice_usd`), sus meses, la cuenta del primer y el último mes en es-VE y la huella, sin escribir; `POST /v1/indices/en-usd/confirmar` la guarda como una importación con huella, fuente e informe (las importaciones citadas y la cuenta de cada mes), con la persona de la sesión como responsable; la misma huella no escribe dos veces y una huella vieja es 409. La cláusula de reajuste la cita como cualquier serie: el núcleo no cambia, la advertencia S1-R11 desaparece y el estudio se recalcula igual (RNF-14); la advertencia de un índice en Bs en un proyecto en USD dice la salida (código: `aplicacion/indices_usd.py`; `api/rutas/indices.py`; `aplicacion/reajuste.py`, `avisos_con_remedio`; `paginas/indices/EnUsd.tsx`, `logicaUsd.ts`). 2026-11-13, provisional, por ratificar (ola 2, línea 4, D-USD-1 a D-USD-4) | Esencial | UC-17, UC-18 | `tests/unit/test_indices_usd.py`, `tests/unit/test_api_indices_usd.py` (de punta a punta: 18.000,00 USD con el índice en USD, 34.200,00 USD y la advertencia con el índice en Bs), `paginas/indices/EnUsd.test.tsx` |

La matriz de trazabilidad (§4) tiene su fila «prueba de punta a punta».

## Enmienda (2026-11-13, ola 2, línea 1): re-congelado de la Hoja, plan por períodos y Control

**PROVISIONAL, POR RATIFICAR:** lo que dejó la prueba de punta a punta para `aplicacion/hoja.py` (archivo congelado del
experimento, re-congelado con acta: [2026-11-13-recongelado-experimento-2.md](bitacora/2026-11-13-recongelado-experimento-2.md))
y las notas del árbitro sobre el plan y Control. Cada decisión se simuló con datos ficticios
([bitácora](bitacora/2026-11-13-ola2-recongelado-y-plan.md)). Nada toca `core/`. La línea 1 usa RF-196 a RF-199.

| ID | Requisito | Prioridad | Caso de uso | Criterio de aceptación |
|---|---|---|---|---|
| RF-196 | Al declarar la línea base de control, los días hábiles por período se proponen desde el plan de la versión: 1 si sus períodos son «Dia n» (o «Día n»), 5 si son «Semana n» y 20 si son «Mes n»; si el plan mezcla unidades, usa otras etiquetas o no existe, 20 (un mes) con un aviso que lo dice. La pantalla llena el campo con la propuesta (`GET /v1/control/dias-por-periodo`) y lo escrito manda; sin días (en blanco o sin el campo) la línea base toma los del plan (código: `aplicacion/control.py`, `dias_de_las_etiquetas` y `dias_por_periodo_del_plan`; `api/rutas/control.py`; `paginas/control/PestanaLineaBase.tsx`). 2026-11-13, provisional, por ratificar | Esencial | UC-19 | `tests/unit/test_control_dias_del_plan.py`, `tests/integration/test_ui_control.py` (OB-S2 en semanas da 5), `tests/unit/test_api_control.py` (la ruta, el 404 y la línea base sin días), `paginas/control/Control.test.tsx` («los días por período salen del plan») |
| RF-197 | El campo «Partida» de una valuación ofrece cada renglón del presupuesto de la línea base, en su orden, con su número y cuántos renglones tiene su código (`GET /v1/control/partidas`); la opción de un código repetido dice «renglón n del presupuesto»; elegirla escribe el código y, si la observación está vacía, «Renglón n»; la ayuda dice que la valuación se revisa con la suma de los renglones del código (el núcleo mide por código). Reajuste sigue con una por código (código: `aplicacion/control.py`, `renglones_de_la_version`; `api/esquemas_partidas.py`, `renglones_a_respuesta`; `comun/partidasDelContrato.ts`; `comun/CampoDePartida.tsx`; `paginas/control/PestanaValuaciones.tsx`). 2026-11-13, provisional, por ratificar | Deseable | UC-19 | `tests/unit/test_api_control.py` (`test_un_codigo_en_dos_renglones_se_ofrece_una_vez_por_renglon`), `paginas/control/PartidasDelContrato.test.tsx` («una vez por renglón») |
| RF-198 | La pestaña «Plan y equilibrio» ofrece también «Meses (20 días hábiles)» para el plan desde los rendimientos; un plan por semanas o por meses se abre con su unidad marcada; las cuadrillas de cada partida se ponen aunque todavía no haya plan (la vista del plan trae `partidas`); el 422 de un plan que no cabe dice la salida que la pantalla permite (otra unidad o más cuadrillas; en meses, más cuadrillas), y el de la primera versión que ni en meses cabe pide asignar cuadrillas y hacer el plan por meses (código: `aplicacion/plan_rendimientos.py`; `aplicacion/hoja_vista.py`, `vista_plan`; `api/esquemas_hoja.py`; `paginas/hoja/PestanaPlan.tsx`). 2026-11-13, provisional, por ratificar | Esencial | UC-15, UC-16 | `tests/unit/test_plan_rendimientos.py` (`test_la_ruta_en_meses`, `test_sin_plan_la_vista_trae_las_partidas_para_poner_las_cuadrillas`, `test_en_meses_demasiado_largo_solo_queda_asignar_cuadrillas`), `paginas/hoja/PlanRendimientos.test.tsx` |
| RF-199 | Enmienda RF-56 y RF-193: la pestaña Precios dice «Sin referencia ni cotización: el precio no tiene fuente» solo si el precio tampoco trae una fuente declarada (la de su `PrecioOrigen` que no sea el `origen` de una lista heredado por un precio sin fila propia); `hoja.crear_primera_version` sin plan arma el de `plan_que_cabe` (días, semanas o meses), como la ruta del producto; el Estado de un renglón no repite el hallazgo que cita a otro renglón de la misma partida; un cambio solo en las especificaciones de un renglón de la versión (p. ej. la directiva `_frente`) es un cambio que se guarda (código: `aplicacion/hoja.py`, `_fuentes_heredadas`, `_estado_de_precio`, `con_plan_por_rendimientos`, `estado_de_items`, `_cambios_de_especificaciones`). 2026-11-13, provisional, por ratificar | Esencial | UC-15, UC-16 | `tests/integration/test_precios_fuente_declarada.py`, `tests/unit/test_hoja_recongelado_2.py`, `tests/unit/test_aplicacion_hoja_guardado.py` (`test_poner_solo_el_frente_de_un_renglon_guarda_la_version_y_el_frente_vuelve`) |

## Enmienda (2026-11-13, ola 2, línea 3): el libro por frentes

**PROVISIONAL, POR RATIFICAR.** La prueba local del libro vial real (un libro de APU por frente y un presupuesto con una
hoja por frente; [bitácora](bitacora/2026-11-13-libro-vial-real-local.md) §3) dejó cuatro límites del lector y dos
funciones que faltaban: llevar el libro auditado a la Hoja y agrupar el presupuesto por frente. Cada decisión se simuló con
casos ficticios ([bitácora de la línea](bitacora/2026-11-13-ola2-libro-por-frentes.md)). `core/` no cambia. RF-205 a
RF-212 son los de esta línea (reparto de la ola 2).

| ID | Requisito | Prioridad | Caso de uso | Criterio de aceptación |
|---|---|---|---|---|
| RF-205 | El perfil de un libro con un APU por hoja puede declarar varias hojas de presupuesto (`presupuesto.hojas`, una por frente) en vez de una (`presupuesto.hoja`), nunca las dos ni repetidas; con varias hojas, el precio unitario se compara renglón por renglón en cada hoja (AH5, que dice la hoja) y la cantidad de la cabecera del APU, una vez, con la suma de las hojas que traen ese renglón (AH6 y AH11); con una hoja todo es como antes (código: `adapters/hoja_empresa/perfil_apu_por_hoja.py`, `_hojas_presupuesto`; `fusion/apu_por_hoja.py`, `_renglones`, `_enlace`, `_otra_obra`). Libro por frentes D1 | Esencial | UC-25 | `tests/unit/test_libro_por_frentes.py` (varias hojas, la suma, AH11 con la suma, las hojas mal declaradas) |
| RF-206 | Una segunda fila de impuesto («Otros impuestos») se declara en el perfil (`porcentajes.otros_impuestos`) y se suma al impuesto de la hoja, con la celda de cada una; AH4 dice el total y las dos partes; sin declararla, la fila no se lee (código: `perfil_apu_por_hoja.py`, `_PORCENTAJES_OPCIONALES`; `lector_apu_por_hoja.py`; `ApuLeido.otros_impuestos`). D2 | Deseable | UC-25 | `tests/unit/test_libro_por_frentes.py` (la segunda fila se suma, sin declararla no se lee, AH4) |
| RF-207 | Las hojas del libro de APU que no empiezan por el prefijo del perfil se dicen en un solo hallazgo AH12 (Información, en la A1 de la primera), por su nombre y sin leerlas (a lo sumo diez nombres y «y n más») (código: `fusion/apu_por_hoja.py`, `_sin_prefijo`; `lector_apu_por_hoja.es_hoja_de_apu`). D3 | Deseable | UC-25 | `tests/unit/test_libro_por_frentes.py` (AH12), `tests/unit/test_fusion_apu_por_hoja.py` (las hojas huecas siguen sin leerse) |
| RF-208 | Las hojas del presupuesto se eligen aparte del perfil: `POST /v1/libros/hojas` dice las hojas de un libro subido (sin leer celdas) y `POST /v1/libros/apu-por-hoja` acepta `hoja_presupuesto` una vez por hoja; una hoja que no está se rechaza (422) diciendo las que hay; el informe dice todas las hojas leídas (`hojas_presupuesto`); la pantalla, al elegir el presupuesto, ofrece sus hojas con las del perfil marcadas (código: `api/rutas/libros.py`; `paginas/auditoria/AuditarApuPorHoja.tsx`). D4 | Esencial | UC-25 | `tests/unit/test_api_libros_frentes.py`, `tests/unit/test_libro_por_frentes.py` (la hoja elegida), `paginas/auditoria/AuditarApuPorHoja.test.tsx` (libro por frentes) |
| RF-209 | Quien administra la empresa pone un perfil local del libro desde «Cuenta › Empresa» (`POST /v1/admin/empresa/perfiles-libros`): se valida entero antes de escribirlo (422 con el motivo), no pisa uno que ya está sin «Reemplazar» (409), ni con «Reemplazar» un JSON de otro tipo de perfil con ese nombre (409), pesa a lo sumo 64 KiB, su `patron_banda` no pasa de 300 caracteres ni lleva una repetición dentro de otra sin un separador fijo detrás de su parte variable, una alternativa dentro de una repetición, una referencia hacia atrás ni más de una parte variable abierta (que pueda quedarse con los mismos caracteres que lo que la sigue), y acepta las bandas con punto de miles «\d{1,3}(?:\.\d{3})*» (también al leerlo de la carpeta; ronda 1 del árbitro de la ola 2, hallazgos 4 y 10, y ronda 2, R2-1; código: `adapters/hoja_empresa/retroceso.py`) y su nombre sale del JSON, nunca de una ruta; se escribe en `<carpeta de datos>/perfiles_libros/` (o la de `SILICE_PERFILES_LIBROS`) (código: `perfil_apu_por_hoja.instalar_perfil_apu_por_hoja`; `api/rutas/admin_empresa.py`; `paginas/administracion/PerfilesDeLibros.tsx`). D5 | Esencial | UC-21, UC-25 | `tests/unit/test_libro_por_frentes.py` (poner un perfil, el patrón de la banda, otro tipo), `tests/unit/test_api_libros_frentes.py` (201, 409, 200 al reemplazar, 422, 403 a quien arma), `paginas/administracion/PerfilesDeLibros.test.tsx` |
| RF-210 | El libro auditado se lleva a la Hoja de una obra sin versiones sin teclear (`POST /v1/hoja/libro`, solo una cuenta con `editar_hoja`): cada APU usado entra al catálogo con sus materiales, equipos, mano de obra, rendimiento y precios en la lista para armar (reutilizado si ya está igual; variante «-B» si el código está con otro APU) y cada precio que puso el libro lleva su referencia «libro, HOJA!CELDA»; cada renglón del presupuesto (o, sin presupuesto, cada APU con su cantidad) es un renglón TABULAR con origen `libro:HOJA!CELDA` y su frente; los porcentajes del libro son los del borrador; llevar otra vez reemplaza los renglones de las mismas hojas; una obra con versiones, otra moneda que la carpeta o que la obra (409: Sílice no convierte los precios del libro; ronda 1 del árbitro de la ola 2, hallazgo 1) o porcentajes distintos entre hojas (422) no se llevan; si algo falla al final, no queda nada (el catálogo se deshace y el borrador vuelve a como estaba); la respuesta dice por partida el P.U. del libro, el de la Hoja y si casan (código: `aplicacion/libro_a_la_hoja.py`; `api/rutas/hoja_libro.py`; `paginas/auditoria/AuditarApuPorHoja.tsx`, `LlevarALaHoja`). D6 | Esencial | UC-25, UC-15 | `tests/integration/test_api_hoja_libro.py`, `paginas/auditoria/AuditarApuPorHoja.test.tsx` (llevar a la Hoja) |
| RF-211 | El presupuesto de la Hoja se agrupa por frente (`GET /v1/hoja/borradores/{id}/vistas/frentes`): el servidor da el subtotal de cada frente (suma de cantidad × P.U. de sus renglones; un renglón pendiente se cuenta aparte y no suma) y el total general, en el orden en que aparece cada frente y con los renglones sin frente al final, rotulados «(sin frente)» en la pantalla y en el PDF (ronda 2 del árbitro de la ola 2, R2-N2); la pestaña Presupuesto lo muestra a pedido y no calcula (código: `aplicacion/frentes.py`, `por_frentes`; `api/rutas/hoja_frentes.py`; `paginas/hoja/PresupuestoPorFrentes.tsx`). D8 | Esencial | UC-15 | `tests/integration/test_api_hoja_libro.py` (agrupado por frente, una obra sin frentes), `paginas/hoja/PresupuestoPorFrentes.test.tsx` |
| RF-212 | El frente de un renglón propio se pone o se quita a mano (`PUT /v1/hoja/borradores/{id}/frentes`, solo con `editar_hoja`; 422 si el renglón no es propio o si el frente se llama «Sin frente» o «(sin frente)», como el grupo de los renglones sin frente, lo que vale también para los frentes del libro que se lleva (R2-N2); 409 con un `rev` viejo) y viaja con el renglón como la directiva `_frente` de sus especificaciones: se guarda con la versión y vuelve al abrirla; R4 no la lee (código: `aplicacion/frentes.py`, `con_frente` y `poner_frentes`). D7 | Esencial | UC-15 | `tests/integration/test_api_hoja_libro.py` (el frente a mano, los frentes vuelven con la versión, quien revisa no los cambia) |

## Enmienda (2026-11-13): ola 2, línea 2 (pendientes del front y parámetros en Componer)

**PROVISIONAL, POR RATIFICAR:** decisiones simuladas con datos ficticios, con Eugenio ausente
([bitácora](bitacora/2026-11-13-ola2-front.md)). Nada de esto toca `core/` ni los archivos congelados del experimento.
Numeración de la ola 2: la línea 2 usa RF-200 a RF-204; RF-202 a RF-204 quedaron reservados sin usar (nota N7 del árbitro de la ola 2). El nombre accesible del aviso AH11 (su título) precisa RF-178 sin
fila nueva.

| ID | Requisito | Prioridad | Caso de uso | Criterio de aceptación |
|---|---|---|---|---|
| RF-200 | Componer muestra los cuatro parámetros del precio unitario (FCAS, bono de alimentación, administración y utilidad) con coma decimal: con una obra abierta, los de su «Ajustes de costo»; sin obra, los de omisión (`GET /v1/composicion/parametros`). Se pueden cambiar para ensayar; el servidor calcula con lo escrito el desglose en vivo y el precio del mensaje de guardado; no se escriben en la obra ni se guardan con la partida, y el contraste con las reglas sigue sobre la base de omisión. Un parámetro mal escrito o negativo deja el desglose «incompleto» (y 422 al prever o guardar, sin escribir) con un mensaje que nombra el parámetro, y su campo queda marcado; si los parámetros no se pueden leer, se dice y se calcula con los de omisión (código: `aplicacion/componer_parametros.py`; `api/rutas/composicion.py`; `paginas/componer/ParametrosDelPrecio.tsx` y `ComponerPartida.tsx`). 2026-11-13, provisional, por ratificar (ola 2, D6) | Esencial | UC-10, UC-11 | `tests/unit/test_api_composicion.py` (oráculo a mano: la tubería de la línea base con FCAS 5,5, bono 2, adm. 0,12 y util. 0,15 da 10,34; el contraste no cambia), `paginas/componer/ParametrosDelPrecio.test.tsx` |
| RF-201 | En las tablas de insumos de Componer, el precio (o el sueldo) con más de dos decimales que no tecleó la persona se lee con dos en reposo, con el número completo en su descripción emergente; al entrar en la celda se ve y se edita el número completo, que es el que viaja; lo tecleado se ve siempre tal cual, y una nota bajo la tabla lo explica mientras alguna celda se lea así; en el panel de Componer, Esc devuelve la celda al número completo (código: `paginas/componer/TablaInsumos.tsx`; `paginas/hoja/ComponerEnPanel.tsx`). 2026-11-13, provisional, por ratificar (ola 2, D2) | Deseable | UC-10, UC-11 | `paginas/componer/TablaInsumos.test.tsx`, `paginas/hoja/ComponerEnPanel.test.tsx`, `AutocompletadoDeInsumos.test.tsx` (el jornal «12,3400» se lee «12,34») |

## Enmienda (2026-11-28): reestructuración del front (rama `feature/front-b1`)

**En la rama `feature/front-b1`, aún sin fusionar en `main`** (la fusión del PR la decide Eugenio; estado en
[ESTADO.md](ESTADO.md)). Recoge lo que la reestructuración del front agregó al comportamiento del programa, todo fuera
de `core/`, de los archivos sellados por la etiqueta `reglas-congeladas-2026-11-24` y de `aplicacion/hoja.py`: el
registro propio con código de 20 caracteres (C9 y G4; especificación
[2026-11-26-registro-con-codigo](especificaciones/2026-11-26-registro-con-codigo.md)), las notificaciones (C11 y C11b;
[notificaciones por evento](especificaciones/2026-11-26-notificaciones-por-evento.md)), la actividad por persona (C10 y
C10b), la fecha de entrega al cliente (G5) y «Auditar un libro» con su «Qué hacer» (B2;
[ficha B2](especificaciones/2026-11-26-cara-papel-y-resaltador/b2/ficha-b2.md)). Cada requisito describe el código de
la rama al 2026-11-28, con el módulo que lo cumple y las pruebas que lo vigilan. La enmienda **no agrega RNF ni cambia
ninguna cifra o umbral** de los requisitos anteriores. Numeración: el siguiente al más alto asignado (RF-214); RF-202 a
RF-204 siguen reservados sin usar. Las tablas y columnas nuevas están en el [modelo de datos](modelo_datos.md) §12 a §14
(y en su §15, lo que se construyó sin tablas nuevas) y los módulos, en la [arquitectura](arquitectura.md) (enmienda del
2026-11-28).

| ID | Requisito | Prioridad | Caso de uso | Criterio de aceptación |
|---|---|---|---|---|
| RF-215 | Cualquiera, sin sesión, pide una cuenta desde la pantalla de entrada («Crear una cuenta») con su nombre, su correo, un usuario y una contraseña (`POST /v1/solicitudes`): Sílice guarda una **solicitud pendiente, no una cuenta**, con la contraseña en Argon2 y la misma política de usuario y contraseña de siempre. Un usuario que ya es una cuenta o que retiene una solicitud viva (pendiente, o aprobada con el código vigente) da 409 con el mismo mensaje; el alta a mano de una cuenta tampoco pisa una solicitud viva. A lo sumo 5 solicitudes por equipo cada hora (IPv6 agrupada por su prefijo `/64`), contadas en memoria **antes** de Argon2 y también contra los eventos de la base, y a lo sumo 50 pendientes en total (429); un `Origin` ajeno da 403 y un dato inválido, 422 sin repetir lo enviado. Una solicitud rechazada o vencida no retiene su usuario: pedirlo de nuevo reutiliza la fila y lo anota. *Añadido el 2026-11-28:* guardada la solicitud, cada cuenta **activa** que administra las cuentas recibe en la campanita «<nombre> pidió una cuenta» (gravedad información; categoría 6 de RF-219), con el nombre que escribió la persona y sin su correo, su usuario ni código alguno; avisa una sola vez por solicitud (clave `solicitud_cuenta:<id>:<creada>`: pedir de nuevo un usuario rechazado o vencido reutiliza la fila con otra fecha y vuelve a avisar); una petición que termina en 409, 422 o 429 no avisa, y un fallo al avisar se registra sin cambiar el 201, porque el aviso corre en su propia transacción después de confirmar la solicitud (código: `seguridad/solicitudes.py`, `solicitar`, `CupoPorEquipo`, `_exigir_cupo`, `validar_nombre`, `validar_correo`; `seguridad/retencion.py`, `retiene_login`; `api/rutas/solicitudes.py`, `pedir_cuenta`; `aplicacion/avisos_por_evento.py`, `solicitud_de_cuenta`; `api/avisos.py`, `avisar`; `sesion/CrearCuenta.tsx`). C9a y G4 | Esencial | UC-21 | `tests/unit/test_seguridad_solicitudes.py` (`test_solicitar_guarda_una_solicitud_pendiente_y_no_una_cuenta`, `test_cinco_por_equipo_en_una_hora_y_la_sexta_no`, `test_cincuenta_pendientes_en_total_y_la_51_no`, `test_el_cupo_en_memoria_se_cuenta_antes_de_argon2`, `test_ipv6_del_mismo_prefijo_64_comparten_cupo_y_otro_64_no`, `test_crear_usuario_rechaza_el_login_de_una_solicitud_viva`, `test_reutilizar_una_rechazada_anota_la_historia_y_la_marca_reutilizada`), `tests/integration/test_api_solicitudes.py` (`test_cualquiera_sin_sesion_pide_una_cuenta_y_recibe_el_mensaje`, `test_un_login_en_uso_da_409_sin_decir_donde`, `test_la_sexta_del_mismo_equipo_en_una_hora_da_429`, `test_un_origen_ajeno_no_pide_cuentas`, `test_una_solicitud_nueva_avisa_al_administrador_y_a_nadie_mas`, `test_el_aviso_no_lleva_el_correo_ni_el_codigo_ni_la_contrasena`, `test_el_tope_y_el_409_no_avisan_y_cada_solicitud_avisa_una_vez`, `test_un_fallo_al_avisar_no_cambia_el_201`), `tests/unit/test_avisos_por_evento.py` (`test_una_solicitud_nueva_llega_a_cada_administrador_activo_una_sola_vez`, `test_pedir_otra_vez_un_usuario_rechazado_vuelve_a_avisar`, `test_el_aviso_de_la_solicitud_no_lleva_el_correo_ni_el_usuario`, `test_un_fallo_al_avisar_la_solicitud_no_sale`), `tests/integration/test_migracion_solicitud_cuenta.py`; la pantalla, `sesion/CrearCuenta.test.tsx` |
| RF-216 | Quien administra cuentas ve las solicitudes en Cuentas y permisos, sección «Solicitudes» (`GET /v1/solicitudes`, solo lectura: la vencida se calcula al responder sin escribir y la reutilizada se marca), y aprueba cada una con un papel, arma o revisa (`POST /v1/solicitudes/{id}/aprobar`): Sílice genera un código de un solo uso de 20 caracteres base32 que **viaja una sola vez**, en esa respuesta, vence a los 7 días y del que solo se guarda el SHA-256; la pantalla lo muestra con «Copiar el código» y «Enviarlo por correo», un enlace `mailto:` que abre el correo del equipo (Sílice no envía correo). Volver a aprobar invalida el código anterior; rechazar (`POST /v1/solicitudes/{id}/rechazar`, con diálogo destructivo) cierra la solicitud y borra su código. Se guarda quién la resolvió (`resuelta_por_id`). Sin el rol de administrador, 403; un papel que no es arma ni revisa, 422; una solicitud ya rechazada o usada, 409. *Añadido el 2026-11-28:* el aviso de RF-215 dice «La pidió el <día>. Revísela en Cuentas y permisos: apruébela con un papel o recházela.» y lleva el enlace «Ver las solicitudes de cuenta» a `/cuenta/cuentas`, la pantalla donde se aprueba o se rechaza (código: `seguridad/solicitudes.py`, `listar`, `aprobar`, `rechazar`, `enlace_de_correo`; `seguridad/cuentas.py`, `LONGITUD_CODIGO`, `ALFABETO_CODIGO`; `api/rutas/solicitudes.py`, `listar_solicitudes`, `aprobar_solicitud`, `rechazar_solicitud`; `aplicacion/avisos_por_evento.py`, `RUTA_DE_LAS_SOLICITUDES`; `paginas/administracion/Cuentas.tsx`). C9a, C9 y G4 | Esencial | UC-21 | `tests/integration/test_api_solicitudes.py` (`test_una_solicitud_nueva_avisa_al_administrador_y_a_nadie_mas`: el enlace y su ruta), `tests/unit/test_seguridad_solicitudes.py` (`test_aprobar_da_un_codigo_de_20_con_formato_y_guarda_solo_su_huella`, `test_reaprobar_invalida_el_codigo_anterior`, `test_rechazar_la_cierra_y_borra_su_codigo`, `test_al_listar_las_aprobadas_que_vencieron_salen_vencidas_sin_escribir`, `test_aprobar_y_rechazar_guardan_resuelta_por_id`, `test_un_correo_con_caracteres_de_url_no_agrega_cabeceras_al_enlace`), `tests/integration/test_api_solicitudes.py` (`test_aprobar_devuelve_el_codigo_una_vez_con_su_vencimiento_y_el_mailto`, `test_sin_el_rol_de_administrador_no_se_ven_ni_se_resuelven`, `test_un_papel_que_no_es_arma_ni_revisa_da_422`, `test_get_solicitudes_calcula_vencida_sin_escribir_en_la_base`), `tests/integration/test_migracion_solicitud_resuelta_por.py`; la pantalla, `paginas/administracion/Cuentas.test.tsx` |
| RF-217 | Con el código aprobado, la persona entra desde «Tengo un código» con su usuario, su contraseña y el código, pegado con o sin guiones (`POST /v1/solicitudes/canjear`): nace la cuenta con el papel aprobado y el correo de la solicitud, la solicitud queda usada y la sesión se abre igual que con `POST /v1/sesion`. Se exige, en este orden, que la solicitud esté aprobada, que `ahora` sea anterior a su vencimiento (a los 7 días exactos ya no vale), que quien la aprobó siga activo y administrando cuentas, la huella del código y la contraseña; cualquier fallo da 401 con el mismo mensaje, cuenta en el contador del usuario (el quinto seguido bloquea, 423) y en el freno global (429 con `Retry-After`). Ningún evento ni respuesta de error lleva el código o la contraseña (código: `seguridad/solicitudes.py`, `canjear`, `_aprobador_vigente`; `seguridad/retencion.py`, `vigente`, `estado_efectivo`; `api/rutas/solicitudes.py`, `canjear_codigo`; `sesion/TengoUnCodigo.tsx`). C9a y G4 | Esencial | UC-21 | `tests/unit/test_seguridad_solicitudes.py` (`test_canjear_crea_la_cuenta_con_su_papel_y_la_solicitud_queda_usada`, `test_un_dia_antes_de_vencer_vale_y_a_los_7_dias_exactos_no`, `test_todos_los_fallos_dan_el_mismo_mensaje`, `test_cada_fallo_cuenta_en_el_contador_del_login_y_en_el_freno`, `test_canjear_falla_si_quien_aprobo_fue_desactivado`, `test_canjear_falla_si_quien_aprobo_perdio_el_rol_de_administrador`, `test_ningun_evento_lleva_el_codigo_ni_la_contrasena`), `tests/integration/test_api_solicitudes.py` (`test_el_canje_abre_la_sesion_igual_que_entrar`, `test_el_segundo_canje_y_un_codigo_ajeno_dan_401_con_el_mismo_mensaje`, `test_el_registro_de_accesos_no_guarda_ni_el_codigo_ni_la_contrasena`, `test_el_canje_da_401_generico_si_quien_aprobo_dejo_de_ser_administrador`); la pantalla, `sesion/TengoUnCodigo.test.tsx` |
| RF-218 | Cada persona tiene sus notificaciones guardadas en el servidor 30 días (`GET` y `POST /v1/notificaciones`, `POST /v1/notificaciones/leidas`): gravedad listo, información, advertencia o error, título, detalle, enlace interno opcional y marca de lectura; ve y marca solo las suyas; las de más de 30 días se borran al listar o agregar (las de 30 días exactos se conservan); a lo sumo 200 por persona, las más nuevas primero (al pasar del tope salen primero las que creó la interfaz y después, si no alcanza, las del servidor, de la más vieja a la más nueva); el enlace solo admite rutas internas (empieza por «/», sin «//», «\\», esquema ni caracteres de control, hasta 300 caracteres), y otro da 422. Sin sesión, 401; con la clave de API, 403 (no es una persona); las escrituras exigen CSRF y `Origin` propio. En la interfaz, la barra de estado inferior lleva la carpeta abierta y la campanita con las sin leer; los avisos emergentes de listo e información se cierran solos a los 3 minutos (se pausan con el cursor o el foco encima) y los de advertencia y error quedan hasta cerrarse; el panel lateral es no modal, agrupa por Hoy, Ayer y fecha, filtra «Todas» o «Sin leer» y marca todas como leídas. *Añadido el 2026-11-28 (en vivo):* con la ventana a la vista, la interfaz vuelve a leer `GET /v1/notificaciones` cada 60 s y en el acto al volver a la ventana; con la ventana oculta no pide y nunca lanza un pedido mientras otro sigue en vuelo. Lo que trae se suma sin duplicar por id (lo leído en la interfaz no vuelve a quedar sin leer; lo leído en el servidor se marca leído) y no trae de vuelta, con otro id, lo que esta sesión acaba de mandar (espera a que terminen sus envíos). Un 401 en esa lectura es la sesión vencida, una sola vez, y el sondeo se detiene; cualquier otro fallo se calla y se reintenta en el ciclo siguiente. De lo nuevo que trae una lectura, solo lo sin leer de advertencia o error sale además como aviso emergente (con un diálogo modal abierto, espera a que se cierre); lo de información solo sube la campanita, y la primera lectura (al entrar, o la primera que llega tras un arranque sin red) no saca emergentes (código: `aplicacion/notificaciones.py`, `listar`, `agregar`, `marcar_leidas`, `validar_ruta`; `api/rutas/notificaciones.py`; `marco/BarraDeEstado.tsx`; `marco/Marco.tsx`; `comun/notificaciones/`, `Campanita.tsx`, `RegionDeNotificaciones.tsx`, `PanelDeNotificaciones.tsx`, `ProveedorDeNotificaciones.tsx` con `INTERVALO_DE_SONDEO_MS`, `almacenDeLaApi.ts`, `modelo.ts` con `fusionarConLoDelServidor`). C11 | Esencial | transversal | `tests/unit/test_aplicacion_notificaciones.py` (`test_retencion_30_dias_exactos_conserva_en_el_limite_y_borra_lo_anterior`, `test_tope_de_200_conserva_las_mas_recientes`, `test_con_el_tope_lleno_de_avisos_del_servidor_la_nueva_queda_y_sale_el_mas_viejo`, `test_cada_persona_ve_solo_las_suyas`, `test_rutas_inseguras_en_enlace_ruta_son_rechazadas`), `tests/integration/test_api_notificaciones.py` (`test_crear_listar_y_marcar_leidas_con_contrato_exacto`, `test_otra_cuenta_no_ve_ni_marca_mis_notificaciones`, `test_sin_sesion_da_401_y_con_clave_de_api_da_403`, `test_escrituras_exigen_csrf_y_origin_propio`, `test_las_del_front_no_empujan_fuera_un_aviso_del_servidor`, `test_el_422_de_forma_no_repite_lo_enviado`, `test_un_id_que_no_cabe_en_el_integer_de_sqlite_da_422_sin_hablar_de_importes`, `test_migracion_ins_0014_subida_restricciones_indice_bajada_y_adopcion`); la interfaz, `comun/notificaciones/modelo.test.ts`, `RegionDeNotificaciones.test.tsx` (179 s visible, 180 s cerrada; la advertencia no se cierra sola), `PanelDeNotificaciones.test.tsx` (aside no modal, Hoy/Ayer), `Campanita.test.tsx`, `ProveedorDeNotificaciones.test.tsx` (en «sondeo de las notificaciones del servidor»: «el intervalo es de 60 segundos», «(b) con el documento oculto no pide; al volver a verse pide en el acto», «(c) no lanza otro pedido mientras uno sigue en vuelo», «(d) una que ya estaba no se duplica ni vuelve a salir como emergente», «(e) un error de red no rompe nada y el siguiente ciclo vuelve a pedir», «un 401 en el sondeo lleva a la sesión vencida una sola vez y deja de sondear», «solo las de advertencia o error que llegan en un sondeo salen como emergente; las de información solo suben la campanita», «lo que ya llegó leído, o lo que trae la primera lectura tras un arranque sin red, no sale como emergente»), `almacenDeLaApi.test.ts` («espera a que termine el envío que va en vuelo antes de leer, para no traer su copia con otro id»), `modelo.test.ts` (`fusionarConLoDelServidor`), `marco/Marco.test.tsx` («el marco sondea GET /v1/notificaciones cada 60 s y un 401 allí avisa que la sesión venció»), `marco/BarraDeEstado.test.tsx` |
| RF-219 | El servidor crea notificaciones cuando pasa algo, en seis categorías (la sexta, añadida el 2026-11-28) y **una sola vez por evento y persona** (clave del evento única por persona): (1) «Versiones por dictaminar», a quienes revisan menos quien envió la versión, y un recordatorio (Advertencia) cuando lleva 2 días hábiles esperando; (2) «Dictamen de sus versiones», a quien la envió, cuando se aprueba, se aprueba con observaciones, se devuelve (Advertencia) o la retira otra cuenta con un envío nuevo, y nada si la cerró esa misma cuenta; (3) «Compras por pedir», a quien arma y trabajó en la obra (guardó o envió una versión), Advertencia desde 2 días hábiles antes de «pedir a más tardar» y Error desde ese día, sin aviso si la obra no tiene línea base; (4) «Listas de precios nuevas», a quienes arman menos quien cargó la lista de la empresa o la referencia MaPreX; (5) «Entregas al cliente», a quien arma y trabajó en la obra, Advertencia desde 3 días hábiles antes de la fecha de entrega (RF-222) y Error desde ese día, mientras no haya un paquete exportado de la obra desde que se fijó la fecha; (6) «Solicitudes de cuenta nuevas», a cada cuenta activa que administra las cuentas, cuando alguien pide una cuenta (RF-215), con el enlace de RF-216. Las de un momento nacen al escribir el índice de aprobaciones, al cargar una lista y al guardar una solicitud de cuenta; las que dependen de la fecha (recordatorio, compras y entregas) se calculan al listar (`GET /v1/notificaciones`), sin hilo de fondo, solo para quien lista y, las compras y entregas, en la carpeta que tiene abierta; la carpeta y las preferencias se leen sin tomar el cerrojo de escritura de la instalación, que se toma solo después, para crear y listar. Un fallo al avisar se registra y no cambia la respuesta de lo que se avisa (código: `aplicacion/avisos_por_evento.py`, `CATEGORIAS`, `emitir`, `de_aprobaciones`, `lista_cargada`, `solicitud_de_cuenta`, `barrer`; `aplicacion/indice_aprobaciones.py`, `escribir_reflejo` con `al_reflejar`; `api/avisos.py`, `avisar`; `api/rutas/aprobaciones.py`, `api/rutas/precios_empresa.py`, `api/rutas/solicitudes.py`). C11b y G5 | Esencial | transversal | `tests/unit/test_avisos_por_evento.py` (`test_las_seis_categorias_vienen_encendidas_y_cada_una_aplica_a_su_rol`, `test_una_solicitud_nueva_llega_a_cada_administrador_activo_una_sola_vez`, `test_emitir_crea_una_sola_vez_por_clave_y_persona`, `test_un_envio_nuevo_llega_a_quienes_revisan_menos_quien_lo_envio`, `test_el_dictamen_llega_a_quien_envio`, `test_la_retirada_por_otra_cuenta_avisa_y_la_propia_no`, `test_el_recordatorio_nace_a_los_2_dias_habiles_y_una_sola_vez`, `test_compras_bordes_de_fecha_aviso_vencida_y_sin_repetir`, `test_sin_linea_base_no_hay_avisos_de_compra`, `test_entregas_bordes_de_fecha_aviso_vencida_y_sin_repetir`, `test_solo_cuenta_lo_exportado_desde_que_se_fijo_la_fecha`, `test_una_lista_nueva_llega_a_quienes_arman_menos_quien_la_cargo`, `test_un_fallo_al_avisar_no_desdice_el_indice`), `tests/integration/test_api_avisos_por_evento.py` (`test_un_envio_avisa_a_quien_revisa_y_el_dictamen_a_quien_envio`, `test_al_listar_quien_revisa_recibe_el_recordatorio_a_los_2_dias_habiles`, `test_la_referencia_cargada_avisa_a_quienes_arman`, `test_al_listar_no_toma_el_cerrojo_de_la_instalacion_mientras_lee_la_carpeta`), `tests/integration/test_migracion_notificacion_por_evento.py` |
| RF-220 | Cada persona elige qué categorías de RF-219 recibe en Cuenta › Notificaciones (`/cuenta/notificaciones`, enlazada desde el pie del panel; `GET` y `PUT /v1/notificaciones/preferencias`): todas vienen encendidas, la pantalla lista solo las que aplican a su papel con su frase, y apagar o encender una se guarda al momento y solo para esa cuenta; quien revisa no puede apagar «Versiones por dictaminar» (se ve encendida y deshabilitada, con la razón en texto). *Añadido el 2026-11-28:* tampoco quien administra las cuentas puede apagar «Solicitudes de cuenta nuevas» (encendida y deshabilitada, con la razón «Quien administra las cuentas recibe siempre las solicitudes de cuenta nuevas.»); cada categoría obligatoria trae su propia razón, que es también el motivo del 422 al intentar apagarla, y el `PUT` admite a lo sumo 12 entradas (dos por categoría). Una categoría desconocida, repetida u obligatoria para el papel da 422 sin cambiar nada; el `PUT` exige CSRF y `Origin` propio (código: `aplicacion/avisos_por_evento.py`, `preferencias`, `fijar_preferencias`, `PreferenciaInvalida`, `DefinicionCategoria.razon_obligatoria`, `MENSAJE_OBLIGATORIA`, `MENSAJE_OBLIGATORIA_SOLICITUDES`; `api/rutas/notificaciones.py`, `leer_preferencias`, `fijar_preferencias`; `paginas/notificaciones/PreferenciasDeNotificaciones.tsx`, `RAZONES_DE_LO_OBLIGATORIO`). C11b | Deseable | transversal | `tests/unit/test_avisos_por_evento.py` (`test_apagar_una_categoria_es_solo_de_esa_cuenta_y_se_puede_encender`, `test_quien_revisa_no_puede_apagar_las_versiones_por_dictaminar`, `test_quien_administra_no_puede_apagar_las_solicitudes_de_cuenta`, `test_una_categoria_desconocida_o_repetida_se_rechaza`, `test_la_categoria_apagada_no_crea_y_al_encenderla_vuelve_a_crear`), `tests/integration/test_api_avisos_por_evento.py` (`test_cada_cuenta_ve_las_suyas_segun_su_rol`, con la de quien administra; `test_apagar_compras_cambia_solo_las_de_quien_lo_pide`, `test_lo_que_no_se_puede_guardar_es_422_sin_cambiar_nada`, con el motivo propio de cada obligatoria; `test_el_put_exige_csrf_y_origin_propio`); la pantalla, `paginas/notificaciones/PreferenciasDeNotificaciones.test.tsx` («a quien administra le llegan siempre las solicitudes de cuenta: encendida, deshabilitada y con su razón») |
| RF-221 | La actividad de una cuenta se consulta sin escribir nada (`GET /v1/actividad`, con `usuario`, `desde` y `hasta`; por omisión, los últimos 365 días hasta hoy): reúne, por día, las versiones guardadas (de la carpeta abierta), las versiones enviadas, los dictámenes de quien dictamina y las auditorías de libros, con sus cifras del período y los eventos del más reciente al más antiguo (a lo sumo 500, con la marca de recorte); reconoce a la persona por su `<login>` aunque cambie su nombre. Cada cuenta ve la suya; la de otra solo quien administra cuentas (403 para los demás, también por una cuenta que no existe; 404 solo para quien administra); la clave de API da 403 y un rango al revés o una fecha mal escrita, 422. La pantalla Cuenta › Actividad (`/cuenta/actividad?usuario=<login>`) muestra el calendario anual en una sola tinta, las cifras, la actividad reciente filtrable y «Ver como tabla»; en Versiones y en el Historial de auditorías, el filtro «Por persona» y el nombre de cada persona enlazan a su actividad (`GET /v1/auditorias-libro` incluye `usuario`) (código: `aplicacion/actividad.py`, `actividad_de`, `armar`, `cuenta_existe`; `api/rutas/actividad.py`, `ver_actividad`; `api/rutas/auditorias_libro.py`; `paginas/actividad/Actividad.tsx` y `logica.ts`; `comun/EnlaceDePersona.tsx`; `paginas/versiones/index.tsx`; `paginas/historial/index.tsx`). C10 y C10b | Deseable | UC-21, UC-30 | `tests/unit/test_aplicacion_actividad.py` (`test_cuatro_tipos_el_mismo_dia_suman_cuatro_en_ese_dia`, `test_sin_carpeta_no_cuenta_versiones_guardadas`, `test_se_reconoce_la_cuenta_por_su_login_aunque_cambie_el_nombre`, `test_armar_recorta_los_eventos_pero_no_las_cifras`), `tests/integration/test_api_actividad.py` (`test_la_propia_cuenta_ve_su_actividad_con_el_contrato_exacto`, `test_por_omision_es_el_ultimo_ano_hasta_hoy`, `test_otra_cuenta_sin_administrar_no_la_ve`, `test_quien_no_administra_recibe_403_y_no_404_por_una_cuenta_que_no_existe`, `test_el_administrador_recibe_404_por_una_cuenta_que_no_existe`, `test_un_rango_al_reves_es_422_sin_cache`, `test_la_clave_de_api_no_es_una_persona_403`); la interfaz, `paginas/actividad/Actividad.test.tsx`, `paginas/actividad/logica.test.ts`, `paginas/versiones/Versiones.test.tsx` y `paginas/historial/Historial.test.tsx` («Por persona») |
| RF-222 | Cada obra puede tener una fecha de entrega al cliente, guardada en la carpeta de la obra fuera de `core/` (`GET` y `PUT /v1/obras/{codigo}/entrega`): leerla pide `leer_proyecto` (o la clave de API) y fijarla o quitarla, `editar_hoja` con CSRF; la fecha es opcional (`null` la quita y conserva quién la actualizó), no puede estar en el pasado al fijarla (422 con el motivo, sin repetir lo enviado; el mismo día vale) y una obra que no existe da 404; se guardan la fecha, cuándo y quién la actualizó, y cada `PUT` deja el evento «fecha de entrega» en el registro de accesos de la instalación con la obra, la fecha anterior y la nueva (si el rastro no se puede guardar, 503 y la fecha no cambia); un código de solo dígitos de más de 18 se busca como nombre y, si no existe, da 404. En la interfaz, el campo «Fecha de entrega al cliente» se escribe a mano como dd/mm/aaaa en Nueva obra (solo en la carpeta de la sesión) y en el Resumen de la obra, donde se guarda o se quita; alimenta la categoría «Entregas al cliente» de RF-219 (código: `aplicacion/entrega_de_obra.py`, `leer_entrega`, `fijar_entrega`, `cambiar_entrega`, `registrar_cambio`, `entregas_de_la_carpeta`; `aplicacion/proyectos.py`, `resolver_proyecto`; `aplicacion/tablas_entrega.py`; `api/rutas/obras_entrega.py`; `comun/fechaEscrita.ts`; `shell/obras/DialogoNuevaObra.tsx`; `paginas/obras/index.tsx`). G5 | Deseable | UC-01, UC-22 | `tests/unit/test_entrega_de_obra.py` (`test_fijar_y_leer_fecha_futura_y_del_mismo_dia`, `test_limpiar_la_fecha_deja_none_y_conserva_quien_la_actualizo`, `test_no_permite_fijar_una_fecha_en_el_pasado`, `test_obra_inexistente_lanza_obra_no_existe`, `test_cambiar_entrega_dice_la_obra_y_la_fecha_que_tenia_para_el_rastro`), `tests/unit/test_aplicacion_proyectos_resolver.py` (`test_un_codigo_que_no_cabe_en_el_integer_de_sqlite_no_desborda`), `tests/integration/test_api_entrega_de_obra.py` (`test_leer_fijar_y_limpiar_la_fecha_de_entrega`, `test_fecha_en_el_pasado_o_mal_formada_da_422_sin_eco`, `test_obra_inexistente_da_404`, `test_permisos_csrf_y_clave_de_api`, `test_cada_cambio_de_la_fecha_deja_rastro_en_la_instalacion`, `test_un_codigo_de_digitos_enorme_da_404_y_no_422`), `tests/integration/test_migracion_entrega_de_obra.py`; la interfaz, `comun/fechaEscrita.test.ts`, `shell/obras/NuevaObra.test.tsx`, `paginas/obras/Resumen.test.tsx` |
| RF-223 | Cada hallazgo y cada alerta de precio de un libro auditado trae su «Qué hacer»: qué quiere decir y qué conviene revisar, en trato de usted, sin jerga y sin pedirle al auditor que decida la intención de quien hizo el libro. Es una capa de **presentación** aparte de lo sellado: no cambia ninguna regla, umbral ni resultado de la auditoría. `GET /v1/libros/que-hacer` devuelve el catálogo, sin recibir ni guardar el libro: la guía de cada código de regla, la de cada tipo de alerta (`alerta:<tipo>`) y una genérica marcada como tal para un código que el catálogo no conoce; mismo acceso que las demás rutas de libros. La interfaz lo muestra plegado en «Auditar un libro» (RF-224) y en el detalle del Historial de auditorías, y si el catálogo no se puede leer el libro se ve igual, sin los «Qué hacer» (código: `aplicacion/que_hacer.py`, `que_hacer_de_regla`, `que_hacer_de_alerta`, `catalogo`, `GENERICO`; `api/rutas/libros_que_hacer.py`; `comun/QueHacer.tsx`; `comun/catalogoQueHacer.ts`; `paginas/historial/Detalle.tsx`). B2 | Deseable | UC-25, UC-30 | `tests/unit/test_que_hacer.py` (`test_cada_regla_del_libro_tiene_su_que_hacer_propio`, `test_los_textos_estan_en_usted_y_sin_jerga`, `test_una_regla_que_no_se_conoce_da_el_generico_y_lo_dice`, `test_las_alertas_cubren_los_cuatro_tipos_de_fusion`, `test_ninguna_guia_le_pide_al_auditor_que_decida`), `tests/integration/test_api_libros_que_hacer.py` (`test_cada_regla_del_libro_trae_su_guia_con_su_codigo`, `test_no_guarda_ni_cambia_nada_y_se_puede_pedir_dos_veces`, `test_la_ruta_no_se_cuela_en_la_auditoria_sellada`); la interfaz, `comun/catalogoQueHacer.test.ts`, `paginas/auditoria/PiezasDelLibro.test.tsx`, `paginas/historial/Historial.test.tsx` (cada hallazgo guardado trae su «Qué hacer») |
| RF-224 | «Auditar un libro» es una sola página en tres pasos numerados: (1) subir el libro (solo `.xlsx`; el original no se modifica ni se guarda), con la fecha de la revisión; (2) qué se encontró: causas raíz, hallazgos uno por uno y, aparte, las alertas de precio de la respuesta de la auditoría (sin fuente, base de la empresa y USD-Bs; la de USD-Bs dentro del umbral no se muestra), la severidad dicha con palabra y cada uno con su «Qué hacer» (RF-223); (3) conclusión y entrega: si cumple o no, el informe en PDF, el enlace al historial y auditar otro libro. La auditoría se pide **una sola vez** (`POST /v1/libros/auditoria`); «Ver la hoja marcada» pide la réplica al pulsar (`POST /v1/libros/replica`) sin auditar otra vez, y «Últimas auditorías guardadas» se refresca al auditar. Un error al auditar muestra el detalle del servidor y conserva el archivo para reintentar (código: `paginas/auditoria/AuditarUnLibro.tsx`, `ProblemasDelLibro.tsx`, `AlertasDePrecio.tsx`, `ConclusionDelLibro.tsx`, `logicaDelLibro.ts`, `useAuditoriaDelLibro.ts`, `index.tsx`; las rutas de `api/rutas/libros.py`, sin cambios). B2 y T7 | Esencial | UC-25, UC-26 | `paginas/auditoria/AuditarUnLibro.test.tsx` («manda una sola auditoría, con la fecha de la revisión, y ninguna réplica», «A1 a A3 salen en «Alertas de precio» y A4 a A6 en «Qué se encontró»», «la alerta USD-Bs dentro del umbral no se muestra», ««Ver la hoja marcada» pide la réplica una vez…», «un error al auditar muestra el detalle del servidor, conserva el archivo y deja reintentar»), `paginas/auditoria/logicaDelLibro.test.ts`, `paginas/auditoria/PiezasDelLibro.test.tsx`, `paginas/auditoria/Auditoria.test.tsx` |
| RF-225 | «Quitar» no da por aceptado lo que el servidor rechazó. Mientras la cantidad de una partida tenga un rechazo del servidor (422) sin resolver, sea el que acaba de llegar o uno anterior, esa partida no se quita: en el inspector de la partida del Presupuesto, «Quitar del presupuesto» queda deshabilitado y descrito por el texto «La cantidad que escribió para <partida> no se guardó. <motivo>.» y «Corríjala, o pulse Esc en la celda para volver a la última cantidad aceptada; después podrá quitar la partida.», con el botón «Ir a la cantidad rechazada», que lleva el foco a la celda; en la pestaña «Partidas» de «Espacio, plan y ajustes», el «Quitar» de esa fila queda impedido (`aria-disabled`, descrito por «No se puede quitar <partida> mientras su cantidad rechazada siga sin corregir. Corríjala, o pulse Esc en la celda para volver a la última cantidad aceptada.»), su clic lleva el foco a la celda en vez de abrir la confirmación y el aviso trae «Ir a la cantidad rechazada». En el APU (la pestaña «Análisis de precio (APU)», el panel que abre «Partidas» y el bloque del APU del inspector) la regla es por APU: con cualquier campo rechazado sin resolver (la cantidad o el desperdicio de una línea, o el rendimiento), ninguna línea se quita, con el texto «No se puede quitar ninguna línea de <código> mientras haya un cambio rechazado sin corregir. Corríjalo, o pulse Esc en el campo para volver al último valor aceptado.» y el botón «Ir al campo rechazado». Si «Quitar» saca lo escrito dentro de la pausa y el servidor lo rechaza, no se quita y el foco va al campo rechazado, no al botón. Al corregir el valor o restaurarlo con Esc, el impedimento desaparece y «Quitar» vuelve a funcionar (código: `paginas/hoja/superficie/InspectorDePartida.tsx`, `rechazoDeLaCantidad`, `alIrALaCantidad`; `paginas/hoja/superficie/SuperficiePresupuesto.tsx`, `rechazoDeLaAbierta`, `irALaCantidadRechazada`; `paginas/hoja/superficie/useCantidadesDeLaSuperficie.ts`, `rechazoDe`; `paginas/hoja/ImpedimentoDeQuitar.tsx`; `paginas/hoja/PestanaPresupuesto.tsx`; `paginas/hoja/EditorDeApu.tsx`; `paginas/hoja/TablaDelRubro.tsx`, `quitarImpedidoPor`, `idDelCampoRechazado`; `paginas/hoja/useEdicionDeSeccion.ts`, `errorAlMomento`). B1, 2026-11-28 | Esencial | UC-11, UC-15 | `paginas/hoja/superficie/SuperficieConectada.test.tsx` («B1-6 (1): «Quitar» con lo escrito dentro de la pausa; si el servidor lo rechaza (422) no manda el POST y deja ver el aviso», «B1-6 (4): si el servidor ya rechazó la cantidad de esa partida, «Quitar» no sale…», «B1-6 (5): al corregir o restaurar la cantidad rechazada (Esc) el impedimento desaparece y «Quitar» vuelve a salir»), `paginas/hoja/superficie/InspectorDePartida.test.tsx` (««Quitar del presupuesto» queda impedido, dice por qué y «Ir a la cantidad rechazada» le da el foco a la celda», «sin rechazo no hay impedimento ni «Ir a la cantidad rechazada»», «si la cola no sacó «Quitar» y lo escrito quedó rechazado, el foco va a la celda y no al botón impedido»), `paginas/hoja/AgregarPartida.test.tsx` («si el servidor ya rechazó la cantidad de esa fila, «Quitar» no sale…», ««Quitar» con lo escrito en esa misma fila dentro de la pausa y rechazado…»), `paginas/hoja/LineasApu.test.tsx` («si el servidor ya rechazó algo del APU, «Quitar» no sale…», ««Quitar» con lo escrito en la pausa y rechazado: no quita y el foco va al campo rechazado, no al botón») |

**Añadido el 2026-11-28, al cierre de la rama:** RF-215, RF-216, RF-218, RF-219 y RF-220 suman lo que se construyó
después de redactar esta enmienda (el aviso al administrador de cada solicitud de cuenta, que es la sexta categoría y
es obligatoria para quien administra, y las notificaciones en vivo), y RF-225 es nuevo: la regla de «Quitar» con un
rechazo sin resolver. RF-96 lleva su propia nota del mismo día (una base nueva nace aparte).

Enmienda a UC-21: dos flujos alternativos nuevos. *21k. La persona pide su propia cuenta* (RF-215): la solicitud espera a
que el administrador la apruebe con un papel o la rechace (RF-216). *21l. La persona entra con el código* (RF-217): con el
código vigente nace su cuenta y se abre su sesión. La postcondición de UC-21 se mantiene: ni la contraseña ni el código
quedan en claro en la base, en el registro ni en los mensajes. Enmienda a UC-25: el paso de revisar el informe se hace en
la página de tres pasos de RF-224, con el «Qué hacer» de RF-223; lo que detecta la auditoría no cambia. La matriz de
trazabilidad (§4) tiene sus filas «registro con código», «notificaciones y fecha de entrega», «actividad por persona» y
«Auditar un libro y Qué hacer».

## Enmienda (2026-12-02): la cadena con IA, capacidades A (cotizaciones) y B (sentido de los APU)

**Estado: propuesto; se construye en la Etapa 3 (enero a marzo de 2027), después de la tarea de deuda D-1.** Nada de
esta enmienda está construido. Detalla las dos IA de la tesis que eligió Eugenio el 2026-11-29 (D1 = A y B;
[diseño de la cadena con IA](especificaciones/2026-11-29-cadena-ia-design.md) §10): **A** lee las cotizaciones de los
proveedores ([especificación de A](especificaciones/2026-12-02-capacidad-a-design.md)) y **B** revisa el sentido de
los APU de un libro ([especificación de B](especificaciones/2026-12-02-capacidad-b-design.md)). Se apoya en los ADR 13
a 18 ([arquitectura.md §6](arquitectura.md#6-decisiones-de-arquitectura): el ADR 14, enmendado el 2026-12-02, con una
sola columna `capacidad`; el ADR 15, condicionado a D2), en el
[protocolo de evaluación](tesis/2026-11-29-protocolo-evaluacion-ia.md) y en la tarjeta de reserva de la
[orquestación de la Etapa 0](planes/2026-11-29-orquestacion-etapa0.md), cuyos 12 puntos cubre. `core/`, las reglas de
auditoría y su dictamen no cambian. La IA propone y una persona acepta: ninguna cifra del cálculo la escribe un modelo
(ADR 13).

**Sin gasto hasta el último paso.** Todas las tareas, salvo la última de cada capacidad (T12 de A y T10 de B), se
prueban solo con el proveedor guionado (`asistente/proveedores/guionado.py`), con turnos grabados y sin llamar a la API
del modelo. La API real del modelo (Gemini u otro) es el último paso: los peldaños del [diseño de la corrida](especificaciones/2026-12-02-corrida-api-design.md) (§3, que fija
el camino de la corrida), con el tope de la corrida de RNF-32; si lo gastado más la cota pasa el tope, no se corre.
Aprobado por Eugenio el 2026-12-02: «Los tres pasos finales con la API no esperan a D2. apruebo». La corrida sigue la
escalera aprobada; el gasto lo acotan el tope de la corrida (D3, RNF-32) y la cota previa de cada trabajo. RS-10
(l. 1451) es del experimento de RF-95, otro gasto.

**Numeración.** Confirmada libre el 2026-12-02 con `grep` sobre este archivo (guion normal y no separable): los
últimos eran RF-214, RNF-30 y UC-30. A usa UC-31, RF-226 a RF-232 y RNF-31 a RNF-33, y B usa UC-32, RF-236 a RF-241 y
RNF-34 a RNF-36, como proponen sus especificaciones. Tres números salen de la tarjeta y no de las especificaciones:
**RF-233**, la evaluación reproducible de B (punto 9; su contenido es el de las tareas T6 y T10 de B), **RF-242**, el
informe de costo por libro (punto 6; B §3.10 y su tarea T9), y **RNF-37**, el criterio de la Parte II (punto 10).
**RF-234 y RF-235 quedan reservados sin usar.** A y B son casos de uso nuevos y no UC-09 ampliado (pregunta P8 de A),
como propone la tarjeta.

**Pruebas y piezas nuevas.** Al 2026-12-17 existen todos los archivos de prueba que cita esta sección (A completa y B hasta
T9); cada uno nació en la tarea indicada («Tn de A» o «Tn de B», tablas de tareas de cada especificación),
con su prueba en rojo primero. La corrida real de B (T10, enero de 2027) amplía `test_medicion_sentido_corrida.py`. Donde la
especificación no nombra el archivo, el nombre sigue la convención de `tests/` y quien construye lo puede cambiar.
Igual con el código: todo módulo, función, constante, campo, ruta o migración nombrado en esta enmienda que no existe
hoy se crea en la tarea T de A o B que lo cita. Por ejemplo, `asistente/gasto.py` y `gasto_del_mes`,
`asistente/cotizaciones/`, `aplicacion/cotizaciones.py`, `asistente/sentido/` con `validar_aviso` y
`PUNTO_DECIMAL_EN_SENTIDO`, `extractor_ia.py` y `preparar_lote`, `cifras_en`, `decidir_con_conteo`, `CapacidadIA`,
`TipoPropuesta.SENTIDO`, `sentido_en_la_nube`, `vista_para_sentido`, `vista_de_libro`, `Mensaje.adjuntos` y
`admite_adjuntos`, las migraciones `caso_0025_ia_capacidad` e `ins_0013_ia`, y el campo `moneda` de
`registrar_observacion` y de `POST /v1/mercado/observaciones`. `cifra_citada` y `PUNTO_DECIMAL_EN_COTIZACIONES` los crea
la tarea 20 de D-1, antes de la Etapa 3.

#### UC‑31 — Leer una cotización y contrastarla con MaPreX

- **Actor principal:** el economista (cuenta con `editar_hoja`). **Secundarios:** el proveedor de IA (externo en la
  nube o local, según D2) y el administrador, que enciende el asistente, guarda la clave y fija el tope mensual (D3).
- **Precondiciones:** una carpeta con su moneda, abierta en «Estudio de mercado»; la cotización como texto, PDF o
  imagen (PNG o JPEG).
- **Flujo principal**
  1. El economista pulsa «Leer cotización» y pega el texto o sube el archivo. Antes de enviar, la pantalla dice a dónde
     va el documento («este equipo» o el nombre del servicio).
  2. Sílice prepara el envío (RNF-33), comprueba los topes (RNF-32) y abre una sesión del registro `ia_*` con
     `capacidad="cotizaciones"` (RF-231).
  3. El modelo devuelve la lectura. Cada línea pasa el esquema y el validador (RF-227); las válidas quedan como
     propuestas pendientes, cada una con su fragmento citado (RF-226).
  4. Por cada propuesta, el economista elige el insumo de su carpeta y la acepta, la edita o la rechaza (RF-229). Si la
     tasa declarada no coincide con la del BCV, ve un aviso (RF-228).
  5. Lo aceptado entra al estudio de mercado por el mismo camino que lo tecleado, en la moneda de la línea (RF-230).
  6. Cada observación aceptada enlaza al estudio de su insumo. El contraste con MaPreX es el de hoy: la búsqueda
     determinista de la referencia, igual con IA y sin IA (ver «Lo que espera una decisión de Eugenio», punto 12).
- **Flujos alternativos**
  - *a. IA apagada, sin clave, sin conexión o con el tope mensual alcanzado:* 503 con la categoría; la pantalla dice
    por qué y ofrece «Teclear la observación» (RNF-31; el tope mensual, RNF-32).
  - *b. Documento demasiado grande o costo estimado por encima del tope de la lectura:* 422; la línea se teclea
    (RNF-32).
  - *c. Respuesta cortada o fuera del esquema:* la lectura queda `incompleta`; un rechazo del proveedor, un error o el
    tope de tiempo la dejan `fallida`. Nunca se reintenta sola: «Leer otra vez» abre otra sesión (RF-226).
  - *d. Línea que rechaza el validador o ilegible («precio a convenir»):* no es una propuesta; aparece con su motivo y
    con «Teclear esta línea» (RF-227).
  - *e. Aceptar una propuesta ya decidida:* 409, sin una segunda observación (RF-229).
- **Postcondiciones:** solo lo aceptado está en `mp_observacion`; la sesión, sus llamadas, sus rechazos y las
  decisiones quedan en `ia_*`.

#### UC‑32 — Revisar el sentido de los APU de un libro

- **Actor principal:** el economista (arma o revisa; `ACCESO_LIBROS`). **Secundarios:** el proveedor de IA y el
  administrador, que activa el asistente y registra el permiso de la empresa (RF-240).
- **Precondiciones:** un libro de la empresa auditado en «Libro de la empresa» (UC-25, UC-26) y un proveedor de IA
  disponible.
- **Flujo principal**
  1. El economista pulsa «Revisar el sentido» y ve la vista previa: el destino, el costo estimado y el texto exacto que
     se enviará (RF-240).
  2. Sílice vuelve a leer el libro con el lector de la auditoría, arma la vista de cada partida sin precios y abre una
     sesión `ia_*` con `capacidad="sentido"` (RF-236).
  3. El modelo propone avisos S1 a S4. Cada uno pasa la validación (RF-237, RNF-36); un rechazo vuelve al modelo con
     su motivo.
  4. Los avisos válidos aparecen en el apartado «Revisión de sentido (IA, informativa)», debajo de la lista de
     hallazgos, con su código, su evidencia y sus celdas; elegir uno lleva a su celda (RF-238).
  5. El economista marca cada aviso como «Es un error» o «No lo es» (RF-239).
- **Flujos alternativos**
  - *a. Sin IA (asistente apagado, sin el permiso o sin proveedor):* el apartado muestra solo el motivo y no hay botón;
    la auditoría es la de hoy (RF-241).
  - *b. Más de 300 partidas:* la revisión no corre y lo dice (RNF-34).
  - *c. La IA falla a medias:* se conservan los avisos válidos que llegaron y el motivo del fin (RF-241).
  - *d. Decidir un aviso ya decidido:* 409 (RF-239).
- **Postcondiciones:** la auditoría, sus conteos y el historial quedan iguales (RF-238); del libro y del texto completo
  de la vista enviada solo queda su SHA-256; la evidencia y el texto de cada turno quedan cortados a 500 caracteres
  (RNF-35).

#### Requisitos de A (cotizaciones)

| ID | Requisito | Prioridad | Caso de uso | Criterio de aceptación |
|---|---|---|---|---|
| RF-226 | Leer una cotización de proveedor (texto pegado, PDF o imagen PNG o JPEG; el JPEG lo aceptó Eugenio el 2026-12-02, pregunta P10 de A) y proponer una observación de precio **pendiente** por línea, con su fragmento citado y los campos leídos: insumo, unidad, precio, moneda, tasa declarada, fecha, validez, proveedor, IVA, flete y condiciones. El modelo no ve el catálogo de la carpeta. Una lectura es una sesión `ia_*` de un solo turno que termina `completa`, `incompleta` (límite de salida o envoltura fuera del esquema) o `fallida` (rechazo o error del proveedor, o tope de tiempo), con los motivos de `MotivoFin` más los nuevos `tope_de_tiempo` y `esquema_invalido`; nunca se reintenta sola. Las rutas van bajo `/v1/cotizaciones` (A §3.12), exigen `editar_hoja` y tienen cada una su prueba de contrato y su lector de respuesta en el front (ADR 18); las cifras que ve la persona van con coma decimal y punto de miles (en el cable de la API viajan como texto con punto decimal de máquina, «10.00», y el front las presenta) y ninguna respuesta lleva el costo. La pantalla «Leer cotización» (antes, la ficha de 10 partes de `interfaz-silice`) dice a dónde va el documento antes de enviarlo; muestra cada propuesta con su fragmento y el selector del insumo; lista debajo las líneas rechazadas y las ilegibles, cada una con su motivo y «Teclear esta línea»; con una imagen, la muestra junto a la transcripción del modelo; y cada observación aceptada enlaza al estudio de su insumo | Esencial | UC-31 | Con el proveedor guionado, la cotización `COT-001` da las propuestas de su guion, pendientes y con su fragmento, y sin aceptación no hay ninguna fila nueva en `mp_observacion`; el `volcado` del registro de la lectura buena y de cada guion hostil coincide con el esperado; los guiones `cortado` y `rechazo` dejan la lectura `incompleta` y `fallida`, sin propuestas: `tests/unit/test_asistente_cotizaciones_servicio.py`. Cada código de estado de las rutas de A §3.12, con el guionado inyectado: `tests/unit/test_api_cotizaciones.py` y `tests/unit/test_openapi.py` (existe); el lector rechaza un cuerpo con un campo de menos o de otro tipo: `frontend-desktop/src/api/cotizaciones.test.ts`. En la pantalla, el destino aparece antes de enviar, cada línea pide su insumo, las líneas rechazadas e ilegibles ofrecen «Teclear esta línea», la imagen se ve junto a la transcripción y la observación aceptada enlaza a su estudio: `frontend-desktop/src/paginas/mercado/LeerCotizacion.test.tsx` |
| RF-227 | Cada línea pasa el esquema estricto (`asistente/cotizaciones/esquema.py`: todos los campos obligatorios, ninguno de más y las cifras como texto, nunca como número JSON) y las capas del validador puro (`asistente/cotizaciones/validacion.py`), en orden, y el primer rechazo da la causa: la cita es literal en el texto fuente (después de juntar los blancos); el precio, leído con `cifra_escrita`, está entre las cifras de su fragmento; la moneda tiene su marca citada; la tasa declarada tiene su cita; y la línea no repite a otra. Las cifras de un fragmento las lee `cifras_en` (`aplicacion/cifras.py`), la única regla de las cifras citadas, que B también usa (RNF-36). Una línea rechazada no es una propuesta: queda en `ia_llamadas` con su causa y las demás siguen. El catálogo `Causa` sigue cerrado y suma `precio_no_positivo`, `moneda_sin_cita`, `moneda_contradice_la_cita` y `linea_repetida`. Por P6 (decidida el 2026-12-02): en el fragmento, `cifras_en` lee la forma anglosajona inequívoca («1,250.00» es 1250); en el campo `precio`, que escribe el modelo, «1,250.00» da `numero_invalido` | Esencial | UC-31 | Cada guion hostil de A §3.6 (`inventa_precio`, `cita_fantasma`, `cambia_moneda`, `moneda_sin_marca`, `json_fuera_de_esquema`, `cifra_anglo`, `precio_cero`, `tasa_sin_cita`, `linea_repetida`, `otra_herramienta`) da su causa exacta y ninguna cifra sin cita llega a una propuesta; `COT-001` con su guion bueno pasa entero; con `orden_inyectada`, la propuesta llega pendiente y con su fragmento visible (riesgo R1, declarado); los 10 campos de la verdad coinciden con `CAMPOS_VERDAD`: `tests/unit/test_asistente_cotizaciones_esquema.py` y `tests/unit/test_asistente_cotizaciones_validacion.py`. La tabla de oráculos de `cifras_en` («Bs 1.250,00 c/u» da {1250}; «US$ 1,250.00» da {1250}; «7.5» no da ningún número con `PUNTO_DECIMAL_EN_COTIZACIONES`): `tests/unit/test_aplicacion_cifras.py` (existe; casos de T1 de A) |
| RF-228 | La tasa que declara la cotización se guarda como dato (en la propuesta y, al aceptar, en la `nota` de la observación) y **nunca se usa para calcular**: la conversión sigue siendo la del BCV del día de la observación. Si difiere de la del BCV de su fecha más que la tolerancia (pregunta P5 de A: 1 % relativo, decidido el 2026-12-02), un aviso lo dice y no bloquea; sin tasa del BCV de ese día, el aviso dice «sin tasa del BCV del dd/mm/aaaa para comparar». «$ a BCV del día» se lee como USD, sin tasa declarada y con esa condición | Esencial | UC-31 | Cambiar la tasa de la nota no cambia `estadisticas`; el aviso aparece por encima de la tolerancia y no por debajo: `tests/unit/test_aplicacion_cotizaciones.py` |
| RF-229 | Cada propuesta se acepta, se edita o se rechaza una por una, después de elegir a mano el insumo de la carpeta (no hay «Aceptar todas»). Aceptar entra solo por `registrar_observacion`, con `fuente_tipo="cotizacion"` y la misma validación que al teclear, en una sola transacción con el cambio de estado; «Editar» abre el mismo formulario de teclear, ya lleno. Queda `aceptada` si precio, moneda y fecha son los propuestos (elegir el insumo no es editar) y `editada` si alguno cambió; rechazar no escribe en `mp_observacion`. Se decide una sola vez con `RegistroIA.decidir_con_conteo` (`UPDATE … WHERE estado = 'pendiente'`; si no cambia exactamente una fila, se deshace todo), el mismo para A y B. `aplicacion/cotizaciones.py` solo puede importar `asistente.registro` (ampliación de la guardia de capas, con su ruling junto a RP9-3). Esa ampliación queda **condicionada a la ratificación de RP9-3** (`docs/arquitectura.md:1731`; ver «Lo que espera una decisión de Eugenio») | Esencial | UC-31 | Aceptar dos veces da una observación y un 409; una falla de `registrar_observacion` deja la propuesta pendiente; `aceptada` frente a `editada`: `tests/unit/test_aplicacion_cotizaciones.py`; la guardia rechaza que `aplicacion/cotizaciones.py` importe `asistente.propuestas`: `tests/unit/test_arquitectura_asistente.py` (existe; caso de T8 de A) |
| RF-230 | Una observación de mercado se registra en `Bs` o en `USD` aunque la carpeta tenga otra moneda, tecleada o aceptada (`registrar_observacion(..., moneda)` y el campo `moneda` de `POST /v1/mercado/observaciones`; sin moneda, la de la carpeta, como hoy), y se cita convertida con la tasa del BCV de su día. Otra moneda es `ReglaDeMercado` (422). Va en el camino sin IA, así que las dos condiciones de la medición lo tienen igual | Esencial | UC-31 | En una carpeta en Bs, una observación en USD se registra y entra convertida en `estadisticas`, igual que la que hoy se inserta a mano; «EUR» da `ReglaDeMercado`; el contrato de la ruta con `moneda` está en `docs/api.json`: `tests/unit/test_mercado.py` y `tests/unit/test_api_mercado.py` (existen; casos de T2 de A) |
| RF-231 | Toda sesión de IA lleva su capacidad en `ia_sesiones.capacidad`: la enumeración cerrada `CapacidadIA` (`armar`, `cotizaciones`, `sentido`), definida una sola vez en `asistente/registro.py`, `String(20)`, `NOT NULL` y con `armar` por omisión, así que las sesiones de antes son de «armar con IA». `RegistroIA.iniciar` la exige como argumento con nombre. La crea la migración aditiva `caso_0025_ia_capacidad`; B la usa sin definir otra (RF-236). Las sesiones de A y de B no entran en `anexos/ia.json` (A §3.4; B §3.10). Es el único requisito de la columna | Esencial | UC-31, UC-32 | La prueba de deriva de RNF-20 con la migración nueva: `tests/integration/test_migraciones.py` (existe); `iniciar` sin `capacidad` falla, una capacidad fuera de la enumeración falla, las filas viejas leen `armar` y una lectura que falla antes de responder deja `capacidad="cotizaciones"`: `tests/integration/test_migracion_ia_capacidad.py` y casos en `tests/unit/test_asistente_registro.py` |
| RF-232 | La IA de A se mide con `ExtractorIA` (`scripts/medicion_ia/extractor_ia.py`), que usa **el mismo** validador del producto, sobre el banco de cotizaciones: una línea rechazada cuenta como omitida, y la medición agrega, solo para la IA, las rechazadas por la validación, los errores peligrosos, la estabilidad pass^k, el costo y el tiempo. La corrida va por el camino del [diseño de la corrida](especificaciones/2026-12-02-corrida-api-design.md) (§3) y se graba (antes, `preparar_lote`, el ensayo en seco, calcula sin red la cota de costo del [diseño de la corrida](especificaciones/2026-12-02-corrida-api-design.md) y se niega si lo gastado más la cota pasa el tope de la corrida de RNF-32) y se mide reproduciendo las grabaciones por clave con el `ProveedorGrabado` del [diseño de la corrida](especificaciones/2026-12-02-corrida-api-design.md) (§4), sin costo. El manifiesto guarda la lista única del [diseño de la corrida](especificaciones/2026-12-02-corrida-api-design.md) (§4), que incluye la temperatura, el nivel de razonamiento y la huella de `asistente/precios_ia.json`. Antes de la primera corrida de evaluación se sellan los SHA-256 y la etiqueta de git de la versión medida (protocolo §0, paso 3; el nombre de la etiqueta es la pregunta Q6 del protocolo). La corrida oficial es una sola, en T12 de A. El veredicto sale de la §7.1 del protocolo, una vez firmada; hasta entonces no hay veredicto | Esencial | UC-31 (tesis) | Con una grabación de prueba, la medición da la misma tabla dos veces; el estimador se niega por encima del tope; las rechazadas cuentan como omitidas; el manifiesto trae cada elemento de la lista del diseño de la corrida (§4), incluidas la temperatura y la huella de `asistente/precios_ia.json`: `tests/unit/test_extractor_ia.py` |
| RNF-31 | Sin IA (asistente apagado, sin clave, sin conexión o con el tope mensual alcanzado) o con la IA fallando, el estudio de mercado funciona entero y la pantalla ofrece «Teclear la observación»; la lectura responde 503 con la categoría (`apagado`, `no_autorizado`, `sin_conexion`, `clave_invalida` u `otro`; la del tope mensual, `tope_mensual`, la define RNF-32). Con D2 = «No» (2026-12-12) la nube se niega antes de mirar la clave, así que «sin clave» llega como `no_autorizado` (`asistente/cotizaciones/disponibilidad.py`). Es, para A, el punto 7 de la tarjeta (cada capacidad funciona sin IA; RNF-08); en B lo cubre RF-241 | Esencial | UC-31 | Con `sin_conexion`, apagado o el tope mensual alcanzado, `POST /v1/cotizaciones/lecturas` responde 503 con la categoría y `POST /v1/mercado/observaciones` funciona: `tests/unit/test_api_cotizaciones.py`; sin IA, el botón explica por qué y deja teclear: `frontend-desktop/src/paginas/mercado/LeerCotizacion.test.tsx` |
| RNF-32 | Topes de A, con los valores que **aceptó Eugenio el 2026-12-02** (preguntas P2 y P3 de A): 1 turno por lectura, sin reintento; 4.096 fichas de salida (al llegar, `incompleta`); 90 s por lectura (`fallida`, `tope_de_tiempo`); 0,10 USD por lectura, comprobado **antes** de enviar con la cota única de costo del [diseño de la corrida](especificaciones/2026-12-02-corrida-api-design.md) (§5) (si pasa, 422 y se teclea); documento de 10 MB, 5 páginas de PDF, 20.000 caracteres y 60 líneas (422). El tope mensual de D3 es **5 USD por instalación**: `gasto_del_mes` (`asistente/gasto.py`, de solo lectura) suma `ia_turnos.costo` de las sesiones del mes de todas las capacidades, en cada caso y en `instalacion.db`. Al llegar, toda lectura de A (`POST /v1/cotizaciones/lecturas`) y toda revisión de B (`POST /v1/libros/sentido`) responde 503 con la categoría `tope_mensual`, y la disponibilidad de cada una da `disponible=false` con ese motivo. El tope de la corrida es **20 USD para A y B juntas** (D3; Eugenio lo ratificó el 2026-12-02: «apruebo ese tope de 20»). El camino de la corrida lo fija el [diseño de la corrida](especificaciones/2026-12-02-corrida-api-design.md) (§3); el tope cubre todo lo que la medición pague en la API (T12 de A y T10 de B): el peldaño 1 si se paga (con su propio tope, **propuesto**: 1 USD y 30 llamadas; Eugenio solo ratificó los 20 USD), el piloto y la corrida oficial. Antes de cada trabajo se imprime la cota, y no se envía si lo gastado más la cota pasa el tope ([diseño de la corrida](especificaciones/2026-12-02-corrida-api-design.md), §5 y §7). Es la única definición del tope mensual y de su respuesta: RNF-31, RNF-34 y UC-31 remiten aquí. El tope de 2 USD por sesión de «armar» no cambia. **Nota del 2026-12-23 (Eugenio: «espere 300 segundos»):** en la corrida oficial de la medición (peldaño 3) el transporte espera hasta 300 s cada respuesta (`PLAZO_DE_ESPERA`, `scripts/medicion_ia/peldano_3.py`), porque Google cuenta en el cupo del día también la petición que el cliente corta (peldaño 1c: dos de tres lecturas cortadas a los 90 s). La medición sigue aplicando los 90 s por lectura con lo que tardó Google: el mismo servicio del producto decide con `segundos >= TOPES.segundos`, así que una lectura de 90 s o más cuenta como `fallida` (`tope_de_tiempo`), su respuesta queda grabada para un análisis secundario sin sumar como correcta, y el informe dice cuántas pasaron el tope; la latencia de todas queda anotada, también la de una falla o un 429 (su hora de llegada en el archivo de envíos), salvo la de una petición que quedó en vuelo por un corte del equipo, que se reenvía y se cuenta aparte como límite. B aplica igual su propio tope de 120 s por revisión (RNF-34). El producto no cambia: sigue cortando a los 90 s ([bitácora del 2026-12-23](bitacora/2026-12-23-plazo-300.md)). **Precisión del 2026-12-24 (decisión del orquestador, P1 de la revisión de plazo-300):** cuenta como `fallida` por `tope_de_tiempo` toda petición que el producto habría cortado a los 90 s: la respuesta de 90 s o más, el corte del transporte a los 300 s y el error de Google que llega con 90 s o más (un 429 también; un 400, 401 o 403 no: detiene la corrida y, al reanudar, la petición se envía de nuevo); esas no se repiten a las 24 h (la repetición de F7 b queda para las fallas técnicas de menos de 90 s). En B vale lo mismo por turno; los 120 s por revisión siguen decidiendo el turno de corrección. Sin la hora de llegada de alguna respuesta la medición no se hace ([bitácora del 2026-12-24](bitacora/2026-12-24-revisiones-cadena.md)). **Decisión del 2026-12-24 (Eugenio: «apruebo todo»; ratifica la precisión anterior):** en la corrida oficial, la falla técnica de menos de 90 s se repite una vez por día hasta el final de la ventana (el 23 de enero de 2027), sin detener la corrida; la que no responda cuenta como `fallida` y se informa aparte (`fallas_del_servicio` en los JSON de A y de B). Los detalles los fijó el orquestador y están en el protocolo, §3.6: entre ellos, un equipo sin internet no cuenta como falla de Google, y la petición que nunca se envió deja la corrida sin medir hasta que salga, aunque sea después del 23 ([bitácora de la repetición diaria](bitacora/2026-12-24-repeticion-diaria-y-pillow.md)) | Esencial | UC-31, UC-32 | Con el guionado y una tarifa de prueba, cada tope se alcanza en el caso calculado a mano; el tope mensual suma el gasto de dos casos y de `instalacion.db`; un caso viejo que nunca se abrió después de la migración suma su gasto y queda sin cambios (misma huella y misma versión de Alembic); un caso sin tablas `ia_*` suma cero: `tests/unit/test_asistente_cotizaciones_servicio.py` y `tests/unit/test_asistente_gasto.py`; con el tope mensual alcanzado, las dos rutas responden 503 `tope_mensual` y su disponibilidad da `disponible=false`: `tests/unit/test_api_cotizaciones.py` y `tests/unit/test_api_libros_sentido.py`; en la corrida oficial, el transporte espera 300 s y una lectura grabada de 90,5 s o de 90,0 s cuenta como `fallida` (`tope_de_tiempo`) y una de 89,75 s no: `tests/unit/test_peldano_3.py` y `tests/unit/test_extractor_ia.py`; una petición con un 503 rápido cada día sale una vez por día del 9 al 23 de enero, la corrida no se detiene y la medición la cuenta en `fallas_del_servicio`: `tests/unit/test_peldano_3.py`; un corte o un rechazo a mitad de un envío, un equipo sin internet y lo que sale después del 23: `tests/unit/test_peldano_3_cortes.py` |
| RNF-33 | Antes de cualquier envío (`asistente/cotizaciones/envio.py`, función pura): un texto con un secreto no se envía (422); se reemplazan los nombres que la instalación conoce (empresa, obras y usuarios); una imagen, que no se puede limpiar, va solo a un proveedor que no envía fuera del equipo si D2 no autoriza imágenes. La cotización sale del equipo solo si D2 lo permite: **POR DECIDIR (la empresa, por la carta; Eugenio propone «solo el texto»)** (ver «Lo que espera una decisión de Eugenio»); en local valen las reglas de RNF-18 (a). El puerto `ProveedorIA` admite adjuntos (`Mensaje.adjuntos`, `admite_adjuntos`) para el PDF y la imagen | Esencial | UC-31 | Lo que recibe el guionado (`recibidos`) no contiene el nombre de la empresa sembrado; un texto con `sk-ant-` no se envía; con D2 = «solo texto», una imagen no va a un proveedor de nube; con D2 = «no», la fábrica no ofrece un proveedor que envía fuera del equipo: `tests/unit/test_asistente_cotizaciones_envio.py` |

#### Requisitos de B (sentido de los APU)

| ID | Requisito | Prioridad | Caso de uso | Criterio de aceptación |
|---|---|---|---|---|
| RF-233 | La IA de B se mide con `scripts/medir_sentido.py` y el revisor de IA del producto (`RevisorIA`, de T5 de B, que cumple el mismo `Revisor` que la medición) sobre el banco de sentido, frente a la línea base por palabras clave: k corridas, estabilidad pass^k y un manifiesto con la lista única del [diseño de la corrida](especificaciones/2026-12-02-corrida-api-design.md) (§4; protocolo §3.6, §4.5 y §4.6). Antes de la primera corrida de evaluación se sellan los SHA-256 y la etiqueta de git de la versión medida (protocolo §0, paso 3). El revisor de IA se registra en `REVISORES` de `medir_sentido.py`; el guionado, no. La corrida oficial es una sola, por el camino del diseño de la corrida (§3) y en dos rondas (la segunda, para los turnos 2; §6), en T10 de B: se imprime la cota, Eugenio la confirma y, si lo gastado más la cota pasa el tope de la corrida de RNF-32, no se corre; una falla técnica deja solo esa clave pendiente para la ronda siguiente y se anota. El veredicto sale de la §7.2 del protocolo, una vez firmada; hasta entonces no hay veredicto. Es el punto 9 de la tarjeta | Esencial | UC-32 (tesis) | Con un revisor guionado que repite la clave, detección 100 % y cero falsos avisos; con un guion vacío, 0 %; con el guionado, el manifiesto trae cada elemento de la lista del diseño de la corrida (§4), la cota impresa incluye los turnos 2 y la corrida se niega por encima del tope: `tests/unit/test_medicion_sentido_corrida.py` |
| RF-236 | «Revisar el sentido» corre **solo cuando la persona lo pide**, sobre el libro abierto en «Libro de la empresa» (`POST /v1/libros/sentido`, que recibe el `.xlsx` como la auditoría, con la puerta `ACCESO_LIBROS`), y devuelve avisos informativos de cuatro tipos: S1 `componente_faltante`, S2 `rendimiento_fuera_de_rango`, S3 `unidad_incorrecta` y S4 `partida_duplicada`, cada uno con su evidencia en palabras y las celdas que la sostienen. El servicio de `asistente/sentido/` lee el libro con el lector de la auditoría (`leer_libro`) y arma la vista de cada partida (`vista_de_libro`) sin precios, PORTADA ni parámetros; la ruta solo traduce HTTP y tiene su prueba de contrato y su lector en el front (ADR 18). La sesión se registra con `capacidad="sentido"` (RF-231) en `instalacion.db`, con el mismo `METADATA_IA` (migración `ins_0013_ia`), porque la auditoría de un libro no tiene caso. En el primer corte queda fuera el libro con un APU por hoja (decidido por Eugenio el 2026-12-02: pregunta 6 de B) | Esencial | UC-32 | Con un guion grabado, la ruta da los avisos y el orden esperados, las filas `ia_*` esperadas y `capacidad="sentido"`: `tests/unit/test_api_libros_sentido.py` y `tests/unit/test_openapi.py` (existe); el lector rechaza una respuesta mal formada: `frontend-desktop/src/api/sentido.test.ts`; `vista_de_libro` de un libro construido no trae ningún precio, todas sus celdas existen en el libro y `medir_sentido.py` da la misma carga sobre `tests/fixtures/sentido/` antes y después de mover el contrato a `asistente/sentido/`: `tests/unit/test_asistente_sentido_contrato.py`; el esquema de `ia_*` es igual, columna por columna, en el caso y en la instalación: `tests/integration/test_migracion_instalacion.py` y `tests/unit/test_migraciones_metadatos.py` (existen; T2 de B actualiza sus aserciones exactas) |
| RF-237 | Cada aviso cumple el esquema estricto de la herramienta `avisar_sentido(fila, tipo, evidencia, celdas)`, sin ningún otro campo (ni cifra, ni corrección, ni severidad), con evidencia de 1 a 500 caracteres y de 1 a 4 celdas `HOJA!REF`, y la validación pura `validar_aviso` (`asistente/sentido/validacion.py`), por capas: esquema (`esquema`, `tipo_desconocido`, `sin_evidencia`); referencias: la fila existe en la vista (`fila_inexistente`), cada celda es de esa partida (`celda_ajena`) y S4 cita la descripción de otra partida existente (`par_invalido`); cifras, según RNF-36. Un rechazo vuelve al modelo con su motivo y queda en `ia_llamadas`; los avisos válidos se conservan; un segundo aviso con la misma fila y el mismo tipo se ignora y se anota «repetido» | Esencial | UC-32 | Un caso por motivo y su frontera (500 y 501 caracteres; 4 y 5 celdas): celda inventada, celda de otra partida, fila inexistente, tipo desconocido, evidencia vacía o de solo espacios, campo de más (`valor_sugerido`) y S4 sin par o con el par en la misma fila: `tests/unit/test_asistente_sentido_validacion.py`; con esos guiones hostiles, más una respuesta cortada, un rechazo del proveedor y una excepción `ErrorDeProveedor`, el revisor conserva los avisos válidos: `tests/unit/test_asistente_sentido_revisor.py` |
| RF-238 | Los avisos «S» **no cambian la auditoría**: ni `cumple`, `por_severidad`, `hallazgos`, `causas` ni `no_aplicables` de su respuesta, ni la fila del historial. No son `Hallazgo` ni tienen `Severidad`, y `core/` no cambia. En la pantalla van en su propio apartado, «Revisión de sentido (IA, informativa)», debajo de la lista de hallazgos y sin halos en la hoja; el conteo «Hallazgos (n)», el apartado «Por causa raíz», el de las reglas que no aplicaron y el resumen por hoja no cambian. Los «S» no van en el `.xlsx` devuelto ni en el PDF de hallazgos (pregunta 8 de B, decidida el 2026-12-02) | Esencial | UC-32 | Para el mismo libro, la respuesta de `POST /v1/libros/auditoria` y la fila del historial son idénticas antes y después de una revisión de sentido: `tests/unit/test_api_libros_sentido.py`; con avisos «S», el conteo «Hallazgos (n)» no cambia: `frontend-desktop/src/visor/Visor.test.tsx` |
| RF-239 | La persona marca cada aviso como «Es un error» (`aceptada`) o «No lo es» (`rechazada`) y queda quién y cuándo (`decidida_por`, `decidida_en`). Cada aviso válido es una propuesta pendiente de tipo `TipoPropuesta.SENTIDO`, con la clave `S:<fila>:<tipo>`, que `aplicar` ignora: no entra a ningún borrador ni a ningún cálculo. En B no hay `editada` (decidido por Eugenio el 2026-12-02: pregunta 7 de B). Se decide una sola vez, con el `decidir_con_conteo` de RF-229. Ese rastro mide el uso y el esfuerzo, nunca la calidad | Esencial | UC-32 | La decisión deja `decidida_por` y `decidida_en`; `"editada"` da 422; decidir el mismo aviso en dos peticiones da 409 la segunda vez: `tests/unit/test_api_libros_sentido.py`; `aplicar` con un `SENTIDO` deja el borrador igual y la clave es `S:<fila>:<tipo>`: `tests/unit/test_asistente_propuestas.py` (existe; casos de T1 de B) |
| RF-240 | Antes de enviar, la vista previa (`POST /v1/libros/sentido/vista-previa`) muestra el destino, el costo estimado (la cota única de costo del [diseño de la corrida](especificaciones/2026-12-02-corrida-api-design.md), §5: `fichas_de_entrada_cota` sobre todo lo que se envía y el máximo de salida por turno de RNF-34) y **exactamente** el texto que se enviará. Ese texto lo arma una sola función, `privacidad.vista_para_sentido`, que amplía la lista blanca con los nombres de los insumos, sus cantidades, el rendimiento y las referencias de las celdas, y deja fuera precios, montos, totales, la PORTADA, los parámetros del libro y los nombres de empresa, obra o usuarios. Cada texto pasa por `limpiar` (80 caracteres) y viaja dentro de `delimitar`; cada cifra se escribe con `texto_de_cifra`, con coma decimal. Con un proveedor que envía fuera del equipo, B solo se ofrece si el administrador registró el permiso de la empresa (`ConfiguracionIA.sentido_en_la_nube`, con la fecha y la referencia de la carta; pregunta 2 de B: Eugenio aceptó esa forma el 2026-12-02, y el permiso mismo espera la respuesta de la empresa). Con un modelo local no hace falta el permiso (RNF-18 (a)), pero el modo local sigue diferido (l. 1446). La medición con libros construidos no depende del permiso | Esencial | UC-32 | El texto de la vista previa es igual a `vista_para_sentido` del libro construido (instantánea exacta) y no contiene ningún precio de `LineaApu.precio`, la PORTADA ni un parámetro; un rendimiento de 1,234 se escribe «1,234»; con el permiso apagado y un proveedor de nube, B no está disponible: `tests/unit/test_asistente_privacidad.py` (existe; casos de T4 de B); en la vista previa, el guionado no recibe nada: `tests/unit/test_api_libros_sentido.py`; con una `Tarifa` de prueba, el costo estimado de la vista previa es el calculado a mano: `tests/unit/test_api_libros_sentido.py` (la cota de la medición es de T9 de B) |
| RF-241 | Sin IA (asistente apagado, sin el permiso de RF-240 o sin proveedor disponible), «Libro de la empresa» es el de hoy: el apartado de sentido muestra solo el motivo, en una línea y sin botón, y la auditoría es la misma byte a byte. `POST /v1/libros/sentido` sin disponibilidad da 409 con un mensaje fijo. Si la IA falla a medias (sin conexión, tope de costo o de tiempo, rechazos seguidos), la respuesta trae los avisos válidos que llegaron y el motivo del fin, y la auditoría no se toca. La línea base por palabras clave no entra al producto (decidido por Eugenio el 2026-12-02: pregunta 11 de B). Es, para B, el punto 7 de la tarjeta (RNF-08) | Esencial | UC-32 | Con el asistente apagado, `GET /v1/libros/sentido/disponible` da `disponible=false` con el motivo de `asistente/fabrica.py`, y la auditoría y su respuesta son iguales a las de hoy: `tests/unit/test_api_libros_sentido.py`; sin disponibilidad, la pantalla muestra solo el motivo: `frontend-desktop/src/visor/ListaSentido.test.tsx` |
| RF-242 | Informe de costo por libro: lo que costó la API del modelo en las revisiones de un libro se informa con una función de solo lectura del servicio de B, `costo_por_libro` (en `asistente/sentido/servicio.py`; el nombre lo propone este ERS, porque B §3.10 no fija el medio). Lee `instalacion.db`, agrupa las sesiones por libro (`proyecto`, que vale `"libro:"` seguido de los primeros 16 caracteres del SHA-256 del libro) y suma el `ia_turnos.costo` de los turnos de esas sesiones. El costo estimado antes de enviar es el de la vista previa (RF-240). Es el registro de costo por libro del plan maestro (§6, punto 5) y el punto 6 de la tarjeta | Esencial | UC-32 | Con una `Tarifa` de prueba, dos revisiones guionadas del mismo libro y una de otro libro: el costo registrado de cada turno es el calculado a mano, y `costo_por_libro` da para el primer libro la suma de los turnos de sus dos revisiones, sin contar la del otro: `tests/unit/test_sentido_costo.py` |
| RNF-34 | Topes de B, con valores **provisionales que aceptó Eugenio el 2026-12-02** (pregunta 5 de B; se recalibran con el diagnóstico de la Etapa 1): por revisión, el costo de `ConfiguracionIA.tope_usd` (hoy 2 USD); 2 turnos (uno principal y uno de corrección si hubo rechazos); 3 rechazos seguidos; 16.384 fichas de salida por turno (provisional: con 100 avisos de hasta 500 caracteres de evidencia, 6.000 cortarían la respuesta; [verificar] si el tope de Gemini incluye el razonamiento); 300 partidas (con más, la revisión no corre y lo dice con 422: nunca revisa una parte en silencio); 100 avisos (los que pasan el tope se descartan y se cuentan); 120 s, dentro de la petición y sin cola. El tope mensual, con su respuesta, es el de RNF-32 | Esencial | UC-32 | Con el proveedor guionado y un `Uso` grabado, cada tope se alcanza en el turno exacto calculado a mano y el tope de costo corta en ese turno: `tests/unit/test_asistente_sentido_revisor.py`; con más de 300 partidas, 422 con el número: `tests/unit/test_api_libros_sentido.py` |
| RNF-35 | El texto completo de la vista enviada (el que arma `vista_para_sentido`) no se guarda en ninguna tabla, ni entero ni en trozos de más de 500 caracteres: de la vista queda solo su SHA-256, en el `pedido` de la sesión junto con la versión de las instrucciones. La evidencia de cada aviso y el texto de cada turno sí se guardan, cortados a 500 caracteres (`ia_turnos.texto` se corta con `limpiar(texto, 500)` antes de `RegistroIA.turno`; el 500 es un valor **propuesto**, el de `TOPE_MENSAJE` del historial). Precisa RNF-28 (l. 1622) para B: el libro tampoco se conserva | Esencial | UC-32 | Tras una revisión guionada sobre un libro construido cuya vista pasa de 500 caracteres: ninguna celda de texto de ninguna tabla de `instalacion.db` contiene la vista entera ni un trozo suyo de 501 caracteres seguidos; el `pedido` de la sesión trae el SHA-256 de la vista; un turno guionado de 501 caracteres queda en `ia_turnos.texto` con 500: `tests/unit/test_asistente_sentido_revisor.py` |
| RNF-36 | Ninguna cifra que no esté en las celdas citadas aparece en un aviso aceptado: las cifras de la evidencia, leídas con `cifras_en` (la regla única de RF-227) con la vía del punto (`PUNTO_DECIMAL_EN_SENTIDO = True`, una sola constante en `asistente/sentido/validacion.py`), son un subconjunto de las cifras del texto citado, escrito con `texto_de_cifra`; si no, el aviso se rechaza con `cifra_no_citada`. B no escribe otro lector de cifras | Esencial | UC-32 | El guion hostil `cifra_no_citada` se rechaza: `tests/unit/test_asistente_sentido_validacion.py`; sobre un rendimiento de 1,234, un aviso que cite «1234» se rechaza y uno que cite «1,234» pasa: `tests/unit/test_asistente_privacidad.py` (existe; caso de T4 de B) |

#### Requisito común de la tesis

| ID | Requisito | Prioridad | Caso de uso | Criterio de aceptación |
|---|---|---|---|---|
| RNF-37 | El aporte de la IA en eficiencia (tiempo por subtarea), esfuerzo (NASA-TLX) y errores que quedan en el resultado se juzga **solo** con el criterio G1 a G5 de la §7.3 del [protocolo de evaluación](tesis/2026-11-29-protocolo-evaluacion-ia.md), firmado por el tutor y Eugenio y sellado antes de medir. Este ERS no copia sus valores: en la §7.3 hoy están en blanco, y el Anexo P del protocolo trae valores propuestos. La usabilidad (SUS) se mide e informa en cada condición (protocolo §5.4) y no tiene umbral propio en G1 a G5. La calidad de las propuestas se mide solo contra la verdad del experto (Parte I), nunca con el rastro de aceptaciones. Es el punto 10 de la tarjeta | Esencial | UC-31, UC-32 (tesis) | La medición de la Parte II con personas (protocolo §5), sobre la versión etiquetada para la evaluación (pregunta Q6 del protocolo), con las hojas de sesión del protocolo §5.5; el veredicto de cada G se toma con la regla de aplicación firmada en la §7. Mientras la §7.3 no esté firmada, este RNF queda pendiente y no se da por cumplido |

#### Lo que espera una decisión de Eugenio

El 2026-12-02 Eugenio adoptó todas las recomendaciones de esta tabla («acepto todas las recomendaciones»). Sigue abierto solo lo que no depende de él: D2 y el permiso de B (los decide la empresa, por la carta) y P7 de A (solo si D2 es «no»). Cada fila conserva la recomendación de la que salió la decisión; la columna «Qué rige mientras tanto» dice ahora lo que rige.

| Punto | Qué se decide | Recomendación de las especificaciones | Qué rige mientras tanto | Requisitos que toca |
|---|---|---|---|---|
| Tarjeta, punto 8 (pregunta P9 de A; Q14 del protocolo) | **DECIDIDO (Eugenio, 2026-12-02): no se parte.** Si el interruptor de la IA se parte por capacidad, para que la versión medida deje activas solo A y B (protocolo §5.2) | No partirlo: bastan la consigna escrita al conductor (protocolo §5.2) y la comprobación en el registro con `ia_sesiones.capacidad` (RF-231); B lo deja fuera de su alcance (B §4 y pregunta 10). Hallazgo de A (P9): hoy ninguna ruta de usuario usa «armar con IA» (en `api/` solo `api/rutas/admin_asistente.py` importa `asistente`), así que A sería la primera IA al alcance del usuario | Un solo interruptor, el de Administración (`ConfiguracionIA.activo`), con la consigna escrita al conductor y la comprobación por `ia_sesiones.capacidad` (RF-231). Partirlo después pediría un RF propio en otra enmienda | UC-09, RF-32, RF-90 a RF-95, RF-231, RNF-37 |
| Tarjeta, punto 5 (D2; pregunta P1 de A) | **POR DECIDIR (la empresa, por la carta).** Eugenio adoptó el 2026-12-02 la recomendación de proponer «solo el texto». Si la cotización del proveedor puede salir del equipo: todo, solo el texto o nada | Proponer «solo el texto»: el texto se puede limpiar de nombres; la imagen no, y se queda en el equipo. A fija qué pasa con cada respuesta (A §3.10): con «sí», Gemini para el producto y la medición; con «solo texto», la nube para el texto y lo local para la imagen; con «no», todo local y Gemini solo con casos construidos (ADR 15) | La cotización no sale del equipo, como hoy (la lista blanca de `asistente/privacidad.py` prohíbe enviar cotizaciones). Con «no», el modo local, hoy diferido (l. 1446), tiene que salir de su pausa (pregunta P7 de A) | RNF-33, RF-90, RNF-18 (b) |
| RP9-3 (`docs/arquitectura.md:1731`) | **RATIFICADO (Eugenio, 2026-12-02).** Ratificar el ruling que deja a `aplicacion/entrega.py` importar `asistente.registro`; A amplía esa excepción a `aplicacion/cotizaciones.py`, limitada igual a `asistente.registro` | Ratificarlo y anotar la ampliación como ruling junto a RP9-3 (especificación de A, §3.8 y T8) | T8 de A se construye con la ampliación, anotada junto a RP9-3 en `docs/arquitectura.md` | RF-229 |
| Pregunta P6 de A | **DECIDIDO (Eugenio, 2026-12-02): (a) no; (b) sí, en el texto citado.** Se decidió antes del sello, porque cambia el SHA-256 del validador. Si las cotizaciones admiten (a) la vía de máquina («7.5») y (b) la forma anglosajona inequívoca, con miles con coma y decimales con punto («1,250.00»; nunca «1.250» ni «1,25», que son ambiguas) | Si (b) se acepta, se agrega a la regla única `cifra_citada` de `aplicacion/cifras.py`, nunca como una expresión aparte en A. Si las dos quedan en «no», la línea se teclea | (a) No vale: `PUNTO_DECIMAL_EN_COTIZACIONES = False`, una sola constante en `aplicacion/cifras.py` (tarea 20 de D-1). (b) Vale en el texto citado: `cifra_citada` lee «1,250.00» como 1250 en los dos modos. Lo que escribe el modelo sigue en la forma de la casa: una propuesta «1,250.00» en el campo `precio` da `numero_invalido` (protocolo, «Los precios y las tasas se comparan como cifras leídas con `cifra_escrita`») | RF-227 |
| Tarjeta, punto 12 (pregunta P4 de A) | **DECIDIDO (Eugenio, 2026-12-02): medir como hoy**; se informa al tutor. Si el contraste con MaPreX pasa a ser una función del producto (un panel en «Estudio de mercado» para las dos condiciones, con enmienda del protocolo §5.1). Solo entonces se enmienda UC-07 | Medir como hoy: el contraste es la búsqueda determinista que ya existe (`buscar_referencia`), igual con IA y sin IA; A no agrega un contraste propio de la condición con IA, porque el tiempo de S+IA mediría automatización y no IA | UC-07 no cambia | UC-07, UC-31 |
| Preguntas abiertas de A y B | **DECIDIDAS (Eugenio, 2026-12-02)**, salvo P1 y P7 de A (D2, de la empresa) y el permiso de B 2, que espera la carta. De A: P2 (D3), P3, P5, P8 y P10. De B: 2 (la forma del permiso), 3, 4, 5, 6, 7, 8 y 11 | Las de cada especificación (A §5; B §5) | P2: D3 en RNF-32. P3: los topes de RNF-32. P5: 1 % relativo (RF-228). P8: casos nuevos, UC-31 y UC-32. P10: se acepta JPEG (RF-226). B 2: basta la casilla del administrador con la fecha y la referencia a la carta; sin el permiso, B no se ofrece con un proveedor de nube (RF-240). B 3: se acepta el reparto de números. B 4: el modelo de la fila siguiente, el mismo proveedor que A. B 5: los topes de RNF-34, provisionales hasta el diagnóstico de la Etapa 1. B 6: fuera del primer corte (RF-236). B 7: sin `editada` (RF-239). B 8: no van (RF-238). B 11: no entra al producto (RF-241) | RF-226, RF-228, RF-236, RF-238 a RF-241, RNF-32, RNF-34 |
| Modelo de la corrida oficial (T12 de A, T10 de B) | **DECIDIDO (Eugenio, 2026-12-02).** Google AI Studio (Gemini) queda aprobado como **el último paso**, con **Gemini 4 Hydrogen en razonamiento `low`**, en la medición por el camino del [diseño de la corrida](especificaciones/2026-12-02-corrida-api-design.md) (§3). **Enmienda (Eugenio, 2026-12-21):** el modelo pasa a **Gemini Helium (`gemini-helium`)**, que sucede a Hydrogen, con el mismo razonamiento `low`, después de que Hydrogen diera solo 503 en el peldaño 1 ([bitácora del cambio de modelo](bitacora/2026-12-21-modelo-helium.md)) | El [diseño de la corrida](especificaciones/2026-12-02-corrida-api-design.md) decide el modelo, la escalera del gasto, la cota de costo, la reanudación y los reintentos; los topes son los de RNF-32 y RNF-34 | No se llama a la API del modelo antes de T12 de A y T10 de B | RNF-32, RNF-34 |

#### Precisiones a requisitos existentes

Las filas originales no se reescriben. Cada precisión dice qué cambia, por qué y a qué requisito nuevo remite; lo
verificable está en el criterio de ese requisito.

| Requisito (línea) | Lo que dice hoy | Qué cambia | Por qué | Vínculo |
|---|---|---|---|---|
| §1.2 Alcance (l. 113-117) | «Incluye: … verificación automática, normalización semántica, detección de anomalías y predicción de precios» | Incluye además las dos IA de la tesis: A, leer cotizaciones (UC-31), y B, revisar el sentido de los APU (UC-32), cada una medida con el protocolo de evaluación. C1 (exploratoria), C4 y C5 (después de defender) quedan diferidos y no tienen requisito en este ERS; el modo local sigue diferido (l. 1446). Los libros de la empresa nunca entran al repositorio (NORMAS §1): los bancos de A y B son construidos | D1 del 2026-11-29 y diseño §10; tarjeta, punto 11 | UC-31, UC-32, §2.6 |
| §2.6 Requisitos futuros (l. 1055-1057) | «Sombra digital (…); multimoneda con factor de actualización; reconocimiento de planos en PDF o escaneados» | Se agregan C1, que Sílice proponga cómo leer un libro de plantilla desconocida; C4, el mapa de series de «Riesgo» propuesto en vez de vacío; y C5, los textos de explicación junto a cada cifra (diseño §6) | Diseño §10 (enmienda del 2026-11-29) y plan maestro §8; tarjeta, punto 11 | §1.2 |
| UC-07 (l. 446) | «Contrastar el precio construido con el precio de mercado» | **DECIDIDO (Eugenio, 2026-12-02)**: no cambia; el contraste con MaPreX se mide como hoy (pregunta P4 de A) | Tarjeta, punto 12 | «Lo que espera una decisión de Eugenio» |
| UC-09 (l. 825) | «Armar el presupuesto con el asistente de IA» | Sigue siendo solo «armar con IA». A y B no lo amplían: son UC-31 y UC-32. El interruptor no se parte por capacidad (decidido el 2026-12-02) | Pregunta P8 de A; tarjeta, puntos 1, 2 y 8 | UC-31, UC-32, RF-231 |
| RF-02 (l. 1112) | «El sistema generará siempre el informe de auditoría al producir o cargar un presupuesto» | Los avisos «S» de B no son parte del informe de auditoría ni lo cambian; el informe se sigue generando siempre, igual | B es informativa y bajo demanda (diseño §13, decisión 3); tarjeta, punto 2 | RF-238, RF-241 |
| RF-88 (l. 1201) | «APU de otras herramientas: Excel con el formato UC-05 (…) y ruta `POST /v1/auditorias` (…) devuelve el informe» | El informe que devuelven la vista de revisión y `POST /v1/auditorias` no lleva avisos «S» | Tarjeta, punto 2 | RF-238 |
| RF-32 (l. 1204) | «El asistente recibe un pedido en lenguaje natural sobre el proyecto abierto y responde solo con propuestas sobre el borrador de la hoja» | Se acota a UC-09. Las propuestas de A y B no tocan el borrador de la hoja: A entra al estudio de mercado (RF-229) y B a ningún cálculo (RF-239). El interruptor es uno solo (decidido el 2026-12-02) | Tarjeta, punto 8 | RF-229, RF-239 |
| RF-90 (l. 1205) | «Una interfaz común de proveedor (`ProveedorIA`) con dos implementaciones, Claude (…) y un modelo local por Ollama» | Gemini es la tercera implementación, condicionada a D2 (ADR 15). Su adaptador entra en la última tarea (T12 de A) y pasa las mismas pruebas de contrato, sobre respuestas grabadas con casos construidos. El puerto gana adjuntos (RNF-33). RF-90 (b), el modo local, sigue diferido (l. 1446) | ADR 15; tarjeta, punto 8; especificación de A, «Enmiendas que esto pide» | RNF-33, RF-232 |
| RF-91 (l. 1206) | «(…) todo dato numérico de entrada trae cita literal del pedido o supuesto declarado; no existe campo de precio, total ni cantidad derivada» | «No existe campo de precio» se acota a UC-09. En A hay un campo de precio, solo con cita literal y bajo RF-227; en B no hay campo numérico y la regla equivalente es «ninguna cifra sin cita de celda» (RNF-36) | ADR 16; tarjeta, punto 3 | RF-227, RNF-36 |
| RF-92 (l. 1207) | «Las propuestas quedan pendientes, el usuario las acepta, edita o rechaza una por una, y las aceptadas entran al borrador con origen «propuesta de IA»» | Un tipo de propuesta por capacidad (ADR 14): `observacion_precio` (A) y `sentido` (B), con los mismos estados; ninguno entra al borrador ni lo aplica `aplicar`. B no ofrece `editada`. Cada decisión se toma una sola vez, con `decidir_con_conteo` | Tarjeta, punto 4 | RF-229, RF-239 |
| RF-93 (l. 1208) | «Registro de cada sesión del asistente (`ia_*`): pedido, turnos, llamadas con su resultado de validación, decisiones del usuario, proveedor, modelo (…), uso de tokens y costo estimado» | Cada sesión lleva su capacidad (RF-231). A registra en el caso, con `proyecto=""` y el pedido como JSON con la huella del documento (de una imagen, solo la huella); B registra en `instalacion.db`, con `proyecto="libro:…"` y la huella de la vista (RNF-35). Cada línea o aviso rechazado queda en `ia_llamadas` con su motivo | Tarjeta, punto 4; ADR 14 enmendado el 2026-12-02 | RF-231, RF-227, RF-237, RNF-35 |
| RF-94 (l. 1209) | «Privacidad y costo: vista previa de lo que se enviará, minimización (§8.1), modo local (…), tope de costo por sesión (§8.4)» | La vista previa de A es el destino y el documento (UC-31, paso 1); la de B muestra el texto exacto, el destino y el costo estimado (RF-240). Cada capacidad tiene sus topes (RNF-32 y RNF-34), y el tope mensual de D3 es uno por instalación (RNF-32) | Tarjeta, punto 5 | RNF-32, RNF-33, RF-240, RNF-34 |
| RF-95 (l. 1210) | «El experimento de §9: banco de tareas de referencia congelado, corrida reproducible con los dos proveedores y cálculo de las métricas» | Sigue siendo el experimento de «armar» (UC-09). La evaluación reproducible de A es RF-232 y la de B, RF-233 | Tarjeta, punto 9 | RF-232, RF-233 |
| RNF-08 (l. 1263) | «(…) (2) el asistente de IA en modo nube, apagado por defecto, (…) que envía al proveedor solo lo de la lista blanca de S4» | La excepción (2) cubre también A y B, cada una con su lista blanca (RNF-33 y RF-240). Cada capacidad funciona sin IA | Tarjeta, puntos 5 y 7 | RNF-31, RF-241 |
| RNF-18 (l. 1271) | «(b) En modo nube, solo viaja lo de la lista blanca de §8.1» | La lista blanca se amplía en dos funciones únicas: para B, `vista_para_sentido` (insumos, cantidades y rendimientos, sin precios), solo con el permiso de la empresa (RF-240); para A, la cotización del proveedor, **POR DECIDIR (la empresa, por la carta)** (D2; RNF-33). (a), (c) y (d) no cambian: las pruebas de A y B tampoco abren la red | Tarjeta, punto 5 | RF-240, RNF-33 |
| RNF-28 (l. 1622) | «Nunca se conserva el libro ni el PDF auditados: ni sus bytes, ni una copia temporal; de ellos solo queda el nombre del archivo (sin ruta) y su SHA-256» | Vale también para la revisión de sentido: el libro se vuelve a leer en memoria en cada revisión y no se guarda entre la auditoría y la revisión. Lo que queda de la vista enviada al modelo lo fija RNF-35 | B lee el libro otra vez en una petición aparte (B §3.2) y registra la sesión en `instalacion.db` (B §3.4) | RNF-35, RF-236 |

La matriz de trazabilidad (§4) tiene su fila «cadena con IA, propuesta».

## Enmienda (2026-12-06): membresía por caso (tarea 25) y límites por equipo y ruta (tarea 21)

**Estado: la membresía está especificada y se construye en la tarea 25 de D-1, sobre la rama `feature/deuda-d1`; los
límites ya están construidos en esa rama (tarea 21).** Nada de la membresía está construido. Las dos cosas salen de la
auditoría del tutor del 2026-12-03 ([bitácora](bitacora/2026-12-03-auditoria-del-tutor.md)): H11, toda cuenta con sesión
ve y abre todas las carpetas de trabajo, y H10, el límite de solicitudes solo en la entrada. La membresía sigue las tres
decisiones de Eugenio del 2026-12-05 ([especificación](especificaciones/2026-12-05-membresia-por-caso-design.md), §2):
la identidad va dentro de cada carpeta y una carpeta sin miembros sigue abierta; quien revisa y quien administra quedan
exentos; las claves de API se rigen por su alcance. `core/` no cambia.

**Numeración.** Confirmada libre el 2026-12-06 con `grep` sobre este archivo y sobre el ERS de cada rama remota (guion
normal y no separable): el último era RF-242. La membresía usa RF-243 y RF-244. No hay RNF ni UC nuevos: los dos
requisitos son de UC-21.

**Pruebas por crear.** Los archivos de prueba que se citan nacen en la tarea 25, con su prueba en rojo primero
(especificación, §10 y §11).

#### Requisitos de la membresía por caso

| ID | Requisito | Prioridad | Caso de uso | Criterio de aceptación |
|---|---|---|---|---|
| RF-243 | **Membresía por carpeta de trabajo.** Una carpeta con miembros queda para ellos y para quien revisa o administra. Una cuenta que solo arma y no es miembro no la ve en `GET /v1/casos` ni en lo que lee varias carpetas («Por aprobar», las obras de todas), no la puede elegir (404, como una que no está) y no puede trabajar en ella (403 desde la petición siguiente, también si se la quitan con la carpeta abierta). Una carpeta sin miembros sigue abierta, como antes: tras migrar, ninguna tiene miembros y nadie pierde acceso. La exención es por rol (`revisa` o `administrador`, basta uno); la clave de API se rige por su alcance (tarea 22), no por membresía. La identidad de cada carpeta va dentro de su archivo (`caso_identidad`): sobrevive a moverlo, renombrarlo y restaurarlo, y es nueva al subirlo o adoptarlo. Si no se puede leer, quien no está exento no entra (falla cerrada). Especificación, §4 a §7 | Esencial | UC-21 | la tabla de verdad de `puede_entrar_al_caso`, escrita a mano en `tests/unit/test_permisos.py`; las pruebas (a) a (l) de `tests/unit/test_membresia_caso.py`; `tests/unit/test_identidad_caso.py`; y las migraciones `caso_0027` e `ins_0018` en `tests/integration/test_migracion_identidad_caso.py` y `tests/integration/test_migracion_miembro_caso.py` (especificación, §10) |
| RF-244 | **Administrar los miembros de una carpeta.** Quien administra, con su sesión y `ADMINISTRAR_CUENTAS` (con la clave de API, 403), ve los miembros de una carpeta (`GET /v1/casos/{caso}/miembros`), agrega o quita una cuenta (`PUT` y `DELETE /v1/casos/{caso}/miembros/{usuario_id}`) y la abre a todos (`DELETE /v1/casos/{caso}/miembros`). Las tres que escriben son idempotentes. Quitar al último miembro da 409: abrirla es un paso aparte. Con dos archivos que comparten identidad (gemelas), agregar y abrir dan 409 hasta separarlos. Cada cambio deja en `evento_acceso`, en la misma transacción y solo si algo cambió, un evento «miembro agregado», «miembro quitado» o «carpeta abierta». Especificación, §8 | Esencial | UC-21 | `tests/unit/test_api_miembros.py` (fila «Las cuatro rutas» de la §10 de la especificación) y las cuatro rutas en la tabla escrita a mano de `tests/unit/test_api_acceso_por_ruta.py` |

#### Precisiones a requisitos existentes

Las filas originales no se reescriben. Cada precisión dice qué cambia, por qué y a qué requisito remite.

| Requisito (línea) | Lo que dice hoy | Qué cambia | Por qué | Vínculo |
|---|---|---|---|---|
| UC-21, flujo alternativo 21i (l. 904); RF-81 (l. 1194); RF-113 (l. 1514); UC-26, flujo alternativo 1c (l. 1496) | «freno global con espera progresiva»; en RF-113, «429 con `Retry-After` si el freno global lo pide» | **Corrección (2026-12-06).** No hay freno global ni espera progresiva. Rigen los límites por equipo y ruta de `seguridad/limites.py` (rama `feature/deuda-d1`, tarea 21): cada equipo (la IP del par TCP; en IPv6, su prefijo /64) tiene un tope por ruta en una ventana deslizante (`:35-42` y `:143-145`). `FALLOS`: 20 fallos de contraseña o de código cada 10 minutos (acceso, primer administrador, canje del código y clave de firma). `ESCRITURAS`: 300 solicitudes por minuto a toda ruta que escribe (dependencia de toda la aplicación, `api/main.py:139`). `SOLICITUDES_DE_CUENTA`: 5 por hora. Con el tope alcanzado, 429 con un `Retry-After` igual a lo que falta para que quepa el siguiente intento, en segundos enteros, hacia arriba y nunca menos de 1 (`api/limites.py:67-71`); lo rechazado no suma, y el intento frenado no prueba la contraseña. Las escrituras de cada ruta tienen cupos aparte con credencial (la cookie o la cabecera de la clave) y, sin ella, con un `Origin` ajeno (`api/limites.py:56-64`), para que una página de otro sitio no deje en 429 a la persona. El bloqueo de una cuenta tras 5 fallos seguidos durante 15 minutos no cambia, ni los criterios de RF-81 y RF-113 | Auditoría del tutor, H10 (R6): el límite de solicitudes solo en la entrada | `tests/unit/test_limites.py` (en `feature/deuda-d1`) |
| UC-21 (l. 880) | El flujo principal y los alternativos no hablan de carpetas | Se agrega el flujo alternativo *21m. El administrador da o quita miembros a una carpeta de trabajo, o la abre a todos* (RF-244). Postcondición: una cuenta que solo arma y no es miembro no ve ni abre esa carpeta (RF-243) | Auditoría del tutor, H11 (R7) | RF-243, RF-244 |
| §2.3, «Herramienta externa» (l. 1034) | «… con su **clave de API** …; sin rol» | La clave de API tiene un alcance: uno o varios roles, resueltos con la matriz de §5.1 (tarea 22, `ins_0017_clave_api_roles`); lo que hace queda firmado a su nombre. La membresía no la restringe | Decisión 3 de Eugenio (2026-12-05), que se apoya en el alcance de la clave | RF-243 |

## Apéndices
- A. Caso de estudio y línea base: [docs/linea_base.md](linea_base.md).
- B. Modelo de datos: [docs/modelo_datos.md](modelo_datos.md).
- C. Arquitectura: [docs/arquitectura.md](arquitectura.md).
