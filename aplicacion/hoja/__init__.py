"""La hoja del proyecto, sin interfaz: borrador, elaboración, versiones, guardado, precios y Excel.

Orquesta lo que la pantalla de la Hoja (`frontend-desktop/`, por las rutas `api/rutas/hoja*.py` y
los casos de uso `aplicacion/hoja_*.py`) solo pinta (spec del sprint final, §5.3, §9.2 a §9.6),
sobre `core.budget` y `adapters.espacio`; no tiene lógica de negocio propia.

Hasta el 2026-12-06 era un solo archivo de 3.235 líneas (`aplicacion/hoja.py`), nacido como copia de
`ui/hoja.py` (Plan C, T10); `ui/` se retiró con Streamlit el 2026-10-21 y su prueba de paridad ya no
existe. El expediente AUD-E5 (H13 de la auditoría del tutor) lo partió en este paquete, un módulo por
responsabilidad, moviendo cada definición tal cual:

| Módulo | Qué hace |
|---|---|
| `modelo` | `Borrador`, `ResultadoHoja`, `EstadoFila` y la regla de las celdas de cifra (`cifra_de_celda`, `texto_editable`) |
| `espacio` | las tablas del espacio como texto (`COLUMNAS`, sus rótulos) y su ida y vuelta: `filas_desde_espacio`, `espacio_desde_filas` |
| `items` | los ítems que deriva el espacio, sus claves y las cantidades escritas a mano |
| `plan` | los parámetros, el plan (`ajustar_plan`, la matriz del editor) y el punto de equilibrio |
| `estado` | el Estado de cada fila y de cada ítem según los hallazgos del informe |
| `elaborar` | `elaborar_hoja` y `elaborar_borrador`: derivar, valorar, ajustar el plan y auditar (RF-52) |
| `trabajo` | la edición del APU de la copia de la versión y las tablas calculadas de la pantalla |
| `cambios` | `cambios_entre`: qué celdas cambió el borrador respecto de la versión abierta |
| `versiones` | abrir una versión guardada (`abrir_version`) y leer su historial y su trazabilidad |
| `guardado` | guardar una versión, crear la primera, restaurar, cotizar, retirar y convertir |
| `precios` | la pestaña Precios: `precios_de_version` y su tabla |
| `exportar` | el Excel de la Hoja (`exportar_excel`, `excel_de_hoja_en_bytes`) |
| `planos` | importar un plano DXF o IFC y fusionarlo con el borrador |

Este `__init__` reexporta (con `__all__`) los mismos nombres públicos que tenía el archivo, así que
`from aplicacion.hoja import X` y `hoja.X` siguen igual; también `HojaInvalida` y `CambioEditado`,
que el resto del programa tomaba de aquí. Los módulos se importan entre sí por su ruta completa
(`aplicacion.hoja.modelo`), nunca por este paquete.

Para las pruebas: un `monkeypatch` va al módulo donde se **busca** el nombre al llamarlo (DS-39).
`guardar_version` y `crear_primera_version` buscan `guardar_espacio` en `aplicacion.hoja.guardado`,
`abrir_version` busca `cargar_elaboracion` en `aplicacion.hoja.versiones` y `excel_de_hoja_en_bytes`
busca `exportar_excel` en `aplicacion.hoja.exportar`: parchearlos en este paquete no los alcanza.

Sin `pandas` ni interfaz; lo vigila `tests/unit/test_arquitectura.py`.
"""  # noqa: E501 (la tabla de módulos lleva una fila por línea)

from __future__ import annotations

from aplicacion.errores import HojaInvalida as HojaInvalida
from aplicacion.hoja.cambios import cambios_entre
from aplicacion.hoja.elaborar import (
    borrador_de_version,
    composiciones_del_catalogo,
    con_plan_secuencial,
    elaborar_borrador,
    elaborar_hoja,
)
from aplicacion.hoja.espacio import (
    COLUMNAS,
    ROTULOS,
    ROTULOS_DE_COLUMNA,
    ROTULOS_DE_VALOR,
    TABLAS_CON_ESTADO,
    LectorDeCifra,
    espacio_desde_filas,
    filas_desde_espacio,
    filas_editables_del_espacio,
    rotulo_de_valor,
)
from aplicacion.hoja.estado import estado_de_filas, estado_de_items
from aplicacion.hoja.exportar import (
    TITULOS_TABLAS_ESPACIO,
    excel_de_hoja_en_bytes,
    exportar_excel,
    tablas_de_espacio,
)
from aplicacion.hoja.guardado import (
    VersionGuardada,
    convertir,
    cotizar,
    crear_primera_version,
    guardar_version,
    motivo_para_no_crear_primera,
    motivo_para_no_guardar,
    puede_guardar,
    restaurar,
    retirar_cotizacion,
)
from aplicacion.hoja.items import (
    TODAS,
    cantidades_desde_filas,
    cantidades_escritas,
    claves_de_items,
    claves_propias,
    items_del_borrador,
    items_elaborados,
    items_sin_escribir,
    notas_propias,
    partidas_sin_composicion,
)
from aplicacion.hoja.modelo import (
    COLUMNAS_CIFRA,
    PREFIJO_ORIGEN_IA,
    TEXTO_OK,
    TEXTO_PENDIENTE,
    Borrador,
    EstadoFila,
    ResultadoHoja,
    cifra_de_celda,
    texto_editable,
    texto_numero,
)
from aplicacion.hoja.plan import (
    CAMPOS_PARAMETROS,
    ajustar_plan,
    con_plan_por_rendimientos,
    filas_de_curva,
    parametros_desde_texto,
    plan_como_filas,
    plan_desde_filas,
    plan_efectivo,
    texto_equilibrio,
)
from aplicacion.hoja.planos import (
    ALTURA_MAXIMA_M,
    COLUMNAS_DEL_INFORME,
    FORMATOS_DE_PLANO,
    ROTULOS_DEL_INFORME,
    UNIDADES_DE_PLANO,
    ResumenDeFusion,
    alturas_pendientes,
    cargar_alturas_desde_texto,
    circuitos_supuestos,
    declarar_circuitos_desde_texto,
    filas_del_informe,
    formato_de_plano,
    fusionar_plano,
    leer_plano,
    resumen_de_importacion,
    resumen_de_la_fusion,
    resumen_del_informe,
    subir_plano,
)
from aplicacion.hoja.precios import (
    COLUMNAS_PRECIOS,
    FilaPrecio,
    precios_de_version,
    tabla_de_precios,
    texto_propio,
)
from aplicacion.hoja.trabajo import (
    TIPOS_DE_LINEA,
    FilaInsumo,
    cambiar_insumo,
    composicion_con_cantidades,
    filas_de_apu,
    filas_de_cierre,
    filas_del_presupuesto,
    filtrar_partidas,
    insumos_candidatos,
)
from aplicacion.hoja.versiones import (
    MOTIVOS_QUE_HEREDAN_EL_ESPACIO,
    RESPONSABLE_POR_OMISION,
    ApuSinPreciosDeLaLista,
    FilaRegistro,
    FilaVersion,
    VersionAbierta,
    abrir_version,
    codigo_vigente,
    completar_composiciones,
    composicion_convertida,
    con_precios_de_la_lista,
    espacio_de_version,
    historial_de_versiones,
    lista_de_version,
    registros_de_version,
    tabla_de_trazabilidad,
)
from core.budget import CambioEditado as CambioEditado

