"""Decidir una propuesta de la lectura de cotizaciones (capacidad A, §3.7 y §3.8; RF-228 y RF-229;
tarea T8).

La propuesta sale del servicio real de T7 (`leer_cotizacion`) con el proveedor guionado: las filas
de `ia_propuestas` son las que escribe el producto, no unas hechas a mano. Datos FICTICIOS de
`tests/fixtures/mercado_ficticio.py` (carpeta en Bs, `hoy = 2026-10-25`, «Cemento gris» es
`MAT-001`); la cotización y la ferretería son inventadas.

Oráculos a mano:
- 3,00 USD del 20/10/2026 con la tasa del BCV de ese día, 36,50 Bs/USD: 3 × 36,50 = 109,50 Bs.
- Tolerancia de la tasa (P5): 1 % relativo, |declarada − BCV| / BCV > 0,01.
  Con BCV 36,50: 36,865 da 0,365/36,50 = 0,01 exacto (sin aviso); 36,87 da 0,37/36,50 = 0,0101…
  (con aviso); 36,00 da 0,50/36,50 = 0,0137… (con aviso).
"""

from __future__ import annotations

import ast
import json
from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from aplicacion import cotizaciones
from aplicacion.cifras import CifraInvalida
from aplicacion.cotizaciones import (
    Aceptada,
    LoDecidido,
    YaDecidida,
    aceptar_propuesta,
    aviso_de_tasa,
    rechazar_propuesta,
)
from aplicacion.mercado import NoExiste, ReglaDeMercado, estadisticas
from aplicacion.tablas_mercado import ObservacionDeMercado
from asistente.cotizaciones.envio import NombresConocidos
from asistente.cotizaciones.servicio import Documento, ResultadoLectura, leer_cotizacion
from asistente.propuestas import TipoPropuesta
from asistente.proveedores.base import FinTurno, LlamadaHerramienta, Tarifa, Turno, Uso
from asistente.proveedores.guionado import ProveedorGuionado
from asistente.registro import CapacidadIA, RegistroIA, crear_esquema_ia, ia_propuestas
from tests.fixtures.arquitectura import archivos, llamadas, ruta
from tests.fixtures.hoja_versiones_api import registrar_tasa_en
from tests.fixtures.mercado_ficticio import AHORA, HOY, RESPONSABLE, nueva_sesion

DIA_DE_LA_TASA = date(2026, 10, 20)
COTIZACION = (
    "Ferretería Demo: Cemento gris USD 3,00 el saco\n"
    "Ferretería Demo: tasa del día {tasa} Bs por dólar\n"
    "Ferretería Demo: Arena lavada Bs 1.250,50 el m3\n"
)


def _linea_del_cemento(tasa: str | None) -> dict[str, Any]:
    return {
        "insumo": "Cemento gris",
        "unidad": "saco",
        "precio": "3,00",
        "moneda": "USD",
        "tasa_declarada": tasa,
        "fecha": "2026-10-20",
        "validez_dias": 3,
        "proveedor": "Ferretería Demo",
        "iva_incluido": True,
        "flete_aparte": False,
        "condiciones": None,
        "cita": {
            "fragmento": "Cemento gris USD 3,00 el saco",
            "fragmento_moneda": None,
            "fragmento_tasa": None if tasa is None else f"tasa del día {tasa} Bs por dólar",
        },
    }


LINEA_DE_LA_ARENA: dict[str, Any] = {
    "insumo": "Arena lavada",
    "unidad": "m3",
    "precio": "1.250,50",
    "moneda": "Bs",
    "tasa_declarada": None,
    "fecha": None,
    "validez_dias": None,
    "proveedor": None,
    "iva_incluido": None,
    "flete_aparte": None,
    "condiciones": "a convenir el despacho",
    "cita": {
        "fragmento": "Arena lavada Bs 1.250,50 el m3",
        "fragmento_moneda": None,
        "fragmento_tasa": None,
    },
}


@pytest.fixture
def s() -> Iterator[Session]:
    for sesion in nueva_sesion():
        sesion.commit()  # la base en memoria es una sola conexión: sin transacción abierta
        crear_esquema_ia(sesion.get_bind())
        yield sesion


