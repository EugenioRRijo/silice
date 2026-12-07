# Competidores a fondo: fichas por producto, LCP y búsqueda del plugin de AutoCAD

Investigación A (de 3 en paralelo), hecha el 2026-10-22 (todas las consultas son de esa fecha). Profundiza `antecedentes-competidores-2026-10-22.md`; no lo reemplaza. Solo web y lectura. No se tocó nada más del repositorio y no se comiteó.

## 0. Resumen (10 líneas)

1. Se abrieron fuentes que el primer estudio no pudo: el folleto oficial **Novedades OPUS 27** (PDF de 31 páginas), el **manual de MaPreX** (279 páginas) y el texto de la **LCP y su Reglamento** (transcripción de Pandectas Digital).
2. **MaPreX queda resuelto y la discrepancia del primer estudio era real en un sentido:** la página comercial NO lista escalatoria ni auditoría, pero el **manual oficial** sí: «Valuaciones, Aumentos y Disminuciones, Obras Adicionales, Variaciones de Precios (Por Fórmulas Polinómicas y por recalculo de los APU), Cuadro de Cierre». No menciona auditoría, IA ni firma. Es el competidor venezolano más completo en reajuste.
3. **OPUS ai (OPUS 27) es más serio de lo que parecía:** lee el concurso, analiza APU sin equivalente, deja marcado lo que la IA infirió, muestra «memoria de cálculo» con rendimiento base, factores y fundamento, y exige aceptar o rechazar la matriz. Tiene bitácora de movimientos, pero es **depurable** (borrable por período). Sin multimoneda ni firma en lo leído.
4. **Hallazgo nuevo que toca la afirmación central de Sílice:** **Presucosto (Colombia)** guarda, al aprobar el cliente, una «constancia» con sello de tiempo, IP y hash del documento, y muestra «íntegra» o «cambió». Es la primera pieza comercial de «huella del presupuesto» que encuentro. Es parcial (no hay cadena por versión, ni firma con clave registrada, ni verificador de un tercero descrito).
5. También nuevo: el preprint **AuditWeave** (arXiv:2607.09682, junio 2026) propone un libro de registro encadenado por hashes para flujos con IA; no es de construcción.
6. **PresconIA** muestra en su portada una lista seca de «auditoría, historial de cambios, roles, aprobación, multimoneda, tasa, reajuste, escalatoria, CPI SPI EAC, valuaciones»; la página no explica ninguna. Pasa de «NE» a INDICIO fuerte, sin poder verificar el alcance.
7. **Plomada no usa IA** (la página dice «APU Inteligente» pero no menciona IA en ninguna parte); sí tiene tasa BCV congelable por proyecto, versiones de revisión de plano y valuaciones.
8. **Texto de la LCP (arts. 133-134) y Reglamento (arts. 140-142):** verificados en una transcripción, no en la Gaceta escaneada. Nota importante: el Reglamento citado es el de 2009 (para la ley de 2008/2010) y la ley de 2014 solo lo mantiene «en tanto no contradiga».
9. **Plugin de AutoCAD: no encontré la tesis.** Candidatos cercanos: un TEG de la UCV (Saber UCV, handle 10872/14094) sobre cómputos eléctricos automáticos desde AutoCAD con archivo para presupuesto (INDICIO: el repositorio dio `ECONNREFUSED` hoy) y la tesis peruana Cuti Janampa (AutoLISP, cuantifica redes hidráulicas, sin APU).
10. **Conclusión:** la candidata A del primer estudio sigue en pie en su forma completa (cadena + firma con clave registrada + dictamen de segundo rol + verificador de tercero), pero conviene reescribirla para reconocer a Presucosto, OPUS ai (revisión humana con memoria de cálculo) y MaPreX (reajuste dual) como cobertura parcial.

## 1. Cómo leer las marcas y los límites de esta investigación

- **VERIFICADO**: lo leí en una fuente abierta hoy y el dato sale de ahí. «**V-doc**» = salió de un documento técnico (manual, folleto de versión, ley). «**V-m**» = salió de una página comercial: prueba lo que el fabricante afirma, no que funcione.
- **INDICIO**: lo vi en un buscador, en un tercero o en una página que no pude leer completa.
- **NE (no encontrado)**: lo busqué en las fuentes que cito y no apareció. No prueba que el producto no lo tenga.
- **Aviso de método.** WebFetch resume cada página con un modelo pequeño: las frases entre comillas de páginas web son lo que la herramienta devolvió como cita y pueden tener diferencias menores de forma; antes de citarlas en la tesis hay que abrir la página. **Las citas de OPUS 27, del manual de MaPreX y de la LCP las extraje yo mismo del texto del archivo** (PDF con PyMuPDF; HTML de Pandectas) y son copias textuales.
- **Qué NO pude hacer.** `web.archive.org` está bloqueado en la herramienta WebFetch («unable to fetch from web.archive.org»); por curl devolvió 429 (límite de peticiones) y 404 para el PDF de OPUS 24. No vi videos de YouTube ni transcripciones (la herramienta no los entrega). Capterra y RIB respondieron 403. Saber UCV respondió `ECONNREFUSED` (parece caído desde aquí). No probé demostraciones ni versiones de prueba. No consulté Scopus ni Web of Science. Un manual de LuloWin (`LULOWinNG.pdf`) se menciona en su página, pero el archivo devolvió HTTP 500.
- «Registro encadenado» = cada entrada del historial incluye la huella (SHA-256) de la anterior, de modo que cambiar una entrada vieja rompe todas las siguientes. «Paquete verificable por un tercero» = un archivo que alguien ajeno puede comprobar con una herramienta propia, sin entrar al sistema original.

## 2. Fichas por producto

Formato de cada ficha: qué dice la fuente primaria, qué es solo mercadeo, qué no dice, y las nueve preguntas. Las preguntas se resumen así en la columna de respuesta: IA / trazabilidad por cifra / registro encadenado o firma / separa armar de revisar / Bs-USD con tasa y fecha / reajuste LCP-BCV / valor ganado y valuaciones / audita Excel o planos ajenos.

### 2.1 OPUS y OPUS ai (Ecosoft, México)

