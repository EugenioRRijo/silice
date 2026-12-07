"""Caracterización de la derivación por capa y de las validaciones del modelo vial (C13b).

Casos construidos, con los valores escritos a mano, que fijan cada rama, cada mensaje y el orden
de las validaciones antes de partir las funciones en piezas.
"""

from __future__ import annotations

import re
from decimal import Decimal

import pytest

from adapters.vial.derivacion import _items_de_capa
from adapters.vial.modelo import Capa, Demarcacion, Tramo

D = Decimal


def _tramo(**kw) -> Tramo:
    base = {
        "id": "T1",
        "progresiva_ini_km": D(0),
        "progresiva_fin_km": D(1),
        "ancho_m": D(7),
        "capas": (),
    }
    base.update(kw)
    return Tramo(**base)


def _capa(tipo: str, e=None, d=None, dosis=None, **kw) -> Capa:
    return Capa(tipo, e, d, dosis, **kw)


def _resumen(items):
    return [(i.codigo_partida, i.regla, i.cantidad) for i in items]


C = "C-000.000."


def test_carpeta_con_distancia_da_area_mezcla_y_transporte() -> None:
    capa = _capa("carpeta", D("0.05"), D("2.4"), asfalto_pct=D("5.5"))
    items = _items_de_capa(_tramo(distancia_planta_km=D(10)), 1, capa)
    assert _resumen(items) == [
        (C + "008", "longitud*ancho", D(7000)),
        (C + "009", "longitud*ancho*espesor*densidad", D(840)),
        (C + "014", "longitud*ancho*espesor*densidad*distancia", D(8400)),
    ]
    assert items[0].origen_id == "tramo:T1:capa:1"
    assert items[0].especificaciones == {"_especialidad": "vial", "_capa": "carpeta"}
    assert items[1].especificaciones == {
        "_especialidad": "vial",
        "_capa": "carpeta",
        "_porcentaje_asfalto": "5.5",
    }
    assert items[2].especificaciones == items[0].especificaciones


def test_carpeta_en_banda_da_transporte_en_toneladas_sin_distancia() -> None:
    capa = _capa("carpeta", D("0.05"), D("2.4"))
    items = _items_de_capa(_tramo(transporte="banda"), 2, capa)
    assert [(i.codigo_partida, i.cantidad) for i in items][:2] == [
        (C + "008", D(7000)),
        (C + "009", D(840)),
    ]
    assert len(items) == 3
    assert items[2].regla == "longitud*ancho*espesor*densidad"
    assert items[2].cantidad == D(840)
    assert items[2].origen_id == "tramo:T1:capa:2"


def test_carpeta_sin_distancia_ni_banda_no_da_transporte() -> None:
    items = _items_de_capa(_tramo(), 1, _capa("carpeta", D("0.05"), D("2.4")))
    assert [i.codigo_partida for i in items] == [C + "008", C + "009"]


def test_carpeta_medida_en_toneladas_reemplaza_la_primera_partida() -> None:
    capa = _capa("carpeta", D("0.05"), D("2.4"), medicion="t")
    items = _items_de_capa(_tramo(distancia_planta_km=D(10)), 1, capa)
    assert _resumen(items) == [
        (C + "023", "longitud*ancho*espesor*densidad", D(840)),
        (C + "009", "longitud*ancho*espesor*densidad", D(840)),
        (C + "014", "longitud*ancho*espesor*densidad*distancia", D(8400)),
    ]


def test_bacheo_sin_densidad_solo_da_su_volumen() -> None:
    items = _items_de_capa(_tramo(distancia_planta_km=D(10)), 1, _capa("bacheo", D("0.1")))
    assert _resumen(items) == [(C + "010", "longitud*ancho*espesor", D(700))]


def test_bacheo_con_densidad_y_asfalto_da_mezcla_con_directiva() -> None:
    capa = _capa("bacheo", D("0.1"), D(2), asfalto_pct=D(6))
    items = _items_de_capa(_tramo(), 1, capa)
    assert _resumen(items) == [
        (C + "010", "longitud*ancho*espesor", D(700)),
        (C + "011", "longitud*ancho*espesor*densidad", D(1400)),
    ]
    assert items[1].especificaciones["_porcentaje_asfalto"] == "6"
    assert "_porcentaje_asfalto" not in items[0].especificaciones


