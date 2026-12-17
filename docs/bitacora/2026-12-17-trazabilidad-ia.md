# Trazabilidad de la cadena con IA (2026-12-17)

Rama `feature/trazabilidad-ia`, sobre `feature/capacidad-a-carril` (`762cfff4`). Sigue el método de la
[ronda 3](2026-12-09-validacion-ronda-3-trazabilidad.md): cada cláusula del ERS se lleva al código que la cumple y a la prueba que la
fija; donde faltaba prueba se escribió con oráculo literal y se comprobó con una mutación a mano del código de producto, restaurada
después. Ningún archivo de producto cambió (ni `core/`, ni los de `SELLOS`, ni los de `archivos_del_auditor`): solo pruebas y documentos.

## Cifra

`RF_SIN_PRUEBA` (`tests/unit/test_arquitectura.py`) baja de **17 a 2**. Ganan fila en `docs/plan_pruebas.md` §8.0m los quince RF
siguientes, y RF-234 y RF-235 (reservados sin usar) tienen la suya en §8.0l:

- A: RF-226, RF-227, RF-228, RF-229, RF-230, RF-231 y RF-232.
- B: RF-236, RF-237, RF-238, RF-239, RF-241 y RF-242.
- Reservados: RF-234 y RF-235 (§8.0l; el ERS los nombra solo en la línea 1890 y no tienen fila `| RF-N |`).

**Quedan en la lista RF-233 y RF-240**, cada uno por una razón comprobada en el árbol:

- **RF-233** (medición de B): `scripts/medir_sentido.py` solo registra `palabras_clave` en `REVISORES` (el propio docstring dice que el de IA se
  registra «cuando se autorice»), el `manifiesto` de su informe trae solo los cinco SHA-256 del banco y no la lista única del diseño de la
  corrida (modelo, temperatura, razonamiento, huella de `precios_ia.json`) y no hay estabilidad pass^k. Es lo que construye T10 de B.
- **RF-240** (vista previa de B): la ruta `POST /v1/libros/sentido/vista-previa`, `vista_para_sentido`, la lista blanca, el permiso de la
  empresa y el costo estimado están construidos y probados (`tests/unit/test_api_libros_sentido.py::test_la_vista_previa_es_exactamente_lo_que_se_enviaria_y_no_envia_nada`,
  `tests/unit/test_asistente_sentido_privacidad.py`, `frontend-desktop/src/api/sentido.test.ts`), pero ninguna pantalla la usa
  (`vistaPreviaDeSentido` solo está en `api/sentido.ts`): «Ver qué se enviaría» es de T10 de B, en `feature/capacidad-b-t10`. Sin esa
  pantalla la persona no ve el texto que se enviará, que es la cláusula.

Los RNF-31 a RNF-36 no están en el guardia (solo vigila RF), pero el plan los lleva ahora en §9 con sus pruebas y su resultado.

## Qué fija cada prueba nueva y qué la hace caer

Todas pasan en verde con el código de hoy (son pruebas de caracterización de cláusulas que nadie fijaba) y cada una cae con la mutación
que se anota. Los oráculos están escritos a mano en la propia prueba (el orden de capas, los 17 valores de `Causa`, los conteos de filas del
historial, los 20 USD con su cuenta, los estados mínimos del contrato).