- **Fuentes.** Folleto oficial *Novedades OPUS 27* (`https://www.ecosoft.com.mx/documents/Novedades_OPUS_27.pdf`, 31 páginas, consultado y extraído hoy) = **V-doc** (es un folleto de novedades de la empresa, con tono comercial, pero describe funciones concretas). Página principal `https://www.ecosoft.com.mx/`, `/pages/productos.html` y `/pages/changelogs.html` = V-m. `opusv24.pdf` sigue en 404 (confirmado por curl) y no está en Wayback accesible desde aquí.
- **Cita literal (folleto):** «Cargas el documento del concurso. OPUS ai lo lee completo y extrae el catálogo de conceptos, con sus unidades y cantidades.» · «Lo que no tiene equivalente lo analiza la IA. Devuelve la matriz completa: insumos, rendimiento, mano de obra, herramienta menor. No es un precio de la nada.» · «Lo que la IA infirió del concurso queda marcado, y lo que solo tú sabes del sitio lo decides tú.» · «Rendimiento base, rendimiento ajustado al contexto de la obra, factores aplicados y su fundamento. Puedes aceptar la matriz o rechazarla.» · «Con sus validaciones y alertas a la vista, para revisar antes de aceptar.»
- **Control (Módulo 2):** «Productividad, valor ganado y proyección a terminación en una sola vista, concepto por concepto. Costo restante proyectado, sobrecosto proyectado y duración estimada.» Contratos: «marcado de firma dentro del sistema» (firma de un contrato entre partes, no firma criptográfica de un presupuesto).
- **Bitácora (Módulo 3):** «Mantenimiento por período… Eliges periodicidad y qué operaciones eliminar: creación, edición o borrado.» Es decir, existe un registro de movimientos, pero el propio folleto dice que se **depura** (se borra). Por lo tanto no es un registro a prueba de alteración.
- **Ajustes de costos:** `/pages/productos.html` lista «ajustes de costos» en M1 (V-m, sin detalle). No hay página que explique el mecanismo.
- **Mercadeo:** «Toda obra se gana dos veces. La primera, aquí.» «El primer sistema que lee una licitación y devuelve el catálogo de conceptos…» (afirmación de primicia sin prueba).
- **No dice (NE en folleto, página y changelog):** multimoneda o tipo de cambio, escalatoria/reajuste con índices (sí «ajustes de costos» sin explicar), auditoría de un presupuesto ajeno, firma o hash, segundo rol que dictamine, importación de Excel ajeno para auditar. M5 integra Revit; AutoCAD no se menciona.
- **Respuestas:** IA: **VERIFICADO (V-doc)**, propone (lee concurso, arma matriz) · Trazabilidad por cifra: **VERIFICADO parcial**: marca lo inferido por la IA y da memoria de cálculo por concepto; no hay origen por cantidad a plano/celda · Registro encadenado/firma/paquete: NE (la bitácora es depurable) · Armar vs. revisar: **parcial**: «el usuario aprueba cada análisis» (misma persona que arma), roles en el contrato M2 no explicados · Bs/USD con tasa: NE · Reajuste LCP/BCV: NE (solo «ajustes de costos») · Valor ganado: **VERIFICADO (V-doc)**, concepto por concepto; valuaciones: «estimaciones» en M2 (V-m, `changelogs`: «Gestiona contratos, estimaciones, valor ganado y más») · Audita Excel/planos ajenos: NE (importa concursos PDF/Excel para **armar**, no para auditar).

### 2.2 Neodata (México)

- **Fuentes (sitio oficial, antes no encontrado):** `https://neodata.mx/` (redirige desde `neodata.com.mx`) = V-m. Productos: PU Win+ (con «licencia en la nube y modo offline»), PU Nube+ (maestros de 11 regiones de ConstruBase), ERP Construcción («Controle cada obra de manera efectiva, evite desviaciones»; «evita que existan gastos por arriba del presupuesto sin autorización»), ConstruBase (versión gratuita con 23.393 insumos, 10.263 matrices y 229 Intelimats).
- **No dice (NE en las 4 páginas abiertas):** IA, escalatorias, valor ganado, auditoría, multimoneda, bitácora, firma. La página `/precios-unitarios` casi no tiene texto de funciones. La búsqueda «Neodata inteligencia artificial precios unitarios 2026» solo devolvió empresas homónimas (Neodata Group, Italia; Neudata) y ninguna página del fabricante mexicano.
- **Respuestas:** todas NE salvo control presupuestario por obra (ERP) V-m. La ficha de distribuidor del primer estudio ya no es el único dato. Pendiente: manual o demo.

### 2.3 DataLaing MaPreX (Venezuela)

- **Fuentes:** `https://datalaing.com/site/datalaing-maprex-4/` (V-m), `https://datalaing.com/site/preguntas-frecuentes/` (V-m) y el **manual oficial** `https://datalaing.com/site/wp-content/uploads/2024/12/Ayuda-MaPreX.pdf` (279 páginas; lo descargué con curl y extraje el texto; **V-doc**).
- **Cita literal (manual, p. 1-2):** «…un nuevo concepto para la elaboración y manejo de Análisis de Precios, Presupuestos, Cronograma de Trabajo, Valuaciones, Aumentos y Disminuciones, Obras Adicionales, Variaciones de Precios (Por Fórmulas Polinómicas y por recalculo de los APU) Cuadro de Cierre, Mediciones de Obra (Hojas automatizadas)…». El menú del manual tiene: «Valuaciones», «Obra Adicional», «Aumentos y Disminuciones», «Reconsideración de Precios», «Mediciones de Obras».
- **Índices BCV (manual):** usa la tabla del BCV «índice de precios a nivel de productor para insumos de la construcción (Excel 4-1-1.xls)» y la de mayoristas (4-1-9.xls), base 1997; recomienda para mano de obra «una cuadrilla típica con salarios del contrato colectivo… añadiendo el Bono y el FCAS», para indirectos el INPC y para transporte el «índice de vehículos». Es decir: el mecanismo de reajuste por familias BCV existe en MaPreX, **verificado en manual**.
- **Monedas (FAQ):** insumos con «$» tienen precio «directamente en dólares»; hay partidas mixtas «$+Bs»; el presupuesto se convierte con «Conversión Monetaria / Adopción de Presupuesto en Dólares». **La página no indica cómo se fija la tasa** (V-m). Del manual no extraje una tasa diaria ni una fecha por precio (las capturas son imágenes; no pude leerlas).
- **Contra el primer estudio:** el estudio del 22-10 decía que la página «enumera APU, 2 monedas, tasa, escalatoria/reconsideración, valuaciones, auditoría e IA». Hoy la lectura de la página da: **no** aparecen tasa, escalatoria, reconsideración, valuaciones, auditoría, IA ni versiones (coincide con el informe del 08-10). Esas funciones (salvo auditoría e IA) sí están en el **manual**. Auditoría, IA, firma, hash y bitácora: NE en el manual extraído (grep de «audit», «inteligencia», «bit[aá]cora» no dio funciones de ese tipo). Aviso: el texto extraído son 98 mil caracteres de 279 páginas (muchas son capturas), así que el NE de auditoría es débil.
- **Descargo propio del manual (cita literal repetida):** «El usuario debe verificar la información suministrada, siendo su decisión si la utiliza o no». Responsabilidad en el usuario, sin verificación automática.
- **Respuestas:** IA: NE · Trazabilidad por cifra: NE (hojas de medición automatizadas, sin origen por cifra descrito) · Cadena/firma: NE · Armar vs. revisar: NE · Bs/USD: **VERIFICADO (V-doc/V-m)** dos monedas y conversión; tasa y fecha por precio: NE · Reajuste: **VERIFICADO (V-doc)** polinómicas + recálculo de APU + familias BCV · Valuaciones: **VERIFICADO (V-doc)**; valor ganado: NE · Excel/planos ajenos: NE (hay «Exportación a Excel con datos para planificación»).

### 2.4 LuloWin (Lulo Software, Venezuela)

