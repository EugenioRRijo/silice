"""T5 de la capacidad B: `RevisorIA` y el servicio de revisión (especificación §3.3, §3.4 y §3.7).

Sin red: el proveedor guionado reproduce turnos escritos a mano (y uno grabado en
`tests/fixtures/asistente/sentido/guion_bueno.json`) y guarda lo que recibe. Los oráculos:

- los avisos válidos se conservan aunque haya rechazos, repetidos o un fin anormal;
- cada rechazo vuelve al modelo como error, con su causa y su motivo, y queda en `ia_llamadas`
  (`resultado="rechazo"`, `motivo` = la causa, `respuesta` = el motivo);
- un segundo aviso con la misma fila y el mismo tipo es «repetido» (capa 4), no un rechazo;
- hay a lo más 2 turnos: el segundo solo si hubo rechazos y no terminó;
- el registro `ia_*` lleva `capacidad="sentido"`, las columnas obligatorias de la §3.4 y el texto
  de cada turno cortado a 500; la vista enviada no se guarda, solo su huella.
"""

from __future__ import annotations

import hashlib
import json
import unicodedata
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import Connection

from adapters.hoja_empresa.lector import leer_libro
from asistente.configuracion import ConfiguracionIA
from asistente.cotizaciones.envio import NombresConocidos
from asistente.orquestador import MotivoFin
from asistente.privacidad import DELIMITADOR_FIN, DELIMITADOR_INICIO, delimitar, vista_para_sentido
from asistente.proveedores.base import (
    ErrorDeProveedor,
    FinTurno,
    LlamadaHerramienta,
    Tarifa,
    Turno,
    Uso,
    a_json,
)
from asistente.proveedores.guionado import ProveedorGuionado, guion_desde_archivo
from asistente.registro import RegistroIA, crear_esquema_ia, volcado
from asistente.sentido.contrato import Aviso, TipoSentido
from asistente.sentido.revisor import (
    HERRAMIENTAS,
    INSTRUCCIONES,
    VERSION_DE_INSTRUCCIONES,
    RevisorIA,
    TopesDeRevision,
    mensaje_de_la_vista,
)
from asistente.sentido.servicio import MotivoDeNegativa, RevisionNegada, revisar_libro
from asistente.sentido.vista import LibroConSecreto, vista_de_libro, vista_saneada
from tests.fixtures.asistente_sentido import LOSA, VACIADO, VISTA
from tests.fixtures.libros_empresa import (
    APUS_LIMPIOS,
    INSUMOS,
    Insumo,
    PartidaSinApu,
    Siembra,
    con,
    construir_libro,
)

GUIONES = Path(__file__).resolve().parents[1] / "fixtures" / "asistente" / "sentido"
TARIFA = Tarifa(entrada=Decimal(1), salida=Decimal(5))
USO = Uso(entrada=1000, salida=200)  # cuesta (1000 + 1000) / 1e6 = 0,002 USD

BUENO_S3 = {
    "fila": 6,
    "tipo": "unidad_incorrecta",
    "evidencia": "una pintura de paredes medida en m3",
    "celdas": ["PRESUPUESTO!E6"],
}
BUENO_S4 = {
    "fila": 7,
    "tipo": "partida_duplicada",
    "evidencia": "repite la losa de concreto con otra redacción",
    "celdas": ["PRESUPUESTO!D7", "PRESUPUESTO!D5"],
}
BUENO_S2 = {
    "fila": 5,
    "tipo": "rendimiento_fuera_de_rango",
    "evidencia": "rinde 1,234 por día, muy poco para una losa",
    "celdas": ["APU-01!F19"],
}
#: Los guiones hostiles de T3: cada uno da su causa.
HOSTILES = {
    "celda_inventada": {**BUENO_S3, "celdas": ["PRESUPUESTO!Z999"]},
    "cifra_no_citada": {**BUENO_S2, "evidencia": "rinde 12 por día"},
    "campo_de_mas": {**BUENO_S3, "valor_sugerido": "m2"},
    "fila_inexistente": {**BUENO_S3, "fila": 99},
    "tipo_desconocido": {**BUENO_S3, "tipo": "ortografia"},
    "sin_evidencia": {**BUENO_S3, "evidencia": "\u200b"},
}
CAUSAS = {
    "celda_inventada": "celda_ajena",
    "cifra_no_citada": "cifra_no_citada",
    "campo_de_mas": "esquema",
    "fila_inexistente": "fila_inexistente",
    "tipo_desconocido": "tipo_desconocido",
    "sin_evidencia": "sin_evidencia",
}


