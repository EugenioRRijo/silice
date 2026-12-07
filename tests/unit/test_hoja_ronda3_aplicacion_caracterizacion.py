"""Caracterización (ronda 3, lote 3a2): las salidas de `editar_apu`, `_sanear`, `agregar_linea`,
`traducir_calculo` y `calculo_de_regla` antes de partirlas en piezas.

Datos FICTICIOS. Los valores esperados están escritos a mano: el orden de las comprobaciones (qué
mensaje gana cuando fallan dos cosas) y cada salida temprana quedan fijados.
"""

from __future__ import annotations

from collections import namedtuple
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest

from aplicacion import hoja, hoja_borradores, hoja_edicion, hoja_lineas_apu
from aplicacion.errores import HojaInvalida
from aplicacion.hoja_exportar import SUSTITUTO, sanear_para_xlsx
from aplicacion.hoja_partidas import CalculoInvalido, calculo_de_regla, traducir_calculo
from aplicacion.listas_para_armar import declarar_moneda_de_la_carpeta
from core.budget import crear_proyecto
from core.budget.moneda import declarar_moneda
from core.catalog import Catalogo, abrir_sesion, crear_motor
from core.contracts.apu import LineaEquipo, LineaManoObra, LineaMaterial, ModalidadManoObra
from core.contracts.dominio import Dominio
from operacion.base_datos import preparar_base
from tests.fixtures.obra_vivienda import COMPOSICIONES, FECHA, ITEMS, sembrar_catalogo

D = Decimal
OBRA = "Vivienda Demo 80 m2"
CONCRETO = COMPOSICIONES["OBRA-02"]


# --- agregar_linea: el orden de las comprobaciones ------------------------------------------------


def _datos(**campos):
    return {
        "descripcion": "Concreto premezclado",
        "unidad": "m3",
        "cantidad": D("1.05"),
        "precio": D(95),
        **campos,
    }


def _mensaje(tipo: str, **campos) -> str:
    with pytest.raises(HojaInvalida) as error:
        hoja_lineas_apu.agregar_linea(CONCRETO, tipo, **_datos(**campos))
    return str(error.value)


def test_agregar_linea_la_descripcion_se_mira_antes_que_todo_lo_demas():
    mensaje = _mensaje("material", descripcion="  ", unidad="", cantidad=D(-1), precio=D(-1))
    assert mensaje == "Escriba la descripción del insumo nuevo."


def test_agregar_linea_un_insumo_repetido_gana_a_la_unidad_y_a_las_cifras():
    mensaje = _mensaje("material", descripcion=" Cemento gris ", unidad="", cantidad=D(-1))
    assert mensaje == "Ese insumo ya está en este rubro del APU: edítelo en la tabla."


def test_agregar_linea_la_unidad_gana_a_la_cantidad_y_la_cantidad_al_precio():
    assert _mensaje("material", unidad="", cantidad=D(-1), precio=D(-1)) == (
        "Escriba la unidad del material, por ejemplo m3."
    )
    assert (
        _mensaje("material", cantidad=D(-1), precio=D(-1)) == "La cantidad no puede ser negativa."
    )
    assert _mensaje("material", precio=D(-1)) == "El precio no puede ser negativo."


def test_agregar_linea_la_cantidad_y_el_precio_se_miran_antes_que_la_depreciacion():
    assert _mensaje("equipo", cantidad=D(-1)) == "La cantidad no puede ser negativa."
    assert _mensaje("equipo", precio=D(-1)) == "El precio no puede ser negativo."
    assert _mensaje("equipo") == "Escriba la depreciación del equipo, por ejemplo 0,005."


def test_agregar_linea_la_unidad_solo_se_exige_a_un_material():
    equipo = hoja_lineas_apu.agregar_linea(
        CONCRETO, "equipo", **_datos(unidad="", depreciacion=D(1))
    )
    assert equipo.equipos[-1] == LineaEquipo("Concreto premezclado", D("1.05"), D(95), D(1))
    obrero = hoja_lineas_apu.agregar_linea(CONCRETO, "mano_obra", **_datos(unidad="x" * 99))
    assert obrero.mano_obra[-1] == LineaManoObra(
        "Concreto premezclado", D("1.05"), D(95), ModalidadManoObra.JORNAL
    )


@pytest.mark.parametrize("depreciacion", [D(0), D("-0.1"), D("1.01")])
def test_agregar_linea_la_depreciacion_fuera_de_rango_se_rechaza(depreciacion):
    mensaje = _mensaje("equipo", depreciacion=depreciacion)
    assert mensaje == "La depreciación debe ser mayor que 0 y a lo sumo 1, por ejemplo 0,005."


