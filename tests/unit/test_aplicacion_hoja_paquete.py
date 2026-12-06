"""AUD-E5 (H13 de la auditoría del tutor): partir `aplicacion/hoja.py` sin cambiar lo que ofrece.

El expediente (`docs/expedientes/2026-12-03-expedientes-auditoria.md`, AUD-E5) pide un paquete
`aplicacion/hoja/` con un módulo por responsabilidad, cuyo `__init__.py` reexporta los mismos
nombres públicos, para que `api/` y las pruebas no cambien ni una importación; y una prueba en rojo:
ningún módulo del paquete pasa del tope de líneas del aval (1.000, el `TOPE_DE_LINEAS` de
`tests/unit/test_arquitectura.py`). Las dos primeras pruebas fijan lo de antes de partir y pasan
antes y después; las otras dos piden la forma nueva.
"""

from __future__ import annotations

import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
PAQUETE = RAIZ / "aplicacion" / "hoja"
TOPE_DE_LINEAS = 1000

#: Lo que `aplicacion/hoja.py` definía antes de partirse (109 nombres, medidos sobre 9dc3d795 con
#: las definiciones de primer nivel que no empiezan por `_`: funciones, clases y asignaciones).
PUBLICOS_DE_HOJA = frozenset(
    {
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
    }
)
#: Lo que el resto del programa toma de `aplicacion.hoja` sin que la Hoja lo defina.
REEXPORTADOS = frozenset({"CambioEditado", "HojaInvalida"})


def _archivos() -> list[Path]:
    """Los módulos de la Hoja: los del paquete o, antes de partirla, el archivo único."""
    return sorted(PAQUETE.glob("*.py")) if PAQUETE.is_dir() else [RAIZ / "aplicacion" / "hoja.py"]


def _definidos(archivo: Path) -> set[str]:
    """Los nombres públicos que `archivo` define en su primer nivel (un import no cuenta)."""
    nombres: set[str] = set()
    for nodo in ast.parse(archivo.read_text(encoding="utf-8")).body:
        if isinstance(nodo, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            nombres.add(nodo.name)
        elif isinstance(nodo, ast.Assign):
            for destino in nodo.targets:
                elementos = destino.elts if isinstance(destino, ast.Tuple) else [destino]
                nombres.update(e.id for e in elementos if isinstance(e, ast.Name))
        elif isinstance(nodo, ast.AnnAssign) and isinstance(nodo.target, ast.Name):
            nombres.add(nodo.target.id)
    return {nombre for nombre in nombres if not nombre.startswith("_")}


def test_la_hoja_ofrece_los_mismos_nombres():
    from aplicacion import hoja

    assert sorted(n for n in PUBLICOS_DE_HOJA | REEXPORTADOS if not hasattr(hoja, n)) == []


def test_ningun_nombre_publico_nace_ni_se_pierde():
    """Entre los módulos de la Hoja los nombres públicos solo cambian de casa."""
    assert set().union(*(_definidos(a) for a in _archivos())) == PUBLICOS_DE_HOJA


def test_la_hoja_es_un_paquete_de_modulos_que_caben_en_el_tope():
    assert PAQUETE.is_dir(), "aplicacion/hoja.py sigue siendo un solo archivo"
    grandes = {
        archivo.name: lineas
        for archivo in _archivos()
        if (lineas := len(archivo.read_text(encoding="utf-8").splitlines())) > TOPE_DE_LINEAS
    }
    assert grandes == {}, f"módulos de la Hoja de más de {TOPE_DE_LINEAS} líneas: {grandes}"


def test_el_paquete_declara_sus_publicos():
    from aplicacion import hoja

    assert sorted(getattr(hoja, "__all__", ())) == sorted(PUBLICOS_DE_HOJA)
