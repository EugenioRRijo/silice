# Validación, ronda 3, lote 7: huecos de pytest (2026-12-09)

Rama `feature/validacion-huecos-python`, desde main 59ad9d48. Cierra 21 de las 24 cláusulas que la sección «Huecos» de
[la ronda 2](2026-12-07-validacion-ronda-2.md) dejó sin prueba automática en Python. Las otras tres (RF-187, RF-188 y
RF-201) son del front y no entran en este lote. Este lote solo añade pruebas y documentación: ningún archivo de
producto, `core/`, `SELLOS` ni `RF_SIN_PRUEBA` cambió.

Cada fila de `docs/plan_pruebas.md` §8.0k de estos 21 RF cita ahora sus pruebas nuevas y conserva «Sin prueba automática»
solo donde queda algo (RF-107, RF-181, RF-184, RF-209).

## Pruebas por cláusula

| RF | Cláusula | Prueba o hallazgo |
|---|---|---|
| 107 | Calcado celda a celda de PORTADA, MEDICIONES, INSUMOS y PRESUPUESTO | `tests/unit/test_huecos_rf_libro_devuelto.py::test_cada_celda_del_origen_esta_en_la_misma_posicion_con_su_valor_y_su_estilo` (4 hojas; estilo entero: fuente, tamaño, negrita, cursiva, color, relleno, alineación horizontal, ajuste, los cuatro bordes y formato; también las celdas en blanco con relleno o borde), `::test_las_combinadas_y_el_alto_de_fila_de_la_hoja_calcada_son_los_del_origen`, `::test_los_anchos_de_columna_son_los_del_origen`, `::test_ejemplos_a_mano_de_posicion_estilo_y_valor`. Queda: imágenes, validaciones, formatos condicionales y paneles en la devolución completa (el libro de prueba no los trae; el nivel de `copiar_hoja` ya tiene prueba) |
| 108 | Sección «REGLAS EVALUADAS» de AUDITORÍA | `tests/unit/test_huecos_rf_libro_devuelto.py::test_reglas_evaluadas_se_escriben_con_codigo_regla_y_conteo_de_hallazgos`, `::test_sin_reglas_evaluadas_la_seccion_dice_raya` |
| 167 | Autocompletado de partida, serie y versión; fuentes MaPreX y lista de la versión | `tests/unit/test_huecos_rf_consulta.py::test_cada_tabla_dice_su_fuente_con_el_texto_exacto`, `::test_el_codigo_de_partida_se_ofrece_con_su_etiqueta_descripcion_y_unidad`, `::test_el_precio_de_la_tasa_se_lee_con_coma_decimal`. **La nota «se comprueba a mano» estaba desactualizada**: serie, versión, MaPreX, lista de la versión y el código de Componer ya tenían prueba (se citan ahora en la fila) |
| 177 | Hoja de APU sin renglón en el presupuesto (AH7) | `tests/unit/test_huecos_rf_fusion_apu_por_hoja.py::test_una_hoja_de_apu_sin_renglon_se_avisa_en_la_celda_de_su_numero`, `::test_con_todos_los_renglones_ninguna_hoja_de_apu_queda_sin_renglon` |
| 178 | «Nada se guarda» en `apu-por-hoja` | `tests/unit/test_huecos_rf_api_libros.py::test_apu_por_hoja_no_deja_nada_en_la_base_ni_en_la_carpeta_de_datos`, `::test_apu_por_hoja_que_se_rechaza_tampoco_guarda_nada`, (con clave de API y con sesión de navegador), con los contrastes `::test_contraste_auditar_un_libro_de_la_empresa_si_deja_una_fila_en_el_historial`, `::test_contraste_la_clave_si_deja_su_evento_y_el_volcado_lo_ve_si_no_se_descuenta`, `::test_contraste_un_evento_de_otro_tipo_si_se_ve_aunque_se_descuente_lo_de_la_clave` y `::test_contraste_un_archivo_nuevo_en_la_carpeta_de_datos_si_lo_ve_el_arbol` |
| 181 | Consola minimizada con el código visible; sin procesos huérfanos | `tests/unit/test_huecos_rf_ventana_y_lanzador.py::test_el_acceso_que_arranca_y_el_que_detiene_dejan_la_consola_minimizada` (`silice.iss`), `::test_la_consola_dice_el_codigo_y_su_archivo_antes_de_decir_que_silice_esta_en_marcha`, `::test_al_cerrar_la_ventana_el_proceso_hijo_real_termina_y_el_estado_se_borra`, `::test_con_ctrl_c_el_proceso_hijo_real_tambien_termina`, `::test_sin_ventana_el_ctrl_c_de_la_consola_termina_el_hijo_real` (procesos hijos reales). Queda para V5: el evento de cierre de la consola de Windows y el Administrador de tareas |
| 184 | Misma CSP en la ventana que en el navegador | `tests/unit/test_huecos_rf_ventana_y_lanzador.py::test_la_ventana_y_el_navegador_abren_la_misma_url`, `::test_la_ventana_carga_la_url_del_servidor_y_no_pone_html_propio`, `::test_el_servidor_manda_la_misma_csp_a_webview2_que_a_cualquier_navegador`. Queda: lo que WebView2 hace con la cabecera (humo V4, pendiente) |
| 191 | Tramo guardado de antes sin `suministro`; columna vacía = «no» | `tests/unit/test_huecos_rf_vial.py::test_un_tramo_guardado_de_antes_sin_la_clave_suministro_se_lee_como_no`, `::test_un_tramo_guardado_con_suministro_conserva_la_clave_y_se_lee_como_si`, `::test_la_columna_suministro_vacia_es_no_y_el_csv_de_antes_se_lee_igual`, `::test_con_la_columna_vacia_el_riego_sigue_exigiendo_la_dosis`. Nota: la lectura de lo guardado vive en `aplicacion/vial.py` (`_capas_de_texto`), no en `adapters/vial/tabular.py` |
| 192 | VR4 con el `patron_banda` del perfil local | `tests/unit/test_huecos_rf_vial.py::test_el_lector_es_el_del_perfil_local_y_no_el_del_paquete`, `::test_sin_carpetas_el_lector_busca_en_la_carpeta_de_perfiles_de_la_instalacion`, `::test_vr4_con_el_perfil_local_lee_la_banda_a_la_que_el_paquete_no_llega`, `::test_las_reglas_viales_de_la_instalacion_leen_el_patron_del_perfil_local` |
| 193 | «Ni en meses cabe» por el guardado y el 422 HTTP; plan elegido sin aviso | `tests/unit/test_huecos_rf_plan_http.py::test_guardar_la_primera_version_que_ni_en_meses_cabe_es_422_y_no_guarda_nada`, `::test_el_ultimo_tamano_que_cabe_en_meses_se_guarda_y_lo_dice`, `::test_un_plan_ya_elegido_se_guarda_sin_aviso_y_tal_cual` |
| 197 | Reajuste sigue con una opción por código | `tests/unit/test_huecos_rf_reajuste_partidas.py::test_reajuste_ofrece_una_opcion_por_codigo_aunque_el_codigo_este_en_dos_renglones` (contraste con Control: tres renglones) |
| 198 | 422 HTTP de un plan que no cabe | `tests/unit/test_huecos_rf_plan_http.py::test_un_plan_de_501_dias_es_422_con_la_salida_y_de_500_cabe`, `::test_un_plan_de_exactamente_500_dias_cabe`, `::test_en_meses_demasiado_largo_el_422_dice_que_solo_queda_asignar_cuadrillas` |
| 200 | Parámetros de ensayo no se escriben; lectura real de los de una obra abierta | `tests/unit/test_huecos_rf_componer_parametros.py::test_guardar_con_parametros_de_ensayo_deja_la_base_como_sin_ellos`, `::test_la_obra_abierta_dice_sus_parametros_y_no_son_los_de_omision`, `::test_los_parametros_de_la_obra_abierta_cambian_el_precio_de_componer_como_el_bono` |
| 205 | Cantidad de un renglón que trae una sola hoja | `tests/unit/test_huecos_rf_fusion_apu_por_hoja.py::test_la_cantidad_de_un_renglon_que_solo_trae_una_hoja_dice_cual`, `::test_si_el_renglon_que_solo_trae_una_hoja_casa_con_su_apu_no_hay_aviso` (499 avisa, 500 no) |
| 208 | `POST /v1/libros/hojas` no lee celdas | `tests/unit/test_huecos_rf_api_libros.py::test_hojas_dice_los_nombres_sin_leer_ninguna_celda`, con el contraste `::test_contraste_leer_las_celdas_de_ese_mismo_libro_si_se_rechaza` |
| 209 | 409 de «Reemplazar» con otro tipo; pestaña Empresa solo con `administrar_empresa` | `tests/unit/test_huecos_rf_admin_empresa.py::test_un_json_de_otro_tipo_con_ese_nombre_es_409_aun_con_reemplazar` (con y sin «Reemplazar»), `::test_contraste_un_perfil_del_mismo_tipo_si_se_reemplaza_con_reemplazar`, `::test_solo_quien_administra_recibe_la_accion_que_muestra_los_perfiles`. **Queda un hueco de front**: la condición `sesion.acciones.includes("administrar_empresa")` de `administracion/index.tsx` no tiene prueba de Vitest |
| 210 | TABULAR por renglón; porcentajes y composición del catálogo | `tests/integration/test_huecos_rf_hoja_libro.py::test_cada_renglon_llevado_es_tabular_con_el_origen_de_la_celda_de_su_cantidad`, `::test_los_porcentajes_del_libro_son_los_del_borrador`, `::test_la_composicion_del_catalogo_es_la_del_apu_del_libro` |
| 211 | Renglón pendiente contado aparte, sin sumar | `tests/unit/test_huecos_rf_frentes.py::test_el_renglon_pendiente_se_cuenta_en_su_frente_pero_no_suma`, `::test_un_pendiente_solo_en_el_grupo_sin_frente_da_total_cero_y_se_cuenta`, `::test_quitar_el_pendiente_no_cambia_ningun_subtotal` |
| 212 | R4 no lee `_frente`; 422 de un renglón que existe y no es propio | `tests/unit/test_huecos_rf_frentes.py::test_r4_no_lee_el_frente_aunque_diga_una_medida_que_el_apu_no_trae`, `::test_el_frente_no_cambia_nada_de_lo_que_audita_la_hoja`, `::test_un_renglon_que_existe_pero_sale_del_espacio_es_422_y_no_cambia_nada`, `::test_poner_frentes_solo_acepta_las_claves_de_los_renglones_propios` (con el mensaje 422 escrito literal en la prueba) |
| 213 | Resumen de auditoría, carta, Vera incrustada, fecha de emisión | `tests/unit/test_huecos_rf_presupuesto_pdf.py::test_el_resumen_de_la_auditoria_dice_cada_severidad_con_su_numero`, `::test_el_resumen_va_en_el_encabezado_antes_de_la_tabla_y_con_las_cifras_de_la_hoja`, `::test_todas_las_paginas_son_carta_vertical`, `::test_el_pdf_de_un_solo_apu_tambien_es_carta`, `::test_todo_el_texto_va_en_vera_incrustada`, `::test_la_fecha_de_emision_es_la_de_hoy_y_no_la_del_presupuesto`, `::test_otro_dia_de_emision_cambia_solo_el_emitido` |
| 214 | Responsable = persona de la sesión; valor con la tasa de compra; identidad (RNF-14) | `tests/unit/test_huecos_rf_indices_usd.py::test_el_responsable_guardado_es_la_persona_de_la_sesion`, `::test_un_responsable_en_el_cuerpo_no_cambia_a_quien_firma_la_serie`, `::test_con_la_tasa_de_compra_el_valor_en_usd_y_el_estudio_son_los_de_esa_tasa`, `::test_el_estudio_con_la_serie_en_usd_guardada_no_cambia_si_despues_se_revisa_el_indice` |