def _leer(s: Session, *, tasa: str | None = "36,50") -> int:
    """Una lectura del servicio real con dos propuestas pendientes: P1 (cemento, USD, con la tasa
    declarada `tasa`) y P2 (arena, Bs, sin fecha ni proveedor). Devuelve la sesión `ia_*`."""
    argumentos = {
        "transcripcion": None,
        "lineas": [_linea_del_cemento(tasa), LINEA_DE_LA_ARENA],
        "ilegibles": [],
    }
    llamada = LlamadaHerramienta("c1", "leer_cotizacion", argumentos)
    turno = Turno("", (llamada,), FinTurno.HERRAMIENTAS, Uso(entrada=900, salida=700), "guion-1")
    resultado = leer_cotizacion(
        Documento.de_texto(COTIZACION.format(tasa=tasa or "36,50")),
        ProveedorGuionado([turno]),
        registro=RegistroIA(s.connection(), ahora=lambda: AHORA),
        tarifa=Tarifa(Decimal(1), Decimal(2)),
        nombres=NombresConocidos(),
        gastado_en_el_mes=Decimal(0),
        reloj=iter((0.0, 1.5)).__next__,
    )
    assert isinstance(resultado, ResultadoLectura), resultado
    assert [p.id for p in resultado.propuestas] == ["P1", "P2"], resultado.rechazos
    s.commit()
    return resultado.sesion


def _estado(s: Session, sesion_ia: int, propuesta: str) -> tuple[str, str | None]:
    fila = s.execute(
        select(ia_propuestas.c.estado, ia_propuestas.c.decidida_por).where(
            ia_propuestas.c.sesion_id == sesion_ia, ia_propuestas.c.propuesta == propuesta
        )
    ).one()
    return fila.estado, fila.decidida_por


def _observaciones(s: Session) -> list[ObservacionDeMercado]:
    return list(s.scalars(select(ObservacionDeMercado).order_by(ObservacionDeMercado.id)))


def _como_propuesta(**cambios: object) -> LoDecidido:
    """Lo que la persona decide si acepta P1 tal cual, eligiendo `MAT-001`."""
    datos: dict[str, Any] = {
        "codigo": "MAT-001",
        "precio": "3,00",
        "moneda": "USD",
        "fecha": DIA_DE_LA_TASA,
        "nota": None,
    }
    datos.update(cambios)
    return LoDecidido(**datos)


def _aceptar(s: Session, sesion_ia: int, decidido: LoDecidido, propuesta: str = "P1") -> Aceptada:
    return aceptar_propuesta(
        s,
        sesion_ia=sesion_ia,
        propuesta=propuesta,
        decidido=decidido,
        responsable=RESPONSABLE,
        ahora=AHORA,
    )


# --- aceptar ------------------------------------------------------------------------------------


def test_aceptar_tal_cual_registra_la_observacion_de_la_cotizacion_y_queda_aceptada(s):
    sesion_ia = _leer(s)
    aceptada = _aceptar(s, sesion_ia, _como_propuesta())
    (fila,) = _observaciones(s)
    assert aceptada.observacion_id == fila.id
    assert aceptada.estado == "aceptada"
    assert (fila.lado, fila.codigo, fila.fuente_tipo) == ("compra", "MAT-001", "cotizacion")
    assert (fila.precio, fila.moneda, fila.fecha) == (Decimal("3.00"), "USD", DIA_DE_LA_TASA)
    assert fila.fuente == f"Cotización de Ferretería Demo (ia:{sesion_ia}:P1)"
    assert fila.nota == (
        "Tasa declarada: 36,50 Bs/USD; IVA incluido: sí; flete aparte: no; validez: 3 días"
    )
    assert (fila.responsable, fila.fecha_hora) == (RESPONSABLE, AHORA)
    assert _estado(s, sesion_ia, "P1") == ("aceptada", RESPONSABLE)
    assert _estado(s, sesion_ia, "P2") == ("pendiente", None)


def test_aceptar_confirma_la_observacion_y_el_estado_juntos(s):
    """«Confirma una vez» (§3.8, paso 4): deshacer después no borra ninguna de las dos cosas."""
    sesion_ia = _leer(s)
    _aceptar(s, sesion_ia, _como_propuesta())
    s.rollback()
    assert len(_observaciones(s)) == 1
    assert _estado(s, sesion_ia, "P1") == ("aceptada", RESPONSABLE)


