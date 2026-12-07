# Herramientas que podrían ser únicas en Sílice: 13 ideas evaluadas (corriente C)

Fecha: 2026-10-22. Todas las consultas web son de esa fecha. Complementa `antecedentes-competidores-2026-10-22.md` (que concluyó: ninguna función suelta es única; lo defendible es la combinación verificable). Estado de Sílice leído en `.worktrees/s2madm` (solo lectura). **No corrí pruebas ni la aplicación.**

## 0. Cómo leer este informe

- **Marcas de antecedente.** VERIFICADO (V): abrí la página y el dato sale de ella. INDICIO (I): lo vi solo en el resumen del buscador, en un título de resultado o en una página que no abrió. NO ENCONTRADO (NE): lo busqué con las consultas citadas y no apareció. **NE no es «no existe».**
- **Limitación importante de mi búsqueda.** La herramienta de búsqueda devuelve resúmenes redactados por un modelo y no permite elegir Google Patents ni GitHub directamente: las «patentes» que salieron vinieron de USPTO/Justia, y GitHub solo apareció por rebote en npm/JSR. Solo abrí con éxito una página (NeurIPS 2026, canarios). El PDF de DimErrors dio «certificate rejected» y Justia dio 403. Por eso casi todo es INDICIO o NE, y lo digo ficha por ficha.
- **Estado de Sílice.** *Implementado* = vi el código. *Diseñado* = está en un spec aprobado o propuesto, sin código visto. *Propuesto* = idea mía, no existe en el repositorio.
- **Puntajes 1 a 5**: novedad, valor para el usuario, encaje con lo existente, esfuerzo (inverso: 5 = barato), defendibilidad ante un tribunal. Total sobre 25.
- **Esfuerzo**: S = 1 a 2 sub-rebanadas; M = 3 a 5; L = 6 o más (una sub-rebanada es lo que se hace en una sesión de trabajo con pruebas).

Términos: **APU** (análisis de precios unitarios: cuánto cuesta una unidad de obra, p. ej. 1 m² de friso, sumando materiales, mano de obra y equipo); **rendimiento** (cuánto hace una cuadrilla por día, p. ej. 12 m²/día); **huella SHA-256** (número de 64 caracteres que cambia por completo si cambia un solo carácter del archivo); **firma Ed25519** (solo quien tiene la clave privada firma, cualquiera con la pública comprueba); **TSA** (autoridad de sello de tiempo que certifica «esta huella existía en esta fecha»).

## 1. Hallazgos de la lectura del código que condicionan las ideas

1. **Ya existe el control de unidades de partida.** `core/verification/reglas.py:315` (R3, «Coherencia dimensional») compara la unidad del cómputo con la unidad del APU; `core/contracts/unidades.py` solo unifica grafías (m³ ≡ m3). **No hay álgebra de dimensiones** (no sabe que 1 t = 1000 kg ni que rendimiento × cuadrilla × jornal da Bs/m²). Implementado: R3. Propuesto: todo lo de la idea 2.
2. **La diferencia entre versiones ya separa precio y cantidad, exacta.** `core/budget/comparacion.py` (Δ total = efecto cantidad + efecto precio, suman exacto, `Decimal`). Implementado.
3. **La reauditoría independiente ya recalcula todo.** `auditoria/reauditoria.py` «nunca confía en lo que trae el documento: recalcula cada precio unitario con el motor». Implementado, pero en Python.
4. **El verificador del paquete es Python, no autónomo.** `paquete/verificar.py` (4 estados, firma contra la clave *registrada*). El paquete es un ZIP reproducible (`paquete/exportar.py`: fechas fijas, mismo contenido = mismos bytes) y **no lleva el Excel** (DA-S3-10: el revisor lo regenera). Implementado en Python; no hay versión HTML/JS ni ejecutable suelto que yo haya visto.
5. **No hay sello de tiempo externo.** Busqué «rfc3161|sello de tiempo|timestamp» en todo el árbol: solo aparece una mención en el spec S3 y ninguna en código. La «anterioridad» de `paquete/verificar.py` (`evaluar_anterioridad`) depende de la fecha de recepción y del registro de retiro de la clave, es decir, de reloj local.
6. **Precios con fecha, moneda y tasa.** `core/verification/precios.py` (R11 fuera de rango contra MaPreX, R12 vencido) usa fecha de evaluación explícita («nunca el reloj») y `PrecioAuditado` guarda `fecha_precio`, `tasa`, `fecha_tasa`, `fuente_tasa`. `core/catalog/indices.py` tiene `valor_en` y `tasa_aplicable` (series fechadas). Cada versión congela sus composiciones (`core/budget/instantanea.py`). Implementado.
7. **Reajuste.** `core/budget/reajuste.py` (cláusula, componentes, escalatoria y comprobación directa lado a lado, `comparar_reajustes`) y `core/budget/puente.py` (cita de valuaciones). Implementado. **La fórmula `Vpm=Vo(Km−1)(1−R)` sigue siendo INDICIO y «a cotejar con la Gaceta»** (lo dice el propio módulo).
8. **Auditor con banco de errores sembrados.** `asistente/experimento/mutaciones.py` (E1 a E8, semilla fija), `banco.py`, `congelado.json`. `docs/resultados_asistente_controlado.json` muestra **detección 24/24 en E2, E4 y E7; 0/24 en E1, E3, E5 y E6; 2/2 en E8** (los intervalos del archivo, p. ej. [0, 0,138], son de tipo Wilson). `protocolo.json` dice `"estado": "borrador"`. Los mutadores actuales trabajan sobre el modelo espacial y los ítems de cómputo del banco del asistente, **no** sobre un presupuesto cualquiera ni sobre un libro Excel.
9. **El asistente no declara confianza.** `grep confianza|confidence asistente/*.py` no halla nada. Lo que hay es aceptar/rechazar por propuesta y rechazo por causa cerrada (`asistente/validacion.py`, `Causa`, incluye `cita_no_literal` y `numero_ausente_de_la_cita`). Hay dos proveedores (`proveedores/claude.py`, `ollama_local.py`).
10. **El dictamen del segundo rol no impide el autodictamen.** `aplicacion/revision.py:321` (`revisor_armo`) solo *informa* en qué versiones quien revisa figura como quien armó (decisión P2 ratificada); no bloquea. Esto aclara una duda del informe anterior.
11. **Procedencia por cifra.** `core/catalog/origen.py`, `adapters/espacio/origen.py`, `OrigenTipo` y regla R8. Implementado.
12. **Mano de obra con jornal o destajo.** `core/contracts/apu.py` (`LineaManoObra`: cantidad de obreros, sueldo, modalidad JORNAL/DESTAJO). Los materiales tienen `unidad`, `cantidad`, `precio`, pero **no declaran en qué unidad se mide la cantidad por unidad de partida** (p. ej. «sacos por m²»): dato que la idea 2 necesitaría.