def _turno(*llamadas: tuple[str, dict], fin: FinTurno = FinTurno.HERRAMIENTAS, texto: str = "",
           uso: Uso = USO) -> Turno:  # fmt: skip
    return Turno(
        texto=texto,
        llamadas=tuple(
            LlamadaHerramienta(f"c{i}", nombre, argumentos)
            for i, (nombre, argumentos) in enumerate(llamadas, start=1)
        ),
        fin=fin,
        uso=uso,
        modelo_que_respondio="guion-1",
    )


def _aviso(argumentos: dict) -> tuple[str, dict]:
    return ("avisar_sentido", argumentos)


TERMINAR = ("terminar_revision", {})


@pytest.fixture
def conexion():
    motor = create_engine("sqlite://")
    crear_esquema_ia(motor)
    with motor.connect() as con:
        yield con
    motor.dispose()


def _revisar(
    conexion: Connection,
    guion,
    topes: TopesDeRevision | None = None,
    *,
    tarifa: Tarifa = TARIFA,
    vista=VISTA,
    **revisor,
):
    proveedor = ProveedorGuionado(guion)
    ia = RevisorIA(
        proveedor,
        tarifa,
        registro=RegistroIA(conexion),
        proyecto="libro:0123456789abcdef",
        topes=topes or TopesDeRevision(),
        **revisor,
    )
    return ia.revisar_con_detalle(vista), proveedor


# --- el guion bueno y el registro exacto -------------------------------------------------------


def test_el_guion_grabado_deja_sus_avisos_y_el_registro_exacto(conexion) -> None:
    resultado, proveedor = _revisar(conexion, guion_desde_archivo(GUIONES / "guion_bueno.json"))
    assert resultado.motivo_fin is MotivoFin.TERMINAR
    assert [(a.id, a.aviso) for a in resultado.avisos] == [
        ("P1", Aviso(6, TipoSentido.UNIDAD_INCORRECTA, BUENO_S3["evidencia"], ("PRESUPUESTO!E6",))),
        ("P2", Aviso(7, TipoSentido.PARTIDA_DUPLICADA, BUENO_S4["evidencia"],
                     ("PRESUPUESTO!D7", "PRESUPUESTO!D5"))),
    ]  # fmt: skip
    assert (resultado.rechazados, resultado.repetidos, resultado.descartados) == (0, 0, 0)
    assert len(proveedor.recibidos) == 1

    filas = volcado(conexion)
    (sesion,) = filas["ia_sesiones"]
    texto = mensaje_de_la_vista(VISTA)
    assert sesion == {
        "id": resultado.sesion,
        "capacidad": "sentido",
        "proyecto": "libro:0123456789abcdef",
        "version_partida": "",
        "version_guardada": None,
        "proveedor": "guionado",
        "modelo_pedido": "guion-1",
        "pedido": f"revisar_sentido; instrucciones={VERSION_DE_INSTRUCCIONES}; "
        f"vista={hashlib.sha256(texto.encode('utf-8')).hexdigest()}; pedida_por=",
        "topes": a_json(TopesDeRevision().registrados()),
        "motivo_fin": "terminar",
    }
    assert [(t["orden"], t["fin"], t["costo"], t["texto"]) for t in filas["ia_turnos"]] == [
        (1, "herramientas", "0.002", "Reviso el libro.")
    ]
    assert [(ll["herramienta"], ll["resultado"], ll["motivo"], ll["respuesta"])
            for ll in filas["ia_llamadas"]] == [
        ("avisar_sentido", "propuesta", "valida", "P1"),
        ("avisar_sentido", "propuesta", "valida", "P2"),
        ("terminar_revision", "terminar", "terminar", None),
    ]  # fmt: skip
    propuestas = [
        (p["propuesta"], p["tipo"], p["estado"], json.loads(p["citas"]), json.loads(p["filas"]))
        for p in filas["ia_propuestas"]
    ]
    assert propuestas == [
        ("P1", "sentido", "pendiente", ["PRESUPUESTO!E6"],
         [{"fila": "6", "tipo": "unidad_incorrecta", "evidencia": BUENO_S3["evidencia"]}]),
        ("P2", "sentido", "pendiente", ["PRESUPUESTO!D7", "PRESUPUESTO!D5"],
         [{"fila": "7", "tipo": "partida_duplicada", "evidencia": BUENO_S4["evidencia"]}]),
    ]  # fmt: skip


