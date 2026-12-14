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
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import Connection

from adapters.hoja_empresa.lector import leer_libro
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
from asistente.sentido.servicio import RevisionNegada, revisar_libro
from asistente.sentido.vista import vista_de_libro
from tests.fixtures.asistente_sentido import VACIADO, VISTA
from tests.fixtures.libros_empresa import construir_libro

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


def _revisar(conexion: Connection, guion, topes: TopesDeRevision | None = None, **revisor):
    proveedor = ProveedorGuionado(guion)
    ia = RevisorIA(
        proveedor,
        TARIFA,
        registro=RegistroIA(conexion),
        proyecto="libro:0123456789abcdef",
        topes=topes or TopesDeRevision(),
        **revisor,
    )
    return ia.revisar_con_detalle(VISTA), proveedor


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
        f"vista={hashlib.sha256(texto.encode('utf-8')).hexdigest()}",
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


def test_el_tope_de_costo_corta_en_el_turno_exacto(conexion) -> None:
    """El turno 1 cuesta 0,002 USD: con tope 0,002 no se pide el de corrección."""
    guion = [_turno(_aviso(BUENO_S3), _aviso(HOSTILES["celda_inventada"])), _turno(TERMINAR)]
    resultado, proveedor = _revisar(conexion, guion, TopesDeRevision(costo=Decimal("0.002")))
    assert resultado.motivo_fin is MotivoFin.TOPE_DE_COSTO
    assert len(proveedor.recibidos) == 1
    assert [a.id for a in resultado.avisos] == ["P1"]
    resultado, proveedor = _revisar(conexion, guion, TopesDeRevision(costo=Decimal("0.0021")))
    assert resultado.motivo_fin is MotivoFin.TERMINAR and len(proveedor.recibidos) == 2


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


# --- el servicio: lee el libro, arma la vista y revisa -----------------------------------------


def test_el_servicio_lee_el_libro_y_marca_el_proyecto_con_la_huella(conexion) -> None:
    construido = construir_libro()
    vista = vista_de_libro(leer_libro(construido.datos, "libro.xlsx"))
    primera = vista[0]
    aviso = {
        "fila": primera.fila,
        "tipo": "componente_faltante",
        "evidencia": "le falta un insumo",
        "celdas": [primera.celdas["descripcion"]],
    }
    proveedor = ProveedorGuionado([_turno(_aviso(aviso), TERMINAR)])
    resultado = revisar_libro(
        construido.datos, "libro.xlsx", proveedor, TARIFA, RegistroIA(conexion), TopesDeRevision()
    )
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
    negada = revisar_libro(
        construido.datos,
        "libro.xlsx",
        proveedor,
        TARIFA,
        RegistroIA(conexion),
        TopesDeRevision(partidas=partidas - 1),
    )
    assert negada == RevisionNegada(partidas=partidas, tope=partidas - 1)
    assert proveedor.recibidos == []
    assert volcado(conexion)["ia_sesiones"] == []