---

## 2. Las fichas

### Idea 1. Verificador autónomo («abre el paquete en cualquier computadora sin instalar nada»)

**(1) Qué es.** Un archivo único (página HTML con JavaScript, o un ejecutable pequeño) que recibe un `.silice` y dice: *verificado / no verificado / alterado / rechazado*, mostrando la cadena de versiones, quién cambió qué y las huellas. Ejemplo de obra: el ingeniero residente del contratante, o un auditor de la contraloría, recibe el paquete por correo en una laptop sin Python; arrastra el archivo a la página y ve «alterado: la partida 3.2 cambió después de firmar». Resuelve el problema de fondo de la tesis: «verificar sin confiar en quien lo armó» hoy exige instalar Sílice.

**(2) Base y construcción.** Base: `paquete/verificar.py`, `paquete/formato.py`, `core/budget/canonico.py`, `core/budget/cadena.py` (formato y reglas ya definidos; el manifiesto trae huellas y la firma cubre el manifiesto con prefijo de dominio). Construir: (a) lector ZIP + SHA-256 + cadena en JS (S); (b) firma Ed25519 con clave pública que el revisor pega o importa de un archivo de «claves registradas» (M, ver riesgo de WebCrypto); (c) opcional: recálculo de precios en JS, que obliga a reimplementar el motor (`core/costing/motor.py`, 28 dígitos, ROUND_HALF_EVEN) y es **L**; mejor ofrecer recálculo con un ejecutable Python empaquetado. Total: **M** (sin recálculo en JS).

**(3) Antecedentes.** Consultas del 22-10: «verificador independiente presupuesto de obra paquete firmado verificar sin instalar software» → NE en construcción; salen verificadores offline de otros dominios. «github static HTML verify signed JSON bundle Ed25519 in browser WebCrypto offline verifier audit bundle» → INDICIO de piezas: un CLI de Node que verifica firmas Ed25519 y cadena de hash de «evidence bundles» (`@walwarden/verifier`, socket.dev), una biblioteca JS de primitivas de verificación (`@clawbureau/clawverify-core`, jsDelivr) y `verdifax-verify` (pkg.go.dev: «offline… sin confiar en el servidor»). Todo visto solo en resumen. «FIEBDC BC3 presupuesto firma digital integridad hash…» → NE: nada de firmar o verificar presupuestos de obra. Patentes: «Google Patents hash chain digital signature construction cost estimate version audit trail…» → solo patentes generales de autenticidad de datos (USPTO), ninguna de presupuestos. **Marca: NE en construcción; I de que el patrón existe en otros dominios.** Conclusión: la técnica no es nueva; el hueco es aplicarla a presupuestos de obra con el flujo emisor/clave registrada.

**(4) Riesgos y honestidad.** (i) WebCrypto con Ed25519: una página de MDN espejo antigua dice que Chrome lo exigía bajo bandera experimental; no sé el estado hoy en los navegadores de las pymes (hay que probar, o incluir una biblioteca JS de Ed25519 en el propio archivo). (ii) La canonicalización del JSON debe ser idéntica byte a byte a la de Python; dos implementaciones pueden divergir. (iii) Un verificador servido desde un sitio web obliga a confiar en el sitio: el valor es un archivo que se descarga, se audita (son pocas líneas) y se ejecuta sin red; hay que decirlo. (iv) La clave «registrada» debe llegar por un canal distinto al paquete; si no, la verificación es circular. **No se puede afirmar** que verifique que las cifras sean correctas, solo integridad, autoría y cadena.

**(5) Cómo se demuestra.** Prueba medible: (a) *equivalencia*: sobre N paquetes (válidos y con cada tipo de alteración: byte cambiado, firma de otra clave, cadena rota, ZIP dañado) el verificador JS y el de Python dan el mismo estado en el 100 %; (b) *autonomía*: una persona ajena, sin instalar nada, obtiene el estado en menos de X minutos (el protocolo `docs/protocolo_indicador_administrador.md` existe; no vi resultados); (c) tamaño del archivo.

**(6) Puntaje.** Novedad 3 · Valor 4 · Encaje 4 · Esfuerzo 3 · Defendibilidad 4 = **18**.

---

### Idea 2. Análisis dimensional del APU («el APU tiene que dar bolívares por metro cuadrado»)

**(1) Qué es.** Tratar cada APU como una ecuación con unidades y comprobar que cierra. Ejemplo: friso de 1 m²: rendimiento 12 m²/día, cuadrilla de 3 obreros, jornal 4.000 Bs/día → mano de obra = 3 × 4.000 / 12 = 1.000 Bs/m². Si alguien escribe el rendimiento en m³/día, o el cemento en kg donde el precio es por saco, o mezcla Bs con USD, la ecuación no cierra y el sistema lo dice con el renglón. Resuelve el error más común de los usuarios sin experiencia en APU: mezclar unidades y monedas sin darse cuenta; el revisor deja de tener que adivinarlo.

**(2) Base y construcción.** Base: `core/contracts/unidades.py` (alias), R3 (`core/verification/reglas.py:315`, ya detecta unidad de partida ≠ unidad del APU, y la medición controlada lo detecta 24/24 en E2), `core/contracts/apu.py` (líneas de material, equipo, mano de obra), `core/verification/precios.py` (moneda por precio). Construir: (a) tabla de dimensiones y factores (m, m², m³, kg, t, h, día, Bs, USD; kg↔t) como datos, no código de dominio (S); (b) cada línea de material declara la unidad en que se mide su cantidad por unidad de partida (hallazgo 12; cambio de contrato en `core/`, que el proyecto trata con rulings, M); (c) regla nueva R-dimensional con hallazgo atribuible por línea y por partida (S); (d) mutador E9 «unidad con factor equivocado» para el banco (S). Total: **M**. Toca `core/`.