def test_agregar_linea_la_depreciacion_de_1_entra_y_la_modalidad_se_mira_al_final():
    assert (
        _mensaje("mano_obra", modalidad="x", cantidad=D(-1)) == "La cantidad no puede ser negativa."
    )
    destajo = hoja_lineas_apu.agregar_linea(CONCRETO, "mano_obra", **_datos(modalidad="destajo"))
    assert destajo.mano_obra[-1].modalidad == ModalidadManoObra.DESTAJO


def test_agregar_linea_un_material_largo_o_un_rubro_desconocido():
    assert _mensaje("material", descripcion="d" * 301) == (
        "La descripción admite a lo sumo 300 caracteres."
    )
    material = hoja_lineas_apu.agregar_linea(CONCRETO, "material", **_datos(unidad="u" * 20))
    assert material.materiales[-1] == LineaMaterial(
        "Concreto premezclado", "u" * 20, D("1.05"), D(95)
    )
    assert material.equipos == CONCRETO.equipos and material.mano_obra == CONCRETO.mano_obra


# --- traducir_calculo -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "texto",
    ["", "   "],
)
def test_traducir_calculo_vacio(texto):
    assert _error(texto) == "Escriba el cálculo, por ejemplo 6*3-2."


def _error(texto: str) -> str:
    with pytest.raises(CalculoInvalido) as error:
        traducir_calculo(texto)
    return str(error.value)


def test_traducir_calculo_el_otro_caracter_se_mira_antes_que_la_cifra_mala():
    solo = _error("2 + a")
    assert _error("1 234 + a") == solo
    assert _error("2**3") == solo
    assert _error("2//3") == solo
    assert _error("1 234") != solo
    assert _error("1 234") == _error("2,*4")


@pytest.mark.parametrize(
    ("texto", "traducido"),
    [
        ("2,5 × 4", "2.5*4"),
        ("(1.234,5 - 4) / 2", "(1234.5-4)/2"),
        ("  -3 +  2  ", "-3+2"),
        ("2 ( 3", "2(3"),
    ],
)
def test_traducir_calculo_salidas(texto, traducido):
    assert traducir_calculo(texto) == traducido


# --- calculo_de_regla (_nodo) ---------------------------------------------------------------------

P = {"a": D(3), "n": D(-2), "inf": D("Infinity")}


@pytest.mark.parametrize(
    ("regla", "calculo"),
    [
        ("a", "3"),
        ("n", "(-2)"),
        ("-a", "(-3)"),
        ("+a", "3"),
        ("-(a+1)", "(-(3+1))"),
        ("a*(1+a)", "3*(1+3)"),
        ("a-(a-1)", "3-(3-1)"),
        ("a-a-1", "3-3-1"),
        ("a/(a/2)", "3/(3/2)"),
        ("a**0", "1"),
        ("a**1", "3"),
        ("(a+1)**1", "(3+1)"),
        ("(a+1)**2", "((3+1)*(3+1))"),
        ("a**3", "(3*3*3)"),
        ("0.7854*a", "0,7854*3"),
        ("2*n", "2*(-2)"),
    ],
)
def test_calculo_de_regla_salidas(regla, calculo):
    esperado = calculo.replace(",", ".") if "," in calculo else calculo
    resultado = calculo_de_regla(regla, P)
    assert resultado is not None
    assert resultado.replace(",", ".") == esperado.replace(",", ".")


@pytest.mark.parametrize(
    "regla",
    [
        "z",
        "inf",
        "True",
        "'x'",
        "1j",
        "a%2",
        "a//2",
        "a**10",
        "a**-1",
        "a**a",
        "a**(1+0)",
        "z**0",
        "f(a)**0",
        "~a",
        "not a",
        "a if a else 1",
        "[a]",
        "a +",
        "",
        "  ",
    ],
)
def test_calculo_de_regla_lo_que_no_es_calculo_da_none(regla):
    assert calculo_de_regla(regla, P) is None


# --- _sanear --------------------------------------------------------------------------------------

Punto = namedtuple("Punto", "x y")


@dataclass(frozen=True)
class _Con:
    texto: str
    fijo: str = field(default="a\x00", init=False)


def test_sanear_un_campo_que_no_es_de_init_no_se_toca():
    original = _Con("b\x01")
    saneado = sanear_para_xlsx(original)
    assert saneado.texto == "b" + SUSTITUTO
    assert saneado.fijo == "a\x00"
    limpio = _Con("ok")
    assert sanear_para_xlsx(limpio) is limpio


def test_sanear_una_tupla_con_nombre_conserva_su_tipo_y_un_conjunto_se_rehace():
    saneado = sanear_para_xlsx(Punto("a\x00", 2))
    assert type(saneado) is Punto and saneado == Punto("a" + SUSTITUTO, 2)
    assert sanear_para_xlsx(frozenset({"a\x00"})) == frozenset({"a" + SUSTITUTO})
    assert sanear_para_xlsx(["a\x00", ("b\x01",)]) == ["a" + SUSTITUTO, ("b" + SUSTITUTO,)]