def test_sin_proveedor_ni_condiciones_la_fuente_y_la_nota_dicen_solo_lo_que_hay(s):
    sesion_ia = _leer(s)
    decidido = LoDecidido("MAT-002", "1.250,50", "Bs", HOY, None)
    aceptada = _aceptar(s, sesion_ia, decidido, propuesta="P2")
    (fila,) = _observaciones(s)
    assert fila.fuente == f"Cotización (ia:{sesion_ia}:P2)"
    assert fila.nota == "Condiciones: a convenir el despacho"
    assert (fila.precio, fila.moneda, fila.fecha) == (Decimal("1250.50"), "Bs", HOY)
    # la cotización no traía fecha: ponerla no es editar (§3.3, elegir el insumo tampoco)
    assert aceptada.estado == "aceptada"


NOTA_DE_P1 = "Tasa declarada: 36,50 Bs/USD; IVA incluido: sí; flete aparte: no; validez: 3 días"


def test_la_nota_de_la_cotizacion_se_anexa_a_la_que_escribe_la_persona(s):
    """H5 de la revisión de T8: lo que declara la cotización (tasa, IVA, flete…) no se pierde."""
    sesion_ia = _leer(s)
    _aceptar(s, sesion_ia, _como_propuesta(nota="Llamar antes de ir."))
    assert _observaciones(s)[0].nota == f"Llamar antes de ir. {NOTA_DE_P1}"
    assert _estado(s, sesion_ia, "P1")[0] == "aceptada"


def test_una_nota_propia_en_blanco_deja_solo_la_de_la_cotizacion(s):
    sesion_ia = _leer(s)
    _aceptar(s, sesion_ia, _como_propuesta(nota="   "))
    assert _observaciones(s)[0].nota == NOTA_DE_P1


def test_la_nota_anexada_no_pasa_del_largo_maximo_y_conserva_entera_la_propia(s):
    """La nota de `mp_observacion` admite 500 caracteres: la propia va entera y lo de la
    cotización se recorta con «…» para caber."""
    propia = "N" * 480
    sesion_ia = _leer(s)
    _aceptar(s, sesion_ia, _como_propuesta(nota=propia))
    nota = _observaciones(s)[0].nota
    assert len(nota) == 500
    assert nota.startswith(f"{propia}. Tasa declarada")
    assert nota.endswith("…")


def test_una_nota_propia_de_mas_del_largo_maximo_se_rechaza_como_al_teclear(s):
    sesion_ia = _leer(s)
    with pytest.raises(ReglaDeMercado):
        _aceptar(s, sesion_ia, _como_propuesta(nota="N" * 501))
    assert _observaciones(s) == []
    assert _estado(s, sesion_ia, "P1")[0] == "pendiente"


def test_un_fallo_inesperado_del_aviso_no_deshace_la_aceptacion(s, monkeypatch, caplog):
    """H6 de la revisión de T8: el aviso es informativo; si falla, la aceptación queda y el aviso
    es `None` (la traza va al registro)."""

    def rota(*_args, **_kwargs):
        raise RuntimeError("tasa rota")

    monkeypatch.setattr(cotizaciones, "tasa_del_dia", rota)
    sesion_ia = _leer(s, tasa="40,00")
    aceptada = _aceptar(s, sesion_ia, _como_propuesta())
    assert aceptada.aviso_de_tasa is None
    assert len(_observaciones(s)) == 1
    assert _estado(s, sesion_ia, "P1")[0] == "aceptada"
    assert "tasa rota" in caplog.text


# --- aceptada frente a editada (§3.3) -----------------------------------------------------------