**(3) Antecedentes.** «dimensional analysis unit price analysis construction estimate software unit consistency check bill of quantities» → NE de herramienta de construcción que haga análisis dimensional de un APU; salieron guías de BoQ y una nota de que variaciones engañan si una estimación usa yardas³ y otra m³ (resumen de un artículo sobre el informe de comparación de Sage Estimating; I). «spreadsheet units of measure dimensional checker Excel add-in detects unit errors formulas» → **INDICIO de que sí existe en hojas de cálculo genéricas**: Erwig y coautores (Oregon State), «DimErrors» (JVLC 2009, PDF en `web.engr.oregonstate.edu/~erwig/papers/DimErrors_JVLC09.pdf`; no abrí el PDF, «certificate rejected») infiere dimensiones por rótulos y detecta errores de dimensión «en casi el 50 %» de los casos evaluados según el resumen; y una solicitud de patente «Spreadsheet Tool for Dimensional Calculations» (patents.justia.com/patent/20150254226; 403 al abrir; I). Patentes de construcción: la consulta «patents.google.com bill of quantities unit of measure validation dimensional analysis…» no devolvió ninguna patente (NE). **Marca: la idea general ya existe (I) en hojas de cálculo; en APU de construcción, NE.** Reposicionar: «análisis dimensional específico del APU venezolano (jornal, cuadrilla, rendimiento, Bs/USD)», no «análisis dimensional» a secas.

**(4) Riesgos.** Falsos positivos: unidades de conteo (punto, pieza, global «sg») no tienen dimensión física; el dominio venezolano usa unidades informales («saco», «viaje», «lata»). Una unidad desconocida no debe bloquear, solo avisar. No puede afirmarse que detecte errores *numéricos* con unidades correctas (un rendimiento de 120 m²/día en vez de 12 pasa el análisis). Exige tocar el contrato `LineaMaterial` (riesgo de regresión en la línea base).

**(5) Demostración.** Banco de errores sembrados de unidades (m²↔m³, kg↔t con factor 1000, Bs↔USD, rendimiento por hora vs día) sobre APU ficticios del repositorio: tasa de detección y de falsas alarmas sobre APU sanos; comparar contra R3 sola (el aporte es lo que R3 no ve). Meta honesta: reportar los tipos no detectados.

**(6) Puntaje.** Novedad 3 · Valor 4 · Encaje 4 · Esfuerzo 3 · Defendibilidad 4 = **18**.

---

### Idea 3. Diferencia firmada entre versiones («qué cambió, por qué y quién, con impacto en el total»)

**(1) Qué es.** Un informe que, al comparar la versión 3 con la 2, dice: «Partida 4.1: la cantidad pasó de 40 a 46 m² (+6,0 m², +1.200 Bs por cantidad); el precio del cemento subió 8 % (+310 Bs por precio); motivo: cotización del proveedor tal, número tal; responsable: fulano; total +1.510 Bs». Y que viaja dentro del paquete, atado a la huella. Resuelve la pregunta típica del contratante: «¿por qué subió el presupuesto entre dos entregas?».

**(2) Base y construcción.** Base: `core/budget/comparacion.py` (Δ total = efecto cantidad + efecto precio, exacto; implementado), `core/budget/edicion.py` (se exige fuente y responsable), `core/budget/cadena.py` (eslabón con cambios, `RegistroCambio`), `core/budget/cotizacion.py` y `decision.py` (versiones con motivo `cotizacion`, `recuperacion`). Construir: (a) unir la descomposición con el motivo y el responsable de cada cambio, por partida, en un solo documento (S); (b) anexo «diferencia» dentro del `.silice`, cubierto por las huellas (S); (c) vista legible para no expertos (S). Total: **S a M**.

**(3) Antecedentes.** «construction estimate version comparison change report price variance quantity variance who changed software» → **existe en el mercado la comparación por precio y cantidad**: el «Comparison report» de Sage Estimating compara dos estimaciones o dos versiones y calcula diferencias de costo, cantidad y precio (resumen de un artículo de terceros, cleverence.com; I). Control de cambios en software que se conecta a OPUS/Neodata (un documento de Scribd sin fecha clara; I). «comparar versiones de presupuesto APU qué cambió precio cantidad quién modificó…» → NE de herramienta latinoamericana con comparación y responsable; CoPres dice tener historial de quién modificó cada partida (V-m del informe anterior). **Marca: la diferencia precio/cantidad ya existe en otros productos (I); lo que NE es la diferencia con motivo y responsable obligatorios, atada a una cadena firmada.** Reposicionar como parte de la historia del paquete, no como función única.

**(4) Riesgos.** El efecto cruzado (cantidad × precio) se asigna al precio por convención; hay que declararlo (ya lo hace el módulo). «Quién» es el usuario de la cuenta, no una persona verificada: la cadena prueba que el cambio lo hizo esa cuenta, no que fuera esa persona. No afirmar «causa» del cambio, solo el motivo declarado.

**(5) Demostración.** Dos versiones con cambios sembrados conocidos: el informe reproduce el Δ total al céntimo (identidad exacta ya probada en el módulo) y el 100 % de los cambios aparece con motivo y responsable; con un cambio sin motivo, se rechaza. Medir tiempo de un revisor para explicar el cambio con y sin informe.

**(6) Puntaje.** Novedad 2 · Valor 4 · Encaje 5 · Esfuerzo 4 · Defendibilidad 3 = **18**.

---

### Idea 4. Máquina del tiempo de precios («rehacer este presupuesto con los precios y la tasa BCV del día X, y poder demostrarlo»)

**(1) Qué es.** Dado un presupuesto, producir otra versión «tal como habría salido el día X» (o al revés, la que habría salido hoy) con las listas de precios vigentes entonces y la tasa BCV de ese día, dejando constancia de cada precio, fecha y tasa usados, y que cualquiera pueda repetir el cálculo y obtener los mismos bytes. Ejemplo: el contratante discute en octubre una obra ofertada en julio, con el dólar a otra tasa. El contratista demuestra su oferta con los precios y la tasa de julio; el revisor comprueba que no se «arregló» después.

**(2) Base y construcción.** Base: `core/catalog/indices.py` (`valor_en`, `tasa_aplicable`: series fechadas), `core/verification/precios.py` (evaluación a fecha explícita; «nada se reescribe»), `core/budget/instantanea.py` (composiciones congeladas por versión), `core/budget/actualizacion.py` (UC-02, revaloración con lista nueva), `core/budget/moneda.py`, `paquete/exportar.py` (ZIP reproducible). Construir: (a) listas de precios y tasas con historial completo y consultables «a fecha X» (depende de que el catálogo conserve versiones de cada lista; verificar antes, M); (b) operación «revalorar a fecha X» que produzca versión nueva con motivo y la cite en la cadena (S); (c) anexo con la tabla de precios/tasas usados (S); (d) prueba de reproducibilidad entre máquinas (S). Total: **M**.