- **Fuentes:** `http://www.lulo.com.ve/LuloWin.htm` (V-m, abre hoy), `/PortadaProductos.htm`, `/ActualizacionNG.htm`. Sin manual accesible (el ZIP del manual dio 500).
- **Cita (página, devuelta por la herramienta):** «Coeficientes de Incidencia para la aplicación de las "FORMULAS POLINÓMICAS"»; insumos «bajo la clasificación de Familias del Banco Central de Venezuela»; «Elaboración y mantenimientos de Valuaciones»; «Reconsideraciones de Precios» y «Reconsideración de Análisis de Precios». Producto descrito como «Automatiza y agiliza los procesos de administración y control de obras».
- **Actualización:** paquete mensual `LWNG_MAY2024.zip` (programas y reportes); base de precios con entregas mensuales o convenio anual. La última actualización visible en la página es de mayo de 2024 (sugiere producto de ritmo lento, INDICIO).
- **No dice (NE):** moneda/dólares, tasa, IA, auditoría, historial de cambios, firma.
- **Respuestas:** IA NE · Trazabilidad NE · Cadena/firma NE · Armar/revisar NE · Bs/USD NE · Reajuste LCP/BCV: **VERIFICADO (V-m)** polinómicas + familias BCV + reconsideraciones · Valuaciones **V-m**; valor ganado NE · Audita Excel NE.

### 2.5 CoPres (probablemente Colombia)

- **Fuentes:** `https://sistemacopres.com/`, `/copres`, `/bitacora`, `/precios`, blog «Análisis de precios unitarios con IA». País: el WhatsApp de contacto es +57 (Colombia) y los planes están en USD (INDICIO sobre el país).
- **Cita:** «Automatiza análisis de precios unitarios con insumos, rendimientos y precios contextualizados» · «Tu equipo valida metrados, confirma precios, ajusta márgenes y aprueba la oferta» · «quién creó o modificó cada partida queda registrado en el historial» · «Historial completo de modificaciones por usuario» · «La bitácora mantiene un registro cronológico para auditorías y reclamaciones» (esta última es la **bitácora de obra**, no del presupuesto) · «Valida cantidades contra planos y metrados del proyecto específico».
- **Bitácora (página oficial `/bitacora`):** es un **diario de obra** (8 tópicos, fotos, firma de supervisor y cliente/residente); «las entradas no se borran ni se editan»; correcciones como registros enlazados; informe en PDF. **Sin hash ni mecanismo criptográfico** según la página. Es un registro de obra, no un registro del presupuesto.
- **Blog sobre APU con IA:** entrega «un borrador editable»; «No deben tomarse como definitivos sin revisión»; no explica verificación automática, no habla de alucinaciones ni fuentes ni reajustes.
- **No dice (NE):** reajuste/escalatoria, firma criptográfica, hash, tasa/fecha por precio (solo «considera ubicación, moneda y contexto»), valor ganado (tiene «control de tiempos»).
- **Respuestas:** IA **V-m**, propone (borrador) y «detecta inconsistencias» (primer estudio) · Trazabilidad por cifra: parcial (historial por partida y usuario) · Cadena/firma: NE (la bitácora de obra es inalterable en lo que dice, sin hash) · Armar vs. revisar: roles (administrador, director de obra, presupuestista, compras, solo lectura) **V-m**; aprobación por «el equipo» · Bs/USD: NE · Reajuste NE · Valor ganado NE (avance programado vs. ejecutado V-m) · Excel/planos ajenos NE.

### 2.6 OneEstimate

- **Fuentes:** `https://oneestimate.ai/es/software-presupuestos-construccion`, blog Venezuela 2026, blog IA, comparativa vs. Presto (todo mercadeo propio). Sin reseñas independientes: una búsqueda en Product Hunt/Capterra/G2/Trustpilot solo devolvió su propio sitio.
- **Cita:** «El software para hacer presupuestos de construcción con IA» · «Historial, respaldo y trabajo en equipo automáticos» · «su fiabilidad depende de datos locales correctos y de la revisión de un profesional» · «El profesional revisa, ajusta y valida» · «Detectar partidas faltantes o duplicadas» (como función de la IA) · «La IA elimina errores de fórmula, referencias rotas y omisiones» (afirmación promocional). Sobre Venezuela: «Precios en USD al tipo de cambio oficial BCV»; se elabora en USD y se convierte «al tipo de cambio BCV vigente al momento de la facturación»; recomienda «establecer claramente el mecanismo de ajuste de precios»; sin fórmulas.
- **Planes:** START US$ 19, PRO US$ 49, BUSINESS US$ 99 al mes.
- **No dice (NE):** trazabilidad por cifra, roles, aprobación, auditoría, firma, multimoneda como función, reajuste con fórmula, importar Excel.
- **Respuestas:** IA V-m propone y dice detectar partidas faltantes · Trazabilidad por cifra: parcial («memorias de cálculo… respaldan cada número», sin detalle) · Cadena/firma NE · Armar/revisar: sin separación de roles; responsabilidad del profesional · Bs/USD: solo en un artículo (tasa vigente al facturar); sin fecha por precio · Reajuste: solo recomendación · Valor ganado NE · Excel/planos: mide planos PDF y lee IFC para armar; audita NE.

### 2.7 PresconIA

- **Fuentes:** `https://www.presconia.com/` y su página de características (la URL con tilde dio 404; sin tilde, `/caracteristicas`, sí abrió) = V-m.
- **Cita:** «DONNA es la asistente IA de PresconIA y funciona con Claude, de Anthropic.» · «DONNA no suma nada a tu catálogo sin tu aprobación.» · «cada precio que trae de la web queda con su fuente y fecha.» · «El software soporta multi-moneda.» · Roles «Propietario, Contribuidor y Visualizador.» · «Avance físico por actividad». Precio: crédito prepago desde US$ 30, sin planes.
- **Lista seca en la portada** (la herramienta la devolvió como tal, sin descripciones): *auditoría, historial de cambios, roles, aprobación, multimoneda, tasa, reajuste, escalatoria, CPI SPI EAC, valuaciones, trazabilidad de cantidades IFC.* La página no explica ninguna. En la lectura previa de hoy, el mismo modelo había dicho «Auditoría y reajuste: no se mencionan» y luego, sobre la página de características, devolvió esa lista: **dos lecturas de la misma herramienta se contradicen**, así que las trato como INDICIO hasta abrir la página a mano.
- **Respuestas:** IA **V-m** (propone presupuesto a partir de pliegos, planos, IFC) · Trazabilidad: **V-m parcial** (fuente y fecha por precio traído de la web; cantidades IFC en lista seca) · Cadena/firma NE · Armar/revisar: **V-m parcial** (roles con «aprobación»; el usuario aprueba lo que entra al catálogo) · Bs/USD: **INDICIO** («multi-moneda», «tasa») · Reajuste/escalatoria: **INDICIO** (lista seca) · Valor ganado: **INDICIO** (CPI, SPI, EAC, VAC, valuaciones de avance) · Excel/planos ajenos: lee planos/IFC para armar; audita NE.

### 2.8 Plomada (Venezuela; «Plomoda» en el texto, Revolut.team C.A.)

