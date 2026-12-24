# 2026-12-24: los arreglos de las revisiones de la cadena de la medición

Rama `fix/revisiones-cadena`, sobre `feature/plazo-300` (`c2193ce1`). Corrige los hallazgos de tres revisiones
independientes: la de #252 (Helium) y #253 (arreglos del peldaño 1), R1 a R5; la de #254 (F12, métricas de A), F1 a
F7; y la de `feature/plazo-300`, P1 a P5. Va antes del sello del 2027-01-08: cambia `sha256_metrica` (la huella de
`scripts/medir_cotizaciones.py`) y el sello de A y de B (`sha256_adaptador`), que después del sello serían una
desviación del protocolo.

No se tocó ningún archivo de `archivos_del_auditor` (`asistente/experimento/protocolo.json`), ni
`asistente/experimento/congelado.json`, ni los `SELLOS` de `tests/unit/test_sellos_de_reglas.py`, ni `core/`: cada
commit se cruzó con esa lista antes de hacerse. Todo con casos construidos y sin red.

## De la revisión de #252 y #253

| Hallazgo | Qué cambió | Qué lo fija |
|---|---|---|
| R1 (Media) | `asistente/esquema_gemini.py` entra en `_ADAPTADOR_DE_A` y `_ADAPTADOR_DE_B` de `scripts/medicion_ia/manifiesto.py` (y por eso en `ARCHIVOS_DE_A`, que usa el repositorio de mentira de la integración); docstring al día | `test_cambiar_un_archivo_del_repositorio_cambia_su_huella_y_el_global[asistente/esquema_gemini.py-…]` (A) y `test_r1_cambiar_el_esquema_de_gemini_cambia_el_sello_de_b` (B), más las listas exactas del adaptador en las dos pruebas del manifiesto. Rojo visto: 5 pruebas |
| R2 (Media, documentación) | La fila «Modelo de la corrida oficial» de `docs/ERS.md` lleva la enmienda del 2026-12-21 (Gemini Helium), con enlace a `docs/bitacora/2026-12-21-modelo-helium.md` | — |
| R3 (Menor) | Adenda fechada al acta `docs/bitacora/2026-12-23-recongelado-helium-y-f9.md`: los topes van escritos en la `description`; la validación los sigue rechazando; el congelado no cambia | — |
| R4 (Menor, pruebas) | El oráculo escrito a mano de `test_gemini_recibe_el_esquema_sin_topes_y_con_cada_tope_escrito` suma una definición de `$defs` llamada `pattern` | Con `"$defs"` fuera de `_MAPAS_DE_ESQUEMAS`, la prueba falla (visto); con el código, pasa. El código ya hacía lo correcto |
| R5 (Nota) | `docs/guias/peldano-1.md`: cada intento nuevo en una carpeta nueva que no exista (`peldano-1e`); para reanudar, la misma | — |

## De la revisión de #254

