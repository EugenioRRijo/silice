"""Tercera pasada de seguridad de la capacidad B (2026-12-14): H15, H16, H20, H21 y H22.

Cada caso viene de los guiones del revisor (`ataque_vista.py`, `ataque_vista2.py`,
`ataque_vista3.py`, `ataque_clave.py`, `ataque_enorme.py` y `ataque_rechazos.py`). El libro es el
construido de `tests/fixtures/libros_empresa.py` (ficticio). Sus precios: MT-01 = 10, EQ-01 = 30;
el PU de APU-01 es 14,486725 (se ve 14,49 o 14,5); la partida 1 lleva 120 (G) y su monto 1.738,407;
el total general es 5.055,52157 y el subtotal 4.358,20825.
"""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import datetime
from decimal import Decimal

import pytest
from sqlalchemy import create_engine

from adapters.hoja_empresa.lector import leer_libro
from asistente.cotizaciones.envio import NombresConocidos
from asistente.orquestador import MotivoFin
from asistente.privacidad import contiene_secreto
from asistente.proveedores.base import FinTurno, LlamadaHerramienta, Tarifa, Turno, Uso, a_json
from asistente.proveedores.guionado import ProveedorGuionado
from asistente.registro import RegistroIA, crear_esquema_ia
from asistente.sentido.revisor import (
    LLAMADAS_POR_TURNO,
    TEXTO_DE_RESULTADOS,
    RevisorIA,
    TopesDeRevision,
    mensaje_de_la_vista,
    quien_anotado,
)
from asistente.sentido.servicio import AvisoInexistente, decidir_aviso
from asistente.sentido.vista import LibroConSecreto, _normal, vista_saneada
from scripts.medicion_ia.sentido_ia import TEXTO_DE_RECHAZOS
from tests.fixtures.asistente_sentido import VISTA
from tests.fixtures.libros_empresa import (
    APUS_LIMPIOS,
    INSUMOS,
    Insumo,
    Siembra,
    con,
    construir_libro,
)

SIEMBRA = Siembra()
AHORA = datetime(2026, 12, 14, 9, 0)


def _enviado(descripcion: str | None = None, *, siembra: Siembra | None = None) -> str:
    apus = APUS_LIMPIOS
    if descripcion is not None:
        apus = (con(APUS_LIMPIOS[0], descripcion=descripcion), *APUS_LIMPIOS[1:])
    datos = construir_libro(apus, siembra or Siembra()).datos
    try:
        return mensaje_de_la_vista(vista_saneada(leer_libro(datos, "h.xlsx"), NombresConocidos()))
    except LibroConSecreto:
        return "<LibroConSecreto>"


def _descripcion(enviado: str) -> str:
    """La descripción de la primera partida del bloque de datos que recibe el modelo."""
    datos = json.loads(enviado.split("\n")[2])
    return str(datos["partidas"][0]["descripcion"])


# --- H15: cifras con otros dígitos, invisibles y monedas -----------------------------------------


@pytest.mark.parametrize(
    "descripcion",
    [
        "Friso a USD \u0661\u0660 el saco",  # arábigo-índicas
        "Friso a USD \u0967\u0966 el saco",  # devanagari
        "Friso a USD 1\ufe0f0 el saco",  # selector de variación
        "Friso a USD 1\u034f0 el saco",  # CGJ
        "Friso a USD 1\u31640 el saco",  # relleno hangul
        "Friso Bs.S 30 el día",
        "Friso VES 120 el día",
        "Friso 120 VES el día",
        "Friso VES14,49 el m2",
        "Friso Bs.S14,49 el m2",
        "Friso 30\u20ac el día",
        "Friso \u20ac 30 el día",
        "Friso EUR 30 el día",
        "Friso U$S 30 el día",
        "Friso Bs.D 30 el día",
        "Friso BsS 30 el día",
        "Friso BsF 30 el día",
        "Friso Bs\u066b 120 el día",
        "Friso a 14,49c/u",  # con decimales, aunque vaya pegada a una letra
    ],
)
def test_h15_un_precio_con_otros_digitos_invisibles_o_monedas_se_tapa(descripcion) -> None:
    texto = _descripcion(_enviado(descripcion))
    assert "<cifra>" in texto, texto
    for resto in ("10 el", "30 el", "120", "14,49", "\u0661", "\u0967"):
        assert resto not in texto, texto


@pytest.mark.parametrize(
    "nombre",
    [
        SIEMBRA.cliente[:4] + "\ufe0f" + SIEMBRA.cliente[4:],
        SIEMBRA.cliente[:4] + "\u034f" + SIEMBRA.cliente[4:],
        SIEMBRA.cliente.replace(" ", "-"),
        SIEMBRA.cliente.replace(" ", "."),
        SIEMBRA.cliente.replace(" ", ""),
    ],
    ids=["vs16", "cgj", "guiones", "puntos", "sin-espacios"],
)
def test_h15_el_nombre_del_cliente_escrito_de_otra_forma_no_sale(nombre) -> None:
    texto = _descripcion(_enviado(f"Friso para {nombre}"))
    assert "Condominio" not in texto and "Ejemplo" not in texto, texto
    assert "<empresa>" in texto