- **Fuente:** `https://plomada.com.ve/` (V-m; sin blog ni manual; ninguna reseña ni nota de prensa encontrada).
- **Cita:** «Gestión dual de divisas con tasa BCV integrada» · «Presupuesta en dólares y ejecuta en bolívares» · permite «congelar la tasa en una fecha para cálculos históricos» (la herramienta lo parafraseó así) · «Guarda múltiples revisiones del mismo plano y compara metrados entre versiones» (es el módulo de medición de planos) · «Historial de versiones» · «Valuaciones de obra» · «Actualización masiva de precios». Planes US$ 29/mes (Starter), US$ 79/mes (Pro), Enterprise a convenir, con opción on-premise.
- **«APU Inteligente»:** es «Análisis de Precios Unitarios con base de datos actualizada»; la página **no menciona IA** en ninguna parte. Cifras de portada («99% precisión en costos», «3.2x más rápido que Excel», «500+ obras») sin metodología.
- **Importa Excel** con un asistente que mapea columnas (V-m), e importa IFC.
- **Respuestas:** IA NE · Trazabilidad por cifra NE (sí alertas de desviación) · Cadena/firma NE · Armar/revisar NE · Bs/USD con tasa BCV **V-m**, tasa congelable por proyecto; **no** declara tasa por precio · Reajuste NE · Valuaciones **V-m**, valor ganado NE (curvas S) · Excel: importa; audita NE.

### 2.9 «Auditor APU Expert»

- **Fuentes:** publicación en Product Hunt `https://www.producthunt.com/p/auditor-apu-expert/auditor-apu-expert` y ficha `https://www.producthunt.com/products/auditor-apu-expert` (hace «3 meses» según la página; 2026; 1 voto, 1 comentario del autor, 0 reseñas; 2 seguidores según el buscador). Autor: Cristopher Téllez. Sitio del producto: `https://control-de-proyectos-723144746427.us-west1.run.app/` (Google Cloud Run). Al abrirlo con WebFetch solo devolvió el texto «Control de proyectos» (puede ser una aplicación que exige JavaScript o sesión; no pude ver nada más).
- **Cita (ficha):** «Detecta sobrecostos y duplicidades en APUs con IA.» Audita estructura de costos directos e indirectos «bajo la LOPSRM», «duplicidades en cuadrillas (HSE y supervisión)», desviaciones del factor de salario real y precios fuera de mercado, y emite «dictámenes respaldados en bases de datos y referencias del mercado técnico 2026».
- **Dato nuevo:** el sitio del producto está en un dominio de Cloud Run con el nombre «control-de-proyectos», lo que sugiere un prototipo (INDICIO). Contexto mexicano inferido por LOPSRM/CMIC; el autor no dice el país.
- **No dice (NE):** reglas, arquitectura, precisión, ninguna prueba, trazabilidad, firma, moneda, reajuste.
- **Respuestas:** IA: audita **con IA** (V-m), no propone · Trazabilidad por cifra NE · Cadena/firma NE · Armar/revisar: audita matrices ajenas, así que separa en la práctica (sin mecanismo descrito) · Bs/USD NE · Reajuste NE · Valor ganado NE · Audita Excel ajeno: dice «matrices de APU» (formato de entrada no aclarado, INDICIO).

### 2.10 S10 (Perú)

- **Fuentes:** `https://www.s10peru.com/`, `/presupuestos/`, `/gerencia-proyectos/` (V-m).
- **Cita (herramienta):** «Análisis de precios unitarios»; la fórmula polinómica «se puede elaborar para presupuestos privados y públicos»; «se pueden importar y exportar presupuestos en formato Excel»; Gerencia de Proyecto: «la curva de valor ganado y el desempeño de las actividades y recursos»; subcontratos: «valorizaciones, autorizaciones de pago y estados de cuenta»; app móvil de Aprobaciones.
- **No dice (NE):** IA, reajuste con índices (solo se dice «fórmula polinómica»; los coeficientes K con INEI aparecen en cursos y en la competencia, INDICIO), auditoría, multimoneda, firma. Una evaluación de SUNAT (2023) lo ubicó como la opción de mayor puntaje entre alternativas (INDICIO, vía buscador; el PDF no abrió).
- **Respuestas:** IA NE · Trazabilidad NE · Cadena/firma NE · Armar/revisar: aprobaciones en mano de obra y valorizaciones (V-m) · Bs/USD NE · Reajuste: **V-m parcial** (polinómica; índices INEI = otro país) · Valor ganado **V-m**, valorizaciones **V-m** · Excel: importa/exporta; audita NE.

### 2.11 Delphin Express (Perú; sitio `https://ddb.express/`)

- **Fuente nueva:** `https://ddb.express/` (V-m). El primer estudio solo tenía un revendedor.
- **Cita (herramienta):** los índices del INEI dan «los coeficientes K de reajuste según la estructura de la fórmula polinómica definida por el usuario»; la pestaña de reajustes indica «el estado de avance valorizado del proyecto por mes»; cuaderno de obra: «Registro digital de bitácoras y actividades diarias de la obra», con gestión de cambios; «Integración de la metodología BIM con costos y presupuestos» (IFC); exporta a MS Project, PDF, XLSX y CSV; curvas S y Gantt.
- **No dice (NE):** multimoneda, auditoría de presupuesto, versiones del presupuesto, IA.
- **Respuestas:** IA NE · Trazabilidad por cifra NE (metrados BIM desde IFC) · Cadena/firma NE · Armar/revisar NE · Bs/USD NE · Reajuste: **V-m** (polinómica con K del INEI; no es LCP ni BCV) · Valorizaciones **V-m**; valor ganado NE (curva S) · Excel: importa/exporta; audita NE.

### 2.12 Presto (RIB Spain)

- **Fuentes:** `https://www.rib-software.com/es/presto` (V-m); `https://www.rib-software.com/en/rib-presto/pricing` (sin funciones); Capterra 403; comparativa de OneEstimate (mercadeo de competidor).
- **Cita:** «Gestione certificaciones y producción»; «precisión y trazabilidad»; presupuestos «fiables, trazables»; integra «inteligencia artificial» para generar información técnica y automatizar tareas (frase genérica, sin función concreta); integración bidireccional con Office; comparativa con Excel y «Excel2Presto».
- **Discrepancia:** OneEstimate afirma «Presto no incluye IA»; RIB dice integrar «inteligencia artificial». Ambas son mercadeo; no se pudo resolver.
- **No dice (NE):** multimoneda, revisión de precios, control de versiones de datos, auditoría, BC3 (en esa página; Presto lee BC3 en general, pero no lo verifiqué).
- **Respuestas:** IA INDICIO · Trazabilidad: **V-m** como palabra («trazabilidad») sin mecanismo · Cadena/firma NE · Armar/revisar NE · Bs/USD NE · Reajuste NE · Valor ganado NE (certificaciones **V-m**) · Excel: integra con Office; audita NE.

### 2.13 metroKUBIKO (España)