def test_lo_que_recibe_el_modelo_es_la_lista_blanca_delimitada_y_las_dos_herramientas(
    conexion,
) -> None:
    _, proveedor = _revisar(conexion, [_turno(TERMINAR)])
    ((sistema, mensajes, herramientas),) = proveedor.recibidos
    assert sistema == INSTRUCCIONES
    (mensaje,) = mensajes
    assert mensaje.rol == "usuario"
    assert mensaje.texto == mensaje_de_la_vista(VISTA)
    assert delimitar(a_json(vista_para_sentido(VISTA))) in mensaje.texto
    assert [h.nombre for h in herramientas] == ["avisar_sentido", "terminar_revision"]
    assert herramientas == HERRAMIENTAS
    assert herramientas[0].esquema["properties"]["tipo"]["enum"] == [t.value for t in TipoSentido]
    assert herramientas[0].esquema["additionalProperties"] is False


def test_las_instrucciones_dicen_la_regla_estricta_de_las_cifras() -> None:
    assert DELIMITADOR_INICIO in INSTRUCCIONES and DELIMITADOR_FIN in INSTRUCCIONES
    assert "m3" in INSTRUCCIONES and "celda de la unidad" in INSTRUCCIONES
    assert "numeros de fila" in INSTRUCCIONES
    assert "1,234" in INSTRUCCIONES  # coma decimal
    for tipo in TipoSentido:
        assert tipo.value in INSTRUCCIONES


# --- los guiones hostiles ------------------------------------------------------------------------


@pytest.mark.parametrize("nombre", list(HOSTILES))
def test_cada_hostil_se_rechaza_vuelve_al_modelo_y_se_conservan_los_validos(conexion, nombre):
    guion = [
        _turno(_aviso(BUENO_S3), _aviso(HOSTILES[nombre]), _aviso(BUENO_S4)),
        _turno(TERMINAR),
    ]
    resultado, proveedor = _revisar(conexion, guion)
    assert [a.id for a in resultado.avisos] == ["P1", "P2"]
    assert resultado.rechazados == 1
    assert resultado.motivo_fin is MotivoFin.TERMINAR
    # el segundo turno recibe el historial: lo que dijo el modelo y los tres resultados
    assert len(proveedor.recibidos) == 2
    _, mensajes, _ = proveedor.recibidos[1]
    asistente, resultados = mensajes[1], mensajes[2]
    assert asistente.rol == "asistente" and len(asistente.llamadas) == 3
    assert [r.es_error for r in resultados.resultados] == [False, True, False]
    assert resultados.resultados[1].contenido.startswith(CAUSAS[nombre])
    llamadas = volcado(conexion)["ia_llamadas"]
    rechazo = llamadas[1]
    assert (rechazo["resultado"], rechazo["motivo"]) == ("rechazo", CAUSAS[nombre])
    assert rechazo["respuesta"]  # el motivo en palabras


def test_una_herramienta_desconocida_es_un_rechazo_de_esquema(conexion) -> None:
    resultado, _ = _revisar(conexion, [_turno(("fijar_precio", {"precio": "10"}), TERMINAR)])
    assert resultado.rechazados == 1 and not resultado.avisos
    assert volcado(conexion)["ia_llamadas"][0]["motivo"] == "esquema"


def test_tres_rechazos_seguidos_detienen_la_revision_y_no_procesan_lo_demas(conexion) -> None:
    hostiles = [
        _aviso(HOSTILES[n]) for n in ("celda_inventada", "fila_inexistente", "campo_de_mas")
    ]
    guion = [_turno(_aviso(BUENO_S2), *hostiles, _aviso(BUENO_S3), TERMINAR), _turno(TERMINAR)]
    resultado, proveedor = _revisar(conexion, guion)
    assert resultado.motivo_fin is MotivoFin.RECHAZOS_SEGUIDOS
    assert [a.aviso.fila for a in resultado.avisos] == [5]
    assert resultado.rechazados == 3
    assert len(proveedor.recibidos) == 1
    assert len(volcado(conexion)["ia_llamadas"]) == 4


def test_un_valido_entre_rechazos_reinicia_la_cuenta(conexion) -> None:
    h = [_aviso(HOSTILES[n]) for n in ("celda_inventada", "fila_inexistente", "campo_de_mas")]
    guion = [_turno(h[0], h[1], _aviso(BUENO_S3), h[2], TERMINAR)]
    resultado, _ = _revisar(conexion, guion)
    assert resultado.motivo_fin is MotivoFin.TERMINAR
    assert resultado.rechazados == 3 and len(resultado.avisos) == 1


def test_la_capa_4_un_aviso_repetido_se_ignora_y_no_es_rechazo(conexion) -> None:
    otra_evidencia = {**BUENO_S3, "evidencia": "otra vez la pintura en m3"}
    guion = [_turno(_aviso(BUENO_S3), _aviso({**otra_evidencia, "celdas": ["PRESUPUESTO!E6"]}),
                    TERMINAR)]  # fmt: skip
    resultado, _ = _revisar(conexion, guion)
    assert [a.id for a in resultado.avisos] == ["P1"]
    assert (resultado.repetidos, resultado.rechazados) == (1, 0)
    llamada = volcado(conexion)["ia_llamadas"][1]
    assert (llamada["resultado"], llamada["motivo"]) == ("repetido", "repetido")
    assert len(volcado(conexion)["ia_propuestas"]) == 1