def test_imprimacion_con_limpieza_la_pone_antes_del_riego() -> None:
    capa = _capa("imprimacion", dosis=D("1.2"), limpieza=True)
    items = _items_de_capa(_tramo(), 1, capa)
    assert _resumen(items) == [
        (C + "017", "longitud*ancho", D(7000)),
        (C + "004", "longitud*ancho", D(7000)),
        (C + "005", "longitud*ancho*dosis", D("8400.0")),
    ]


def test_riego_con_suministro_omite_el_ligante() -> None:
    capa = _capa("riego_adherencia", suministro=True)
    items = _items_de_capa(_tramo(), 1, capa)
    assert _resumen(items) == [(C + "006", "longitud*ancho", D(7000))]


def test_riego_con_suministro_y_dosis_tambien_omite_el_ligante() -> None:
    capa = _capa("imprimacion", dosis=D("1.2"), suministro=True)
    assert [i.codigo_partida for i in _items_de_capa(_tramo(), 1, capa)] == [C + "004"]


def test_fresado_con_esponjamiento_da_transporte_del_fresado() -> None:
    capa = _capa("fresado", D("0.05"), esponjamiento=D("1.25"))
    items = _items_de_capa(_tramo(distancia_planta_km=D(10)), 1, capa)
    assert _resumen(items) == [
        (C + "001", "longitud*ancho*espesor", D(350)),
        (C + "018", "longitud*ancho*espesor*esponjamiento", D("437.5000")),
    ]


def test_fresado_en_area_conserva_el_transporte_del_fresado() -> None:
    capa = _capa("fresado", D("0.05"), esponjamiento=D("1.25"), medicion="m2")
    items = _items_de_capa(_tramo(), 1, capa)
    assert _resumen(items) == [
        (C + "022", "longitud*ancho", D(7000)),
        (C + "018", "longitud*ancho*espesor*esponjamiento", D("437.5000")),
    ]


def test_base_granular_da_una_sola_partida() -> None:
    items = _items_de_capa(_tramo(), 1, _capa("base_granular", D("0.2")))
    assert _resumen(items) == [(C + "002", "longitud*ancho*espesor", D(1400))]


# --- Capa: validaciones, en orden ---------------------------------------------------------------


def _falla(exc, mensaje, fabrica) -> None:
    with pytest.raises(exc, match=re.escape(mensaje)):
        fabrica()


E = D("0.05")


@pytest.mark.parametrize(
    ("exc", "mensaje", "kw"),
    [
        (
            ValueError,
            "capa desconocida: 'x' (se esperaba una de fresado, base_granular",
            {"tipo": "x"},
        ),
        (
            TypeError,
            "el suministro de la capa imprimacion es sí o no, no 1",
            {"tipo": "imprimacion", "dosis_l_m2": D(1), "suministro": 1},
        ),
        (
            ValueError,
            "la capa carpeta no usa suministro: solo la imprimación y el riego de adherencia",
            {"tipo": "carpeta", "espesor_m": E, "densidad_t_m3": D(2), "suministro": True},
        ),
        (ValueError, "la capa carpeta exige densidad", {"tipo": "carpeta", "espesor_m": E}),
        (ValueError, "la capa imprimacion exige dosis", {"tipo": "imprimacion"}),
        (
            ValueError,
            "la capa base_granular no usa dosis: déjelo vacío",
            {"tipo": "base_granular", "espesor_m": E, "dosis_l_m2": D(1)},
        ),
        (
            TypeError,
            "espesor de la capa fresado debe ser Decimal, no int",
            {"tipo": "fresado", "espesor_m": 5},
        ),
        (
            ValueError,
            "espesor de la capa fresado debe ser un número mayor que cero: 0",
            {"tipo": "fresado", "espesor_m": D(0)},
        ),
        (
            ValueError,
            "asfalto de la capa carpeta debe ser un porcentaje menor que 100: 100",
            {"tipo": "carpeta", "espesor_m": E, "densidad_t_m3": D(2), "asfalto_pct": D(100)},
        ),
        (
            ValueError,
            "la capa carpeta no usa esponjamiento: déjelo vacío",
            {"tipo": "carpeta", "espesor_m": E, "densidad_t_m3": D(2), "esponjamiento": D(2)},
        ),
        (
            ValueError,
            "debe ser mayor o igual a 1: 0.9",
            {"tipo": "fresado", "espesor_m": E, "esponjamiento": D("0.9")},
        ),
        (
            TypeError,
            "la limpieza de la capa fresado es sí o no, no 'si'",
            {"tipo": "fresado", "espesor_m": E, "limpieza": "si"},
        ),
        (
            ValueError,
            "la capa fresado no usa limpieza: solo la imprimación y el riego de adherencia",
            {"tipo": "fresado", "espesor_m": E, "limpieza": True},
        ),
        (
            ValueError,
            "la capa base_granular no admite otra medición: déjela vacía",
            {"tipo": "base_granular", "espesor_m": E, "medicion": "m2"},
        ),
        (
            ValueError,
            "medición de la capa carpeta: vacía (m2) o t, no 'kg'",
            {"tipo": "carpeta", "espesor_m": E, "densidad_t_m3": D(2), "medicion": "kg"},
        ),
    ],
)
def test_capa_rechaza_con_su_tipo_y_mensaje(exc, mensaje, kw) -> None:
    kw = {"espesor_m": None, "densidad_t_m3": None, "dosis_l_m2": None, **kw}
    _falla(exc, mensaje, lambda: Capa(**kw))


