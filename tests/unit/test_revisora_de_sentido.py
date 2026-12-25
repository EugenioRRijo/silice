"""T10 de la capacidad B: quién revisa el sentido en la instalación (especificación de B, §3.8,
«T10 une `proveedor_de_sentido` a `asistente.fabrica.proveedores`»).

`elegir_revisora` toma las ofertas de la fábrica para «sentido» y elige como `elegir_lectora` de A:
primero el proveedor que eligió el administrador y después los demás, sin cambiar en silencio (la
disponibilidad dice a dónde va el texto). Se queda con el primero que B ofrece
(`disponibilidad_de_sentido`: el permiso de la empresa y D2); si ninguno, con el primero que hay,
para que la pantalla diga por qué no. **Con D2 = «No», ningún proveedor de nube revisa un libro de
la empresa**, con o sin permiso. Sin red y sin clave: los proveedores son guionados.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from asistente import instalacion
from asistente.configuracion import ConfiguracionIA
from asistente.cotizaciones.envio import D2, D2_VIGENTE
from asistente.fabrica import APAGADO
from asistente.proveedores.base import Disponibilidad, ProveedorIA, Tarifa
from asistente.proveedores.guionado import ProveedorGuionado
from asistente.sentido.disponibilidad import SIN_PERMISO_D2, SIN_PERMISO_DE_LA_EMPRESA
from asistente.sentido.servicio import NO_CONECTADA, Revisora, disponibilidad, elegir_revisora

ACTIVO = ConfiguracionIA(activo=True, tope_usd=Decimal("1.5"))
CON_PERMISO = ConfiguracionIA(
    activo=True,
    sentido_en_la_nube=True,
    sentido_permiso_fecha="2026-12-14",
    sentido_permiso_carta="Carta ficticia 001",
)


def _tarifa(proveedor: ProveedorIA) -> Tarifa:
    return Tarifa(Decimal(3), Decimal(15)) if proveedor.envia_fuera_del_equipo else Tarifa(0, 0)  # type: ignore[arg-type]


def _nube() -> ProveedorGuionado:
    return ProveedorGuionado([], envia_fuera_del_equipo=True)


def _local() -> ProveedorGuionado:
    return ProveedorGuionado([], envia_fuera_del_equipo=False)


def test_d2_sigue_en_no():
    assert D2_VIGENTE is D2.NO


def test_apagado_no_hay_revisora_y_dice_por_que():
    ofertas = {"claude": (None, APAGADO), "ollama": (None, APAGADO), "gemini": (None, APAGADO)}
    revisora = elegir_revisora(
        ofertas, configuracion=ConfiguracionIA(), preferido="claude", tarifa_de=_tarifa
    )
    assert revisora.proveedor is None
    assert disponibilidad(revisora, Decimal(0)) == Disponibilidad(False, APAGADO)


@pytest.mark.parametrize(
    ("configuracion", "motivo"),
    [(ACTIVO, SIN_PERMISO_DE_LA_EMPRESA), (CON_PERMISO, SIN_PERMISO_D2)],
    ids=["sin-permiso", "con-permiso-y-d2-no"],
)
def test_con_d2_no_la_nube_no_revisa_libros_de_la_empresa(configuracion, motivo):
    nube = _nube()
    ofertas = {"claude": (nube, ""), "ollama": (None, "No hay un modelo local configurado.")}
    revisora = elegir_revisora(
        ofertas, configuracion=configuracion, preferido="claude", tarifa_de=_tarifa
    )
    # G5 (revisión de seguridad de T10): no lleva el proveedor que no se puede usar; la pantalla
    # sigue diciendo a dónde iría y por qué no.
    assert (revisora.proveedor, revisora.envia_fuera_del_equipo) == (
        None,
        nube.envia_fuera_del_equipo,
    )
    assert disponibilidad(revisora, Decimal(0)) == Disponibilidad(False, motivo)


def test_un_proveedor_que_no_sale_del_equipo_revisa_aunque_el_preferido_sea_de_nube():
    nube, local = _nube(), _local()
    ofertas = {"claude": (nube, ""), "ollama": (local, "")}
    revisora = elegir_revisora(
        ofertas, configuracion=CON_PERMISO, preferido="claude", tarifa_de=_tarifa
    )
    assert revisora.proveedor is local
    assert revisora.tarifa == Tarifa(0, 0)  # type: ignore[arg-type]
    assert disponibilidad(revisora, Decimal(0)).disponible


def test_el_preferido_va_primero_y_los_topes_llevan_el_costo_del_administrador():
    primero, segundo = _local(), _local()
    ofertas = {"claude": (segundo, ""), "ollama": (primero, "")}
    revisora = elegir_revisora(ofertas, configuracion=ACTIVO, preferido="ollama", tarifa_de=_tarifa)
    assert revisora.proveedor is primero
    assert revisora.topes.costo == Decimal("1.5")
    assert revisora.configuracion is ACTIVO


def test_sin_ningun_proveedor_el_motivo_es_el_del_preferido():
    ofertas = {"claude": (None, "Falta la clave."), "gemini": (None, "Solo casos construidos.")}
    revisora = elegir_revisora(ofertas, configuracion=ACTIVO, preferido="gemini", tarifa_de=_tarifa)
    assert (revisora.proveedor, revisora.motivo) == (None, "Solo casos construidos.")
    vacia = elegir_revisora({}, configuracion=ACTIVO, preferido="claude", tarifa_de=_tarifa)
    assert vacia.motivo == NO_CONECTADA


def test_la_revisora_de_la_instalacion_apagada_no_toca_la_clave(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(instalacion, "ruta_de_configuracion", lambda: tmp_path / "ia_config.json")

    def sin_clave() -> None:
        raise AssertionError("apagado no se toca la clave")

    monkeypatch.setattr(instalacion, "clave_de_la_instalacion", sin_clave)
    revisora = instalacion.revisora_de_sentido()
    assert isinstance(revisora, Revisora)
    assert disponibilidad(revisora, Decimal(0)) == Disponibilidad(False, APAGADO)