**(3) Antecedentes.** «point-in-time reproducible cost estimate reprice historical date prices exchange rate audit construction estimating software "as of" date» → **existe repricing con índices y con bases históricas**: Sage Estimating reprecia con índices de costo y con base de datos estándar (la ayuda de Sage advierte que no se recupera el original si se sube y se baja el mismo porcentaje), Deltek tiene «repricing» condicionado, Ediphi escala costos históricos por tiempo y región (resúmenes de resultados; I). Sin moneda dual ni tasa del banco central ni reproducibilidad demostrable: NE. Venezuela: «valor ganado… dos monedas… Venezuela» ya figuraba NE en el informe anterior. **Marca: repricing existe (I); reproducibilidad auditable con tasa BCV y paquete firmado, NE.** Dato clave: el resumen del buscador mismo recomendó «guardar los índices, tasas y versiones usados en cada fecha y mantener inmutable el original», que es lo que Sílice ya hace en parte.

**(4) Riesgos.** Solo reproduce lo que se guardó: si en julio no se registró la lista de precios, no hay máquina del tiempo (hay que decir «desde la fecha en que se empezó a guardar»). La tasa BCV tiene problemas de acceso (certificado TLS incompleto, sin API oficial; informe del 08-10). «Los precios de ese día» son los *registrados* por la empresa, no «los precios reales del mercado». No prometer retroactividad sobre datos nunca cargados.

**(5) Demostración.** Prueba de reproducibilidad: tomar N versiones históricas ficticias, revalorar a su propia fecha y comprobar total idéntico y bytes idénticos del anexo en dos máquinas distintas (Windows/Linux). Prueba de sensibilidad: mostrar cuánto cambia el total en Bs entre la tasa de dos fechas.

**(6) Puntaje.** Novedad 4 · Valor 4 · Encaje 4 · Esfuerzo 3 · Defendibilidad 4 = **19**.

---

### Idea 5. Reajuste con recibo («cada bolívar del reajuste con su fórmula, su índice y su fuente»)

**(1) Qué es.** Un reporte del reajuste donde cada monto se descompone: «Material cemento, peso 18 %, índice base 112,4 (mes X, BCV), índice actual 131,9 (mes Y, BCV), coeficiente 1,174, aporte +…» y una línea de «dónde se leyó cada número». El contratista puede mostrarlo al contratante sin explicar nada de memoria. Resuelve el problema de no ser experto: el reajuste pasa de «caja negra» a recibo.

**(2) Base y construcción.** Base: `core/budget/reajuste.py` (`Clausula`, `Componente`, `coeficiente_de_partida`, `reajuste_escalatorio`, `reajuste_por_comprobacion`, `comparar_reajustes`: dos mecanismos lado a lado), `core/budget/puente.py` (cita de valuaciones), `adapters/bcv/inpc.py`, `core/catalog/indices.py`. Construir: (a) generador de «recibo» paso a paso a partir del resultado ya calculado (S); (b) cada índice con enlace a su observación (serie, mes, archivo BCV de origen y huella) (S); (c) anexo en el paquete (S). Total: **S**.

**(3) Antecedentes.** «escalation formula explanation transparent price adjustment calculation audit trail index source construction contract software» → solo guía general: recomendar citar la fuente y fecha del índice y guardar la captura por período (resumen; I); ningún producto de construcción. **LuloWin ya hace fórmulas polinómicas con familias del BCV (V-m del informe anterior)** y MaPreX lista «escalatoria/reconsideración» (I). NE: explicación paso a paso con fuente por cifra. **Marca: el cálculo del reajuste no es único (V-m en LuloWin); el «recibo» con fuente y huella es NE.** Reposicionar como transparencia, no como cálculo.

**(4) Riesgos.** **La fórmula `Vpm=Vo(Km−1)(1−R)` es INDICIO y no se ha cotejado con la Gaceta** (el propio `reajuste.py` lo advierte; los arts. 133 y 134 de la LCP se leyeron en transcripción no oficial). Un recibo muy claro de una fórmula equivocada hace más daño. No afirmar que el reajuste sea «el legal» hasta que un experto en contratación pública lo valide. INPC 2026 es provisional.

**(5) Demostración.** Reconstruir con calculadora independiente (tabla a mano) 10 casos de reajuste y mostrar que cada línea del recibo coincide al céntimo; medir si un tercero entiende el origen de cada cifra (prueba con 3 a 5 personas no expertas).

**(6) Puntaje.** Novedad 2 · Valor 4 · Encaje 5 · Esfuerzo 4 · Defendibilidad 3 = **18**.

---

### Idea 6. Certificado de detección del auditor («prueba de humo»: el auditor dice cuánto detecta y qué no ve)

**(1) Qué es.** Cada informe de auditoría de Sílice incluye una sección «qué tan fiable es este auditor»: «sobre 8 tipos de error sembrados en casos de referencia, detectó 5 de 8; **no detecta**: cambio de código por otro de la misma unidad, punto movido dentro de su ambiente». Es el auditor mostrando sus límites, con números y el protocolo congelado por huellas. Además, un modo «simulacro»: Sílice siembra en una copia de *su* presupuesto un error conocido y comprueba si el auditor (o el revisor humano) lo encuentra. Resuelve el problema de que hoy nadie sabe qué tan bueno es un revisor automático; la pyme sabe qué *no* está cubierta.

**(2) Base y construcción.** Base: `asistente/experimento/mutaciones.py` (E1 a E8, semilla fija), `banco.py`, `congelado.py`/`congelado.json`, `docs/resultados_asistente_controlado.json`, `adapters/hoja_empresa/reglas.py` (L1–L9, determinista). Construir: (a) **primero aclarar los 0/24 de E1, E3, E5 y E6** (límites a declarar o reglas que no disparan; el protocolo esperaba detección en E3 y E5) (S); (b) sección «cobertura del auditor» generada desde los resultados congelados e incluida en el informe y el paquete (S); (c) mutadores sobre presupuestos arbitrarios y sobre libros Excel (L1–L9: p. ej. romper un enlace partida↔APU) para el modo simulacro (M); (d) controles limpios (documentos sin error) para medir falsas alarmas (S). Total: **M**.

**(3) Antecedentes.** «auditor self-test seeded errors detection rate shown to user product feature "canary"…» → **la técnica (siembra de errores / bebugging) es clásica** (artículos de siembra de errores en software; I) y **Panko: inspección de hojas de cálculo con errores sembrados, humanos 50–80 % (resumen; I, arXiv:1009.2785 ya citado)**. **V (abrí la página): «The Verifier Never Saw the Error: Canary Audits for Document Agents»** (NeurIPS 2026, `neurips.cc/virtual/2026/172962`): auditorías con «canarios» (extractos bancarios con un saldo que contradice las transacciones) para medir cuántas veces el lector corrige en silencio el error y el verificador aritmético lo deja pasar; reporta 27,8 % de fallo silencioso con un modelo y 89,6 % con otro en sus conjuntos. Es del mismo estilo pero en documentos bancarios, no en presupuestos, y no es una función de producto. «revisión de presupuesto de obra errores sembrados capacitación revisores simulacro auditoría presupuesto software» → NE (solo simulacros de auditoría genéricos). Mercadeo con puntaje de detección: la crítica de un benchmark de QA con IA (Canary) advierte que un puntaje no es «detecta X % de errores reales» (I). **Marca: la técnica existe (V/I); mostrarle la tasa de detección *al usuario como función del auditor de presupuestos*, NE.**