## Hallazgos de conducta (el código no cumple el ERS)

Ninguno. Todas las cláusulas se cumplen hoy; ninguna prueba se escribió para algo que fallara.

## Observaciones para el revisor

1. **RF-107.** El libro limpio no trae bordes, alineación ni celdas en blanco con relleno: la prueba inyecta en `styles.xml` un estilo con cuatro bordes distintos, centrado, ajuste de texto, cursiva y relleno, y lo estrena en PORTADA!B1 (en blanco) y PORTADA!B9 (con valor); con eso la devolución conserva todos esos atributos (ningún defecto). Una celda de texto vacío (`""`, p. ej. INSUMOS!F11) sale de la devolución como celda en blanco (sin valor). Se ve igual;
   la prueba las trata como equivalentes.
2. **RF-167.** La fila decía «se comprueban a mano en la prueba con personas», pero la serie, la versión, la referencia MaPreX, la
   lista de la versión y el código de partida de Componer ya tenían prueba (pytest y Vitest). La fila las cita ahora y se quitó
   la frase.
3. **RF-178.** Con la clave de API el volcado de «nada se guarda» descuenta solo la columna `clave_api.ultimo_uso` y las filas de
   `evento_acceso` de tipo «accion con clave de api» (`api/proteccion.py`): es la autenticación, no lo que guarda la ruta. Con la
   sesión de navegador (la que usa la pantalla) no se descuenta nada. Los contrastes demuestran que el volcado sí ve una
   escritura de la ruta (`auditoria`), el evento de la clave si no se descuenta, un evento de otro tipo y un archivo nuevo.