| Hallazgo | Qué cambió (`scripts/medir_cotizaciones.py`) | Qué lo fija |
|---|---|---|
| F1 (Media) | `metricas_por_linea_por_formato`; en el JSON de la regla y en cada corrida de la IA, `lineas_por_formato` y `lineas_solo_texto`; en el de la IA, `estabilidad_pass_k_por_formato` | `test_f1_las_metricas_por_linea_se_desglosan_por_formato`, `test_f1_el_json_de_la_regla_desglosa_…` (banco de mentira con texto, pdf y png), `test_f1_la_estabilidad_pass_k_se_desglosa_por_formato` y el desglose de cada corrida en `test_f12_…`. Mutantes que mueren: pass^k por formato vacía; `lineas_solo_texto` con todo el banco |
| F2 (Media) | `_proporcion` trae `intervalo_wilson_95` (nulo con n = 0) | `test_f2_omitidas_e_inventadas_traen_su_intervalo_de_wilson` (valores calculados aparte con la fórmula de Wilson: 2 de 7 da [0,0822; 0,6411] y 1 de 6, [0,0301; 0,5635]) y las fronteras. Mutante: intervalo siempre nulo |
| F3 (Media, pruebas) | `DETALLE` suma una línea con solo la tasa mal y otra con solo el precio mal; cuentas a mano: 2 completas de 7, 2 omitidas de 7, 1 inventada de 6 | Mutante `all(ln[c] for c in CRITICOS[:2])`: muere |
| F4 (Media, pruebas) | Oráculo cruzado en `test_f4_las_discordancias_cuadran_con_la_ia_y_con_la_regla_sobre_las_mismas_lineas`: «ambos + solo IA» son los aciertos de la IA en la corrida; «ambos + solo regla», los del JSON de la regla medido aparte, sobre los mismos ids; igual solo en texto. El JSON de la regla, con un extractor de mentira sobre un banco de mentira, con sus métricas fijadas a mano | Mutantes: la regla «todo mal» en `_carga_ia`; `por_campo_por_formato([])` y `metricas_por_linea([])` en el JSON de la regla. Los tres mueren |
| F5 (Baja, pruebas) | Una PNG en la prueba de discordancias; las cadenas con coma decimal («28,6 %», «16,7 %», «100,0 %»); el intervalo de la línea completa con n > 0; la línea del resumen con omitidas e inventadas por corrida; las fronteras «la IA no propone nada» y «todo inventado» | Mutantes: «solo texto» que excluye solo el PDF; intervalo nulo; proporción con texto falso; resumen sin omitidas. Los cuatro mueren |
| F6 (Baja) | `_una_corrida_ia` usa `una["por_linea"]` en vez de volver a llamar a `aciertos_por_linea`; adenda en `docs/bitacora/2026-12-21-f12-metricas-de-a.md` | Refactorización: las pruebas de `test_extractor_ia.py` siguen iguales y en verde |
| F7 (Baja) | Ver la decisión de abajo | `test_f7_una_lectura_que_no_queda_completa_no_suma_lineas_propuestas`. Rojo visto: 14 == 0. Mutante: `lineas_propuestas` con otra cuenta; muere |

Los 12 mutantes de F1 a F7 se corrieron con un guion del scratchpad (`mutantes.py`), que aplica cada uno, corre
`test_metricas_de_a.py`, `test_extractor_ia.py` y `test_linea_base_cotizaciones.py` y restaura el archivo. Mueren los 12.

### F7: la decisión y su fundamento

**Qué pasaba.** `ExtractorIA` devuelve cero líneas si la lectura no queda `completa`, pero
`DetalleDeLectura.propuestas` contaba `len(resultado.propuestas)`, y `corrida["lineas_propuestas"]` sumaba ese
conteo. Con propuestas parciales (el tipo `ResultadoLectura` las admite con cualquier estado), el total de la corrida no
coincidía con `lineas_inventadas.total`, que suma las líneas de cada cotización que entraron al emparejamiento.

**La decisión.** `lineas_propuestas` de la corrida es la suma de las líneas que entraron al emparejamiento (la de cada
cotización, `len(extraccion.lineas)`), el mismo denominador de las inventadas. Una lectura que no queda completa no
propone ninguna línea, y sus líneas de la verdad cuentan como omitidas. Se quitó `DetalleDeLectura.propuestas`: ya no
tenía uso, y era la segunda cuenta que permitía el desacuerdo.

**El fundamento en el protocolo** (`docs/tesis/2026-11-29-protocolo-evaluacion-ia.md`, §3.5): «Líneas omitidas: líneas
de la verdad sin pareja aceptada / líneas de la verdad. Una propuesta rechazada por el validador de la cita no entra al
emparejamiento: su línea cuenta como omitida»; «Líneas inventadas: líneas propuestas sin pareja en la verdad / líneas
propuestas». Lo que el producto no le da a la persona para aceptar (una lectura incompleta o fallida: «teclee la
cotización») no es una línea propuesta.

