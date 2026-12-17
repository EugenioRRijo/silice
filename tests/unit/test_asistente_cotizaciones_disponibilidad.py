"""Quién lee las cotizaciones y por qué no (capacidad A, §3.9, §3.10 y §3.12; RNF-31 y RNF-32; T9).

`elegir_lectora` toma las ofertas de la fábrica para la capacidad «cotizaciones» y devuelve la
lectora (el proveedor y su tarifa) o `SinLectora` con su categoría y su motivo, que la API responde
con 503. Nunca cambia de proveedor en silencio (RS4-5): prueba primero el que eligió el
administrador. Con D2 = «No» (Eugenio, 2026-12-12) la nube no se ofrece, y sin un modelo local la
lectura no está autorizada: el estudio de mercado sigue tecleando (RNF-31). Sin red: los proveedores
son el guionado.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from asistente.cotizaciones import envio
from asistente.cotizaciones.disponibilidad import (
    CategoriaSinLectura,
    Lectora,
    SinLectora,
    con_el_tope_mensual,
    destino,
    elegir_lectora,
    formatos,
    sin_lectura,
)
from asistente.cotizaciones.envio import D2, MotivoDeNoEnvio
from asistente.cotizaciones.servicio import (
    EstadoLectura,
    LecturaNegada,
    MotivoDeNegativa,
    ResultadoLectura,
)
from asistente.fabrica import APAGADO, NO_AUTORIZADO, SIN_MODELO_LOCAL
from asistente.orquestador import MotivoFin
from asistente.proveedores.base import ProveedorIA, Tarifa
from asistente.proveedores.guionado import ProveedorGuionado

TARIFA = Tarifa(Decimal(1), Decimal(2))
NUBE = ProveedorGuionado([], nombre="claude", modelo="claude-opus-5-5", envia_fuera_del_equipo=True)
LOCAL = ProveedorGuionado([], nombre="ollama", modelo="m")
NO_RESPONDE = "El servicio de Ollama no responde (OSError)."


def _tarifa(_proveedor: ProveedorIA) -> Tarifa:
    return TARIFA


def _elegir(ofertas, preferido: str = "claude", *, activo: bool = True):
    return elegir_lectora(ofertas, preferido=preferido, activo=activo, tarifa_de=_tarifa)


def test_con_el_asistente_apagado_la_categoria_es_apagado():
    ofertas = {"claude": (None, APAGADO), "ollama": (None, APAGADO)}
    assert _elegir(ofertas, activo=False) == SinLectora(CategoriaSinLectura.APAGADO, APAGADO)


def test_con_d2_no_y_sin_modelo_local_la_lectura_no_esta_autorizada():
    """Lo que ve la persona hoy en el producto con el asistente encendido (D2 = «No»)."""
    ofertas = {"claude": (None, NO_AUTORIZADO), "ollama": (None, SIN_MODELO_LOCAL)}
    assert _elegir(ofertas) == SinLectora(
        CategoriaSinLectura.NO_AUTORIZADO,
        "La empresa no autorizo que sus cotizaciones salgan del equipo (D2 = «No»): solo se "
        "ofrece el modelo local. No hay un modelo local configurado.",
    )


def test_un_modelo_local_que_no_responde_es_sin_conexion():
    ofertas = {"claude": (None, NO_AUTORIZADO), "ollama": (None, NO_RESPONDE)}
    assert _elegir(ofertas) == SinLectora(CategoriaSinLectura.SIN_CONEXION, NO_RESPONDE)


def test_si_el_preferido_no_esta_se_ofrece_el_otro_con_su_tarifa():
    ofertas = {"claude": (None, NO_AUTORIZADO), "ollama": (LOCAL, "")}
    assert _elegir(ofertas, "claude") == Lectora(LOCAL, TARIFA)


def test_con_los_dos_disponibles_gana_el_que_eligio_el_administrador():
    ofertas = {"claude": (NUBE, ""), "ollama": (LOCAL, "")}
    assert _elegir(ofertas, "ollama").proveedor is LOCAL  # type: ignore[union-attr]
    assert _elegir(ofertas, "claude").proveedor is NUBE  # type: ignore[union-attr]


def test_la_tarifa_es_la_del_proveedor_elegido():
    vistos: list[ProveedorIA] = []

    def tarifa_de(proveedor: ProveedorIA) -> Tarifa:
        vistos.append(proveedor)
        return TARIFA

    elegir_lectora(
        {"claude": (None, NO_AUTORIZADO), "ollama": (LOCAL, "")},
        preferido="claude",
        activo=True,
        tarifa_de=tarifa_de,
    )
    assert vistos == [LOCAL]


@pytest.mark.parametrize(
    ("gastado", "queda"),
    [(Decimal("4.99"), True), (Decimal(5), False), (Decimal("5.01"), False)],
)
def test_el_tope_mensual_se_cumple_al_llegar(gastado: Decimal, queda: bool):
    """RNF-32: 5 USD por instalación; con 5 o más, no hay lectora."""
    lectora = Lectora(LOCAL, TARIFA)
    elegida = con_el_tope_mensual(lectora, gastado)
    if queda:
        assert elegida is lectora
    else:
        assert elegida == SinLectora(
            CategoriaSinLectura.TOPE_MENSUAL,
            "Se alcanzó el tope mensual de gasto en lectura automática de la instalación; "
            "teclee la observación.",
        )


def test_sin_lectora_el_tope_mensual_no_cambia_la_categoria():
    apagada = SinLectora(CategoriaSinLectura.APAGADO, APAGADO)
    assert con_el_tope_mensual(apagada, Decimal(9)) is apagada


def _resultado(motivo: MotivoFin, estado: EstadoLectura, categoria: str = "") -> ResultadoLectura:
    return ResultadoLectura(1, estado, motivo, "mensaje", categoria=categoria)


@pytest.mark.parametrize("categoria", ["sin_conexion", "clave_invalida", "otro"])
def test_un_error_del_proveedor_es_503_con_su_categoria(categoria: str):
    resultado = _resultado(MotivoFin.ERROR_DE_PROVEEDOR, EstadoLectura.FALLIDA, categoria)
    assert sin_lectura(resultado) == SinLectora(CategoriaSinLectura(categoria), "mensaje")


def test_el_tope_de_tiempo_es_503_con_su_propia_categoria():
    """Con el error del adaptador («otro») o sin él (el turno volvió tarde), la categoría es la del
    tope de tiempo."""
    for categoria in ("otro", ""):
        resultado = _resultado(MotivoFin.TOPE_DE_TIEMPO, EstadoLectura.FALLIDA, categoria)
        assert sin_lectura(resultado) == SinLectora(CategoriaSinLectura.TOPE_DE_TIEMPO, "mensaje")


@pytest.mark.parametrize(
    ("motivo", "estado"),
    [
        (MotivoFin.FIN_DEL_MODELO, EstadoLectura.COMPLETA),
        (MotivoFin.LIMITE_DE_SALIDA, EstadoLectura.INCOMPLETA),
        (MotivoFin.ESQUEMA_INVALIDO, EstadoLectura.INCOMPLETA),
        (MotivoFin.REHUSADO, EstadoLectura.FALLIDA),
    ],
)
def test_una_lectura_que_el_proveedor_contesto_no_es_503(motivo: MotivoFin, estado: EstadoLectura):
    assert sin_lectura(_resultado(motivo, estado)) is None


def test_de_las_negativas_solo_el_tope_mensual_es_503():
    tope = LecturaNegada(MotivoDeNegativa.TOPE_MENSUAL, "tope")
    assert sin_lectura(tope) == SinLectora(CategoriaSinLectura.TOPE_MENSUAL, "tope")
    for motivo in (*MotivoDeNegativa, *MotivoDeNoEnvio):
        if motivo is not MotivoDeNegativa.TOPE_MENSUAL:
            assert sin_lectura(LecturaNegada(motivo, "x")) is None, motivo


def test_las_categorias_son_las_de_la_especificacion_y_las_del_proveedor():
    assert [c.value for c in CategoriaSinLectura] == [
        "apagado",
        "no_autorizado",
        "sin_conexion",
        "tope_mensual",
        "clave_invalida",
        "otro",
        "tope_de_tiempo",
    ]


def test_el_destino_dice_este_equipo_o_el_servicio():
    assert destino(LOCAL) == "este equipo"
    assert destino(NUBE) == "claude"


def test_los_formatos_dependen_de_los_adjuntos_y_de_d2(monkeypatch):
    assert formatos(LOCAL) == ("texto", "pdf")
    con_adjuntos = ProveedorGuionado([], admite_adjuntos=True)
    assert formatos(con_adjuntos) == ("texto", "pdf", "png", "jpeg")
    nube = ProveedorGuionado([], envia_fuera_del_equipo=True, admite_adjuntos=True)
    monkeypatch.setattr(envio, "D2_VIGENTE", D2.SOLO_TEXTO)
    assert formatos(nube) == ("texto", "pdf")  # una imagen no se puede limpiar de nombres
    monkeypatch.setattr(envio, "D2_VIGENTE", D2.SI)
    assert formatos(nube) == ("texto", "pdf", "png", "jpeg")