| RF | Cláusula | Prueba nueva | Mutación a mano que la rompe |
|---|---|---|---|
| RF-226 | el modelo no ve el catálogo de la carpeta (ni su obra) | `tests/unit/test_api_cotizaciones.py::test_el_modelo_no_ve_el_catalogo_ni_la_obra_de_la_carpeta` | `api/rutas/cotizaciones.py::_documento`: `Documento.de_texto((texto or "") + " MAT-001")`: cae |
| RF-226, RF-229 | sin aceptación no hay fila nueva en `mp_observacion`; rechazar tampoco escribe; aceptar escribe una | `tests/unit/test_api_cotizaciones.py::test_ni_leer_ni_rechazar_escriben_en_el_estudio_y_aceptar_escribe_una_sola_fila` | `aplicacion/cotizaciones.py::rechazar_propuesta` llama además a `registrar_observacion`: cae |
| RF-227 | las capas van en orden y el primer rechazo da la causa (esquema, cita, cifra, moneda, tasa, repetida) | `tests/unit/test_asistente_cotizaciones_validacion.py::test_el_primer_rechazo_manda_las_capas_van_en_orden` (5 casos) y `::test_la_tasa_se_juzga_antes_que_la_repeticion_y_la_repeticion_va_al_final` | `validacion.py::_validar_linea`: la moneda antes que la cifra del precio: cae `[cifra]`; sin la capa de la tasa: cae `[tasa]`; sin el rechazo por línea repetida: cae el segundo |
| RF-227 | el catálogo `Causa` sigue cerrado (13 + `precio_no_positivo`, `moneda_sin_cita`, `moneda_contradice_la_cita`, `linea_repetida`) | `::test_el_catalogo_de_causas_sigue_cerrado_y_suma_las_cuatro_de_las_cotizaciones` | una causa de más, en memoria: `asistente/validacion.py` es de `archivos_del_auditor` y no se tocó en disco; cae con 18 contra 17 |
| RF-227, RF-228 | «$ a BCV del día» es USD, sin tasa declarada y con esa condición | `::test_un_dolar_a_bcv_del_dia_es_usd_sin_tasa_declarada_y_con_la_condicion` y `::test_un_dolar_a_bcv_del_dia_no_admite_ni_bolivares_ni_una_tasa_inventada` (3 casos) | `monedas.py`: `"$": "Bs"`: cae la primera; `_moneda` que siempre acepta: cae el caso de la moneda |
| RF-228 | la tolerancia del 1 % es relativa y simétrica | `tests/unit/test_aplicacion_cotizaciones.py::test_la_tolerancia_del_1_por_ciento_vale_tambien_por_debajo_de_la_tasa_del_bcv` | `aplicacion/cotizaciones.py`: quitar el `abs(...)`: cae `[36,13-True]` |
| RF-229 | cada línea se decide sola, sin «Aceptar todas» | `frontend-desktop/src/paginas/mercado/LeerCotizacion.test.tsx::RF-229: cada línea se decide sola: ni «Aceptar todas» ni nada que decida varias a la vez` | un botón «Aceptar todas» en `LeerCotizacion.tsx`: cae |
| RF-231 | las sesiones de A (`proyecto=""`) y de B (`libro:<sha>`) no entran en `anexos/ia.json` | `tests/unit/test_asistente_registro.py::test_las_sesiones_de_cotizaciones_y_de_sentido_no_entran_en_el_anexo_del_paquete` | `asistente/registro.py::anexo_ia` sin el filtro de `version_guardada`: cae (el anexo del proyecto vacío trae la sesión) |
| RF-232 | hasta firmar la §7.1 no hay veredicto | `tests/unit/test_extractor_ia.py::test_el_informe_no_trae_veredicto_porque_la_7_1_del_protocolo_aun_no_esta_firmada` | `scripts/medir_cotizaciones.py::_carga_ia` con la clave `"veredicto"`: cae |
| RNF-32 | el tope de la corrida es de 20 USD para A y B juntas (sin decirlo) | `tests/unit/test_medicion_corrida.py::test_sin_decirlo_el_tope_de_la_corrida_es_de_20_usd_para_a_y_b_juntas` (cuenta a mano: (19.999.000 + 1.000) / 10⁶ = 20; una ficha más pasa) | `scripts/medicion_ia/corrida.py`: `TOPE_DE_LA_CORRIDA = Decimal(25)`: cae (`DID NOT RAISE`) |
| RF-236 | contrato de las cuatro rutas (ADR 18), ninguna para el APU por hoja; lo que decide la persona es `aceptada` o `rechazada` | `tests/unit/test_openapi.py::test_el_contrato_del_sentido` | `docs/api.json`: `"editada"` en el enum de `DecisionDeSentido`: cae; quitar el 409 de la decisión: cae |
| RF-236 | corre solo cuando la persona lo pide | `frontend-desktop/src/visor/ListaSentido.test.tsx::RF-236: no revisa nada hasta que la persona lo pide: ni al abrir ni mientras mira el apartado` | `useEffect(() => { void revisar(); }, [])` en `ListaSentido.tsx`: cae |
| RF-238, RF-241 | la respuesta entera de la auditoría, la fila del historial y el `.xlsx` devuelto no cambian por revisar (el historial pasa de 1 a 2 filas solo por la segunda auditoría) | `tests/unit/test_api_libros_sentido.py::test_la_revision_no_toca_la_auditoria_entera_ni_el_historial_ni_el_libro_devuelto` | `libros_sentido.py::revisar` inserta una fila en `auditoria_libro`: cae (`2 == 1`) |
| RF-238 | el PDF de hallazgos se pide solo con el libro y la fecha: ningún aviso «S» viaja | `frontend-desktop/src/visor/Visor.test.tsx::RF-238: con avisos «S» en pantalla, «Descargar PDF» pide el informe solo con el libro y la fecha: ningún aviso viaja` | `Visor.tsx::cuerpoDeLibro` agrega un campo `sentido`: cae |
| RF-241 | sin IA, revisar y la vista previa dan 409 con el mismo motivo en palabras de la persona | `tests/unit/test_api_libros_sentido.py::test_sin_disponibilidad_el_409_dice_siempre_el_mismo_motivo_en_palabras_de_la_persona` | `_proveedor_disponible`: 409 con otro texto: cae |
| RF-241 | la IA que cae a medias devuelve el aviso válido que llegó, la cuenta de rechazados y `error_de_proveedor`, y la auditoría queda igual | `::test_si_el_proveedor_cae_a_medias_llegan_los_avisos_validos_y_el_motivo_del_fin` | `revisar` devuelve avisos solo si el fin fue `terminar`: cae |
| RNF-36 | B no escribe otro lector de cifras: A y B usan el mismo `cifras_en`, cada una con su vía del punto | `tests/unit/test_aplicacion_cifras.py::test_a_y_b_leen_las_cifras_citadas_con_la_misma_funcion_y_cada_una_con_su_via_del_punto` | `asistente/sentido/validacion.py` con un `cifras_en` propio: cae (`is cifras_en`) |