def test_capa_el_primer_error_gana() -> None:
    # suministro no bool antes que datos faltantes; tipo antes que todo
    with pytest.raises(TypeError, match="el suministro"):
        Capa("carpeta", None, None, None, suministro="x")
    with pytest.raises(ValueError, match="no usa suministro"):
        Capa("carpeta", None, None, None, suministro=True)
    with pytest.raises(ValueError, match="exige espesor"):
        Capa("carpeta", None, None, None, limpieza=True)
    with pytest.raises(ValueError, match="no usa esponjamiento"):
        Capa("carpeta", E, D(2), None, esponjamiento=D("0.5"), limpieza=True)
    with pytest.raises(TypeError, match="la limpieza"):
        Capa("fresado", E, None, None, esponjamiento=D("1.5"), limpieza=1, medicion="x")
    with pytest.raises(ValueError, match="no usa limpieza"):
        Capa("fresado", E, None, None, limpieza=True, medicion="kg")


def test_capa_medicion_usual_se_guarda_como_none_y_otra_se_conserva() -> None:
    assert Capa("fresado", E, None, None, medicion="m3").medicion is None
    assert Capa("fresado", E, None, None, medicion="m2").medicion == "m2"
    assert Capa("carpeta", E, D(2), None, medicion="m2").medicion is None
    assert Capa("carpeta", E, D(2), None, medicion="t").medicion == "t"


def test_capa_suministro_exime_la_dosis_y_limpieza_valida_en_riego() -> None:
    capa = Capa("riego_adherencia", None, None, None, suministro=True, limpieza=True)
    assert capa.dosis_l_m2 is None
    assert capa.limpieza is True


# --- Demarcacion --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("exc", "mensaje", "args"),
    [
        (
            ValueError,
            "demarcación desconocida: 'x' (se esperaba continua, discontinua, superficie, "
            "captafaros)",
            ("x", 1),
        ),
        (ValueError, "las lineas de demarcación deben ser un entero ≥ 1: 0", ("continua", 0)),
        (ValueError, "las lineas de demarcación deben ser un entero ≥ 1: True", ("continua", True)),
        (ValueError, "las lineas de demarcación deben ser un entero ≥ 1: 1.5", ("continua", 1.5)),
        (
            ValueError,
            "la demarcación de superficie exige el área de cada elemento",
            ("superficie", 2),
        ),
        (
            TypeError,
            "el área de cada elemento de la demarcación debe ser Decimal, no int",
            ("superficie", 2, 3),
        ),
        (
            ValueError,
            "la demarcación de superficie no usa captafaros: déjelos vacíos",
            ("superficie", 2, D(3), 4),
        ),
        (
            ValueError,
            "la demarcación de captafaros exige el número de captafaros",
            ("captafaros", 1),
        ),
        (
            ValueError,
            "la demarcación de captafaros no usa lineas: el número va en captafaros",
            ("captafaros", 2, None, 5),
        ),
        (
            ValueError,
            "la demarcación captafaros no usa área: déjela vacía",
            ("captafaros", 1, D(1), 5),
        ),
        (ValueError, "la demarcación continua no usa área: déjela vacía", ("continua", 1, D(1))),
        (ValueError, "los captafaros deben ser un entero ≥ 1: 0", ("continua", 1, None, 0)),
        (ValueError, "los captafaros deben ser un entero ≥ 1: True", ("continua", 1, None, True)),
        (ValueError, "los captafaros deben ser un entero ≥ 1: 2.5", ("captafaros", 1, None, 2.5)),
    ],
)
def test_demarcacion_rechaza_con_su_tipo_y_mensaje(exc, mensaje, args) -> None:
    _falla(exc, mensaje, lambda: Demarcacion(*args))