**(4) Riesgos y honestidad.** La tasa mide solo los tipos de error *sembrados* (realismo limitado, sesgo del sembrador: lo dice la propia literatura de siembra). 12 tareas ficticias; intervalos de confianza anchos. No usar «preregistrado» salvo que se registre el protocolo en un sitio externo antes de correr (el informe anterior lo advirtió). Mostrar «0/24» es honesto pero puede parecer debilidad: el tribunal debe leerlo como límite declarado. Los libros reales de la empresa nunca se suben, así que el simulacro sobre libros reales se corre en local y no se cita como evidencia reproducible.

**(5) Demostración.** Es la propia prueba medible: tasa de detección por tipo con intervalo de Wilson, tasa de falsas alarmas sobre casos limpios, comparación contra revisión humana (tiempo y errores hallados, protocolo ya previsto).

**(6) Puntaje.** Novedad 4 · Valor 3 · Encaje 5 · Esfuerzo 3 · Defendibilidad 5 = **20**.

---

### Idea 7. Índice de respaldo («qué porcentaje del dinero del presupuesto tiene fuente que se puede comprobar»)

**(1) Qué es.** Un número y un gráfico simple por presupuesto: «62 % del monto sale de planos medidos, 21 % de un supuesto declarado, 12 % propuesto por IA y aceptado, 5 % sin origen». Ejemplo: el revisor recibe un presupuesto de 80 partidas; el índice le dice «empieza por estas 6 partidas, que suman 33 % del monto y son supuestos». Resuelve la pregunta del revisor: ¿dónde miro primero?

**(2) Base y construcción.** Base: `core/contracts/item_computo.py` (`OrigenTipo`), `core/catalog/origen.py`, `adapters/espacio/origen.py`, regla R8 (origen sin referencia), `asistente/propuestas.py` (`OrigenIA`), `core/budget/presupuesto.py` (montos por partida). Construir: (a) cálculo ponderado por monto por tipo de origen (S); (b) incluirlo en el informe y el paquete (S); (c) vista de «las partidas de mayor monto con origen débil» (S). Total: **S**.

**(3) Antecedentes.** «estimate evidence coverage score percentage of cost with documented source traceability quantity takeoff audit confidence index» → NE de un índice estándar; salen el «Takeoff Audit report» de Sage Estimating (lista de valores de dimensión y cantidades por pasada, partidas añadidas o eliminadas; I) y un benchmark arXiv 2608.15032 de cobertura de takeoff con IA frente a estimadores (I; mide otra cosa: cuántas cantidades halla la IA frente a un estándar). El mismo buscador sugirió que hay que definir uno propio. Zebel (otro nicho, de V-m del informe anterior) enlaza cada cifra con su texto de origen. **Marca: NE como métrica ponderada por monto en presupuestos de obra.**

**(4) Riesgos.** Mide *documentación*, no verdad: un 95 % de «medido de plano» puede ser un plano equivocado. No llamarlo «confianza» ni «calidad», llamarlo «respaldo». Que un usuario manipule el origen declarado para subir el índice (declarar «medido» sin plano): la regla R8 ayuda pero no lo impide en un levantamiento de campo. El índice debe publicarse con su fórmula.

**(5) Demostración.** Sobre presupuestos ficticios con orígenes conocidos, el índice coincide con el cálculo a mano; con errores sembrados de origen (E8, R8), cae. Medir si el revisor encuentra más errores revisando primero por el orden del índice que por el orden del libro (experimento con 2 grupos, n pequeño; declararlo).

**(6) Puntaje.** Novedad 3 · Valor 4 · Encaje 5 · Esfuerzo 4 · Defendibilidad 4 = **20**.

---

### Idea 8. Sello de tiempo externo del paquete (RFC 3161)

**(1) Qué es.** Al exportar, Sílice pide a una autoridad de sello de tiempo (TSA) que certifique que *esa huella* existía en esa fecha, y guarda el sello en el paquete. Ejemplo: una oferta de licitación cerrada el día 10; el sello demuestra que el paquete existía el día 9, aunque después alguien adelante el reloj del computador. Hoy la firma prueba *quién*, no *cuándo*.

**(2) Base y construcción.** Base: `paquete/exportar.py`, `paquete/verificar.py` (`evaluar_anterioridad`, hoy basada en recepción y retiro de clave), `core/budget/cadena.py` (última huella). Construir: (a) cliente de petición/verificación RFC 3161 de la última huella de cadena (S, hay bibliotecas; no verifiqué cuáles); (b) nuevo anexo del paquete cubierto por manifiesto y nuevo estado «con sello de tiempo / sin sello» en el verificador (S); (c) modo sin internet: sellar cuando haya conexión, antes de enviar (S). Total: **S a M**. Requiere red externa (hoy el sistema es sin red para el núcleo, RNF-14).

**(3) Antecedentes.** «RFC 3161 timestamp construction cost estimate bid document trusted timestamping tender» → V del estándar (IETF RFC 3161, datatracker.ietf.org/doc/rfc3161, resultados de la búsqueda; abrí solo la lista), NE de uso en presupuestos o ofertas de obra (la búsqueda solo devolvió el estándar). «Google Patents hash chain digital signature construction…» → I: una biblioteca abierta de registros encadenados señala que una cadena de huellas sola no cierra la brecha de «repetición o truncado por el operador» y que el anclaje a una TSA lo cierra (resumen del buscador; fuente: hexdocs `pkcs11ex_audit`; I). Eso ya lo refuerza como mejora técnica real. En el informe anterior: blockchain en cambios de obra (Cao 2025) y pagos (Hamledari 2021) existen. **Marca: la técnica es conocida (V); aplicada a presupuestos de obra, NE.**

**(4) Riesgos.** Depende de una TSA externa (disponibilidad, confianza, a veces costo; no verifiqué TSAs gratuitas ni su validez). **Validez legal en Venezuela: no investigada** (hay una ley de mensajes de datos y firmas electrónicas con ente certificador oficial, pero no la consulté); un sello técnico no equivale a prueba legal. Puede no cubrir el momento de la *elaboración*, solo el de la huella sellada. No afirmar «prueba legal», afirmar «evidencia técnica de anterioridad».