def test_sanear_un_diccionario_limpio_es_el_mismo_y_uno_sucio_conserva_el_tipo():
    limpio = {"a": 1}
    assert sanear_para_xlsx(limpio) is limpio
    sucio = sanear_para_xlsx({"a\x00": "b\x01", "c": 3})
    assert sucio == {"a" + SUSTITUTO: "b" + SUSTITUTO, "c": 3}


# --- editar_apu -----------------------------------------------------------------------------------


@pytest.fixture
def base(tmp_path: Path) -> Iterator:
    ruta = tmp_path / "caso.db"
    preparar_base(ruta)
    motor = crear_motor(f"sqlite:///{ruta.as_posix()}")
    with abrir_sesion(motor) as sesion:
        sembrar_catalogo(sesion)
        declarar_moneda_de_la_carpeta(
            sesion, "Bs", responsable="Ana", ahora=datetime(2026, 11, 2, 8, 0)
        )
        proyecto = crear_proyecto(sesion, OBRA, dominio=Dominio.CIVIL)
        declarar_moneda(sesion, proyecto, "Bs", responsable="Ana")
        sesion.commit()
        borrador = hoja.Borrador(fecha=FECHA, moneda="Bs", items_base=ITEMS)
        hoja.crear_primera_version(
            sesion, Catalogo(sesion), OBRA, borrador, fuente="Medición en sitio", responsable="Ana"
        )
        yield sesion
    motor.dispose()
    hoja_borradores.olvidar_todo()


def _abierto(sesion):
    abierta = hoja.abrir_version(sesion, Catalogo(sesion), OBRA, "001")
    return hoja_borradores.crear("ficha", "caso", OBRA, "001", abierta.borrador, abierta)


def _editar(sesion, vivo, rev, materiales, desperdicios=None, partida="OBRA-02"):
    return hoja_edicion.editar_apu(
        sesion, "ficha", vivo.id, rev, partida, "6", materiales, ["1"], ["2"], desperdicios
    )


def test_editar_apu_una_partida_sin_apu_se_rechaza_y_no_sube_el_rev(base):
    vivo = _abierto(base)
    with pytest.raises(hoja_edicion.PartidaSinApu):
        _editar(base, vivo, 0, ["1"], partida="NO-EXISTE")
    assert vivo.rev == 0


def test_editar_apu_sin_cambio_ni_desperdicios_no_sube_el_rev(base):
    vivo = _abierto(base)
    editado = _editar(base, vivo, 0, ["1"])
    assert editado.rev == 0 and editado.desperdicios == {}


def test_editar_apu_un_cambio_de_cantidad_sube_el_rev_y_deja_el_borrador_sin_trazas(base):
    vivo = _abierto(base)
    editado = _editar(base, vivo, 0, ["2"])
    assert editado.rev == 1
    assert editado.borrador.composiciones["OBRA-02"].materiales[0].cantidad == D(2)
    assert editado.desperdicios == {} and editado.vigentes_del_desperdicio == {}


def test_editar_apu_aplicar_sin_desglose_no_anota_nada(base):
    vivo = _abierto(base)
    editado = _editar(base, vivo, 0, ["2"], [""])
    assert editado.rev == 1
    assert editado.desperdicios == {} and editado.vigentes_del_desperdicio == {}


def test_editar_apu_un_desglose_se_anota_con_las_vigentes_y_las_trazas_sobreviven_sin_desperdicios(
    base,
):
    vivo = _abierto(base)
    editado = _editar(base, vivo, 0, ["0,8"], ["25"])
    traza = editado.desperdicios["OBRA-02"]
    assert [(t.descripcion, t.cantidad_neta, t.desperdicio_pct, t.cantidad) for t in traza] == [
        ("Cemento gris", D("0.8"), D("25"), D("1.0000"))
    ]
    assert editado.vigentes_del_desperdicio == {"OBRA-02": ()}
    # sin `desperdicios` las trazas del borrador no cambian
    otra = _editar(base, vivo, editado.rev, ["3"])
    assert otra.desperdicios["OBRA-02"] == traza
    assert otra.vigentes_del_desperdicio == {"OBRA-02": ()}


def test_editar_apu_quitar_el_desglose_lo_saca_del_borrador(base):
    vivo = _abierto(base)
    editado = _editar(base, vivo, 0, ["0,8"], ["25"])
    sin = _editar(base, vivo, editado.rev, ["1"], [""])
    assert sin.desperdicios == {} and sin.vigentes_del_desperdicio == {}
    assert sin.calculo is None