## El resto de las cláusulas: la prueba que ya las fijaba

Las demás cláusulas ya tenían prueba y no se tocaron ni se mutaron; el plan (§8.0m y §9) las cita con su nombre real, y las 212 citas de
las secciones nuevas se comprobaron una por una contra el árbol (cada `def` de Python existe; cada título de Vitest está en su archivo).
Lo que se revisó leyendo el cuerpo de la prueba y no solo su nombre: el volcado exacto de la lectura buena y de cada guion hostil
(`test_asistente_cotizaciones_servicio.py`), la frontera 1 % de la tasa (36,865 pasa y 36,87 avisa), los 4.096/90 s/0,10 USD/5 USD/10 MB/5
páginas/20.000 caracteres/60 líneas de A, los topes de B (2 turnos, 3 rechazos, 300 partidas, 100 avisos, 16.384 por turno), el costo por
libro con su cuenta a mano (0,0134 y 0,004) y el techo de un peldaño 1 de 30 llamadas y 1 USD.

## Hallazgos (no se corrigieron: el lote es solo de pruebas y documentos)

1. **RF-233 y RF-240 siguen sin cumplirse del todo** (arriba): la medición de B y la pantalla de la vista previa son de T10. Quedan en la
   lista y cada una gana su fila al construirse.
2. **RNF-31: el ERS dice `sin_clave` y el producto da `no_autorizado`.** Con D2 = «No» la nube se niega antes de mirar la clave
   (`asistente/cotizaciones/disponibilidad.py`, docstring: «`sin_clave` no se produce con D2 = "No"... se agrega cuando D2 cambie»). Es
   deliberado y está escrito en el módulo, pero el ERS no lo recoge: enmendar RNF-31 o agregar la categoría cuando D2 cambie.
3. **RNF-34: las 16.384 fichas de salida de B no llegan al proveedor.** Entran en la cota del costo (`asistente/sentido/revisor.py:396`),
   pero `ProveedorIA.turno(sistema, mensajes, herramientas)` no recibe un tope de salida y el adaptador de Gemini fija `maxOutputTokens` con
   `TOPES.fichas_de_salida` de A (4.096; `asistente/proveedores/gemini.py:205`). Con Gemini, una revisión de B se cortaría a 4.096 y no a 16.384; la cota del costo, calculada con 16.384, sobreestima, así que no hay riesgo
   de gasto, pero el ERS promete otro corte. A confirmar en T10, que toca el adaptador para B.