**(5) Demostración.** Prueba: sellar un paquete, adelantar el reloj local, comprobar que el verificador sigue marcando la fecha del sello; alterar un byte y comprobar que el sello deja de coincidir; medir latencia y tasa de fallo de la TSA elegida.

**(6) Puntaje.** Novedad 3 · Valor 3 · Encaje 4 · Esfuerzo 4 · Defendibilidad 4 = **18**.

---

### Idea 9. Contraste de cotizaciones de proveedores («¿esta cotización está razonable?»)

**(1) Qué es.** Al registrar una cotización, Sílice normaliza unidad y moneda, la lleva a la fecha de hoy con la tasa BCV y la contrasta con la referencia (MaPreX o historial de la empresa): «el proveedor cotiza el cable 12 AWG a 1,8 USD/m; la referencia es 1,2 USD/m a la misma fecha (+50 %); su cotización venció hace 12 días». Resuelve un problema diario de la pyme: aceptar una cotización sin saber si es alta, vieja o en otra unidad.

**(2) Base y construcción.** Base: `core/budget/cotizacion.py` (`cotizar_insumo`: lista de proyecto con proveedor, número y fecha), `core/verification/precios.py` (R11 contra MaPreX con tasa y moneda; R12 vigencia), `aplicacion/atipicos.py` (variaciones atípicas), `ml/anomaly`. Construir: (a) aplicar R11/R12 *antes* de aceptar la cotización y mostrar el veredicto en el flujo (S); (b) normalización de unidad (sacos vs kg) apoyada en idea 2 (M si se hace bien, S si solo avisa); (c) registro del contraste como anexo (S). Total: **S a M**.

**(3) Antecedentes.** «auditoría de cotizaciones de proveedores contra lista de precios construcción software comparar cotización precio fuera de rango» → NE herramienta en español; en inglés, métodos manuales: comparar contra precios de mercado por partida, reglas de coincidencia, marcar atípicos (resumen; I). SAP compara cotizaciones entre sí (I); 12build compara subcontratistas (I). **Zebel AI Bid Review (V-m del informe anterior) nivela ofertas de subcontratistas con enlace al texto de origen, EE. UU., no APU.** «alertas precios desactualizados vigencia de precio…» → NE de alerta de vigencia por antigüedad; salen alertas de desvío presupuestario (I). **Marca: contraste de cotizaciones existe en otros nichos (V-m/I); con normalización Bs/USD por tasa BCV y referencia local, NE.**

**(4) Riesgos.** La referencia MaPreX es un referente de mercado, no un precio de verdad, y su uso con IA en la nube está restringido por la decisión P7 (solo código y unidad); el contraste debe ser local y determinista. Una cotización «alta» puede ser correcta (flete, volumen). Alertar, no bloquear (R11 ya es advertencia). No afirmar «detecta sobreprecio», afirmar «marca desvíos contra la referencia».

**(5) Demostración.** Con cotizaciones ficticias sembradas (precio ×1,5, unidad cambiada, moneda cambiada, vencida), tasa de detección y falsas alarmas sobre cotizaciones en rango; comparación con el tiempo que tarda una persona.

**(6) Puntaje.** Novedad 2 · Valor 5 · Encaje 4 · Esfuerzo 4 · Defendibilidad 3 = **18**.

---

### Idea 10. Contrato vivo (cláusulas de reajuste ejecutables)

**(1) Qué es.** El contrato se guarda como datos (índices, pesos, periodicidad, tope, mes base) y cada período, al publicarse el índice, Sílice recalcula el reajuste, lo guarda con evidencia y avisa «hay un reajuste por reclamar de X Bs». No es un contrato inteligente en cadena de bloques; es una cláusula que se ejecuta sola y deja registro.

**(2) Base y construcción.** Base: `core/budget/reajuste.py` (`Clausula`, `PartidaContrato`, `contrato_de_version`, `guardar_estudio`/`cargar_estudio`), `core/budget/puente.py`, `adapters/bcv/inpc.py` (importación de índices), `core/budget/valuaciones.py`. Construir: (a) importación periódica de índices con aviso (bloqueada por acceso al BCV; M); (b) estado «período pendiente» y recordatorio (M); (c) sin red el núcleo (RNF-14): la importación es manual o por script. Total: **M a L**.

**(3) Antecedentes.** «smart contract price escalation clause construction automated adjustment index executable contract» → NE de contratos inteligentes de construcción con reajuste; guías generales de cláusulas de escalación (I). La observación del buscador (que un contrato inteligente necesitaría fijar índice, mes y redondeo o un oráculo) es suya, no de una fuente. Alertas de reajuste en software de contratos (procurement): I, no localicé producto. **Marca: NE.**

**(4) Riesgos.** Depende de la fórmula sin cotejar y del acceso inestable al BCV. «Ejecutable» no es «vinculante»: el contrato legal es el papel. Riesgo de exigir mantener un servicio vivo que el sistema (local, sin red) no tiene. La mayoría de las pymes de mantenimiento no firman contratos públicos con escalatoria obligatoria, así que el valor puede ser menor al supuesto. Es la idea más cercana a «prometer más de lo que se puede».

**(5) Demostración.** Simular 12 períodos con índices reales publicados y comprobar que el reajuste acumulado coincide con el cálculo a mano; medir cuánto tarda en detectar un período vencido.

**(6) Puntaje.** Novedad 3 · Valor 3 · Encaje 3 · Esfuerzo 2 · Defendibilidad 2 = **13**.

---

### Idea 11. Canarios para el asistente de IA («¿corrige la IA en silencio lo que le damos?»)

**(1) Qué es.** Prueba que se corre antes de confiar en un modelo: se le entrega un plano o una nota con una contradicción sembrada (p. ej. «cuarto de 3 × 4 m, área 14 m²») y se mide si la IA copia el dato tal cual (el auditor lo ve), lo corrige en silencio (el error desaparece sin alarma) o pregunta. Resuelve el riesgo específico de que la IA «arregle» sin avisar y el revisor jamás vea el problema.

**(2) Base y construcción.** Base: `asistente/validacion.py` (ya rechaza `numero_ausente_de_la_cita` y `cita_no_literal`: la defensa existe), `asistente/experimento/mutaciones.py` (E8 copia el valor sembrado), `asistente/proveedores/*`. Construir: (a) bancos de canarios con respuesta esperada «preguntar o copiar» (S); (b) métrica de «corrección silenciosa» (S); (c) correrlo con modelos reales exige autorización de gasto (T20 pendiente). Total: **S a M**.

