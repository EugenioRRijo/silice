"""Las métricas de la §3.5 del protocolo que faltaban en el JSON de A (F12 del diseño del
peldaño 3): línea completa correcta, líneas omitidas, líneas inventadas, el desglose por
formato y la tabla de discordancias de la IA frente a la regla, por campo crítico.

Los oráculos están calculados a mano sobre registros construidos: cada línea de la verdad es `None`
(sin pareja) o el diccionario de qué campos acertó, como lo da `aciertos_por_linea`.
"""

from __future__ import annotations

import pytest

from scripts.medicion_ia import Formato
from scripts.medicion_ia.linea_base_cotizaciones import CAMPOS
from scripts.medir_cotizaciones import (
    CRITICOS,
    discordancias,
    metricas_por_linea,
    por_campo_por_formato,
)


def _linea(*mal: str) -> dict[str, bool]:
    """Una línea emparejada que acierta todos los campos salvo los de `mal`."""
    return {campo: campo not in mal for campo in CAMPOS}


def _cotizacion(formato: Formato, por_linea, propuestas: int, sobrantes: int) -> dict:
    return {
        "formato": formato,
        "por_linea": por_linea,
        "lineas_propuestas": propuestas,
        "lineas_sobrantes": sobrantes,
    }


#: Dos cotizaciones, 5 líneas de la verdad:
#: - texto: completa, con la moneda mal, sin pareja; 3 propuestas, 1 sobrante (inventada).
#: - pdf: completa salvo la unidad (no es crítica: cuenta como completa), sin pareja; 1 propuesta.
DETALLE = [
    _cotizacion(Formato.TEXTO, [_linea(), _linea("moneda"), None], propuestas=3, sobrantes=1),
    _cotizacion(Formato.PDF, [_linea("unidad"), None], propuestas=1, sobrantes=0),
]


def test_la_linea_completa_correcta_pide_los_tres_campos_criticos_bien():
    assert set(CRITICOS) == {"precio", "moneda", "tasa_declarada"}
    m = metricas_por_linea(DETALLE)
    # completas: la 1.ª de texto y la 1.ª de pdf (la unidad no decide) = 2 de 5
    assert (m["linea_completa_correcta"]["aciertos"], m["linea_completa_correcta"]["total"]) == (
        2,
        5,
    )


def test_las_omitidas_son_las_lineas_de_la_verdad_sin_pareja():
    m = metricas_por_linea(DETALLE)
    assert (m["lineas_omitidas"]["cuenta"], m["lineas_omitidas"]["total"]) == (2, 5)


def test_las_inventadas_son_las_propuestas_sin_pareja_sobre_las_propuestas():
    m = metricas_por_linea(DETALLE)
    assert (m["lineas_inventadas"]["cuenta"], m["lineas_inventadas"]["total"]) == (1, 4)


def test_sin_lineas_las_proporciones_no_dividen_por_cero():
    m = metricas_por_linea([])
    assert m["linea_completa_correcta"]["total"] == 0
    assert m["lineas_omitidas"]["cuenta"] == m["lineas_inventadas"]["cuenta"] == 0


def test_el_desglose_por_formato_suma_los_campos_de_cada_formato():
    detalle = [
        {"formato": Formato.TEXTO, "por_campo": {c: (2, 3) for c in CAMPOS}},
        {"formato": Formato.TEXTO, "por_campo": {c: (1, 1) for c in CAMPOS}},
        {"formato": Formato.PDF, "por_campo": {c: (0, 2) for c in CAMPOS}},
    ]
    tabla = por_campo_por_formato(detalle)
    assert set(tabla) == {"texto", "pdf"}
    assert (tabla["texto"]["precio"]["aciertos"], tabla["texto"]["precio"]["total"]) == (3, 4)
    assert (tabla["pdf"]["moneda"]["aciertos"], tabla["pdf"]["moneda"]["total"]) == (0, 2)


def test_las_discordancias_cuentan_cada_linea_en_una_sola_casilla_por_campo():
    ia = {"T": [_linea(), _linea("precio"), None], "P": [_linea()]}
    regla = {"T": [_linea("precio"), _linea(), _linea("moneda")], "P": [None]}
    formatos = {"T": Formato.TEXTO, "P": Formato.PDF}
    d = discordancias(ia, regla, formatos)
    # precio: T1 solo IA; T2 solo regla; T3 solo regla (la IA no tiene pareja); P1 solo IA.
    assert d["total"]["precio"] == {"solo_ia": 2, "solo_regla": 2, "ambos": 0, "ninguno": 0}
    # moneda: T1 ambos; T2 ambos; T3 ninguno (IA sin pareja, regla mal); P1 solo IA.
    assert d["total"]["moneda"] == {"solo_ia": 1, "solo_regla": 0, "ambos": 2, "ninguno": 1}
    # solo texto: sin la cotización P.
    assert d["solo_texto"]["precio"] == {"solo_ia": 1, "solo_regla": 2, "ambos": 0, "ninguno": 0}
    for alcance in ("total", "solo_texto"):
        assert set(d[alcance]) == set(CRITICOS)
    lineas = sum(len(v) for v in ia.values())
    assert all(sum(c.values()) == lineas for c in d["total"].values())


def test_las_discordancias_exigen_la_misma_verdad_en_las_dos():
    with pytest.raises(ValueError, match="misma verdad"):
        discordancias({"T": [None, None]}, {"T": [None]}, {"T": Formato.TEXTO})