**La prueba.** Envuelve el servicio real de lectura (`leer_cotizacion`) para que su resultado pase a
`limite_de_salida` con sus propuestas intactas, sobre la grabación de prueba de `test_extractor_ia.py`. Con el código de
antes, la corrida 1 contaba 14 propuestas; ahora, 0, igual a `lineas_inventadas.total`, con 15 de 15 omitidas.

## De la revisión de plazo-300

### La decisión (del orquestador, 2026-12-24) y su fundamento

Eugenio dijo el 2026-12-23 «espere 300 segundos», y la medición aplica los topes del producto. El producto corta cada
petición a Gemini a los 90 s: `TransporteHTTP` espera `TOPES.segundos` por omisión, en A y en cada turno de B
(`asistente/proveedores/gemini.py`). Por eso **cuenta como `fallida` por `tope_de_tiempo` toda petición que el producto
habría cortado a los 90 s**: la respuesta que llega con 90 s o más (ya era así en A), el corte del transporte a los
300 s y el error de Google que llega con 90 s o más. **Esas no se repiten a las 24 h.** La repetición de F7 b queda para
las fallas técnicas que llegan antes de los 90 s (un 503 rápido, la red). En B vale lo mismo por turno, y los 120 s por
revisión de RNF-34 siguen decidiendo el turno de corrección. Eugenio puede revertirla.

La regla vive en un solo sitio: `cortadas(latencias)` y `CORTE_DEL_PRODUCTO` (`= TOPES.segundos`) en
`scripts/medicion_ia/capa_gratuita.py`. La usan la corrida (no repite), la ronda de B, la medición de A y la cuenta del
progreso.

### Lo que cambió

| Hallazgo | Qué cambió | Qué lo fija |
|---|---|---|
| P1 (Media) | La `falla` del archivo de envíos lleva `recibida` (`ClienteUnoPorUno._enviar`), y `latencias_de_google` mide también las fallas (gana el último evento de una clave). `Corrida` recibe `cerradas`: esas claves no quedan pendientes ni cuentan como falla del día. `ProveedorGrabado` recibe `cortadas`: su turno adelanta el reloj lo que tardó Google y termina en `PeticionCortada`, sin quedar pendiente. En A se le dan solo las cortadas sin respuesta (la respuesta de 90 s o más ya la corta el servicio de lectura, que la registra); en B, todas (el revisor no corta por turno). `RondaDeSentido.cortadas` dice qué revisiones tuvieron un turno cortado. El progreso dice cuántas de A se cortaron y no las cuenta como repetidas | `test_p1_en_a_la_falla_de_90_segundos_o_mas_…` (corte a los 300 s, 503 a los 95 s y a los 90 s), `test_p1_en_a_la_falla_de_menos_de_90_segundos_…` (2 y 89,75 s: se repite), `test_p1_en_b_el_corte_a_los_300_segundos_…`, `test_p1_en_b_la_falla_rapida_…` y `test_p1_la_cortada_no_se_anuncia_como_falla_que_se_repite` |
| P2 (Media) | `medir` sale con 2 («No se midió nada») si alguna respuesta no tiene su hora de llegada. La huella SHA-256 de `uno_por_uno.jsonl` (con LF, `huella_lf`) va en `informe.md` y en el `manifiesto` de los dos JSON de la IA (`sha256_envios`) | `test_p2_sin_el_archivo_de_envios_no_se_mide`, `test_p2_sin_las_latencias_de_b_tampoco_se_mide` y `test_p2_la_huella_del_archivo_de_envios_va_al_informe_y_a_los_json` |
| P3 (Baja) | La cuenta de B dice cuántas revisiones pasaron un tope del producto: un turno de 90 s o más o 120 s o más de revisión, aunque termine bien (lo completó M1 de la segunda vuelta: en la primera solo contaba el motivo `tope_de_tiempo`) («Pasaron un tope del producto (un turno de 90 s o más, o 120 s por revisión)»; en el JSON, `segundos_por_turno: 90`). Ajustada la enmienda del diseño de la corrida | `test_p3_tres_revisiones_de_200_segundos_sin_rechazos_pasaron_el_tope` (antes daba 0) |
| P4 (Baja, pruebas) | La prueba del tope de B afirma, con el turno 1 de 90 s, que `progreso.md` dice «por enviar ahora: 0; turnos de corrección que pueden venir: 0». Con la decisión, su frontera pasa de 120 a 90 s (120 s ya no se alcanza con un solo turno: a los 90 s el producto lo corta) | Mutante «la cuenta sin latencias» en `_cuenta`: muere |
| P5 | Adenda en `docs/bitacora/2026-12-23-plazo-300.md`: lo que quedaba por decidir sobre el corte de B ya está decidido | — |