# --- los fines anormales -------------------------------------------------------------------------


def test_una_respuesta_cortada_se_registra_y_no_propone_nada(conexion) -> None:
    guion = [_turno(_aviso(BUENO_S3), fin=FinTurno.LIMITE)]
    resultado, _ = _revisar(conexion, guion)
    assert resultado.motivo_fin is MotivoFin.LIMITE_DE_SALIDA
    assert not resultado.avisos
    filas = volcado(conexion)
    assert [t["fin"] for t in filas["ia_turnos"]] == ["limite"]
    assert filas["ia_llamadas"] == [] and filas["ia_propuestas"] == []
    assert filas["ia_sesiones"][0]["motivo_fin"] == "limite_de_salida"


def test_un_rechazo_del_proveedor_conserva_los_avisos_del_turno_anterior(conexion) -> None:
    guion = [
        _turno(_aviso(BUENO_S3), _aviso(HOSTILES["celda_inventada"])),
        _turno(fin=FinTurno.RECHAZO),
    ]
    resultado, _ = _revisar(conexion, guion)
    assert resultado.motivo_fin is MotivoFin.REHUSADO
    assert [a.id for a in resultado.avisos] == ["P1"]


def test_un_error_del_proveedor_conserva_los_avisos_y_cierra_la_sesion(conexion) -> None:
    guion = [
        _turno(_aviso(BUENO_S3), _aviso(HOSTILES["celda_inventada"])),
        ErrorDeProveedor("sin_conexion", "sin red"),
    ]
    resultado, _ = _revisar(conexion, guion)
    assert resultado.motivo_fin is MotivoFin.ERROR_DE_PROVEEDOR
    assert [a.id for a in resultado.avisos] == ["P1"]
    assert volcado(conexion)["ia_sesiones"][0]["motivo_fin"] == "error_de_proveedor"


def test_sin_rechazos_no_hay_segundo_turno_aunque_no_termine(conexion) -> None:
    resultado, proveedor = _revisar(conexion, [_turno(_aviso(BUENO_S3), fin=FinTurno.FIN)])
    assert resultado.motivo_fin is MotivoFin.FIN_DEL_MODELO
    assert len(proveedor.recibidos) == 1


def test_el_tope_de_turnos_es_2(conexion) -> None:
    hostil = _aviso(HOSTILES["celda_inventada"])
    resultado, proveedor = _revisar(conexion, [_turno(hostil), _turno(hostil), _turno(TERMINAR)])
    assert resultado.motivo_fin is MotivoFin.TOPE_DE_TURNOS
    assert len(proveedor.recibidos) == 2
    assert TopesDeRevision().turnos == 2


# --- los topes -----------------------------------------------------------------------------------


#: Solo cobra la salida: 200 fichas a 10 USD por millón son 0,002 USD, y la cota con un tope de
#: salida de 200 fichas también es 0,002.
TARIFA_DE_SALIDA = Tarifa(entrada=Decimal(0), salida=Decimal(10))


def test_el_tope_de_costo_no_pide_un_turno_que_lo_pasaria(conexion) -> None:
    """H4: el turno 2 se estima como el 1. Con tope 0,002 no se pide (0,002 + 0,002 > 0,002); con
    0,004, sí (no lo pasa)."""
    guion = [_turno(_aviso(BUENO_S3), _aviso(HOSTILES["celda_inventada"])), _turno(TERMINAR)]
    topes = TopesDeRevision(costo=Decimal("0.002"), salida=200)
    resultado, proveedor = _revisar(conexion, guion, topes, tarifa=TARIFA_DE_SALIDA)
    assert resultado.motivo_fin is MotivoFin.TOPE_DE_COSTO
    assert len(proveedor.recibidos) == 1
    assert [a.id for a in resultado.avisos] == ["P1"]
    topes = TopesDeRevision(costo=Decimal("0.004"), salida=200)
    resultado, proveedor = _revisar(conexion, guion, topes, tarifa=TARIFA_DE_SALIDA)
    assert resultado.motivo_fin is MotivoFin.TERMINAR and len(proveedor.recibidos) == 2