**(3) Antecedentes.** **V:** NeurIPS 2026, «The Verifier Never Saw the Error: Canary Audits for Document Agents» (neurips.cc/virtual/2026/172962, abierta): mide fallo silencioso del lector en extractos bancarios. En construcción/presupuestos: NE. Consulta: «auditor self-test seeded errors detection rate…». **Marca: el método existe (V); en presupuestos de obra, NE.**

**(4) Riesgos.** Es un diseño de experimento más que una función de usuario; el valor para la pyme es indirecto. Resultados con modelos concretos caducan en meses. n pequeño. No generalizar de dos modelos a «la IA».

**(5) Demostración.** Tasa de corrección silenciosa por modelo e intervalo, con y sin la capa de validación de citas de Sílice: la diferencia es el aporte medible.

**(6) Puntaje.** Novedad 4 · Valor 2 · Encaje 4 · Esfuerzo 3 · Defendibilidad 4 = **17**.

---

### Idea 12. Consenso de varios modelos con juez determinista

**(1) Qué es.** Pedir lo mismo a dos o tres modelos (Claude, el local) y aceptar sin preguntar solo lo que coincide y pasa el validador; lo discrepante va a revisión humana. Ejemplo: tres modelos proponen la partida para «tubería de 2"»; si dos coinciden y la unidad es compatible, se marca «alta coincidencia».

**(2) Base y construcción.** Base: dos proveedores ya existen (`asistente/proveedores/claude.py`, `ollama_local.py`), el juez determinista ya es `asistente/validacion.py` y el auditor R1–R15. Construir: orquestar N corridas y comparar propuestas (M), pantalla de discrepancias (M). Total: **M a L**; multiplica el gasto (sesión estimada en 1,2144 USD con Opus 5.5 según el diseño del asistente de la Hoja) y amplía a quién se envían los datos (privacidad).

**(3) Antecedentes.** «multi-model consensus LLM deterministic judge construction cost estimation unit price analysis» → consenso multimodelo en general abunda (p. ej. «Reasoning Jury», arXiv 2608.12585, y artículos de votación; I); un preprint sobre estimación de costos con LLM encontró que corridas repetidas dan precios muy distintos (resumen; I). **En contra:** «Beyond Consensus: Mitigating the Agreeableness Bias in LLM Judge Evaluations» (arXiv 2510.11822; I) y la nota del buscador de que acuerdo entre modelos no garantiza corrección. NE: juez determinista adjudicando salidas de varios modelos en APU. **Marca: el patrón existe (I); la variante «juez determinista de presupuesto», NE, pero es una extensión pequeña.**

**(4) Riesgos.** Los modelos comparten sesgos: coinciden y se equivocan juntos; el acuerdo no puede presentarse como verificación. Duplica costo y exposición de datos. Aporta poco sobre lo que ya hace el validador.

**(5) Demostración.** Como condición extra del experimento: ¿baja la tasa de errores no detectados con consenso frente a un modelo solo, a qué costo? Si no mejora, se reporta como resultado negativo.

**(6) Puntaje.** Novedad 2 · Valor 2 · Encaje 3 · Esfuerzo 2 · Defendibilidad 2 = **11**.

---

### Idea 13. Calibración de la confianza de las propuestas de IA

**(1) Qué es.** Que cada propuesta traiga «confianza: media» y que, con el historial de propuestas aceptadas o rechazadas y contra MaPreX, se compruebe si «alta» realmente acierta más que «baja» (curva de calibración).

**(2) Base y construcción.** Base: registro de propuestas y estados (`asistente/propuestas.py`, `registro.py`), R11 contra MaPreX. **No hay campo de confianza** (hallazgo 9). Construir: campo en las herramientas del asistente (cambia el esquema del banco congelado y rompe huellas, M), recolección de historial (L: depende de uso real), métricas de calibración (S). Total: **L**. Con 12 tareas el tamaño de muestra no alcanza.

**(3) Antecedentes.** «calibration of LLM confidence construction cost estimation reliability diagram expected calibration error unit rates» → calibración de LLM abunda en general (arXiv 2603.29559, 2604.12491; I); un estudio sobre preguntas con tablas halla sobreconfianza severa (ECE 0,35 a 0,64; I). En construcción: NE. **Marca: NE en el dominio; es investigación aparte.**

**(4) Riesgos.** «Aceptada» no es «correcta»; se calibraría contra el usuario, no contra la verdad. La confianza verbalizada de un LLM es poco fiable. Sin datos reales (prohibido subirlos) la tesis no podría validar.

**(5) Demostración.** Diagrama de confiabilidad y ECE sobre el banco; solo creíble con n grande.

**(6) Puntaje.** Novedad 3 · Valor 2 · Encaje 2 · Esfuerzo 2 · Defendibilidad 2 = **11**.

---

## 3. Ideas descartadas (y por qué)

| Semilla | Veredicto | Razón |
|---|---|---|
| Benchmarks anónimos de rendimientos entre pymes con privacidad diferencial | Descartada | Exige muchas empresas y datos reales que el proyecto no puede subir. La búsqueda («differential privacy benchmark productivity rates construction companies anonymous data sharing») halló patentes genéricas de benchmarking con privacidad diferencial (USPTO; I), el Construction Data Trust británico (I) y un estudio que concluye que la adopción empresarial de privacidad diferencial es baja (PoPETs; I); en construcción venezolana: NE. Con 1 a 3 empresas la privacidad diferencial destruye la señal. |
| Modo offline en LAN con sincronización firmada | Descartada | Es ingeniería de sincronización (L), no un aporte de la tesis, y existen soluciones genéricas; no busqué antecedentes porque no la defendería. Se menciona solo como evolución futura. |
| Alertas de vigencia de precios | Ya cubierta, no única | R12 (`core/verification/precios.py`) ya existe; la búsqueda no halló alerta de antigüedad en otros productos (NE), pero es una regla pequeña, no una herramienta distintiva. Se absorbe en la idea 9. |
| Lenguaje controlado para pedirle cosas al asistente | Descartada | Va contra el diseño: el autocompletado guiado (`docs/especificaciones/2026-10-21-autocompletado-de-campos-design.md`, diseñado, no construido) y las herramientas cerradas del asistente ya resuelven que el usuario novato no escriba libre. Un lenguaje aparte añadiría curva de aprendizaje a quien no sabe de APU. |

## 4. Ranking