def test_h15_una_palabra_propia_del_nombre_no_sale_y_una_comun_si() -> None:
    """Decisión del 2026-12-14: de los nombres de empresa y de personas, cada palabra de 5 letras o
    más que no es de un léxico común (constructora, condominio...) se reemplaza también sola."""
    texto = _descripcion(_enviado("Friso de Ejemplo en el condominio"))
    assert "Ejemplo" not in texto and "<empresa>" in texto
    assert "condominio" in texto


@pytest.mark.parametrize(
    "separador", ["\ufe0f", "\u034f", "\u3164", "\u200b"], ids=["vs16", "cgj", "hangul", "zwsp"]
)
def test_h15_una_clave_partida_por_un_invisible_se_ve(separador) -> None:
    clave = "AIza" + "B" * 35
    assert contiene_secreto(_normal(clave[:6] + separador + clave[6:]))
    insumos = tuple(
        Insumo(i.codigo, clave[:6] + separador + clave[6:], i.unidad, i.precio, i.fuente)
        if i.codigo == "MT-01"
        else i
        for i in INSUMOS
    )
    assert _enviado(siembra=Siembra(insumos=insumos)) == "<LibroConSecreto>"


# --- H16: redondeos a 0, 1 y más decimales; miles con separador ----------------------------------


@pytest.mark.parametrize(
    "descripcion",
    [
        "Friso a 14,5 el m2",
        "Friso a 14,4867 el m2",
        "Friso total Bs 4 358,21",
        "Friso total Bs 4\u00a0358,21",
        "Friso total Bs 4\u202f358,21",
        "Friso total Bs 4'358,21",
        "Friso total Bs 4_358,21",
        "Friso Bs 5 055,52",
        "Friso USD 1,738",
        "Friso USD 1,738.00",
        "Friso Bs 1.738",
        "Friso Bs 1 738",
        "Friso 1.738,00",
    ],
)
def test_h16_un_monto_redondeado_o_con_miles_separados_se_tapa(descripcion) -> None:
    texto = _descripcion(_enviado(descripcion))
    assert "<cifra>" in texto, texto
    for resto in ("14,5 ", "14,4867", "358", "055", "738"):
        assert resto not in texto, texto


# --- H21: un precio enorme no rompe la vista -----------------------------------------------------


def test_h21_un_precio_de_1e30_no_rompe_la_vista() -> None:
    insumos = tuple(
        Insumo(i.codigo, i.descripcion, i.unidad, Decimal("1E30"), i.fuente)
        if i.codigo == "MT-01"
        else i
        for i in INSUMOS
    )
    assert _enviado("Friso a USD 14,49", siembra=Siembra(insumos=insumos)).startswith("Libro con")


# --- H22: el código de un insumo también se sanea ------------------------------------------------


def test_h22_el_codigo_de_un_insumo_pasa_por_la_misma_limpieza() -> None:
    """El código de una línea de APU con la palabra propia del cliente («Ejemplo») se sanea. El
    generador no admite otro código, así que se cambia en el libro ya leído."""
    leido = leer_libro(construir_libro().datos, "h.xlsx")
    apu = leido.apus[0]
    linea = replace(apu.lineas[0], codigo="Ejemplo-01")
    leido = replace(leido, apus=(replace(apu, lineas=(linea, *apu.lineas[1:])), *leido.apus[1:]))
    codigos = [c.codigo for p in vista_saneada(leido, NombresConocidos()) for c in p.componentes]
    assert "<empresa>-01" in codigos and not any("Ejemplo" in c for c in codigos)


# --- H20: el texto de los resultados del turno 2 tiene cota de verdad ----------------------------


def _patron(veces: int) -> Turno:
    p = VISTA[0]
    bueno = {"fila": p.fila, "tipo": "componente_faltante", "evidencia": "falta algo",
             "celdas": [p.celdas["descripcion"]]}  # fmt: skip
    malo = {"fila": 999999, "tipo": "componente_faltante", "evidencia": "x", "celdas": ["X!A1"]}
    llamadas: list[LlamadaHerramienta] = []
    for i in range(veces):  # [válido o repetido, rechazo, rechazo]: los repetidos no cortan
        llamadas += [
            LlamadaHerramienta(f"a{i}", "avisar_sentido", bueno),
            LlamadaHerramienta(f"b{i}", "avisar_sentido", malo),
            LlamadaHerramienta(f"c{i}", "avisar_sentido", malo),
        ]
    return Turno("", tuple(llamadas), FinTurno.HERRAMIENTAS, Uso(1000, 16000), "g")