@pytest.mark.parametrize(
    ("cambios", "estado"),
    [
        ({}, "aceptada"),
        ({"precio": "3"}, "aceptada"),  # la misma cifra escrita de otra forma
        ({"precio": "3,000"}, "aceptada"),
        ({"codigo": "MAT-002"}, "aceptada"),  # elegir el insumo no es editar
        ({"nota": "otra nota"}, "aceptada"),
        ({"precio": "3,10"}, "editada"),
        ({"moneda": "Bs", "precio": "109,50"}, "editada"),
        ({"moneda": "Bs"}, "editada"),
        ({"fecha": date(2026, 10, 21)}, "editada"),
    ],
)
def test_aceptada_si_precio_moneda_y_fecha_son_los_propuestos_y_si_no_editada(s, cambios, estado):
    registrar_tasa_en(s, date(2026, 10, 21), "36.60")
    sesion_ia = _leer(s)
    aceptada = _aceptar(s, sesion_ia, _como_propuesta(**cambios))
    assert aceptada.estado == estado
    assert _estado(s, sesion_ia, "P1") == (estado, RESPONSABLE)
    (fila,) = _observaciones(s)
    decidido = _como_propuesta(**cambios)
    assert (fila.codigo, fila.moneda, fila.fecha) == (
        decidido.codigo,
        decidido.moneda,
        decidido.fecha,
    )


def test_la_editada_conserva_lo_propuesto_en_ia_propuestas(s):
    sesion_ia = _leer(s)
    _aceptar(s, sesion_ia, _como_propuesta(precio="3,10"))
    filas = s.execute(
        select(ia_propuestas.c.filas).where(
            ia_propuestas.c.sesion_id == sesion_ia, ia_propuestas.c.propuesta == "P1"
        )
    ).scalar_one()
    assert json.loads(filas)[0]["precio"] == "3,00"
    assert _observaciones(s)[0].precio == Decimal("3.10")


# --- una sola vez: 409 --------------------------------------------------------------------------


def test_aceptar_dos_veces_deja_una_observacion_y_la_segunda_es_ya_decidida(s):
    sesion_ia = _leer(s)
    primera = _aceptar(s, sesion_ia, _como_propuesta())
    with pytest.raises(YaDecidida, match="ya está aceptada"):
        _aceptar(s, sesion_ia, _como_propuesta(precio="9,99"))
    assert [f.id for f in _observaciones(s)] == [primera.observacion_id]
    assert _estado(s, sesion_ia, "P1") == ("aceptada", RESPONSABLE)


def test_rechazar_despues_de_aceptar_es_ya_decidida_y_no_cambia_nada(s):
    sesion_ia = _leer(s)
    _aceptar(s, sesion_ia, _como_propuesta())
    with pytest.raises(YaDecidida):
        rechazar_propuesta(s, sesion_ia=sesion_ia, propuesta="P1", responsable="luis", ahora=AHORA)
    assert _estado(s, sesion_ia, "P1") == ("aceptada", RESPONSABLE)


def test_si_otra_decision_gana_entre_leer_y_marcar_se_deshace_la_observacion(s, monkeypatch):
    """La carrera de dos peticiones (§3.8, paso 3): la propuesta estaba pendiente al leerla, pero
    otra decisión la marca antes del `UPDATE … WHERE estado = 'pendiente'`. `decidir_con_conteo`
    no cambia ninguna fila y la aceptación se deshace entera, con su observación."""
    sesion_ia = _leer(s)
    registrar = cotizaciones.registrar_observacion

    def registrar_y_que_otro_rechace(*args: object, **kwargs: Any) -> int:
        ident = registrar(*args, **kwargs)
        RegistroIA(s.connection()).decidir_con_conteo(sesion_ia, "P1", "rechazada", "luis")
        return ident

    monkeypatch.setattr(cotizaciones, "registrar_observacion", registrar_y_que_otro_rechace)
    with pytest.raises(YaDecidida):
        _aceptar(s, sesion_ia, _como_propuesta())
    assert _observaciones(s) == []
    assert _estado(s, sesion_ia, "P1") == ("pendiente", None)


# --- una falla deja la propuesta pendiente ------------------------------------------------------


@pytest.mark.parametrize(
    ("cambios", "error"),
    [
        ({"codigo": "MAT-999"}, NoExiste),
        ({"precio": "3.5"}, CifraInvalida),
        ({"precio": "0"}, ReglaDeMercado),
        ({"moneda": "EUR"}, ReglaDeMercado),
        ({"fecha": date(2026, 10, 26)}, ReglaDeMercado),  # posterior a hoy
    ],
)
def test_una_falla_al_registrar_deja_la_propuesta_pendiente_y_sin_observacion(s, cambios, error):
    sesion_ia = _leer(s)
    with pytest.raises(error):
        _aceptar(s, sesion_ia, _como_propuesta(**cambios))
    assert _observaciones(s) == []
    assert _estado(s, sesion_ia, "P1") == ("pendiente", None)
    # y se puede aceptar después, ya corregida
    assert _aceptar(s, sesion_ia, _como_propuesta()).estado == "aceptada"