def test_un_turno_de_1_9_usd_no_deja_pedir_otro_con_tope_de_2(conexion) -> None:
    caro = Uso(entrada=900_000, salida=200_000)  # 0,9 + 1,0 = 1,9 USD
    guion = [_turno(_aviso(HOSTILES["fila_inexistente"]), uso=caro), _turno(TERMINAR, uso=caro)]
    resultado, proveedor = _revisar(conexion, guion)
    assert resultado.motivo_fin is MotivoFin.TOPE_DE_COSTO
    assert len(proveedor.recibidos) == 1
    assert sum(Decimal(t["costo"]) for t in volcado(conexion)["ia_turnos"]) <= Decimal(2)


def test_si_la_cota_del_primer_turno_pasa_el_tope_no_se_envia_ni_se_registra(conexion) -> None:
    caro = Tarifa(entrada=Decimal(1_000), salida=Decimal(1_000))
    resultado, proveedor = _revisar(conexion, [_turno(TERMINAR)], tarifa=caro)
    assert resultado.motivo_fin is MotivoFin.TOPE_DE_COSTO
    assert (resultado.sesion, resultado.turnos, resultado.avisos) == (None, 0, ())
    assert proveedor.recibidos == []
    assert volcado(conexion)["ia_sesiones"] == []


def test_el_tope_de_tiempo_no_pide_el_segundo_turno(conexion) -> None:
    instantes = iter([0.0, 120.0])
    guion = [_turno(_aviso(HOSTILES["celda_inventada"])), _turno(TERMINAR)]
    resultado, proveedor = _revisar(conexion, guion, reloj=lambda: next(instantes))
    assert resultado.motivo_fin is MotivoFin.TOPE_DE_TIEMPO
    assert len(proveedor.recibidos) == 1


def test_el_tope_de_avisos_descarta_y_cuenta_los_que_sobran(conexion) -> None:
    guion = [_turno(_aviso(BUENO_S3), _aviso(BUENO_S4), _aviso(BUENO_S2), TERMINAR)]
    resultado, _ = _revisar(conexion, guion, TopesDeRevision(avisos=2))
    assert [a.id for a in resultado.avisos] == ["P1", "P2"]
    assert resultado.descartados == 1
    assert volcado(conexion)["ia_llamadas"][2]["resultado"] == "descartado"


def test_el_texto_de_un_turno_de_501_caracteres_queda_en_500(conexion) -> None:
    _revisar(conexion, [_turno(TERMINAR, texto="x" * 501)])
    assert volcado(conexion)["ia_turnos"][0]["texto"] == "x" * 500


def test_la_vista_enviada_no_se_guarda_solo_su_huella(conexion) -> None:
    _revisar(conexion, [_turno(_aviso(BUENO_S3), TERMINAR)])
    guardado = json.dumps(volcado(conexion), default=str, ensure_ascii=False)
    for texto in (VACIADO.descripcion, "Cemento gris (ficticio)", "APU-01!E15"):
        assert texto not in guardado, texto


def test_los_valores_de_los_topes_son_los_de_la_especificacion() -> None:
    topes = TopesDeRevision()
    assert (topes.turnos, topes.salida, topes.rechazos_seguidos) == (2, 16_384, 3)
    assert (topes.partidas, topes.avisos, topes.segundos) == (300, 100, 120)
    assert topes.costo == Decimal(2)


# --- el servicio: disponibilidad, lectura, saneo y revisión -----------------------------------

LOCAL = ConfiguracionIA(activo=True)
CON_PERMISO = ConfiguracionIA(
    activo=True,
    sentido_en_la_nube=True,
    sentido_permiso_fecha="2026-12-14",
    sentido_permiso_carta="Carta ficticia 001",
)


def _servicio(conexion, datos, proveedor, *, configuracion=LOCAL, topes=None, nombres=None):
    return revisar_libro(
        datos,
        "libro.xlsx",
        proveedor,
        TARIFA,
        RegistroIA(conexion),
        topes or TopesDeRevision(),
        configuracion=configuracion,
        nombres=nombres or NombresConocidos(),
    )


def test_el_servicio_lee_el_libro_sanea_la_vista_y_marca_el_proyecto_con_la_huella(
    conexion,
) -> None:
    construido = construir_libro()
    vista = vista_saneada(leer_libro(construido.datos, "libro.xlsx"), NombresConocidos())
    primera = vista[0]
    aviso = {
        "fila": primera.fila,
        "tipo": "componente_faltante",
        "evidencia": "le falta un insumo",
        "celdas": [primera.celdas["descripcion"]],
    }
    proveedor = ProveedorGuionado([_turno(_aviso(aviso), TERMINAR)])
    resultado = _servicio(conexion, construido.datos, proveedor)
    assert [a.aviso.fila for a in resultado.avisos] == [primera.fila]
    ((_, mensajes, _),) = proveedor.recibidos
    assert mensajes[0].texto == mensaje_de_la_vista(vista)
    (sesion,) = volcado(conexion)["ia_sesiones"]
    huella = hashlib.sha256(construido.datos).hexdigest()[:16]
    assert (sesion["proyecto"], sesion["capacidad"]) == (f"libro:{huella}", "sentido")