La nota de RNF-32 (`docs/ERS.md`) dice ahora que la latencia de todas queda anotada, también la de una falla, y lleva
la precisión del 2026-12-24.

**Lo que no se hizo como decía el encargo.** El encargo proponía anotar la duración de cada falla en
`errores_de_google.jsonl` (`Envio`). Se anotó en el evento `falla` de `uno_por_uno.jsonl`, que es de donde
`latencias_de_google` ya leía la de las respuestas (F10): una sola fuente para la latencia de cada petición, con la
misma regla `recibida - enviada`. `errores_de_google.jsonl` sigue siendo el registro de lo que dijo Google.

Los 13 mutantes de P1 a P4 se corrieron igual (`mutantes_p.py` del scratchpad, sobre `tests/unit/test_peldano_3.py`)
y mueren todos: la cuenta del progreso sin latencias (P4, el que sobrevivía); la falla sin hora de llegada; las
latencias solo de respuestas; la corrida que repite las cortadas; el corte con `>` en vez de `>=`; B sin cortadas; A
sin cortadas al medir; el `recogido` que cuenta la cortada como falla del día; las repetidas que la cuentan; `medir`
sin la comprobación de P2; el informe y los JSON sin la huella. `test_p1_la_cortada_no_se_anuncia_como_falla_que_se_repite`
se escribió después del código, para el mutante del `recogido`; se vio morir el mutante con ella.

La suite completa vio una prueba vieja que fijaba la regla de antes: `test_f10_la_respuesta_guarda_cuando_se_recibio`
afirmaba que una falla no lleva `recibida`. Ahora afirma sus 7,5 s, y `tests/unit/test_medicion_latencia.py` suma la
latencia de una falla con hora (gana el último evento de la clave) y la frontera de `cortadas` (90,0 s se corta; 89,75 s
no).

## Comprobación

- `uv run ruff check .`: «All checks passed!».
- `uv run python -m mypy` (configuración del repositorio): «Success: no issues found in 336 source files».
- `uv run python scripts/meta_datos.py`: «RESULTADO: 4/4 metas OK».
- `uv run pytest -W error -q -n auto --dist loadfile`, una vez al final con todo junto: 19.057 pasan y 1 falla,
  `tests/unit/test_api_hoja_versiones.py::test_dos_peticiones_a_la_vez_obtienen_codigos_distintos_y_la_cadena_queda_sana[retirar]`
  (503 en vez de 200 en dos peticiones simultáneas: carga del equipo, fuera de lo tocado). Sola,
  `tests/unit/test_api_hoja_versiones.py` da «64 passed». La corrida anterior de la suite (antes del arreglo de
  `test_f10_…`) también vio caer `test_arranque_real`, una de las inestables conocidas, que sola pasa.
- Cada commit se cruzó con los 72 `archivos_del_auditor`, `congelado.json`, `test_sellos_de_reglas.py` y `core/`: ningún
  cruce.