- **Fuentes:** `https://www.metrokubiko.com/`, `/laura-agente-ia-construccion`, `/analisis-de-precios-unitarios` (V-m).
- **Cita:** «Laura es un agente inteligente integrado en metroKUBIKO.»; «Se genera un presupuesto detallado, con análisis de precios unitarios.»; Laura puede «alertar sobre inconsistencias» al comparar versiones de documentos; **«Todas las acciones ejecutadas por el agente están registradas y auditables»**; la colaboración «no busca reemplazar la experiencia y criterio humano»; APU con «múltiples bases de almacenamiento»; «registros detallados de diversos procesos» y control de acceso de colaboradores.
- **No dice (NE):** moneda, versiones del presupuesto, reajuste, hash, firma, valor ganado.
- **Respuestas:** IA V-m propone y compara versiones de documentos · Trazabilidad: **V-m**: registro de acciones del agente («registradas y auditables»), sin detalle técnico · Cadena/firma NE · Armar/revisar NE · Bs/USD NE · Reajuste NE · Valor ganado NE · Excel/planos: compara documentos, audita NE.

### 2.14 Esfera AI (Miami)

- **Fuentes:** `https://esfera.ai/modulos/apu/`, `https://esfera.ai/` (V-m); `https://docs.esfera.ai/` abre pero solo con el título «Esfera Docs» (sin contenido para la herramienta, posiblemente carga por JavaScript).
- **Cita:** «Análisis de precio unitario (APU) con catálogo listo para usar.» «Los APUs alimentan el cómputo por etapas y los totales del presupuesto de la obra.» Implementación profesional «desde USD 2.500».
- **No dice (NE):** IA aplicada a APU (el módulo APU solo menciona la marca), versiones, historial, auditoría, valor ganado, aprobación.
- **Respuestas:** todas NE salvo APU y presupuesto de obra V-m.

### 2.15 Añadido: Presucosto (Colombia), **no estaba en el primer estudio**

- **Fuentes:** `https://presucosto.com/`, `/blog/novedades-presucosto-2-0`, `/blog/asistente-ia-presupuestos-construccion-colombia` (V-m).
- **Cita:** «Aprobación del cliente sin cuenta ni instalar nada» · la constancia incluye «sello de tiempo, IP y hash del documento, para detectar cambios posteriores» · «Constancia verificable (“íntegra” o “cambió”)» · actas de corte firmadas por «director e interventor» · «La IA digita; tú decides» · asistente que «ejecuta acciones reales dentro del sistema».
- **Qué no dice:** qué cubre el hash (todo el presupuesto o partes), cómo se verifica ni quién (si un tercero necesita cuenta), cadena por versión, firma con clave registrada, moneda, reajuste. El asistente: no se describe confirmación previa ni registro de sus acciones.
- **Respuestas:** IA V-m propone y ejecuta acciones · Trazabilidad por cifra NE · Registro encadenado/firma/paquete: **V-m parcial**: huella del documento al aprobar (una instantánea, no cadena) · Armar vs. revisar: roles presupuestador/control de obra (V-m); firman director e interventor en actas de corte · Bs/USD NE · Reajuste NE · Valor ganado NE (seguimiento por APU y Gantt) · Excel/planos: importa Excel/PDF y extrae cantidades con Vision AI para **armar**; audita NE.

### 2.16 Reseñas, precios, videos, foros, LinkedIn, GitHub

- **Reseñas:** Capterra devolvió 403 (Presto: solo 2 valoraciones de 5,0 según el buscador); Product Hunt: Auditor APU Expert tiene 0 reseñas; para OneEstimate y PresconIA, ninguna reseña independiente apareció. Para Plomada, LuloWin y MaPreX, ninguna reseña ni nota de prensa.
- **Videos/webinars/foros/LinkedIn:** no los pude abrir con las herramientas disponibles (no hay acceso a transcripciones de YouTube ni LinkedIn). **No encontré** nada por esta vía; no afirmo que no exista.
- **GitHub:** el único repositorio relacionado que apareció fue ajeno al tema (ejemplos de AutoCAD .NET). Ninguno de los 15 productos mostró código abierto.

## 3. Matriz comparativa actualizada (con lo verificado hoy)

Clave: **V-doc** (documento técnico), **V-m** (mercadeo), **I** (indicio), **NE**. «–» = no aplica.

| Pregunta | OPUS/OPUS ai | Neodata | MaPreX | LuloWin | CoPres | OneEstimate | PresconIA | Plomada | Auditor APU Expert | S10 | Delphin | Presto | metroKUBIKO | Esfera | Presucosto | **Sílice** |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ¿Usa IA? | **V-doc** | NE | NE | NE | V-m | V-m | V-m | NE | V-m | NE | NE | I | V-m | NE | V-m | Sí (Claude/Ollama) |
| ¿Para qué? | propone (arma matriz) | – | – | – | propone, «detecta inconsistencias» | propone, «partidas faltantes» | propone | – | audita (con IA) | – | – | – | propone, compara versiones | solo chat | propone y ejecuta | propone; auditor determinista revisa |
| Trazabilidad de origen por cifra | **V-doc parcial** (memoria de cálculo, marca de lo inferido) | NE | NE | NE | parcial (historial por partida) | parcial (memorias) | V-m parcial (fuente y fecha de precios web) | NE | NE | NE | NE | V-m (palabra) | V-m parcial (acciones del agente registradas) | NE | NE | Sí (origen por cantidad, R8) |
| Registro encadenado / firma / paquete verificable por tercero | NE (bitácora depurable) | NE | NE | NE | NE (diario de obra inalterable, sin hash) | NE | NE | NE | NE | NE | NE | NE | NE | NE | **V-m parcial** (hash + sello + IP al aprobar) | Sí (cadena + Ed25519 + clave registrada + verificador) |
| ¿Separa quién arma de quién revisa? | parcial (usuario aprueba) | NE | NE | NE | V-m (roles) | NE | V-m parcial (roles/aprobación) | NE | – | V-m (aprobaciones) | NE | NE | NE | NE | V-m (roles; firman director e interventor) | Parcial: dictamen de segundo rol; no verificado que lo impida |
| Bs/USD con tasa y fecha por precio | NE | NE | V-doc (2 monedas; tasa no descrita) | NE | NE | I (solo artículo) | I | V-m (tasa BCV congelable por proyecto) | NE | NE | NE | NE | NE | NE | NE | Sí (según código; por precio = spec) |
| Reajuste LCP / índices BCV | NE | NE | **V-doc** (polinómica + recálculo + familias BCV) | **V-m** | NE | NE | I | NE | NE | V-m (polinómica, INEI) | V-m (K INEI) | NE | NE | NE | NE | Sí (escalatoria + directa) |
| Valor ganado / valuaciones | **V-doc** EV; estimaciones | I | valuaciones V-doc | valuaciones V-m | NE | NE | I (CPI, SPI, EAC) | valuaciones V-m | NE | **V-m** EV y valorizaciones | valorizaciones V-m | certificaciones V-m | NE | NE | seguimiento por APU | Sí |
| Audita Excel o planos ajenos | NE | NE | NE | NE | NE | NE | NE (lee planos para armar) | NE | I (matrices APU) | NE | NE | NE | NE | NE | NE (Vision AI lee planos para armar) | Sí (L1-L9; DXF/IFC) |

## 4. Ley de Contrataciones Públicas y Reglamento