4. **RF-191.** El ERS y el lote citan `adapters/vial/tabular.py` para «lo guardado de antes», pero esa lectura es
   `aplicacion/vial.py::_capas_de_texto`; la prueba va ahí.
5. **RF-200.** La prueba de «la base queda idéntica» comprueba antes que el guardado sí escribe (la partida nueva está en el volcado y no estaba antes). El bono de OF-001 se lee «5,8100» (la fixture `caso_ti001` lo declara con cuatro decimales y `texto_de_cifra`
   conserva los ceros); el oráculo es ese texto, no «5,81».
6. **RF-213.** Las cifras 82 advertencias y 1 aviso informativo de OF-001 se observaron y se cruzan con el recuento del
   informe, no se derivaron a mano. La redacción de cada severidad sí está escrita a mano con documentos construidos.
7. **RF-181 y RF-184.** Son las únicas pruebas con procesos reales (un `python` que duerme, terminado por `arrancar`). Cada
   prueba cuenta los hijos vivos al volver de `arrancar`, antes de su propia limpieza. Una prueba de este grupo tardaba 120 s
   mientras el hijo se agotaba solo; ahora la espera se corta con un Ctrl+C simulado (todas juntas, unos 20 s).
8. **RF-209.** Queda un hueco de front (Vitest), fuera del alcance de este lote.
9. **INV-052.** `test_ningun_modulo_de_prueba_importa_de_otro_modulo_de_prueba` prohíbe que una prueba importe de otra:
   los montajes que necesitaban (la carpeta de la vía, la vivienda en Bs, el reajuste en USD, la composición de la tubería,
   el lector de `silice.iss`) están copiados en cada archivo nuevo. Si un día se prefiere compartirlos, van a `tests/fixtures/`.

## Comprobaciones

Mutación a mano en cada archivo de pruebas (se invirtió un oráculo literal, se vio caer la prueba y se restauró). En RF-181 se
dejó además `_terminar` como no-op y se cuidó que la prueba cayera.