4. **ADR 18 a medias en las rutas de B.** `POST /v1/libros/sentido` y `POST /v1/libros/sentido/vista-previa` responden 409 (sin
   disponibilidad) y 415 (no es `.xlsx`) y la prueba de comportamiento lo comprueba, pero `docs/api.json` solo documenta 201/200, 422 y
   503. La prueba de contrato nueva fija como mínimo lo que el ERS promete y no cristaliza la omisión; documentar el 409 y el 415 es un cambio
   de `responses=` en `api/rutas/libros_sentido.py`.
5. **El ERS cita pruebas que no estaban.** RF-236 nombra `tests/unit/test_openapi.py (existe)` y esa suite no tenía ninguna prueba de
   contrato de B (la de A sí); la creó este lote. RF-238 nombra `frontend-desktop/src/visor/ListaSentido.test.tsx` para «el conteo
   "Hallazgos (n)" no cambia» y esa prueba vive en `frontend-desktop/src/visor/Visor.test.tsx` (el apartado está montado en el panel del visor).
   Conviene corregir la cita del ERS.
6. **RF-226: «las cifras van con coma decimal».** La API entrega los precios como texto con punto de máquina (`"10.00"`; los lee
   `decimal_de_maquina`), y la coma está en la instrucción al modelo («con coma decimal y punto de miles», regla 3 de `instrucciones.txt`), en la
   pantalla (es-VE: `LeerCotizacion.test.tsx`, «lo leído en es-VE») y en lo que la persona escribe al aceptar. La redacción del ERS es ambigua;
   la conducta es la de NORMAS (coma para la persona, punto solo en el cable).
7. **Circularidad leve, acotada.** `test_la_vista_previa_es_exactamente_lo_que_se_enviaria_y_no_envia_nada` calcula su `costo_estimado` con
   `fichas_de_entrada_cota` y `Tarifa.cota`, las mismas funciones del producto: fija la composición (qué texto y qué tope de salida se
   pasan), no la fórmula, que tiene su oráculo a mano en `test_medicion_corrida.py::test_la_cota_de_la_corrida_es_la_del_diseno_a_mano`.
   Igual, la prueba nueva del 409 compara contra la constante `NO_CONECTADA`/`APAGADO` del producto: el «mensaje fijo» queda fijado por
   identidad con `disponible`, no por su texto literal (que el ERS no da).
8. **Huecos que se dejaron como están.** (a) RF-231 pide `CapacidadIA` «definida una sola vez»: es cierto (una sola `class CapacidadIA`
   en el árbol, verificado con una búsqueda) pero no hay prueba que lo fije. (b) RF-241 dice que la línea base por palabras clave no entra al
   producto: `REVISORES` vive en `scripts/` y la guardia del transporte (`test_arquitectura_asistente.py`) impide que el producto tome algo de ahí,
   pero ninguna prueba nombra a `palabras_clave`. (c) RF-229 condiciona la ampliación de la guardia de capas a la ratificación de RP9-3: una
   decisión, no una prueba. (d) RF-232: el sellado de los SHA-256 y de la etiqueta, la corrida oficial única (T12 de A) y la firma de la §7.1
   son actos del protocolo; no se automatizan.
9. **Fragilidad vista.** Varios archivos de producto de la cadena tienen fin de línea CRLF en el árbol de trabajo (índice en LF) y las
   mutaciones a mano deben respetarlo (el ancla de una mutación de varias líneas no coincide si se escribe con LF). No es un defecto de las
   pruebas.

## Comprobación

`uv run ruff check .`: limpio. `uv run pytest -W error -q` de los archivos tocados y de `tests/unit/test_arquitectura.py`; `npx vitest run` de
`LeerCotizacion.test.tsx`, `ListaSentido.test.tsx` y `Visor.test.tsx`; `uv run python scripts/meta_datos.py`. La salida literal va en el informe de entrega.