**Fuente y su límite.** Transcripciones de Pandectas Digital (blog jurídico): ley `https://pandectasdigital.blogspot.com/2016/05/decreto-n-1399-de-fecha-13-de-noviembre.html` (marca «Vigente» y dice: «Decreto N° 1.399 de fecha 13 de noviembre de 2014, con Rango, Valor y Fuerza de Ley de Contrataciones Públicas, publicado en la Gaceta Oficial… N° 6.154 Extraordinario de fecha 19 de noviembre de 2014»); reglamento `https://pandectasdigital.blogspot.com/2016/05/reglamento-de-la-ley-de-contrataciones.html` («Decreto N° 6.708 de fecha 19 de mayo de 2009… Gaceta Oficial… Nº 39.181 de la misma fecha»). **No es una fuente oficial.** Descargué el HTML y copié el texto; no hay PDF de la Gaceta. Búsquedas de una fuente oficial (tsj.gob.ve, asambleanacional.gob.ve, gaceta oficial) no devolvieron nada utilizable. **Estado: VERIFICADO en transcripción; falta cotejo con la Gaceta antes de citar.**

**Artículo 133 (texto copiado):** «Todas las variaciones de precios que afecten el valor de los bienes y servicios suministrados u obra contratada, debidamente aprobadas por el contratante, se reconocerán y pagarán al contratista de acuerdo a los mecanismos establecidos en los contratos, aplicables según su naturaleza y fines, entre los cuales se señalan el calculado con base en las variaciones de índices incluidos en fórmulas escalatorias o el de comprobación directa. El Reglamento del presente Decreto con Rango, Valor y Fuerza de Ley, establecerá los elementos para considerar las variaciones de precios que por diversos motivos sean presentadas a los contratantes.»

**Artículo 134 (texto copiado, título «Mecanismos de ajustes a contratos con ejecución superior a un año»):** se podrán incorporar mecanismos de ajuste en contrataciones de más de un año; en el contrato debe constar: «1. La estructura de costos por renglón o partida. 2. Los mecanismos de ajuste que será aplicado. 3. La periodicidad de los ajustes. 4. Los precios referenciales o índices seleccionados para los efectos de cálculo, indicando para éste último el órgano competente que los genere o los publique. 5. Que durante el primer año de vigencia del contrato los precios ofertados permanecerán fijos… siempre y cuando no vulnere el equilibrio económico del contrato. Después del primer año sólo se reconocerán ajustes a los precios de aquellos renglones o partidas que tengan continuidad. 6. En cada período de ajuste se afectará sólo la porción de obra ejecutada… sin afectar las porciones ejecutadas… con anterioridad y los nuevos renglones o partidas no incluidas en el presupuesto original.» Cierre: «En reconsideraciones de precios la fórmula escalatoria solo podrá ser utilizada como mecanismo de ajuste en contrataciones de obras y servicios.»

**Reglamento (Decreto 6.708 de 2009), artículos que hoy sí quedaron verificados en la transcripción** (el primer estudio solo tenía un resumen «arts. 140-142», que resultó correcto):
- **Art. 140:** las leyes, reglamentos, decretos o contratos colectivos posteriores a la presentación del presupuesto que afecten el contrato se pagan, y su cuantificación se hace «tomando en cuenta los análisis de precios unitarios de cada partida que conforma el presupuesto original».
- **Art. 141:** el precio de las partidas «podrá ser aumentado o disminuido» cuando los insumos varíen por medidas arancelarias o de regulación del Ejecutivo posteriores a la oferta, y las partidas con componente importado variarán por «variaciones en la tasa cambiaria oficial del bolívar respecto a la moneda del país de origen». «Si el contrato prevé la utilización de fórmulas polinómicas… se determinará en la forma establecida en el contrato, solo en las partidas que varíen.»
- **Art. 142:** sin fórmula polinómica, el contratista pide por escrito, razonada y con pruebas; las solicitudes por mano de obra, materiales y equipos solo se tramitan si se presentan «dentro de los tres (3) meses siguientes» al evento; el contratante decide en «un lapso no mayor de quince (15) días hábiles» y puede auditar libros del contratista.
- **Art. 146:** reconsideración de precios unitarios si las cantidades de una partida superan el 30 %.
- El texto del art. 16, numeral 14 del Reglamento (atribuciones de las comisiones de contrataciones; en la transcripción: «Conocer y recomendar las variaciones en los precios establecidos en el contrato…», línea 801) corresponde a las funciones de la comisión; el umbral del 10 % que el estudio del 08-10 atribuía a la comisión **no lo encontré en el Reglamento**: sigue INDICIO.

**Cautelas que importan para Sílice.**
1. El Reglamento de 2009 desarrolla la ley de 2008/2010 (cita «el artículo 108 de la Ley»); la ley de 2014 solo lo conserva en lo que no contradiga («Tercera… se mantendrán las disposiciones que regulan el… Reglamento de la Ley de Contrataciones Públicas… N° 39.181», pero para el Fondo de Responsabilidad Social). **No verifiqué** cuál es el Reglamento hoy vigente de la ley de 2014. Los artículos 140-142 hablan de «fórmulas polinómicas»; la ley de 2014 dice «fórmulas escalatorias».
2. **Ley o reglamento nuevos 2022-2026: NE** con las consultas «Ley de Contrataciones Públicas Venezuela reforma 2022 2023 2024 2025 nueva ley…» (solo aparecen la ley de 2008, la reforma de 2009/2010 y la de 2014). No es prueba de que no exista.
3. La fórmula `Vpm = Vo(Km−1)(1−R)` de práctica sigue sin fuente primaria. La norma solo exige que el contrato incluya estructura de costos, mecanismo, periodicidad e índices.
4. El art. 134 es la base del aporte «b» (reajuste por partida ejecutada en cada período, sin tocar lo ya ejecutado): conviene citar el numeral 6 literal.

## 5. Tesis o proyecto del plugin de AutoCAD (optimiza planos de redes y exporta APU)

**Resultado: NO ENCONTRADO el trabajo exacto.** No afirmo que no exista.

