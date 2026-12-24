"""Caracterización de `scripts/derivar_listas_telecom.py::derivar_lista_arenaza` (lote 5, ronda 3).

Las composiciones se construyen aquí (sustituyen a `_composiciones`), con el resultado escrito a
mano para cada rama: ajuste, suma global, renglón contradicho, mismo precio repetido, dos precios y
equipos.
"""

from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace

from scripts import derivar_listas_telecom as listas
from scripts.seed_telecom import MARCA_AJUSTE, UNIDAD_SUMA_GLOBAL

D = Decimal


def _mat(descripcion: str, unidad: str, precio: str) -> SimpleNamespace:
    return SimpleNamespace(descripcion=descripcion, unidad=unidad, precio=D(precio))


def _eq(descripcion: str, precio: str) -> SimpleNamespace:
    return SimpleNamespace(descripcion=descripcion, precio=D(precio))


def _comp(origen: str, materiales=(), equipos=()):
    return origen, SimpleNamespace(materiales=list(materiales), equipos=list(equipos))


def _derivar(monkeypatch, composiciones):
    monkeypatch.setattr(listas, "_composiciones", lambda: list(composiciones))
    return listas.derivar_lista_arenaza()


def _tuplas(filas):
    return [(f.tipo, f.insumo, f.unidad, f.precio) for f in filas]


def test_sin_composiciones_no_hay_filas_ni_excluidos(monkeypatch):
    assert _derivar(monkeypatch, []) == ([], {})


def test_materiales_y_equipos_conservan_el_orden_de_primera_aparicion(monkeypatch):
    filas, excluidos = _derivar(
        monkeypatch,
        [
            _comp(
                "R1", [_mat("Cable", "m", "2.50"), _mat("Tubo", "pza", "7")], [_eq("Taladro", "9")]
            ),
            _comp("R2", [_mat("Anillo", "pza", "1")], [_eq("Escalera", "4")]),
        ],
    )
    assert excluidos == {}
    assert _tuplas(filas) == [
        ("material", "Cable", "m", D("2.50")),
        ("material", "Tubo", "pza", D("7")),
        ("equipo", "Taladro", "", D("9")),
        ("material", "Anillo", "pza", D("1")),
        ("equipo", "Escalera", "", D("4")),
    ]


def test_el_mismo_precio_repetido_es_una_sola_fila(monkeypatch):
    filas, excluidos = _derivar(
        monkeypatch,
        [
            _comp("R1", [_mat("Cable", "m", "2.50")]),
            _comp("R2", [_mat("Cable", "m", "2.5")], [_eq("Taladro", "9")]),
            _comp("R3", [], [_eq("Taladro", "9.0")]),
        ],
    )
    assert excluidos == {}
    assert _tuplas(filas) == [
        ("material", "Cable", "m", D("2.50")),
        ("equipo", "Taladro", "", D("9")),
    ]


def test_dos_precios_distintos_excluyen_la_descripcion_con_ambos_precios(monkeypatch):
    filas, excluidos = _derivar(
        monkeypatch,
        [
            _comp("R1", [_mat("Cable", "m", "2.50"), _mat("Tubo", "pza", "7")]),
            _comp("R2", [_mat("Cable", "m", "3.10")]),
            _comp("R3", [_mat("Cable", "m", "2.50")]),
        ],
    )
    assert _tuplas(filas) == [("material", "Tubo", "pza", D("7"))]
    assert excluidos == {
        "Cable": (
            "dos precios distintos en la fuente para la misma descripcion y unidad: 2.50 y 3.10"
        )
    }


def test_la_misma_descripcion_con_otra_unidad_es_otra_fila(monkeypatch):
    filas, excluidos = _derivar(
        monkeypatch, [_comp("R1", [_mat("Cable", "m", "2"), _mat("Cable", "rollo", "90")])]
    )
    assert excluidos == {}
    assert _tuplas(filas) == [
        ("material", "Cable", "m", D("2")),
        ("material", "Cable", "rollo", D("90")),
    ]


def test_una_linea_de_ajuste_se_excluye_y_contradice_al_resto_del_renglon(monkeypatch):
    ajuste = MARCA_AJUSTE + " del total"
    filas, excluidos = _derivar(
        monkeypatch,
        [
            _comp(
                "R7", [_mat("Cable", "m", "2"), _mat(ajuste, "und", "0.5")], [_eq("Taladro", "9")]
            ),
            _comp("R8", [_mat("Tubo", "pza", "7")]),
        ],
    )
    # el equipo del renglón contradicho sí se registra: solo los materiales se excluyen
    assert _tuplas(filas) == [
        ("equipo", "Taladro", "", D("9")),
        ("material", "Tubo", "pza", D("7")),
    ]
    assert excluidos == {
        "Cable": listas.MOTIVO_CONTRADICHO.format(origen="R7"),
        ajuste: listas.MOTIVO_AJUSTE,
    }


def test_una_suma_global_se_excluye_sin_contradecir_a_los_demas(monkeypatch):
    filas, excluidos = _derivar(
        monkeypatch,
        [_comp("R1", [_mat("Miscelaneos", UNIDAD_SUMA_GLOBAL, "100"), _mat("Cable", "m", "2")])],
    )
    assert _tuplas(filas) == [("material", "Cable", "m", D("2"))]
    assert excluidos == {"Miscelaneos": listas.MOTIVO_SUMA_GLOBAL}


def test_un_material_excluido_no_pasa_a_las_filas_aunque_aparezca_en_otro_renglon(monkeypatch):
    filas, excluidos = _derivar(
        monkeypatch,
        [
            _comp("R1", [_mat("Cable", "m", "2"), _mat(MARCA_AJUSTE, "und", "1")]),
            _comp("R2", [_mat("Cable", "m", "2")]),
        ],
    )
    assert _tuplas(filas) == [("material", "Cable", "m", D("2"))]
    assert excluidos == {
        "Cable": listas.MOTIVO_CONTRADICHO.format(origen="R1"),
        MARCA_AJUSTE: listas.MOTIVO_AJUSTE,
    }


def test_con_los_presupuestos_del_fixture_cuenta_lo_documentado():
    filas, excluidos = listas.derivar_lista_arenaza()
    assert (len(filas), len(excluidos)) == (27, 6)
