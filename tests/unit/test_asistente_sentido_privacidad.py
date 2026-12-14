"""T4 de la capacidad B: la lista blanca ampliada y el permiso de la empresa (especificación §3.5).

`privacidad.vista_para_sentido(vista)` es la única función que arma lo que ve el modelo de un
libro: descripciones, unidades, rendimientos, insumos con su cantidad y las celdas, cada texto con
`limpiar` y cada cifra con `texto_de_cifra` (coma decimal), nunca con `_n`. Nada de precios, montos,
totales, PORTADA ni parámetros del libro.

El permiso (`ConfiguracionIA.sentido_en_la_nube`) arranca apagado, exige la fecha y la referencia de
la carta de la empresa, y aun encendido no basta mientras D2 sea «No» (`D2_VIGENTE`, decisión de
Eugenio del 2026-12-12: nada de la empresa sale a la nube).
"""

from __future__ import annotations

import json
from decimal import Decimal

import pytest

from adapters.hoja_empresa.lector import leer_libro
from aplicacion.cifras import texto_de_cifra
from asistente import privacidad
from asistente.configuracion import ConfiguracionIA, guardar, leer
from asistente.cotizaciones import envio
from asistente.fabrica import APAGADO
from asistente.proveedores.base import Disponibilidad, a_json
from asistente.proveedores.guionado import ProveedorGuionado
from asistente.sentido.contrato import Aviso, Componente, PartidaVista
from asistente.sentido.disponibilidad import (
    SIN_PERMISO_D2,
    SIN_PERMISO_DE_LA_EMPRESA,
    disponibilidad_de_sentido,
)
from asistente.sentido.validacion import Causa, Rechazo, validar_aviso
from asistente.sentido.vista import vista_de_libro
from tests.fixtures.libros_empresa import INSUMOS, PARAMETROS, Siembra, construir_libro

LOSA = PartidaVista(
    fila=5,
    descripcion="Concreto f'c 210 en losa (ficticio)",
    unidad="m3",
    hoja="APU-01",
    rendimiento=Decimal("1.234"),
    componentes=(
        Componente("MT-01", "Cemento gris (ficticio)", "saco", Decimal("7.5"), "APU-01!E10"),
    ),
    celdas={
        "descripcion": "PRESUPUESTO!D5",
        "unidad": "PRESUPUESTO!E5",
        "rendimiento": "APU-01!F19",
    },
)
VACIADO = PartidaVista(
    fila=7,
    descripcion="Vaciado de losa maciza (ficticio)",
    unidad="m3",
    hoja=None,
    rendimiento=None,
    componentes=(),
    celdas={"descripcion": "PRESUPUESTO!D7", "unidad": "PRESUPUESTO!E7"},
)

#: La instantánea exacta, escrita a mano.
INSTANTANEA = (
    '{"partidas":['
    '{"celdas":{"descripcion":"PRESUPUESTO!D5","rendimiento":"APU-01!F19",'
    '"unidad":"PRESUPUESTO!E5"},'
    '"componentes":[{"cantidad":"7,5","celda":"APU-01!E10","codigo":"MT-01",'
    '"descripcion":"Cemento gris (ficticio)","unidad":"saco"}],'
    '"descripcion":"Concreto f\'c 210 en losa (ficticio)","fila":5,"rendimiento":"1,234",'
    '"unidad":"m3"},'
    '{"celdas":{"descripcion":"PRESUPUESTO!D7","unidad":"PRESUPUESTO!E7"},'
    '"descripcion":"Vaciado de losa maciza (ficticio)","fila":7,"unidad":"m3"}'
    "]}"
)


def test_la_vista_para_el_modelo_es_la_instantanea_exacta() -> None:
    assert a_json(privacidad.vista_para_sentido((LOSA, VACIADO))) == INSTANTANEA