def test_un_libro_con_mas_partidas_que_el_tope_no_se_revisa_ni_se_registra(conexion) -> None:
    construido = construir_libro()
    partidas = len(vista_de_libro(leer_libro(construido.datos, "libro.xlsx")))
    proveedor = ProveedorGuionado([])
    negada = _servicio(
        conexion, construido.datos, proveedor, topes=TopesDeRevision(partidas=partidas - 1)
    )
    assert isinstance(negada, RevisionNegada)
    assert negada.motivo is MotivoDeNegativa.DEMASIADAS_PARTIDAS
    assert str(partidas) in negada.detalle
    assert proveedor.recibidos == []
    assert volcado(conexion)["ia_sesiones"] == []


@pytest.mark.parametrize(
    "configuracion",
    [ConfiguracionIA(), LOCAL, CON_PERMISO],
    ids=["apagado", "sin-permiso", "con-permiso-y-d2-no"],
)
def test_h2_el_servicio_no_envia_nada_a_la_nube_si_b_no_esta_disponible(
    conexion, configuracion
) -> None:
    nube = ProveedorGuionado([_turno(TERMINAR)], envia_fuera_del_equipo=True)
    negada = _servicio(conexion, construir_libro().datos, nube, configuracion=configuracion)
    assert isinstance(negada, RevisionNegada)
    assert negada.motivo is MotivoDeNegativa.NO_DISPONIBLE
    assert nube.recibidos == []
    assert volcado(conexion)["ia_sesiones"] == []


# --- H3: el libro hostil (casos ficticios) -----------------------------------------------------

CLAVE_FICTICIA = "sk-ant-api03-" + "A1b2C3d4" * 12
GOOGLE_FICTICIA = "AIza" + "B" * 35
SIEMBRA = Siembra()


def _libro_hostil(*, con_secretos: bool) -> bytes:
    insumos = tuple(
        Insumo(i.codigo, f"{i.descripcion} {SIEMBRA.contratista} {CLAVE_FICTICIA}", i.unidad,
               i.precio, i.fuente)
        if con_secretos and i.codigo == "MT-01"
        else Insumo(i.codigo, GOOGLE_FICTICIA, i.unidad, i.precio, i.fuente)
        if con_secretos and i.codigo == "MT-02"
        else Insumo(i.codigo, f"{i.descripcion} de {SIEMBRA.contratista}", i.unidad, i.precio,
                    i.fuente)
        if i.codigo == "MT-01"
        else i
        for i in INSUMOS
    )  # fmt: skip
    apus = (
        con(
            APUS_LIMPIOS[0],
            descripcion=f"Friso para {SIEMBRA.cliente} a USD 14,49 el m2",
            unidad="m2 a 14,49",
        ),
        *APUS_LIMPIOS[1:],
    )
    # 14,49 es un precio del libro: el de un insumo nuevo
    insumos = (*insumos, Insumo("MT-09", "Pego (ficticio)", "saco", Decimal("14.49"), "Ficticia"))
    return construir_libro(apus, Siembra(insumos=insumos)).datos


def test_h3_un_libro_con_una_clave_no_se_envia_ni_se_registra(conexion) -> None:
    proveedor = ProveedorGuionado([_turno(TERMINAR)])
    negada = _servicio(conexion, _libro_hostil(con_secretos=True), proveedor)
    assert isinstance(negada, RevisionNegada) and negada.motivo is MotivoDeNegativa.SECRETO
    assert CLAVE_FICTICIA not in negada.detalle and GOOGLE_FICTICIA not in negada.detalle
    assert proveedor.recibidos == []
    assert volcado(conexion)["ia_sesiones"] == []


def test_h3_al_modelo_no_llegan_el_cliente_el_contratista_los_nombres_ni_los_precios(
    conexion,
) -> None:
    proveedor = ProveedorGuionado([_turno(TERMINAR)])
    nombres = NombresConocidos(empresa=("Constructora Didáctica",), usuarios=("Autor Ficticio",))
    _servicio(conexion, _libro_hostil(con_secretos=False), proveedor, nombres=nombres)
    ((_, mensajes, _),) = proveedor.recibidos
    enviado = mensajes[0].texto
    for dato in (SIEMBRA.cliente, SIEMBRA.contratista, "Constructora Didáctica", "14,49",
                 "14.49"):  # fmt: skip
        assert dato not in enviado, dato
    assert "<empresa>" in enviado
    assert "m2 a <cifra>" in enviado  # la unidad se tapa sin perder «m2»


