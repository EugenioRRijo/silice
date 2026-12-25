"""Las métricas de la §3.5 del protocolo que faltaban en el JSON de A (F12 del diseño del
peldaño 3): línea completa correcta, líneas omitidas, líneas inventadas, el desglose por
formato y la tabla de discordancias de la IA frente a la regla, por campo crítico.

Los oráculos están calculados a mano sobre registros construidos: cada línea de la verdad es `None`
(sin pareja) o el diccionario de qué campos acertó, como lo da `aciertos_por_linea`.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

import pytest

from scripts import medir_cotizaciones as mc
from scripts.medicion_ia import Extraccion, Formato
from scripts.medicion_ia.linea_base_cotizaciones import CAMPOS, aciertos_por_linea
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


#: Dos cotizaciones, 7 líneas de la verdad:
#: - texto: completa, con la moneda mal, sin pareja, con solo la tasa mal y con solo el precio mal
#:   (F3: cada campo crítico decide por sí solo); 5 propuestas (4 con pareja), 1 sobrante.
#: - pdf: completa salvo la unidad (no es crítica: cuenta como completa), sin pareja; 1 propuesta.
DETALLE = [
    _cotizacion(
        Formato.TEXTO,
        [_linea(), _linea("moneda"), None, _linea("tasa_declarada"), _linea("precio")],
        propuestas=5,
        sobrantes=1,
    ),
    _cotizacion(Formato.PDF, [_linea("unidad"), None], propuestas=1, sobrantes=0),
]


def test_la_linea_completa_correcta_pide_los_tres_campos_criticos_bien():
    assert set(CRITICOS) == {"precio", "moneda", "tasa_declarada"}
    m = metricas_por_linea(DETALLE)
    # completas: la 1.ª de texto y la 1.ª de pdf (la unidad no decide) = 2 de 7; la de la tasa mal
    # y la del precio mal no lo son.
    completa = m["linea_completa_correcta"]
    assert (completa["aciertos"], completa["total"]) == (2, 7)
    assert completa["exactitud"] == "28,6 %"


def test_las_omitidas_son_las_lineas_de_la_verdad_sin_pareja():
    m = metricas_por_linea(DETALLE)
    omitidas = m["lineas_omitidas"]
    assert (omitidas["cuenta"], omitidas["total"], omitidas["proporcion"]) == (2, 7, "28,6 %")


def test_las_inventadas_son_las_propuestas_sin_pareja_sobre_las_propuestas():
    m = metricas_por_linea(DETALLE)
    inventadas = m["lineas_inventadas"]
    assert (inventadas["cuenta"], inventadas["total"], inventadas["proporcion"]) == (1, 6, "16,7 %")


def test_f2_omitidas_e_inventadas_traen_su_intervalo_de_wilson():
    """Protocolo §6: toda proporción lleva su intervalo de Wilson al 95 %, y A5 (inventadas) puede
    decidir con su límite superior (§7). Valores calculados aparte con la fórmula de Wilson
    (z = 1,96): 2 de 7 da [0,0822; 0,6411] y 1 de 6, [0,0301; 0,5635]."""
    m = metricas_por_linea(DETALLE)
    assert m["lineas_omitidas"]["intervalo_wilson_95"] == pytest.approx(
        [0.082219, 0.641066], abs=1e-6
    )
    assert m["lineas_inventadas"]["intervalo_wilson_95"] == pytest.approx(
        [0.030053, 0.563503], abs=1e-6
    )
    assert m["linea_completa_correcta"]["intervalo_wilson_95"] == pytest.approx(
        [0.082219, 0.641066], abs=1e-6
    )


def test_sin_lineas_las_proporciones_no_dividen_por_cero():
    m = metricas_por_linea([])
    assert m["linea_completa_correcta"]["total"] == 0
    assert m["lineas_omitidas"]["cuenta"] == m["lineas_inventadas"]["cuenta"] == 0
    # con n = 0 no hay intervalo (como en la exactitud por campo)
    for clave in ("linea_completa_correcta", "lineas_omitidas", "lineas_inventadas"):
        assert m[clave]["intervalo_wilson_95"] is None, clave
    assert m["lineas_omitidas"]["proporcion"] == "sin dato"


def test_frontera_la_ia_no_propone_nada():
    """Ninguna propuesta: toda la verdad omitida, nada completo y ninguna inventada (0 de 0)."""
    m = metricas_por_linea([_cotizacion(Formato.TEXTO, [None, None], propuestas=0, sobrantes=0)])
    assert (m["linea_completa_correcta"]["aciertos"], m["linea_completa_correcta"]["total"]) == (
        0,
        2,
    )
    assert (m["lineas_omitidas"]["cuenta"], m["lineas_omitidas"]["total"]) == (2, 2)
    assert m["lineas_omitidas"]["proporcion"] == "100,0 %"
    assert m["lineas_omitidas"]["intervalo_wilson_95"] == pytest.approx([0.34238, 1.0], abs=1e-5)
    assert (m["lineas_inventadas"]["cuenta"], m["lineas_inventadas"]["total"]) == (0, 0)
    assert m["lineas_inventadas"]["intervalo_wilson_95"] is None


def test_frontera_todo_inventado():
    """Tres propuestas y ninguna con pareja: 3 de 3 inventadas y las 2 de la verdad omitidas."""
    m = metricas_por_linea([_cotizacion(Formato.TEXTO, [None, None], propuestas=3, sobrantes=3)])
    inventadas = m["lineas_inventadas"]
    assert (inventadas["cuenta"], inventadas["total"], inventadas["proporcion"]) == (
        3,
        3,
        "100,0 %",
    )
    assert inventadas["intervalo_wilson_95"] == pytest.approx([0.438503, 1.0], abs=1e-5)
    assert (m["lineas_omitidas"]["cuenta"], m["lineas_omitidas"]["total"]) == (2, 2)


def test_f1_las_metricas_por_linea_se_desglosan_por_formato():
    """Protocolo §3.5: «todo se informa por formato». Sobre `DETALLE`: texto, 1 completa de 5, 1
    omitida de 5 y 1 inventada de 5; pdf, 1 de 2, 1 de 2 y 0 de 1."""
    tabla = mc.metricas_por_linea_por_formato(DETALLE)
    assert set(tabla) == {"texto", "pdf"}
    texto, pdf = tabla["texto"], tabla["pdf"]
    assert (
        texto["linea_completa_correcta"]["aciertos"],
        texto["linea_completa_correcta"]["total"],
    ) == (1, 5)
    assert (texto["lineas_omitidas"]["cuenta"], texto["lineas_omitidas"]["total"]) == (1, 5)
    assert (texto["lineas_inventadas"]["cuenta"], texto["lineas_inventadas"]["total"]) == (1, 5)
    assert (
        pdf["linea_completa_correcta"]["aciertos"],
        pdf["linea_completa_correcta"]["total"],
    ) == (1, 2)
    assert (pdf["lineas_omitidas"]["cuenta"], pdf["lineas_omitidas"]["total"]) == (1, 2)
    assert (pdf["lineas_inventadas"]["cuenta"], pdf["lineas_inventadas"]["total"]) == (0, 1)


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
    ia = {"T": [_linea(), _linea("precio"), None], "P": [_linea()], "I": [_linea("moneda")]}
    regla = {"T": [_linea("precio"), _linea(), _linea("moneda")], "P": [None], "I": [None]}
    formatos = {"T": Formato.TEXTO, "P": Formato.PDF, "I": Formato.IMAGEN}
    d = discordancias(ia, regla, formatos)
    # precio: T1 solo IA; T2 solo regla; T3 solo regla (la IA no tiene pareja); P1 solo IA;
    # I1 solo IA.
    assert d["total"]["precio"] == {"solo_ia": 3, "solo_regla": 2, "ambos": 0, "ninguno": 0}
    # moneda: T1 ambos; T2 ambos; T3 ninguno (IA sin pareja, regla mal); P1 solo IA; I1 ninguno.
    assert d["total"]["moneda"] == {"solo_ia": 1, "solo_regla": 0, "ambos": 2, "ninguno": 2}
    # solo texto: sin la cotización P (PDF) ni la I (imagen), F5.
    assert d["solo_texto"]["precio"] == {"solo_ia": 1, "solo_regla": 2, "ambos": 0, "ninguno": 0}
    assert d["solo_texto"]["moneda"] == {"solo_ia": 0, "solo_regla": 0, "ambos": 2, "ninguno": 1}
    for alcance in ("total", "solo_texto"):
        assert set(d[alcance]) == set(CRITICOS)
    lineas = sum(len(v) for v in ia.values())
    assert all(sum(c.values()) == lineas for c in d["total"].values())


def test_las_discordancias_exigen_la_misma_verdad_en_las_dos():
    with pytest.raises(ValueError, match="misma verdad"):
        discordancias({"T": [None, None]}, {"T": [None]}, {"T": Formato.TEXTO})


# --- el JSON de la regla, de punta a punta con un extractor de mentira (F1 y F4) --------------


def _de_la_verdad(insumo: str, **cambios: object) -> dict[str, object]:
    """Una línea de la verdad (los 10 campos de `CAMPOS_VERDAD`), con `cambios` encima."""
    base: dict[str, object] = {
        "insumo": insumo,
        "unidad": "m3",
        "precio": "1.250,00",
        "moneda": "Bs",
        "tasa_declarada": "BCV",
        "fecha": "2026-11-14",
        "validez_dias": 3,
        "proveedor": "Agregados de Mentira C.A.",
        "iva_incluido": None,
        "flete_aparte": True,
    }
    return {**base, **cambios}


#: El banco de mentira: cotización → (formato, verdad, lo que propone el extractor).
#: - T (texto): verdad Arena, Base y Gasoil; propone Arena bien, Base con el precio mal y un
#:   «Cemento gris» que no está en la verdad.
#: - P (pdf): verdad Arena; la propone con la moneda mal.
#: - I (imagen): verdad Arena y Piedra; no propone nada.
BANCO_DE_MENTIRA = {
    "T": (
        "texto",
        [_de_la_verdad("Arena lavada"), _de_la_verdad("Base granular"), _de_la_verdad("Gasoil")],
        [
            _de_la_verdad("Arena lavada"),
            _de_la_verdad("Base granular", precio="9,99"),
            _de_la_verdad("Cemento gris"),
        ],
    ),
    "P": ("pdf", [_de_la_verdad("Arena lavada")], [_de_la_verdad("Arena lavada", moneda="USD")]),
    "I": ("imagen", [_de_la_verdad("Arena lavada"), _de_la_verdad("Piedra picada")], []),
}
_EXTENSION = {"texto": "txt", "pdf": "pdf", "imagen": "jpg"}


def _medir_de_mentira(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    cotizaciones: Mapping[str, tuple[str, dict, list]],
) -> tuple[dict, str]:
    """El JSON y el resumen de `cotizaciones`: (formato, el JSON de su verdad, lo que propone)."""
    banco = tmp_path / "banco"
    banco.mkdir()
    entradas = []
    for cot, (formato, verdad, _) in cotizaciones.items():
        archivo = f"{cot}.{_EXTENSION[formato]}"
        (banco / archivo).write_bytes(b"contenido de mentira\n")
        (banco / f"{cot}.json").write_text(json.dumps(verdad), encoding="utf-8")
        entradas.append(
            {"id": cot, "formato": formato, "archivo": archivo, "verdad": f"{cot}.json"}
        )
    (banco / "indice.json").write_text(json.dumps({"semilla": 1, "cotizaciones": entradas}),
                                       encoding="utf-8")  # fmt: skip

    class DeMentira:
        nombre = "de_mentira"
        formatos = frozenset(Formato)

        def extraer(self, ruta: Path, formato: Formato) -> Extraccion:
            return Extraccion(list(cotizaciones[ruta.stem][2]))

    monkeypatch.setitem(mc.EXTRACTORES, "de_mentira", DeMentira)
    destino, resumen = mc.ejecutar(
        banco, tmp_path / "m", extractor="de_mentira", raiz_repo=tmp_path / "r"
    )
    return json.loads(destino.read_text(encoding="utf-8")), resumen


@pytest.fixture
def informe_de_la_regla(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict:
    cotizaciones = {
        cot: (formato, {"lineas": verdad}, propone)
        for cot, (formato, verdad, propone) in BANCO_DE_MENTIRA.items()
    }
    return _medir_de_mentira(tmp_path, monkeypatch, cotizaciones)[0]


def _tres(metricas: dict) -> tuple[tuple[int, int], tuple[int, int], tuple[int, int]]:
    completa, omitidas, inventadas = (
        metricas[c] for c in ("linea_completa_correcta", "lineas_omitidas", "lineas_inventadas")
    )
    return (
        (completa["aciertos"], completa["total"]),
        (omitidas["cuenta"], omitidas["total"]),
        (inventadas["cuenta"], inventadas["total"]),
    )


def test_f4_el_json_de_la_regla_trae_las_metricas_por_linea_calculadas_a_mano(informe_de_la_regla):
    """6 líneas de la verdad: completa solo la Arena de T (1 de 6); omitidas Gasoil y las dos de I
    (3 de 6); inventada el Cemento gris, sobre 3 + 1 + 0 = 4 propuestas (1 de 4)."""
    assert _tres(informe_de_la_regla) == ((1, 6), (3, 6), (1, 4))
    assert informe_de_la_regla["lineas_omitidas"]["proporcion"] == "50,0 %"
    assert informe_de_la_regla["lineas_inventadas"]["proporcion"] == "25,0 %"


def test_f1_el_json_de_la_regla_desglosa_las_metricas_por_linea_por_formato(informe_de_la_regla):
    por_formato = informe_de_la_regla["lineas_por_formato"]
    assert set(por_formato) == {"texto", "pdf", "imagen"}
    assert _tres(por_formato["texto"]) == ((1, 3), (1, 3), (1, 3))
    assert _tres(por_formato["pdf"]) == ((0, 1), (0, 1), (0, 1))
    assert _tres(por_formato["imagen"]) == ((0, 2), (2, 2), (0, 0))
    assert por_formato["imagen"]["lineas_inventadas"]["intervalo_wilson_95"] is None
    assert _tres(informe_de_la_regla["lineas_solo_texto"]) == ((1, 3), (1, 3), (1, 3))


def test_f4_el_json_de_la_regla_trae_la_exactitud_por_campo_de_cada_formato(informe_de_la_regla):
    """Precio: T acierta la Arena (1 de 3), P la acierta (1 de 1), I nada (0 de 2). Moneda: T,
    Arena y Base (2 de 3); P mal (0 de 1)."""
    tabla = informe_de_la_regla["por_campo_por_formato"]
    assert set(tabla) == {"texto", "pdf", "imagen"}
    fila = {f: (tabla[f]["precio"]["aciertos"], tabla[f]["precio"]["total"]) for f in tabla}
    assert fila == {"texto": (1, 3), "pdf": (1, 1), "imagen": (0, 2)}
    assert (tabla["texto"]["moneda"]["aciertos"], tabla["pdf"]["moneda"]["aciertos"]) == (2, 0)


# --- las líneas ilegibles (protocolo §3.4) y lo que la cotización no dice -------------------------


def test_una_linea_ilegible_no_es_omitida_y_proponer_algo_por_ella_es_inventar(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """«Precio a convenir»: «la respuesta correcta de un sistema es no proponer nada» (§3.4).

    A mano: 1 línea en la verdad (la Arena de C, bien leída) y 3 ilegibles. De las 2 propuestas,
    la de D no tiene pareja: 1 inventada de 2. Omitidas, 0 de 1: las ilegibles no se esperan."""
    informe, resumen = _medir_de_mentira(
        tmp_path,
        monkeypatch,
        {
            "C": (
                "texto",
                {"lineas": [_de_la_verdad("Arena lavada")], "ilegibles": 2},
                [_de_la_verdad("Arena lavada")],
            ),
            "D": ("pdf", {"lineas": [], "ilegibles": 1}, [_de_la_verdad("Cemento gris")]),
        },
    )
    assert _tres(informe) == ((1, 1), (0, 1), (1, 2))
    assert informe["banco"]["lineas"] == 1
    assert informe["banco"]["ilegibles"] == 3
    assert [c["ilegibles_en_la_verdad"] for c in informe["cotizaciones"]] == [2, 1]
    assert "1 líneas en la verdad y 3 ilegibles (lo correcto es no proponerlas)" in resumen


def test_un_banco_sin_ilegibles_dice_que_son_cero(informe_de_la_regla):
    assert informe_de_la_regla["banco"]["ilegibles"] == 0


def test_lo_que_la_cotizacion_no_dice_se_acierta_dejandolo_vacio():
    """Si la verdad dice `null`, proponer cualquier dato es un error de ese campo."""
    calla = {"unidad": None, "tasa_declarada": None, "fecha": None, "validez_dias": None,
             "proveedor": None, "iva_incluido": None, "flete_aparte": None}  # fmt: skip
    verdad = [_de_la_verdad("Arena lavada", **calla)]
    [callo] = aciertos_por_linea([_de_la_verdad("Arena lavada", **calla)], verdad)
    [invento] = aciertos_por_linea(
        [_de_la_verdad("Arena lavada", iva_incluido=False, tasa_declarada="36,5")], verdad
    )
    assert all(callo.values())
    assert {campo for campo, bien in invento.items() if not bien} == set(calla)
