"""El contrato de la capacidad B en el paquete `asistente.sentido` (especificación de B, §2.3 y T0).

`TipoSentido`, `Componente`, `PartidaVista`, `Aviso` y `Revisor` salen de `scripts.medicion_ia`
(la API no puede importar `scripts`) y la traducción del libro a la vista, `vista_de_libro`, sale
del banco de desarrollo: cada decisión vive en un solo lugar y la medición la importa de ahí.

Oráculo de la vista, independiente del lector: el `.xlsx` construido se abre con openpyxl y los
precios salen de la siembra (`INSUMOS`), no de lo que leyó Sílice.
"""

from __future__ import annotations

import io
from dataclasses import fields
from decimal import Decimal

import pytest
from openpyxl import load_workbook

from adapters.hoja_empresa.lector import leer_libro
from asistente.sentido import contrato
from asistente.sentido.vista import vista_de_libro
from tests.fixtures.libros_empresa import INSUMOS, PartidaSinApu, Siembra, construir_libro

#: Una partida escrita a mano, sin hoja APU (L2), con un precio que no es cantidad de nadie.
SIN_APU = PartidaSinApu(7, "E.999.000.001", "Limpieza final de obra (ficticia)", "m2",
                        Decimal("40"), Decimal("123.45"))  # fmt: skip


@pytest.fixture(scope="module")
def construido():
    return construir_libro(siembra=Siembra(partidas_sin_apu=(SIN_APU,)))


@pytest.fixture(scope="module")
def vista(construido):
    return vista_de_libro(leer_libro(construido.datos, "construido.xlsx"))


def test_scripts_medicion_ia_usa_el_mismo_contrato_que_asistente() -> None:
    """Un solo lugar: lo que importa la medición es el mismo objeto que el del paquete."""
    import scripts.medicion_ia as mi
    from scripts.medicion_ia import banco_sentido

    for nombre in ("TipoSentido", "TIPOS_SENTIDO", "Componente", "PartidaVista", "Aviso",
                   "Revisor"):  # fmt: skip
        assert getattr(mi, nombre) is getattr(contrato, nombre), nombre
    assert banco_sentido.vista_de_libro is vista_de_libro
    assert not hasattr(banco_sentido, "_vista")


def test_la_vista_trae_cada_partida_del_presupuesto_con_y_sin_apu(construido, vista) -> None:
    assert [p.fila for p in vista] == sorted(construido.filas_partida.values())
    sin_apu = [p for p in vista if p.hoja is None]
    assert [(p.descripcion, p.rendimiento, p.componentes) for p in sin_apu] == [
        (SIN_APU.descripcion, None, ())
    ]
    assert all(p.componentes for p in vista if p.hoja is not None)


def test_las_celdas_de_la_vista_existen_y_dicen_lo_que_la_vista_dice(construido, vista) -> None:
    libro = load_workbook(io.BytesIO(construido.datos), data_only=True)

    def valor(celda: str):
        hoja, ref = celda.split("!")
        assert hoja in libro.sheetnames, celda
        return libro[hoja][ref].value

    for p in vista:
        assert valor(p.celdas["descripcion"]) == p.descripcion
        assert valor(p.celdas["unidad"]) == p.unidad
        if p.hoja is not None:
            assert Decimal(str(valor(p.celdas["rendimiento"]))) == p.rendimiento
        for c in p.componentes:
            assert Decimal(str(valor(c.celda))) == c.cantidad, c


def test_la_vista_no_trae_ningun_precio(construido, vista) -> None:
    """Ningún componente tiene campo de precio, y ningún precio de la siembra que no sea también
    una cantidad o un rendimiento aparece entre las cifras de la vista."""
    assert {f.name for f in fields(contrato.Componente)} == {
        "codigo", "descripcion", "unidad", "cantidad", "celda"
    }  # fmt: skip
    sembradas = {a.rendimiento for a in construido.apus} | {
        cantidad
        for a in construido.apus
        for _, cantidad in (*a.materiales, *a.mano_obra, *a.equipos, *a.mano_obra_destajo)
    }
    solo_precios = ({i.precio for i in INSUMOS} | {SIN_APU.precio}) - sembradas
    assert SIN_APU.precio in solo_precios  # la prueba no es vacía
    cifras = {p.rendimiento for p in vista} | {c.cantidad for p in vista for c in p.componentes}
    assert not solo_precios & cifras
    texto = repr(vista)
    assert "123.45" not in texto
    assert "precio" not in texto.casefold()