def test_una_falla_al_marcar_deshace_la_observacion(s, monkeypatch):
    sesion_ia = _leer(s)

    def falla(*args: object, **kwargs: object) -> int:
        raise RuntimeError("la base se cayó")

    monkeypatch.setattr(RegistroIA, "decidir_con_conteo", falla)
    with pytest.raises(RuntimeError):
        _aceptar(s, sesion_ia, _como_propuesta())
    assert _observaciones(s) == []
    assert _estado(s, sesion_ia, "P1") == ("pendiente", None)


# --- qué propuesta se puede decidir -------------------------------------------------------------


@pytest.mark.parametrize(("sesion_extra", "propuesta"), [(0, "P9"), (1, "P1")])
def test_una_propuesta_que_no_existe_es_no_existe(s, sesion_extra, propuesta):
    sesion_ia = _leer(s)
    # H3 de la revisión de T9: el mensaje dice la lectura y no repite el id que llegó de fuera.
    with pytest.raises(NoExiste) as error:
        _aceptar(s, sesion_ia + sesion_extra, _como_propuesta(), propuesta=propuesta)
    assert str(error.value) == (
        f"No hay esa propuesta en la lectura de cotización n.º {sesion_ia + sesion_extra}."
    )
    with pytest.raises(NoExiste):
        rechazar_propuesta(
            s,
            sesion_ia=sesion_ia + sesion_extra,
            propuesta=propuesta,
            responsable=RESPONSABLE,
            ahora=AHORA,
        )
    assert _observaciones(s) == []


def test_una_propuesta_de_armar_con_ia_no_se_decide_aqui(s):
    """Solo las de una lectura (`capacidad="cotizaciones"`, tipo `observacion_precio`): ninguna
    otra propuesta entra a `mp_observacion` por esta puerta."""
    registro = RegistroIA(s.connection(), ahora=lambda: AHORA)
    armar = registro.iniciar(
        capacidad=CapacidadIA.ARMAR,
        proyecto="OF",
        version_partida="001",
        proveedor="guion",
        modelo="guion-1",
        pedido="{}",
        topes={},
    )
    registro.propuesta(armar, "P1", "ambiente", "pendiente", {}, [], [{"id": "A"}])
    lectura = registro.iniciar(
        capacidad=CapacidadIA.COTIZACIONES,
        proyecto="",
        version_partida="",
        proveedor="guion",
        modelo="guion-1",
        pedido="{}",
        topes={},
    )
    registro.propuesta(lectura, "P1", "ambiente", "pendiente", {}, [], [{"id": "A"}])
    s.commit()
    for sesion_ia in (armar, lectura):
        with pytest.raises(NoExiste):
            _aceptar(s, sesion_ia, _como_propuesta())
        assert _estado(s, sesion_ia, "P1") == ("pendiente", None)
    assert _observaciones(s) == []


def test_el_tipo_de_la_observacion_es_el_del_asistente():
    assert cotizaciones.TIPO_OBSERVACION_PRECIO == TipoPropuesta.OBSERVACION_PRECIO.value


# --- rechazar -----------------------------------------------------------------------------------


def test_rechazar_marca_rechazada_y_no_escribe_en_mp_observacion(s):
    sesion_ia = _leer(s)
    estado = rechazar_propuesta(
        s, sesion_ia=sesion_ia, propuesta="P2", responsable=RESPONSABLE, ahora=AHORA
    )
    assert estado == "rechazada"
    assert _estado(s, sesion_ia, "P2") == ("rechazada", RESPONSABLE)
    assert _estado(s, sesion_ia, "P1") == ("pendiente", None)
    assert _observaciones(s) == []
    s.rollback()  # ya estaba confirmada
    assert _estado(s, sesion_ia, "P2") == ("rechazada", RESPONSABLE)
    with pytest.raises(YaDecidida, match="ya está rechazada"):
        rechazar_propuesta(
            s, sesion_ia=sesion_ia, propuesta="P2", responsable=RESPONSABLE, ahora=AHORA
        )