| # | Idea | Nov | Val | Enc | Esf | Def | Total | Esfuerzo |
|---|---|---|---|---|---|---|---|---|
| 1 | 6. Certificado de detección del auditor | 4 | 3 | 5 | 3 | 5 | **20** | M |
| 2 | 7. Índice de respaldo | 3 | 4 | 5 | 4 | 4 | **20** | S |
| 3 | 4. Máquina del tiempo de precios | 4 | 4 | 4 | 3 | 4 | **19** | M |
| 4 | 1. Verificador autónomo | 3 | 4 | 4 | 3 | 4 | **18** | M |
| 5 | 2. Análisis dimensional del APU | 3 | 4 | 4 | 3 | 4 | **18** | M |
| 6 | 9. Contraste de cotizaciones | 2 | 5 | 4 | 4 | 3 | **18** | S–M |
| 7 | 3. Diferencia firmada entre versiones | 2 | 4 | 5 | 4 | 3 | **18** | S–M |
| 8 | 5. Reajuste con recibo | 2 | 4 | 5 | 4 | 3 | **18** | S |
| 9 | 8. Sello de tiempo RFC 3161 | 3 | 3 | 4 | 4 | 4 | **18** | S–M |
| 10 | 11. Canarios para el asistente | 4 | 2 | 4 | 3 | 4 | **17** | S–M |
| 11 | 10. Contrato vivo | 3 | 3 | 3 | 2 | 2 | **13** | M–L |
| 12 | 12. Consenso multimodelo | 2 | 2 | 3 | 2 | 2 | **11** | M–L |
| 13 | 13. Calibración de confianza | 3 | 2 | 2 | 2 | 2 | **11** | L |

Desempates del 4 al 9: primero defendibilidad, luego novedad, luego esfuerzo. Los totales son juicios míos con escala de 1 a 5, no mediciones.

## 5. Las tres que recomiendo construir primero

1. **Certificado de detección del auditor (idea 6).** Es la única idea que convierte «el auditor sirve» en un dato, y la tesis ya tiene banco, sembrador, congelado y resultados parciales. Sin ella el aporte «medimos» no es cierto todavía. Antes hay que aclarar los 0/24 de E1, E3, E5 y E6 y decidir si se registra el protocolo en un sitio público. No requiere gasto de IA para el auditor determinista (el gasto es solo para correr los modelos reales, T20). Es la de mayor defendibilidad (5).
2. **Verificador autónomo (idea 1), en su versión mínima.** Integridad + cadena + firma en un archivo que se abre sin instalar nada, sin recálculo en JS. Es la demostración tangible de la afirmación central («un tercero verifica sin confiar en quien lo armó»); hoy esa afirmación depende de que el tercero instale Python. Riesgo controlable: probar WebCrypto/Ed25519 y la canonicalización en pruebas cruzadas Python/JS. Mi puntaje la deja cuarta (18), pero pasa al frente por el encaje con la afirmación A del informe anterior; si Eugenio prefiere el orden estricto del ranking, la tercera sería la idea 4.
3. **Índice de respaldo (idea 7).** Barata (S), usa lo ya implementado (procedencia por cifra, R8), útil de inmediato para el revisor y fácil de explicar a un tribunal. Es tarea corta que da una cifra por presupuesto.

Siguientes, en este orden: la 4 (máquina del tiempo), la 2 (dimensional) y el sello de tiempo (8), que refuerza el paquete en el eje «cuándo».

## 6. Narrativa de aporte (propuesta)

> **Sílice = un presupuesto de cualquier origen (a mano, plano, Excel ajeno o IA) + un auditor determinista que declara cuánto detecta y qué no ve + un paquete firmado y reproducible en el tiempo que un tercero puede verificar sin confiar en quien lo armó.**

Cada pieza por separado tiene antecedentes (IA que propone APU, reajuste con familias BCV, Bs/USD, hash/blockchain en obra, error seeding). Lo que ningún antecedente hallado en estas búsquedas combina es la tercia: **origen abierto + auditor que se autoevalúa + paquete verificable fuera del sistema**. «Reproducible en el tiempo» (idea 4) y «autoevaluación» (idea 6) son los dos añadidos de esta corriente que más cierran el argumento.

## 7. Lo que NO debes prometer

- «Nadie lo ha hecho» o «es único en el mundo»: solo se puede decir «en la búsqueda declarada (consultas del 22-10-2026) no encontré…», y esta búsqueda fue de resúmenes, sin Scopus, Web of Science ni Google Patents directo.
- «Verifica que el presupuesto sea correcto»: la cadena, la firma y el sello prueban integridad, autoría y anterioridad, no que las cifras o las fuentes sean verdaderas.
- «Detecta X % de los errores» sin decir **qué tipos** y **sobre qué banco**; hoy el resultado controlado es 24/24 en tres tipos y 0/24 en cuatro. «Preregistrado» solo si se registra fuera del repositorio.
- «Reajuste legal» o «conforme a la LCP» mientras la fórmula siga sin cotejarse con la Gaceta.
- «Prueba legal» del sello de tiempo o de la firma en Venezuela: no investigué su validez jurídica.
- «Máquina del tiempo» hacia fechas anteriores al primer registro de precios y tasas de la empresa.
- «La IA acierta más cuando varios modelos coinciden» o «la IA declara su confianza»: ni el consenso ni la confianza están construidos, y el consenso no garantiza corrección.
- «Impide que el mismo usuario arme y dictamine»: hoy el sistema solo lo marca (`revisor_armo`).
- Cualquier cifra con datos reales de empresas o libros (nunca se suben; la evidencia debe ser de casos ficticios).

## 8. Qué NO pude verificar

- No abrí ninguna página de producto, patente o artículo salvo la de NeurIPS 2026 (canarios). DimErrors (PDF de Oregon State): «certificate rejected»; Justia (patente 20150254226): 403. Todo lo marcado I viene de resúmenes del buscador.
- No hubo búsqueda directa en Google Patents, GitHub ni Scopus/Web of Science: la herramienta no lo permite. Las patentes mencionadas son de USPTO/Justia y genéricas.
- No probé demos de ningún producto; las ausencias (NE) en OPUS, Neodata, Presto, S10, MaPreX, LuloWin y CoPres pueden desmentirse con su documentación interna.
- No corrí pruebas de Sílice ni el experimento; `resultados_asistente_controlado.json` puede estar desactualizado respecto a las reglas actuales.
- No verifiqué si el catálogo conserva historial completo de listas de precios y tasas (clave para la idea 4), ni cuántos navegadores soportan hoy Ed25519 en WebCrypto (idea 1), ni disponibilidad, costo y validez legal de TSAs (idea 8).
- La fórmula de reajuste y los arts. 133-134 de la LCP siguen sin cotejarse con la Gaceta.
- Los puntajes y las estimaciones S/M/L son mi juicio, no medición.