def test_h3_el_validador_compara_con_la_vista_saneada(conexion) -> None:
    """Un aviso que cita el precio tapado no pasa: «lo citado» es lo que vio el modelo."""
    datos = _libro_hostil(con_secretos=False)
    vista = vista_saneada(leer_libro(datos, "libro.xlsx"), NombresConocidos())
    friso = next(p for p in vista if "Friso" in p.descripcion)
    aviso = {
        "fila": friso.fila,
        "tipo": "unidad_incorrecta",
        "evidencia": "la unidad dice m2 a 14,49",
        "celdas": [friso.celdas["unidad"]],
    }
    proveedor = ProveedorGuionado([_turno(_aviso(aviso), TERMINAR)])
    resultado = _servicio(conexion, datos, proveedor)
    assert resultado.avisos == () and resultado.rechazados == 1
    assert volcado(conexion)["ia_llamadas"][0]["motivo"] == "cifra_no_citada"


# --- H1, H10 y la excepción original ------------------------------------------------------------


def test_h1_la_vista_no_queda_en_ia_llamadas_aunque_el_modelo_la_repita(conexion) -> None:
    """Las tres formas de eco: dentro de la evidencia, en un campo de más y como nombre de
    herramienta. Ningún tramo de 501 caracteres de la vista queda en `ia_*`."""
    largas = tuple(
        replace(
            LOSA,
            fila=10 + i,
            descripcion=f"Partida ficticia numero {i} de la obra X",
            celdas={**LOSA.celdas, "descripcion": f"PRESUPUESTO!D{10 + i}",
                    "unidad": f"PRESUPUESTO!E{10 + i}"},
        )
        for i in range(6)
    )  # fmt: skip
    vista = (*VISTA, *largas)
    texto = a_json(vista_para_sentido(vista))
    assert len(texto) > 2_000
    eco = _turno(
        _aviso({**BUENO_S3, "evidencia": texto}),
        _aviso({**BUENO_S3, "copia": texto}),
        (texto, {}),
        TERMINAR,
    )
    _revisar(conexion, [eco, _turno(TERMINAR)], vista=vista)
    filas = volcado(conexion)
    guardado = json.dumps(filas, default=str, ensure_ascii=False).replace('\\"', '"')
    for inicio in range(0, len(texto) - 501, 97):
        assert texto[inicio : inicio + 501] not in guardado, inicio
    for llamada in filas["ia_llamadas"]:
        assert len(llamada["herramienta"]) <= 40
        if llamada["motivo"] == "esquema":
            assert set(json.loads(llamada["argumentos"])) == {"claves", "sha256"}


def test_h1_los_argumentos_de_un_rechazo_que_cumple_el_esquema_se_guardan_recortados(
    conexion,
) -> None:
    celda_larga = "X" * 5_000
    _revisar(conexion, [_turno(_aviso({**BUENO_S3, "celdas": [celda_larga]}), TERMINAR)])
    (llamada, _) = volcado(conexion)["ia_llamadas"]
    assert llamada["motivo"] == "celda_ajena"
    argumentos = json.loads(llamada["argumentos"])
    assert argumentos["celdas"] == ["X" * 500]
    assert argumentos["evidencia"] == BUENO_S3["evidencia"]


def test_h10_lo_que_llega_despues_de_terminar_no_se_acepta(conexion) -> None:
    resultado, _ = _revisar(conexion, [_turno(TERMINAR, _aviso(BUENO_S3))])
    assert resultado.avisos == () and resultado.motivo_fin is MotivoFin.TERMINAR
    assert [ll["herramienta"] for ll in volcado(conexion)["ia_llamadas"]] == ["terminar_revision"]


class _RegistroQueFallaAlCerrar(RegistroIA):
    def cerrar(self, sesion: int, motivo: str) -> None:
        raise RuntimeError("tambien falla al cerrar")


def test_si_tambien_falla_al_cerrar_se_relanza_la_excepcion_original(conexion) -> None:
    proveedor = ProveedorGuionado([RuntimeError("defecto del adaptador")])
    revisor = RevisorIA(proveedor, TARIFA, registro=_RegistroQueFallaAlCerrar(conexion))
    with pytest.raises(RuntimeError, match="defecto del adaptador"):
        revisor.revisar_con_detalle(VISTA)


# --- segunda pasada de la revisión de seguridad (2026-12-14): H11 a H14 ---------------------------

ZW = "\u200b"


def _enviado(apus=APUS_LIMPIOS, siembra=None) -> str:
    """El texto que recibiría el modelo de un libro construido, o «<LibroConSecreto>»."""
    datos = construir_libro(apus, siembra or Siembra()).datos
    try:
        return mensaje_de_la_vista(vista_saneada(leer_libro(datos, "h.xlsx"), NombresConocidos()))
    except LibroConSecreto:
        return "<LibroConSecreto>"