## Segunda vuelta: la revisión independiente de #261 (APROBADO CON OBSERVACIONES)

| Hallazgo | Qué cambió | Qué lo fija (mutante que muere) |
|---|---|---|
| M1 (Media) | `ronda_de_sentido` anota el reloj del `ProveedorGrabado` antes de cada revisión; `RondaDeSentido.pasaron_un_tope` (antes `cortadas`) lleva las revisiones con un turno cortado o de `topes.segundos` o más, aunque terminen bien. `medir_sentido` solo cuenta esa pertenencia. Enmienda del diseño de la corrida corregida | `test_b_no_pide_el_turno_2_…` con 89,75 s (179,5 s de revisión: cuenta), 60 s (120 s: cuenta) y 59,75 s (119,5 s: no). Mueren: sin los 120 s; `>` en vez de `>=`; sin el turno cortado |
| M2 (Media, regresión de `51dae18d`) | Progreso e informe cuentan las repetidas con `fallas_con_hora` del diario (`_fallas_tecnicas`), no filtrando por clave | `test_m2_la_repetida_que_despues_se_corto_sigue_contando_como_repetida` (503 a los 2,5 s, repetido al día siguiente: 95 s o corte a los 300 s): 1 repetida. Mueren: repetidas en cero; informe sin repetidas |
| M3 (Media, documento) | Enmienda fechada a la §3.6 del protocolo, marcada PENDIENTE DE RATIFICACIÓN DE EUGENIO, debajo del texto original, con el fundamento; la remisión del diseño de la corrida apunta a ella | — |
| B1 (Baja) | El 429 ya no deja la petición «en vuelo». `reenviadas_tras_quedar_en_vuelo` da las claves que volvieron a salir sin respuesta, falla ni 429 anotados; `progreso.md` las cuenta con nombre y clave, y el informe tiene «Lo reenviado tras quedar en vuelo». La guía y la nota de RNF-32 lo anotan como límite | `test_b1_la_peticion_que_quedo_en_vuelo_…` (un `BaseException` a mitad, como un Ctrl+C) y `test_b1_sin_peticiones_en_vuelo_el_informe_lo_dice`. Mueren: sin contar; progreso sin la línea; informe sin la sección |
| B2 (Baja) | `docs/guias/peldano-3.md`: la falla rápida se repite al día siguiente; la de 90 s o más no. Y el equipo no se debe suspender durante la corrida (configuración de energía), por B1 | — |
| Nota: «N cortadas» | Una línea propia del progreso cuenta toda petición cortada: las de A (también la respuesta de 90 s o más) y los turnos de B | `test_p1_la_cortada_no_se_anuncia_…` y `test_medir_cuenta_como_fallida_…[90.0-3]` (3 de A y 3 de B). Mueren: B en cero; A sin las respondidas |
| Nota: el 429 | El 429 anota un evento `cupo` con `recibida` (no es un resultado: la petición sigue por enviar); `latencias_de_google` lo lee y `cortadas()` le aplica los 90 s. La nota de RNF-32 dice que la latencia de todas queda anotada, salvo la de una petición que quedó en vuelo | `test_nota_un_429_de_90_segundos_o_mas_…` y la prueba unitaria de `cupo` y reenviadas. Mueren: 429 sin `cupo`; latencias sin `cupo` |

El 429 no se anotó como `falla`, como sugería la revisión: una `falla` es un resultado de la corrida (se graba y cuenta
para las 2 rondas de F7 b), y un 429 rápido es el cupo de Google, no una falla de la petición. Con el evento `cupo` el
429 tiene su hora y la regla de los 90 s, y el 429 rápido sigue esperando el cupo como antes.

Los mutantes de esta vuelta están en `mutantes_r2.py` del scratchpad (sobre `test_peldano_3.py` y
`test_medicion_latencia.py`).