# --- la tasa declarada es solo un dato (§3.7, RF-228) -------------------------------------------


@pytest.mark.parametrize("tasa", ["36,50", "99,00", None])
def test_la_tasa_declarada_no_cambia_estadisticas(s, tasa):
    """3,00 USD del 20/10 entran con la tasa del BCV de ese día: 3 × 36,50 = 109,50 Bs, declare la
    cotización la tasa que declare (o ninguna)."""
    registrar_tasa_en(s, DIA_DE_LA_TASA, "36.50")
    sesion_ia = _leer(s, tasa=tasa)
    _aceptar(s, sesion_ia, _como_propuesta())
    cifras = estadisticas(s, lado="compra", codigo="MAT-001", hoy=HOY)
    assert (cifras.n, cifras.convertidas, cifras.sin_tasa) == (1, 1, 0)
    assert cifras.minimo == cifras.maximo == Decimal("109.50")


@pytest.mark.parametrize(
    ("declarada", "aviso"),
    [
        ("36,50", None),
        ("36,865", None),  # 1 % exacto: no pasa la tolerancia
        (
            "36,87",
            "La cotización declara 36,87 Bs/USD; la del BCV del 20/10/2026 es 36,50. "
            "Sílice usa la del BCV.",
        ),
        (
            "36,00",
            "La cotización declara 36,00 Bs/USD; la del BCV del 20/10/2026 es 36,50. "
            "Sílice usa la del BCV.",
        ),
        (None, None),
    ],
)
def test_el_aviso_de_la_tasa_sale_por_encima_de_la_tolerancia(s, declarada, aviso):
    registrar_tasa_en(s, DIA_DE_LA_TASA, "36.50")
    assert aviso_de_tasa(s, declarada, DIA_DE_LA_TASA) == aviso


@pytest.mark.parametrize(
    ("declarada", "hay_aviso"),
    [
        ("36,135", False),  # |36,135 − 36,50| / 36,50 = 0,365 / 36,50 = 1 % exacto: no pasa
        ("36,13", True),  # 0,37 / 36,50 = 1,0137 %: pasa
    ],
)
def test_la_tolerancia_del_1_por_ciento_vale_tambien_por_debajo_de_la_tasa_del_bcv(
    s, declarada, hay_aviso
):
    """P5 de A (RF-228): el 1 % es relativo a la tasa del BCV y simétrico; el borde de arriba
    (36,865 y 36,87) ya lo fija `test_el_aviso_de_la_tasa_sale_por_encima_de_la_tolerancia`."""
    registrar_tasa_en(s, DIA_DE_LA_TASA, "36.50")
    assert (aviso_de_tasa(s, declarada, DIA_DE_LA_TASA) is not None) is hay_aviso


def test_sin_tasa_del_bcv_de_ese_dia_el_aviso_lo_dice(s):
    registrar_tasa_en(s, date(2026, 10, 19), "36.40")
    assert aviso_de_tasa(s, "36,50", DIA_DE_LA_TASA) == (
        "sin tasa del BCV del 20/10/2026 para comparar"
    )


def test_al_aceptar_el_aviso_usa_la_fecha_de_la_cotizacion_y_no_bloquea(s):
    registrar_tasa_en(s, DIA_DE_LA_TASA, "36.50")
    sesion_ia = _leer(s, tasa="40,00")
    aceptada = _aceptar(s, sesion_ia, _como_propuesta(fecha=HOY))
    assert aceptada.aviso_de_tasa == (
        "La cotización declara 40,00 Bs/USD; la del BCV del 20/10/2026 es 36,50. "
        "Sílice usa la del BCV."
    )
    assert aceptada.estado == "editada"  # cambió la fecha
    assert len(_observaciones(s)) == 1


def test_al_aceptar_sin_fecha_en_la_cotizacion_el_aviso_usa_la_de_la_observacion(s):
    sesion_ia = _leer(s)
    aceptada = _aceptar(
        s, sesion_ia, LoDecidido("MAT-002", "1.250,50", "Bs", HOY, None), propuesta="P2"
    )
    assert aceptada.aviso_de_tasa is None  # P2 no declara tasa
    assert aviso_de_tasa(s, "36,50", HOY) == "sin tasa del BCV del 25/10/2026 para comparar"