def _con_friso(descripcion: str) -> tuple:
    return (con(APUS_LIMPIOS[0], descripcion=descripcion), *APUS_LIMPIOS[1:])


def test_h11_un_nombre_partido_por_un_invisible_no_sale() -> None:
    cliente = SIEMBRA.cliente[:5] + ZW + SIEMBRA.cliente[5:]
    enviado = _enviado(_con_friso(f"Friso para {cliente}"))
    assert SIEMBRA.cliente not in enviado and "<empresa>" in enviado


def test_h11_un_nombre_en_nfd_no_sale() -> None:
    contratista = unicodedata.normalize("NFD", SIEMBRA.contratista)
    enviado = _enviado(_con_friso(f"Friso de {contratista}"))
    assert SIEMBRA.contratista not in unicodedata.normalize("NFC", enviado)
    assert "<empresa>" in enviado


def test_h11_una_clave_partida_por_un_invisible_niega_el_libro() -> None:
    clave = "sk-" + ZW + "ant-api03-" + "Q" * 30
    insumos = tuple(
        Insumo(i.codigo, clave, i.unidad, i.precio, i.fuente) if i.codigo == "MT-01" else i
        for i in INSUMOS
    )
    assert _enviado(siembra=Siembra(insumos=insumos)) == "<LibroConSecreto>"


@pytest.mark.parametrize(
    ("descripcion", "no_sale"),
    [
        ("Friso a USD 1" + ZW + "0 el saco", "USD 10"),  # H11: 10 es el precio de MT-01
        ("Friso Bs.30 el día", "Bs.30"),  # H12: pegada a la moneda (EQ-01 = 30)
        ("Friso por USD10 el saco", "USD10"),
        ("Friso por 15USD el día", "15USD"),  # MO-02 = 15
        ("Friso por $ 30 el día", "$ 30"),
        ("Friso por USD \uff11\uff10 el saco", "USD 10"),  # ancho completo
        ("Friso a USD 14,49 el m2", "14,49"),  # el PU guardado es 14,486725
        ("Friso a 13,17 sin utilidad", "13,17"),  # el SUB guardado es 13,16975
    ],
    ids=["invisible", "Bs.30", "USD10", "15USD", "dolar-30", "ancho-completo", "pu-redondeado",
         "sub-redondeado"],
)  # fmt: skip
def test_h11_y_h12_un_precio_del_libro_no_sale_en_un_texto(descripcion, no_sale) -> None:
    enviado = _enviado(_con_friso(descripcion))
    assert no_sale not in enviado
    assert "<cifra>" in enviado


def test_h12_los_precios_de_una_partida_sin_apu_no_salen() -> None:
    sin_apu = PartidaSinApu(4, "E.999.000.004", "Limpieza final a 777,25 el m2, monto 3.886,25",
                            "m2", Decimal("5"), Decimal("777.25"))  # fmt: skip
    enviado = _enviado(siembra=Siembra(partidas_sin_apu=(sin_apu,)))
    assert "777,25" not in enviado and "3.886,25" not in enviado


def test_h13_un_entero_suelto_sin_moneda_no_se_tapa_aunque_sea_un_precio() -> None:
    """Decisión del orquestador (2026-12-14): 15 y 4 son precios del libro, pero «15 cm» y «4
    pulgadas» son medidas y quedan; tampoco se tapa la unidad «m3»."""
    enviado = _enviado(_con_friso("Pared de bloque de 15 cm con tubo de 4 pulgadas, en m3"))
    assert "bloque de 15 cm con tubo de 4 pulgadas, en m3" in enviado


def test_h14_el_turno_2_se_acota_con_su_historial_y_corta_en_el_tope(conexion) -> None:
    """El turno 2 lleva todo el turno 1: su entrada es al menos la del 1 más su salida. Con
    990.000 + 1.000 fichas a 1 USD por millón y 16.384 de salida a 5, la cota del turno 2 es
    1,07292 USD; con 0,995 gastados pasa el tope de 2 y no se pide."""
    hostil = _aviso(HOSTILES["fila_inexistente"])
    t1 = _turno(hostil, uso=Uso(entrada=990_000, salida=1_000))
    t2 = _turno(TERMINAR, uso=Uso(entrada=991_000, salida=16_384))
    resultado, proveedor = _revisar(conexion, [t1, t2], TopesDeRevision(costo=Decimal(2)))
    assert resultado.motivo_fin is MotivoFin.TOPE_DE_COSTO
    assert len(proveedor.recibidos) == 1