__all__ = [
    "ALTURA_MAXIMA_M",
    "ApuSinPreciosDeLaLista",
    "Borrador",
    "CAMPOS_PARAMETROS",
    "COLUMNAS",
    "COLUMNAS_CIFRA",
    "COLUMNAS_DEL_INFORME",
    "COLUMNAS_PRECIOS",
    "EstadoFila",
    "FORMATOS_DE_PLANO",
    "FilaInsumo",
    "FilaPrecio",
    "FilaRegistro",
    "FilaVersion",
    "LectorDeCifra",
    "MOTIVOS_QUE_HEREDAN_EL_ESPACIO",
    "PREFIJO_ORIGEN_IA",
    "RESPONSABLE_POR_OMISION",
    "ROTULOS",
    "ROTULOS_DEL_INFORME",
    "ROTULOS_DE_COLUMNA",
    "ROTULOS_DE_VALOR",
    "ResultadoHoja",
    "ResumenDeFusion",
    "TABLAS_CON_ESTADO",
    "TEXTO_OK",
    "TEXTO_PENDIENTE",
    "TIPOS_DE_LINEA",
    "TITULOS_TABLAS_ESPACIO",
    "TODAS",
    "UNIDADES_DE_PLANO",
    "VersionAbierta",
    "VersionGuardada",
    "abrir_version",
    "ajustar_plan",
    "alturas_pendientes",
    "borrador_de_version",
    "cambiar_insumo",
    "cambios_entre",
    "cantidades_desde_filas",
    "cantidades_escritas",
    "cargar_alturas_desde_texto",
    "cifra_de_celda",
    "circuitos_supuestos",
    "claves_de_items",
    "claves_propias",
    "codigo_vigente",
    "completar_composiciones",
    "composicion_con_cantidades",
    "composicion_convertida",
    "composiciones_del_catalogo",
    "con_plan_por_rendimientos",
    "con_plan_secuencial",
    "con_precios_de_la_lista",
    "convertir",
    "cotizar",
    "crear_primera_version",
    "declarar_circuitos_desde_texto",
    "elaborar_borrador",
    "elaborar_hoja",
    "espacio_de_version",
    "espacio_desde_filas",
    "estado_de_filas",
    "estado_de_items",
    "excel_de_hoja_en_bytes",
    "exportar_excel",
    "filas_de_apu",
    "filas_de_cierre",
    "filas_de_curva",
    "filas_del_informe",
    "filas_del_presupuesto",
    "filas_desde_espacio",
    "filas_editables_del_espacio",
    "filtrar_partidas",
    "formato_de_plano",
    "fusionar_plano",
    "guardar_version",
    "historial_de_versiones",
    "insumos_candidatos",
    "items_del_borrador",
    "items_elaborados",
    "items_sin_escribir",
    "leer_plano",
    "lista_de_version",
    "motivo_para_no_crear_primera",
    "motivo_para_no_guardar",
    "notas_propias",
    "parametros_desde_texto",
    "partidas_sin_composicion",
    "plan_como_filas",
    "plan_desde_filas",
    "plan_efectivo",
    "precios_de_version",
    "puede_guardar",
    "registros_de_version",
    "restaurar",
    "resumen_de_importacion",
    "resumen_de_la_fusion",
    "resumen_del_informe",
    "retirar_cotizacion",
    "rotulo_de_valor",
    "subir_plano",
    "tabla_de_precios",
    "tabla_de_trazabilidad",
    "tablas_de_espacio",
    "texto_editable",
    "texto_equilibrio",
    "texto_numero",
    "texto_propio",
]