def test_el_rendimiento_va_con_coma_decimal_y_solo_lo_citado_pasa() -> None:
    """1,234 es uno coma doscientos treinta y cuatro: con `_n` llegaría «1.234», que la regla de la
    casa lee como mil doscientos treinta y cuatro."""
    (partida,) = privacidad.vista_para_sentido((LOSA,))["partidas"]
    assert partida["rendimiento"] == "1,234" != privacidad._n(LOSA.rendimiento)
    aviso = {"fila": 5, "tipo": "rendimiento_fuera_de_rango", "celdas": ["APU-01!F19"]}
    assert isinstance(validar_aviso({**aviso, "evidencia": "rinde 1,234"}, (LOSA,)), Aviso)
    rechazo = validar_aviso({**aviso, "evidencia": "rinde 1234"}, (LOSA,))
    assert isinstance(rechazo, Rechazo) and rechazo.causa is Causa.CIFRA_NO_CITADA


def test_cada_texto_se_limpia_y_se_corta_a_80() -> None:
    sucia = PartidaVista(
        fila=9,
        descripcion="Friso\u200b liso\x07 " + "x" * 100,
        unidad="m2\u202e",
        hoja=None,
        rendimiento=None,
        componentes=(),
        celdas={"descripcion": "PRESUPUESTO!D9", "unidad": "PRESUPUESTO!E9"},
    )
    (partida,) = privacidad.vista_para_sentido((sucia,))["partidas"]
    assert partida["descripcion"] == ("Friso liso " + "x" * 100)[:80]
    assert partida["unidad"] == "m2"


def test_de_un_libro_construido_no_sale_ningun_precio_ni_la_portada_ni_los_parametros() -> None:
    siembra = Siembra()
    construido = construir_libro(siembra=siembra)
    vista = vista_de_libro(leer_libro(construido.datos, "construido.xlsx"))
    datos = privacidad.vista_para_sentido(vista)
    texto = a_json(datos)
    for dato in (siembra.cliente, siembra.obra, siembra.contratista, siembra.ubicacion,
                 siembra.autor, siembra.moneda, siembra.fecha_texto):  # fmt: skip
        assert dato not in texto, dato
    for nombre in PARAMETROS:
        assert f'"{nombre}"' not in texto, nombre
    assert "precio" not in texto.casefold() and "total" not in texto.casefold()
    sembradas = {a.rendimiento for a in construido.apus} | {
        cantidad
        for a in construido.apus
        for _, cantidad in (*a.materiales, *a.mano_obra, *a.equipos, *a.mano_obra_destajo)
    }
    solo_precios = {i.precio for i in INSUMOS} - sembradas
    assert solo_precios  # la prueba no es vacía
    cifras = {
        valor
        for partida in datos["partidas"]
        for valor in [
            partida.get("rendimiento"),
            *(c["cantidad"] for c in partida.get("componentes", [])),
        ]
        if valor is not None
    }
    assert not cifras & {texto_de_cifra(p) for p in solo_precios}
    assert json.loads(texto) == datos  # es JSON y nada más


# --- el permiso de la empresa y D2 -------------------------------------------------------------


def test_el_permiso_arranca_apagado_y_exige_la_fecha_y_la_carta(tmp_path) -> None:
    assert ConfiguracionIA().sentido_en_la_nube is False
    with pytest.raises(ValueError, match="carta"):
        ConfiguracionIA(sentido_en_la_nube=True)
    with pytest.raises(ValueError, match="carta"):
        ConfiguracionIA(sentido_en_la_nube=True, sentido_permiso_fecha="2026-12-14")
    con_carta = ConfiguracionIA(
        activo=True,
        sentido_en_la_nube=True,
        sentido_permiso_fecha="2026-12-14",
        sentido_permiso_carta="Carta ficticia 001",
    )
    ruta = tmp_path / "ia_config.json"
    guardar(ruta, con_carta)
    assert leer(ruta) == con_carta


class _NoDisponible(ProveedorGuionado):
    def disponible(self) -> Disponibilidad:
        return Disponibilidad(False, "Falta registrar la clave de IA de la empresa.")


ACTIVO = ConfiguracionIA(activo=True)
CON_PERMISO = ConfiguracionIA(
    activo=True,
    sentido_en_la_nube=True,
    sentido_permiso_fecha="2026-12-14",
    sentido_permiso_carta="Carta ficticia 001",
)