Comprobación de la segunda vuelta, al final y con todo junto: `uv run ruff check .` da «All checks passed!»;
`uv run python -m mypy` da «Success: no issues found in 336 source files»; `uv run python scripts/meta_datos.py` da
«RESULTADO: 4/4 metas OK»; `uv run pytest -W error -q -n auto --dist loadfile` termina en «[100%]» sin ninguna falla:
19.066 pasan (el `addopts -q` del repositorio suprime la línea de conteo; se contaron los puntos de progreso).

## Tercera vuelta: la revisión de 07de7957..2fb8825f (APROBADO CON OBSERVACIONES)

| Hallazgo | Qué cambió | Qué lo fija (mutante que muere) |
|---|---|---|
| N1 (Baja) | `ClienteUnoPorUno` anota un evento `rechazo` (con `recibida`, el código y el aviso) antes de lanzar un 400, 401 o 403. Cierra la petición para `reenviadas_tras_quedar_en_vuelo` (`_CIERRAN_LA_PETICION`) y para el aviso de `crear` (junto al `cupo`), pero no entra en `_CON_HORA_DE_LLEGADA` | `test_n1_un_rechazo_400_o_403_…` (403 y 400, a los 2,5 y a los 95 s, reanudando) y la unitaria del `rechazo`. Mueren: sin evento `rechazo`; el `rechazo` mide a Google; el `rechazo` no cierra; `crear` avisa de petición en vuelo |
| N2 (Baja) | `docs/guias/peldano-3.md`: si se apaga el equipo o se cierra la ventana, la petición se reenvía; si se suspende, puede quedar fallida por el tope de tiempo y no se repite | — |
| N3 (Baja) | La enmienda de la §3.6 describe la conducta exacta: la falla técnica de menos de 90 s se repite una sola vez, no antes de 24 h, y si vuelve a fallar se detiene toda la corrida; el 429 rápido espera cupo y no cuenta como repetición; el 400, 401 o 403 detiene la corrida y al reanudar no cuenta como tope ni repetición; la suspensión del equipo. Sigue marcada PENDIENTE DE RATIFICACIÓN DE EUGENIO | — |

**La decisión de N1.** Un 400, 401 o 403 es un rechazo por la clave o por el contrato de la petición: un problema de
configuración, no una medida del modelo, y por eso detiene la corrida (`Corrida`, «un 400, 401 o 403 detiene la
corrida de una vez»). Su hora se anota para cerrar la petición, pero no cuenta como latencia: un 403 que llega con 95 s
no queda `fallida` por `tope_de_tiempo`. Al reanudar, la petición se envía de nuevo, como cualquier pendiente, y no
figura como «reenviada tras quedar en vuelo». El código de antes no hacía otra cosa por un motivo del protocolo:
simplemente no anotaba nada, y la §3.6 no habla de estos errores (la enmienda ahora sí).

Los mutantes de esta vuelta están en `mutantes_r3.py` del scratchpad. `test_n1_…` también afirma que al reanudar no
sale el aviso de petición en vuelo; esa línea se escribió después del código, para el cuarto mutante.

Comprobación de la tercera vuelta. A la vez, en procesos separados: `uv run ruff check .` da «All checks passed!»;
`uv run python -m mypy`, «Success: no issues found in 336 source files»; y las pruebas dirigidas (`test_peldano_3`,
`test_medicion_latencia`, `test_capa_gratuita`, `test_cliente_uno_por_uno`, `test_medicion_corrida` y
`test_proveedor_gemini`), «283 passed». Después, la suite completa una vez (`uv run pytest -W error -q -n auto --dist
loadfile`): pasan 19.070 y falla 1, `tests/unit/test_api_hoja_guardado.py::test_dos_personas_que_confirman_a_la_vez_obtienen_codigos_distintos`
(`[503, 200] == [200, 200]`: dos peticiones simultáneas bajo carga, una de las inestables conocidas, fuera de lo tocado).
Sola, `tests/unit/test_api_hoja_guardado.py` da «61 passed».
