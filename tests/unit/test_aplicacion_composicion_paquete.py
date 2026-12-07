"""Partir `aplicacion/composicion.py` sin cambiar lo que ofrece (último paso de la partición de
los módulos protegidos, antes del re-congelado; como AUD-E5 con `aplicacion/hoja.py`).

El archivo único (1.469 líneas) pasa a un paquete `aplicacion/composicion/` con un módulo por
responsabilidad, ninguno de más de 1.000 líneas (el `TOPE_DE_LINEAS` de
`tests/unit/test_arquitectura.py`), cuyo `__init__.py` reexporta con `__all__` los mismos nombres
públicos, para que `api/`, `aplicacion/`, `scripts/` y las pruebas no cambien ni una importación.
Las dos primeras pruebas fijan lo de antes de partir y pasan antes y después; las otras dos piden
la forma nueva.
"""

from __future__ import annotations

import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
PAQUETE = RAIZ / "aplicacion" / "composicion"
TOPE_DE_LINEAS = 1000

#: Lo que `aplicacion/composicion.py` definía antes de partirse (46 nombres, medidos sobre
#: 7f52902c con las definiciones de primer nivel que no empiezan por `_`).
PUBLICOS_DE_COMPOSICION = frozenset(
    {
        "Advertencia",
        "AvisoVariante",
        "ComposicionInvalida",
        "ContrasteAace",
        "ContrasteEvaluado",
        "Evaluacion",
        "FilaReferencia",
        "Guardado",
        "MENSAJE_CONDICIONES_OBLIGATORIAS",
        "MENSAJE_FORMULARIO_VACIO",
        "MENSAJE_PARTIDA_NUEVA",
        "MENSAJE_SIN_JUSTIFICACION",
        "MENSAJE_SIN_RENDIMIENTO_NUEVO",
        "Precarga",
        "Prevision",
        "ResultadoGuardado",
        "SimilarConComposicion",
        "SugerenciaReferencia",
        "TIPOS_DE_REFERENCIA",
        "TablasDeTexto",
        "advertencia_precio_atipico",
        "buscar_referencia",
        "composicion_desde_tablas",
        "contrastar_precio_con_reglas",
        "decimal_desde_texto",
        "desglose",
        "etiqueta_referencia",
        "evaluar_composicion",
        "fila_equipos_desde_referencia",
        "fila_mano_obra_desde_referencia",
        "fila_materiales_desde_referencia",
        "filas_desde_composicion",
        "formulario_vacio",
        "guardar_composicion",
        "guardar_desde_tablas",
        "item_desde_cantidad",
        "motivo_para_no_reemplazar",
        "precarga_de_partida",
        "presentar",
        "prever_guardado",
        "rendimiento_desde_texto",
        "similares_con_composicion",
        "sugerencias_de_referencia",
        "sugerir_partidas_similares",
        "texto_de_celda",
        "veredicto_ml_rendimiento",
    }
)


def _archivos() -> list[Path]:
    """Los módulos de la composición: los del paquete o, antes de partirla, el archivo único."""
    if PAQUETE.is_dir():
        return sorted(PAQUETE.glob("*.py"))
    return [RAIZ / "aplicacion" / "composicion.py"]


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


def test_la_composicion_ofrece_los_mismos_nombres():
    from aplicacion import composicion

    assert sorted(n for n in PUBLICOS_DE_COMPOSICION if not hasattr(composicion, n)) == []


def test_ningun_nombre_publico_nace_ni_se_pierde():
    """Entre los módulos de la composición los nombres públicos solo cambian de casa."""
    assert set().union(*(_definidos(a) for a in _archivos())) == PUBLICOS_DE_COMPOSICION


def test_la_composicion_es_un_paquete_de_modulos_que_caben_en_el_tope():
    assert PAQUETE.is_dir(), "aplicacion/composicion.py sigue siendo un solo archivo"
    grandes = {
        archivo.name: lineas
        for archivo in _archivos()
        if (lineas := len(archivo.read_text(encoding="utf-8").splitlines())) > TOPE_DE_LINEAS
    }
    assert grandes == {}, f"módulos de la composición de más de {TOPE_DE_LINEAS} líneas: {grandes}"


def test_el_paquete_declara_sus_publicos():
    from aplicacion import composicion

    assert sorted(getattr(composicion, "__all__", ())) == sorted(PUBLICOS_DE_COMPOSICION)