Consultas hechas (todas 2026-10-22; las extendidas con el buscador web, no Google Académico, que no se pudo usar):
1. «tesis plugin AutoCAD optimización trazado redes tuberías exporta metrados análisis de precios unitarios presupuesto» (extendida)
2. «saber.ucv.ve trabajo especial de grado AutoCAD complemento programa optimiza red instalaciones sanitarias presupuesto APU» (extendida)
3. «AutoCAD plugin thesis optimize piping network layout automatic bill of quantities unit price analysis export university repository» (extendida)
4. «desarrollo de un plugin para AutoCAD .NET ObjectARX redes eléctricas hidráulicas optimización ruta mínima costo presupuesto tesis ingeniería» (extendida)
5. «tesis "plugin" AutoCAD planos redes "análisis de precios unitarios" exportar Excel presupuesto automatizado» (extendida)
6. «trabajo de grado complemento AutoCAD automatiza cómputos métricos y presupuesto redes de distribución optimización de planos Venezuela universidad» (extendida)
7. «herramienta software AutoCAD optimizar plano red eléctrica canalizaciones cuantificación materiales APU tesis UNEXPO OR ULA OR UCLA OR USB OR UNIMET OR UCAB» (extendida)
8. «AutoCAD add-in .NET thesis automatic takeoff quantities pipes cables export cost estimate unit prices…» (extendida)
9. «tesis aplicación para AutoCAD que optimiza el trazado de redes y genera presupuesto con APU automáticamente repositorio institucional» (extendida)
10. «plugin AutoCAD redes sanitarias hidráulicas gas contra incendio optimización de planos exportación a presupuesto APU Colombia Ecuador México tesis de grado» (extendida)
11. «desarrollo de software complemento AutoCAD AutoLISP VBA cómputos métricos análisis de precios unitarios COVENIN trabajo especial de grado Venezuela…» (extendida)
12. «redalyc OR scielo OR dialnet AutoCAD complemento redes de tuberías optimización costo cuantificación presupuesto software propuesta artículo» (extendida)
13. «Trabajo de grado UNEXPO OR UCLA OR "Universidad de Carabobo" OR LUZ AutoCAD programa redes instalaciones optimiza materiales presupuesto análisis de precios unitarios automatizado» (extendida)
14. «Universidad del Norte tesis software extrae información de planos eléctricos CAD dxf…» (estándar)

**Candidatos, de más a menos cercano:**
| Candidato | Qué es | Lo que SÍ y NO tiene | Marca |
|---|---|---|---|
| **UCV, TEG, Saber UCV handle 10872/14094** (`https://saber.ucv.ve/jspui/bitstream/10872/14094/1/Tesis.pdf`) | Tesis de ingeniería eléctrica (según el buscador) con un programa para **cómputos métricos automáticos** de instalaciones eléctricas a partir de las capas de AutoCAD, «un archivo que alimenta el cálculo del presupuesto» y manual de implementación | Cercano a «cuantifica planos y alimenta presupuesto». No vi «optimiza» ni «APU». No pude abrirlo: `ECONNREFUSED` desde WebFetch y `curl` (HTTP 000); `hdl.handle.net/10872/14094` devolvió 500. Título, autor y año: desconocidos | INDICIO (solo fragmento del buscador, dos consultas coinciden) |
| **Cuti Janampa (UNSCH, Ayacucho, Perú, 2022/2024)**, «Desarrollo de herramientas CAD para optimizar la esquematización de planos en redes hidráulicas de tuberías» (`https://repositorio.unsch.edu.pe/items/9dcaa6b3-0fee-432a-afa5-c1ba9bf2efc4`) | AutoLISP (no plugin .NET): conjunto «Accs1.0» para simbolizar, esquematizar y **cuantificar** accesorios, válvulas, cámaras, hidrantes y tuberías | Dice «optimizar» (el tiempo del diseñador) y reducir errores de cuantificación; la página **no menciona** metrados exportables, presupuesto ni APU | **VERIFICADO** (página del repositorio abierta) |
| URU (Maracaibo), Rodríguez, 2004, «Diseño automatizado de instalaciones de aguas blancas en edificaciones con el uso de herramientas CAD» (`https://documentos.uru.edu/pdf/2301-04-00595.pdf`) | Software en Visual Basic 6.0 sobre AutoCAD que dimensiona la red | En el PDF leído: «presupuesto» 0 apariciones, «APU» 0, «optimiz» 0, «precios unitarios» 1. No coincide | **VERIFICADO** (leído el PDF; descartado) |
| Universidad del Norte (Colombia) | Tesis que extrae información de planos eléctricos DXF a hojas de cálculo | Solo se vio un fragmento del buscador; la página no abrió (error SSL) | INDICIO |
| UFC (Brasil, 2019) AutoCAD + Epanet; AQUACAD plugin (Brasil) | Trazado de redes de agua en AutoCAD con AutoLISP/VBA o C#, sin presupuestos | Útiles como arquitectura de plugin, no como el trabajo buscado | INDICIO |
| Comerciales: CADprofi, NZN MEP Quantity Takeoff, CivilCAD, DIRED-CAD, HidroCAD Amanco | Plugins de pago que cuantifican y generan listas de materiales | No son tesis | INDICIO |

**Lo que no pude revisar:** UCAB, UNIMET, UNEXPO, ULA, USB, UCLA, LUZ, UC uno por uno (sus repositorios no salieron en ninguna consulta y no los exploré con búsquedas internas); Google Académico, Dialnet, SciELO, Redalyc con consulta propia (solo vía buscador general); ResearchGate; Scopus y Web of Science. La palabra «plugin» es poco usada en tesis venezolanas; probar «macro», «rutina», «AutoLISP», «módulo», «aplicación».

## 6. Qué quedó verificado ahora

- OPUS ai (OPUS 27): lectura del concurso, matriz analizada por IA, marca de lo inferido, memoria de cálculo con rendimiento base y factores, aceptar o rechazar, valor ganado concepto por concepto, bitácora **depurable** (documento técnico, **V-doc**).
- MaPreX: valuaciones, aumentos y disminuciones, obras adicionales, variaciones por fórmula polinómica y por recálculo de APU, cuadro de cierre, familias de insumos BCV con la tabla 4-1-1.xls del BCV, dos monedas con conversión (**V-doc** del manual). Se resuelve la discrepancia: la página comercial no los lista, el manual sí.
- LuloWin: polinómicas, familias BCV, valuaciones, reconsideraciones (V-m; confirmada la lectura del primer estudio).
- Neodata: sitio oficial hallado (`neodata.mx`); no menciona IA, escalatorias, valor ganado, auditoría ni multimoneda (NE firme sobre esas páginas).
- Plomada: no menciona IA; tasa BCV congelable por proyecto, versiones, valuaciones.
- Delphin Express: sitio oficial `ddb.express`; polinómica con K del INEI, cuaderno de obra, IFC.
- S10: polinómica, valor ganado (curva), valorizaciones, Excel.
- LCP arts. 133 y 134 y Reglamento arts. 140, 141, 142 y 146 (transcripción, falta Gaceta).
- Auditor APU Expert: sitio y ficha de Product Hunt; es un prototipo en Cloud Run (INDICIO) sin documentación.
- CoPres: su «bitácora» es un diario de obra inalterable sin hash (no es registro del presupuesto).

## 7. Qué sigue sin poder verificarse y por qué

- Nada de OPUS 24, 25 y de multimoneda/escalatorias de OPUS: `opusv24.pdf` 404; la página de cambios de OPUS 25 y 24 «no está disponible».
- Neodata PU Win+: páginas de producto sin lista de funciones; hace falta manual o demo.
- MaPreX: cómo se fija la tasa y si se guarda fecha por precio (capturas de pantalla en el manual, no texto). Auditoría: NE débil (texto extraído parcial).
- LuloWin: manual 500; moneda desconocida.
- PresconIA: la lista seca de funciones (auditoría, escalatoria, reajuste, CPI/SPI/EAC) no está explicada y la herramienta se contradijo entre dos lecturas.
- Presto: IA, multimoneda y revisión de precios (403 en Capterra; RIB sin detalle).
- Presucosto: alcance del hash y del verificador; necesito el post completo o una prueba.
- Esfera: la documentación no cargó.
- Wayback, YouTube, LinkedIn, foros: inaccesibles con estas herramientas.
- Texto de la LCP en Gaceta oficial: sin fuente oficial accesible.
- Tesis del plugin: ver §5.
- Bases Scopus/WoS: no consultadas.