def test_demarcacion_valida_se_construye() -> None:
    assert Demarcacion("discontinua", 2, None, 3).captafaros == 3
    assert Demarcacion("captafaros", 1, None, 4).captafaros == 4
    assert Demarcacion("superficie", 2, D(3)).area_m2 == D(3)


def test_demarcacion_el_orden_de_las_validaciones() -> None:
    with pytest.raises(ValueError, match="entero ≥ 1: 0"):
        Demarcacion("superficie", 0)
    with pytest.raises(ValueError, match="exige el área"):
        Demarcacion("superficie", 1, None, 3)
    with pytest.raises(ValueError, match="no usa captafaros"):
        Demarcacion("superficie", 1, D(1), 0)
    with pytest.raises(ValueError, match="no usa lineas"):
        Demarcacion("captafaros", 2, D(1), 5)
    with pytest.raises(ValueError, match="no usa área"):
        Demarcacion("captafaros", 1, D(1), 0)


# --- Tramo --------------------------------------------------------------------------------------


def _t(**kw):
    base = {
        "id": "T1",
        "progresiva_ini_km": D(0),
        "progresiva_fin_km": D(1),
        "ancho_m": D(7),
        "capas": [],
    }
    base.update(kw)
    return Tramo(**base)


@pytest.mark.parametrize(
    ("exc", "mensaje", "kw"),
    [
        (
            ValueError,
            "tramo T1: el transporte se mide en t·km (vacío) o por banda, no 'x'",
            {"transporte": "x"},
        ),
        (ValueError, "el tramo necesita un id", {"id": "  "}),
        (ValueError, "el id del tramo pasa de 80 caracteres: '" + "a" * 81 + "'", {"id": "a" * 81}),
        (ValueError, "el id del tramo no puede llevar «:»: 'a:b'", {"id": "a:b"}),
        (
            ValueError,
            "tramo T1: progresiva_ini_km debe ser un Decimal finito",
            {"progresiva_ini_km": 0},
        ),
        (
            ValueError,
            "tramo T1: progresiva_fin_km debe ser un Decimal finito",
            {"progresiva_fin_km": D("NaN")},
        ),
        (
            ValueError,
            "tramo T1: la progresiva_ini_km no puede ser negativa: -1",
            {"progresiva_ini_km": D(-1)},
        ),
        (
            ValueError,
            "tramo T1: la progresiva final (1) debe ser mayor que la inicial (1)",
            {"progresiva_fin_km": D(1), "progresiva_ini_km": D(1)},
        ),
        (ValueError, "tramo T1: el ancho debe ser un número mayor que cero: 0", {"ancho_m": D(0)}),
        (TypeError, "tramo T1: el ancho debe ser Decimal, no int", {"ancho_m": 7}),
        (
            ValueError,
            "tramo T1: la distancia a la planta debe ser un número mayor que cero: 0",
            {"distancia_planta_km": D(0)},
        ),
    ],
)
def test_tramo_rechaza_con_su_tipo_y_mensaje(exc, mensaje, kw) -> None:
    _falla(exc, mensaje, lambda: _t(**kw))


def test_tramo_normaliza_transporte_y_convierte_secuencias_en_tuplas() -> None:
    capa = Capa("base_granular", E, None, None)
    t = _t(transporte="t·km", capas=[capa], demarcacion=[Demarcacion("continua", 1)])
    assert t.transporte is None
    assert t.capas == (capa,)
    assert t.demarcacion == (Demarcacion("continua", 1),)
    assert _t(transporte="banda").transporte == "banda"


def test_tramo_el_orden_de_las_validaciones() -> None:
    with pytest.raises(ValueError, match="el transporte se mide"):
        _t(transporte="x", id="")
    with pytest.raises(ValueError, match="necesita un id"):
        _t(id="", progresiva_ini_km=0)
    with pytest.raises(ValueError, match="pasa de 80"):
        _t(id="a:" + "b" * 90)
    with pytest.raises(ValueError, match="progresiva_ini_km debe ser un Decimal"):
        _t(progresiva_ini_km=0, progresiva_fin_km=D("NaN"))
    with pytest.raises(ValueError, match="no puede ser negativa"):
        _t(progresiva_ini_km=D(-1), progresiva_fin_km=D(-2))
    with pytest.raises(ValueError, match="debe ser mayor que la inicial"):
        _t(progresiva_fin_km=D(0), ancho_m=D(0))
    with pytest.raises(ValueError, match="el ancho"):
        _t(ancho_m=D(0), distancia_planta_km=D(0))
