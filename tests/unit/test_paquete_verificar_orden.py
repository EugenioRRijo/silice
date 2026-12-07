"""Caracterización del ORDEN de las comprobaciones de `verificar` cuando fallan varias a la vez.

El paquete verifica integridad: qué se informa primero importa. Cada caso combina dos o más
defectos construidos y fija el que `verificar` informa (el primero del orden: abrir -> manifiesto
-> formato -> integridad -> presupuesto -> firma -> cadena -> marca) y, en los avisos, su orden.
"""

from __future__ import annotations

import json
from datetime import datetime

from paquete.formato import CAMPO_NO_APROBADA
from paquete.verificar import ALTERADO, NO_VERIFICADO, RECHAZADO, EmpresaConocida, verificar
from seguridad import firma
from tests.fixtures.paquetes import (
    EMPRESA,
    canonico,
    con_archivo_rehecho,
    con_manifiesto,
    leer_zip,
    paquete,
    reempaquetar,
)

PAR = firma.generar_par()
RECIBIDO = datetime(2026, 11, 12, 10, 0)


def _ver(datos: bytes, estado: str = "activa", fecha=None, **mas):
    conocida = EmpresaConocida(EMPRESA, PAR.publica, estado, fecha)
    tabla = {firma.huella_completa(PAR.publica): conocida}
    return verificar(datos, buscar_empresa=tabla.get, recibido_en=RECIBIDO, **mas)


def _salida(v) -> tuple:
    return (v.estado, v.motivo, v.detalle)


def _cadena_alterada(datos: bytes) -> bytes:
    cadena = json.loads(leer_zip(datos)["cadena.json"])
    cadena["eslabones"][0]["usuario"] = "Otra Persona"
    return con_archivo_rehecho(datos, "cadena.json", canonico(cadena))


def test_la_integridad_va_antes_que_el_presupuesto_ilegible() -> None:
    datos = reempaquetar(paquete(par=PAR), {"presupuesto.json": b"{"})
    assert _salida(_ver(datos)) == (
        ALTERADO,
        "integridad",
        "presupuesto.json cambió después de firmarse",
    )


def test_el_presupuesto_ilegible_va_antes_que_la_firma() -> None:
    datos = con_archivo_rehecho(paquete(par=PAR), "presupuesto.json", b"{")  # firma vieja
    v = _ver(datos)
    assert v.estado == RECHAZADO and v.motivo == "rechazado"
    assert v.detalle.startswith("presupuesto.json no es un JSON válido: ")


def test_el_presupuesto_ilegible_va_antes_que_la_cadena() -> None:
    datos = con_archivo_rehecho(_cadena_alterada(paquete(par=None)), "presupuesto.json", b"[1,")
    assert _ver(datos).detalle.startswith("presupuesto.json no es un JSON válido: ")


def test_la_firma_va_antes_que_la_cadena_ilegible_o_alterada() -> None:
    mala = con_archivo_rehecho(paquete(par=PAR), "cadena.json", b"{")  # firma vieja
    assert _salida(_ver(mala)) == (
        ALTERADO,
        "firma",
        "la firma no es válida con la clave registrada",
    )
    alterada = _cadena_alterada(paquete(par=PAR))
    assert _salida(_ver(alterada)) == (
        ALTERADO,
        "firma",
        "la firma no es válida con la clave registrada",
    )


def test_la_firma_de_largo_malo_va_antes_que_buscar_la_empresa() -> None:
    llamadas: list[str] = []

    def buscar(huella: str):
        llamadas.append(huella)

    datos = reempaquetar(paquete(par=PAR), {"firma.ed25519": b"corta"})
    v = verificar(datos, buscar_empresa=buscar, recibido_en=RECIBIDO)
    assert _salida(v) == (ALTERADO, "firma", "firma.ed25519 no es una firma válida")
    assert llamadas == []


def test_la_cadena_ilegible_se_informa_con_el_error_del_lector_y_sin_cadena() -> None:
    v = _ver(con_archivo_rehecho(paquete(par=None), "cadena.json", b"{"))
    assert (v.estado, v.motivo) == (ALTERADO, "cadena")
    assert v.detalle.startswith("cadena.json no es un JSON válido: ")
    assert v.cadena is None


def test_la_cadena_alterada_va_antes_que_la_marca_incoherente() -> None:
    datos = con_manifiesto(_cadena_alterada(paquete(par=None)), **{CAMPO_NO_APROBADA: True})
    v = _ver(datos)
    assert _salida(v) == (ALTERADO, "cadena", "el eslabón de la versión 004 no cuadra")
    assert v.cadena is not None


def test_la_marca_incoherente_se_informa_con_la_cadena_ya_leida() -> None:
    v = _ver(con_manifiesto(paquete(par=None), **{CAMPO_NO_APROBADA: True}))
    assert _salida(v) == (
        ALTERADO,
        "marca",
        "la marca «Versión NO aprobada» del manifiesto no es la del informe: "
        "alguien la quitó o la cambió",
    )
    assert v.cadena is not None


def test_los_avisos_salen_en_orden_destinatario_y_luego_retirada() -> None:
    datos = paquete(par=PAR, destinatario="Otra Constructora, C.A.")
    v = _ver(datos, "retirada", datetime(2026, 11, 13), mi_empresa=("Mi Empresa", "abc"))
    assert v.retirada is True
    assert v.avisos == (
        "Este paquete se emitió para Otra Constructora, C.A..",
        "La clave del emisor se retiró después de que usted recibió este paquete.",
    )


def test_una_clave_retirada_recibida_tarde_no_marca_retirada_ni_avisa() -> None:
    v = _ver(paquete(par=PAR), "retirada", datetime(2026, 11, 11))
    assert (v.estado, v.motivo, v.retirada, v.avisos) == (
        NO_VERIFICADO,
        "retirada_tarde",
        False,
        (),
    )