# --- la única puerta (ADR 13) -------------------------------------------------------------------


def test_solo_la_aceptacion_lleva_una_propuesta_a_mp_observacion():
    """Ningún otro camino de `api/` ni de `aplicacion/` registra una observación a partir de una
    propuesta: `registrar_observacion` la llaman teclear (la ruta), la compra recibida y la
    aceptación, y solo la aceptación lee `ia_propuestas`. Un precio leído por la IA entra al
    cálculo solo con la decisión de una persona."""
    produccion = [*archivos("api"), *archivos("aplicacion")]
    llaman = {ruta(a) for a in produccion if llamadas(a, "registrar_observacion")}
    assert llaman == {
        "api/rutas/mercado.py",
        "aplicacion/procura.py",
        "aplicacion/cotizaciones.py",
    }
    leen_propuestas = {
        ruta(a) for a in produccion if "ia_propuestas" in a.read_text(encoding="utf-8")
    }
    assert leen_propuestas == {"aplicacion/cotizaciones.py"}


#: Los paquetes de producción donde se busca otra puerta a `mp_observacion` (H1 de la revisión de
#: T8). Las migraciones (`migraciones/`) crean la tabla y quedan fuera.
PRODUCCION = ("api", "aplicacion", "asistente", "adapters", "ml", "paquete", "scripts", "operacion")
#: Donde puede aparecer la tabla: la lógica del estudio de mercado, su tabla y la lista de tablas
#: del paquete de entrega.
DONDE_VIVE_LA_TABLA = {
    "aplicacion/mercado.py",
    "aplicacion/tablas_mercado.py",
    "paquete/anexos.py",
}


def _nombra(archivo: Path, nombre: str) -> bool:
    """`archivo` usa `nombre` de cualquier forma: lo importa (también con otro nombre, `as`), lo
    llama, lo nombra o accede a él como atributo (`mercado.registrar_observacion`)."""
    for nodo in ast.walk(ast.parse(archivo.read_text(encoding="utf-8"))):
        if isinstance(nodo, ast.ImportFrom) and any(a.name == nombre for a in nodo.names):
            return True
        if (isinstance(nodo, ast.Name) and nodo.id == nombre) or (
            isinstance(nodo, ast.Attribute) and nodo.attr == nombre
        ):
            return True
    return False


def test_la_guardia_de_la_unica_puerta_ve_un_alias(tmp_path):
    archivo = tmp_path / "otra_puerta.py"
    archivo.write_text(
        "from aplicacion.mercado import registrar_observacion as anotar\n\n\n"
        "def f(s):\n    return anotar(s)\n",
        encoding="utf-8",
    )
    assert _nombra(archivo, "registrar_observacion")
    assert not llamadas(archivo, "registrar_observacion")  # por qué no basta mirar las llamadas


def test_en_toda_la_produccion_la_tabla_y_su_registro_tienen_su_lista_cerrada():
    """H1 de la revisión de T8: en ningún paquete de producción hay otra puerta al estudio de
    mercado. `registrar_observacion` (también con alias o como atributo) solo la usan teclear (la
    ruta), la compra recibida y la aceptación (su módulo solo la define);
    `ObservacionDeMercado(` y el texto `mp_observacion`, solo donde vive la tabla."""
    produccion = [a for paquete in PRODUCCION for a in archivos(paquete)]
    assert len({ruta(a).split("/")[0] for a in produccion}) == len(PRODUCCION)
    usan = {ruta(a) for a in produccion if _nombra(a, "registrar_observacion")}
    assert usan == {
        "api/rutas/mercado.py",
        "aplicacion/procura.py",
        "aplicacion/cotizaciones.py",
    }
    construyen = {
        ruta(a) for a in produccion if "ObservacionDeMercado(" in a.read_text(encoding="utf-8")
    }
    nombran_la_tabla = {
        ruta(a) for a in produccion if "mp_observacion" in a.read_text(encoding="utf-8")
    }
    assert construyen <= DONDE_VIVE_LA_TABLA, construyen
    assert nombran_la_tabla <= DONDE_VIVE_LA_TABLA, nombran_la_tabla