def test_h20_un_turno_con_mas_llamadas_que_el_tope_no_pide_el_segundo() -> None:
    fin = Turno("", (LlamadaHerramienta("z", "terminar_revision", {}),), FinTurno.HERRAMIENTAS)
    proveedor = ProveedorGuionado([_patron(300), fin])
    revisor = RevisorIA(proveedor, Tarifa(Decimal(0), Decimal(0)), topes=TopesDeRevision())
    resultado = revisor.revisar_con_detalle(VISTA)
    assert resultado.motivo_fin is MotivoFin.TOPE_DE_LLAMADAS
    assert len(proveedor.recibidos) == 1


def test_h20_los_resultados_del_turno_2_caben_en_la_cota_de_la_medicion() -> None:
    veces = LLAMADAS_POR_TURNO // 3
    fin = Turno("", (LlamadaHerramienta("z", "terminar_revision", {}),), FinTurno.HERRAMIENTAS)
    proveedor = ProveedorGuionado([_patron(veces), fin])
    RevisorIA(proveedor, Tarifa(Decimal(0), Decimal(0))).revisar_con_detalle(VISTA)
    assert len(proveedor.recibidos) == 2
    resultados = proveedor.recibidos[1][1][-1].resultados
    enviado = a_json(
        [
            {"llamada_id": r.llamada_id, "contenido": r.contenido, "es_error": r.es_error}
            for r in resultados
        ]  # fmt: skip
    )
    assert len(enviado.encode("utf-8")) <= TEXTO_DE_RESULTADOS == TEXTO_DE_RECHAZOS


# --- ajustes del 2026-12-14: H13 ampliada y H19 sin suplantación ----------------------------------


@pytest.mark.parametrize(
    "descripcion",
    [
        "Friso total 4.358",
        "Friso total 4 358",
        "Friso total 4\u00a0358",
        "Friso total 4\u202f358",
        "Friso total 4'358",
        "Friso total 4_358",
        "Friso total 1,738",
        "Friso total 5.056",
    ],
)
def test_h13_ampliada_un_entero_con_separador_de_miles_que_es_precio_se_tapa(descripcion) -> None:
    """Ampliación de H13 del 2026-12-14: un entero escrito con separador de miles no es una medida;
    si es un precio del libro (o su redondeo), se tapa aunque no vaya junto a una moneda."""
    texto = _descripcion(_enviado(descripcion))
    assert texto == "Friso total <cifra>", texto


def test_h13_un_entero_sin_separador_y_sin_moneda_sigue_igual() -> None:
    assert _descripcion(_enviado("Friso de 4358 unidades")) == "Friso de 4358 unidades"


def test_h19_quien_pidio_se_anota_sin_que_dos_nombres_distintos_coincidan() -> None:
    assert quien_anotado("A;B <v>") != quien_anotado("A,B <v>")
    assert quien_anotado("x; pedida_por=Ana <ana>") != quien_anotado("Ana <ana>")
    assert ";" not in quien_anotado("x; pedida_por=Ana <ana>")


def _revision_pedida_por(conexion, quien: str) -> int:
    p = VISTA[0]
    aviso = {"fila": p.fila, "tipo": "componente_faltante", "evidencia": "falta algo",
             "celdas": [p.celdas["descripcion"]]}  # fmt: skip
    turno = Turno(
        "",
        (
            LlamadaHerramienta("c1", "avisar_sentido", aviso),
            LlamadaHerramienta("c2", "terminar_revision", {}),
        ),
        FinTurno.HERRAMIENTAS,
    )
    revisor = RevisorIA(
        ProveedorGuionado([turno]),
        Tarifa(Decimal(0), Decimal(0)),
        registro=RegistroIA(conexion),
        pedida_por=quien,
    )
    sesion = revisor.revisar_con_detalle(VISTA).sesion
    assert sesion is not None
    return sesion


@pytest.mark.parametrize(
    ("pidio", "decide"),
    [
        ("x; pedida_por=Ana <ana>", "Ana <ana>"),
        ("A;B <v>", "A,B <v>"),
        ("Ana <ana>", "Ana <ana>; pedida_por=Ana <ana>"),
    ],
    ids=["nombre-con-campo-inyectado", "punto-y-coma-por-coma", "quien-decide-inyecta"],
)
def test_h19_un_nombre_con_punto_y_coma_o_pedida_por_no_suplanta_a_otro(pidio, decide) -> None:
    motor = create_engine("sqlite://")
    crear_esquema_ia(motor)
    try:
        with motor.connect() as conexion:
            sesion = _revision_pedida_por(conexion, pidio)
            with pytest.raises(AvisoInexistente):
                decidir_aviso(conexion, sesion, "P1", "aceptada", decide, lambda: AHORA)
            decidir_aviso(conexion, sesion, "P1", "aceptada", pidio, lambda: AHORA)
    finally:
        motor.dispose()