@pytest.mark.parametrize(
    ("configuracion", "proveedor", "esperada"),
    [
        (ConfiguracionIA(), ProveedorGuionado([]), Disponibilidad(False, APAGADO)),
        (
            ACTIVO,
            _NoDisponible([]),
            Disponibilidad(False, "Falta registrar la clave de IA de la empresa."),
        ),
        (ACTIVO, ProveedorGuionado([]), Disponibilidad(True)),
        (
            ACTIVO,
            ProveedorGuionado([], envia_fuera_del_equipo=True),
            Disponibilidad(False, SIN_PERMISO_DE_LA_EMPRESA),
        ),
        (
            CON_PERMISO,
            ProveedorGuionado([], envia_fuera_del_equipo=True),
            Disponibilidad(False, SIN_PERMISO_D2),
        ),
    ],
    ids=[
        "apagado",
        "proveedor-no-disponible",
        "local",
        "nube-sin-permiso",
        "nube-con-permiso-y-d2-no",
    ],
)
def test_la_disponibilidad_de_b(configuracion, proveedor, esperada) -> None:
    assert envio.D2_VIGENTE is envio.D2.NO  # la decisión vigente
    assert disponibilidad_de_sentido(configuracion, proveedor) == esperada


def test_con_d2_que_deja_salir_el_texto_y_el_permiso_b_esta_disponible_en_la_nube(
    monkeypatch,
) -> None:
    """La tabla de D2 vive en `envio`: si algún día D2 deja salir el texto, el permiso decide."""
    nube = ProveedorGuionado([], envia_fuera_del_equipo=True)
    monkeypatch.setattr(envio, "D2_VIGENTE", envio.D2.SOLO_TEXTO)
    assert disponibilidad_de_sentido(CON_PERMISO, nube) == Disponibilidad(True)
    assert disponibilidad_de_sentido(ACTIVO, nube) == Disponibilidad(
        False, SIN_PERMISO_DE_LA_EMPRESA
    )


# --- H5: el permiso no se enciende con un texto ---------------------------------------------------


@pytest.mark.parametrize(
    "campos",
    [
        {"activo": "si"},
        {"sentido_en_la_nube": "no", "sentido_permiso_fecha": "2026-12-14",
         "sentido_permiso_carta": "Carta ficticia 001"},
        {"sentido_en_la_nube": True, "sentido_permiso_fecha": "x",
         "sentido_permiso_carta": "Carta ficticia 001"},
        {"sentido_en_la_nube": True, "sentido_permiso_fecha": "2026-14-02",
         "sentido_permiso_carta": "Carta ficticia 001"},
        {"sentido_en_la_nube": True, "sentido_permiso_fecha": "2026-12-14",
         "sentido_permiso_carta": "x"},
        {"sentido_en_la_nube": True, "sentido_permiso_fecha": "2026-12-14",
         "sentido_permiso_carta": "- - -"},
    ],
    ids=["activo-texto", "permiso-texto", "fecha-x", "fecha-invalida", "carta-x",
         "carta-sin-letras"],
)  # fmt: skip
def test_h5_el_permiso_exige_tipos_y_datos_de_verdad(campos) -> None:
    with pytest.raises(ValueError):
        ConfiguracionIA(**campos)


def test_h5_un_ia_config_editado_a_mano_con_textos_vuelve_a_la_configuracion_apagada(
    tmp_path,
) -> None:
    ruta = tmp_path / "ia_config.json"
    ruta.write_text(
        json.dumps(
            {"activo": True, "sentido_en_la_nube": "no", "sentido_permiso_fecha": "x",
             "sentido_permiso_carta": "x"}
        ),
        encoding="utf-8",
    )  # fmt: skip
    configuracion = leer(ruta)
    assert configuracion == ConfiguracionIA()
    nube = ProveedorGuionado([], envia_fuera_del_equipo=True)
    assert not disponibilidad_de_sentido(configuracion, nube).disponible