## 8. Qué cambia respecto al primer estudio (y si alguien ya cubre lo que Sílice presume)

1. **MaPreX deja de ser INDICIO:** reajuste (polinómicas + recálculo + familias BCV), valuaciones y obras adicionales son V-doc. El primer estudio lo tenía como «no encontrado/indicio»; el competidor venezolano de reajuste ya no es solo LuloWin. El diferenciador de Sílice no puede ser «reajuste con índices BCV» ni «valuaciones»; debe ser «los dos mecanismos de la LCP lado a lado con evidencia guardada» (el primer estudio ya lo proponía; sigue NE en los competidores).
2. **Registro/cadena/firma deja de ser NE absoluto:** **Presucosto** tiene hash + sello de tiempo + IP al aprobar y un estado «íntegra/cambió». Es una instantánea de aprobación, no una cadena de versiones, y no describe firma con clave registrada ni verificador externo, pero la frase «ningún producto guarda la huella del presupuesto» **ya no se puede decir**. La frase defendible: «ningún antecedente hallado combina cadena por versión, firma con clave registrada comprobada por un tercero sin cuenta y dictamen de un segundo rol».
3. **OPUS ai** hace la mitad de «la IA propone y deja rastro» (marca lo inferido, memoria de cálculo, aceptar/rechazar). Lo que no hace (según lo leído): origen por cifra hasta plano o celda, auditoría determinista, registro a prueba de alteración (su bitácora se puede depurar), segundo rol.
4. **PresconIA** podría cubrir auditoría, reajuste, escalatoria y CPI/SPI/EAC (INDICIO por una lista sin explicación). Es la ficha más urgente para abrir a mano: corre sobre Claude y declara multimoneda, valuaciones y tasa. Si esa lista resulta ser funciones reales, es el competidor que más se acerca a Sílice en alcance (aunque sin verificación formal visible).
5. **Antecedente académico nuevo:** AuditWeave (arXiv:2607.09682, junio 2026): libro de registro de solo anexado, encadenado por hashes, para flujos asistidos por IA; detectó todas las mutaciones inyectadas en cuatro clases (2.000 pruebas aleatorias, según el resumen). No es de construcción, y confirma que «cadena de hashes para IA» es técnica conocida (refuerza la advertencia del 08-10: aporte bajo por sí solo).
6. **Auditor APU Expert** sigue siendo el único con «auditar APU» pero es un prototipo sin documentación en Google Cloud Run; no cambia el análisis.
7. **Plomada no tiene IA** (se corrige la ambigüedad de «APU Inteligente»).
8. **Candidata B (medir detección) y C (auditor de Excel)** no cambian: no apareció ningún trabajo nuevo.
9. **Alerta para la redacción:** quitar de la tesis cualquier frase de primicia sobre «trazabilidad» o «historial»; OPUS ai, Presucosto y metroKUBIKO ya hablan de registros.

## 9. Recomendaciones inmediatas (para Eugenio y el tutor)

1. Abrir a mano `https://www.presconia.com/caracteristicas` y, si es posible, pedir una demo de PresconIA, OPUS ai y Presucosto; son los tres que más estrechan la candidata A.
2. Escribir en la tesis la diferencia entre «huella del documento» (Presucosto) y «paquete con cadena por versión y firma verificable por un tercero» (Sílice), con tabla de lo que cada una prueba y lo que no.
3. Pedir a alguien con acceso a la UCV el TEG 10872/14094 (o reintentar cuando Saber vuelva) para confirmar título, autor y año; si resulta ser el plugin que buscan, fijar sus datos.
4. Cotejar los arts. 133-134 y 140-142 con la Gaceta 6.154 Ext. y la 39.181 (o con la ONCP) y averiguar qué reglamento rige hoy la ley de 2014.
5. Si el aporte de reajuste se mantiene, comparar contra el manual de MaPreX (secciones «Reconsideración de Precios» y «Variaciones de Precios») para mostrar qué agrega Sílice: dos mecanismos lado a lado, índice y tasa guardados como evidencia, y combinación con valor ganado.

## 10. Lista de fuentes abiertas hoy

- Ecosoft: `https://www.ecosoft.com.mx/`, `/pages/productos.html`, `/pages/changelogs.html`, `/documents/Novedades_OPUS_27.pdf`
- Neodata: `https://neodata.mx/`, `/precios-unitarios`, `/erp-construccion`
- DataLaing: `https://datalaing.com/`, `/site/datalaing-maprex-4/`, `/site/preguntas-frecuentes/`, `/site/wp-content/uploads/2024/12/Ayuda-MaPreX.pdf`
- Lulo: `http://www.lulo.com.ve/LuloWin.htm`, `/PortadaProductos.htm`, `/ActualizacionNG.htm`, `/MENU.HTM`
- CoPres: `https://sistemacopres.com/`, `/copres`, `/bitacora`, `/precios`, `/blog/analisis-de-precios-unitarios-con-ia`
- OneEstimate: `https://oneestimate.ai/es/software-presupuestos-construccion`, `/es/blog/apu-construccion-venezuela-2026`, `/es/blog/inteligencia-artificial-presupuestos-construccion`, `/es/comparar/oneestimate-vs-presto`
- PresconIA: `https://www.presconia.com/`, `/caracteristicas`
- Plomada: `https://plomada.com.ve/`
- Product Hunt: `https://www.producthunt.com/p/auditor-apu-expert/auditor-apu-expert`, `https://www.producthunt.com/products/auditor-apu-expert`
- S10: `https://www.s10peru.com/`, `/presupuestos/`, `/gerencia-proyectos/`
- Delphin: `https://ddb.express/`
- Presto: `https://www.rib-software.com/es/presto`, `https://www.rib-software.com/en/rib-presto/pricing`
- metroKUBIKO: `https://www.metrokubiko.com/`, `/laura-agente-ia-construccion`, `/analisis-de-precios-unitarios`
- Esfera: `https://esfera.ai/modulos/apu/`, `https://docs.esfera.ai/`
- Presucosto: `https://presucosto.com/`, `/blog/novedades-presucosto-2-0`, `/blog/asistente-ia-presupuestos-construccion-colombia`
- PresupuestAPP: `https://presupuesta.eu/` (hash en facturas, no presupuestos)
- LCP: `https://pandectasdigital.blogspot.com/2016/05/decreto-n-1399-de-fecha-13-de-noviembre.html`; Reglamento: `https://pandectasdigital.blogspot.com/2016/05/reglamento-de-la-ley-de-contrataciones.html`
- Plugin: `https://repositorio.unsch.edu.pe/items/9dcaa6b3-0fee-432a-afa5-c1ba9bf2efc4`, `https://documentos.uru.edu/pdf/2301-04-00595.pdf`
- arXiv: `https://arxiv.org/abs/2607.09682`
