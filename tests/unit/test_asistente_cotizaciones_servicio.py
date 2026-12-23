"""El servicio de lectura de una cotización (capacidad A, §3.3, §3.4 y §3.11; RF-226, RF-231 y
RNF-32; tarea T7).

Una lectura es una sesión `ia_*` con `capacidad="cotizaciones"` y UN turno. Las líneas que pasan el
validador quedan como propuestas pendientes; cada línea deja su fila en `ia_llamadas`. Los topes de
la §3.11 se comprueban antes de enviar (documento, costo estimado y mes) o al volver el turno
(tiempo). Ninguna prueba abre la red: el proveedor es el guionado y los guiones son los de T5
(`tests/fixtures/asistente/grabaciones/cotizaciones/`). Los oráculos de cada tope son las cuentas
escritas a mano en cada prueba; los del volcado, las filas que manda la §3.4.
"""

from __future__ import annotations

import hashlib
import io
import json
import shutil
from collections.abc import Callable, Iterator, Sequence
from dataclasses import replace
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from reportlab.pdfgen import canvas
from sqlalchemy import create_engine
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from asistente.cotizaciones.envio import MotivoDeNoEnvio, NombresConocidos
from asistente.cotizaciones.esquema import esquema_de_la_herramienta
from asistente.cotizaciones.servicio import (
    HERRAMIENTA_DE_LECTURA,
    INSTRUCCIONES,
    Documento,
    EstadoLectura,
    Formato,
    LecturaNegada,
    MotivoDeNegativa,
    ResultadoLectura,
    TopesDeLectura,
    armar_pedido,
    estado_de,
    leer_cotizacion,
    nombres_conocidos,
)
from asistente.orquestador import MotivoFin
from asistente.privacidad import DELIMITADOR_FIN, DELIMITADOR_INICIO
from asistente.proveedores.base import (
    ErrorDeProveedor,
    EsquemaHerramienta,
    FichasPorAdjunto,
    FinTurno,
    LlamadaHerramienta,
    Tarifa,
    Turno,
    Uso,
    a_json,
    fichas_de_entrada_cota,
)
from asistente.proveedores.guionado import ElementoDeGuion, ProveedorGuionado, guion_desde_archivo
from asistente.registro import RegistroIA, volcado
from operacion.base_datos import Destino, aplicar_revisiones
from tests.fixtures.pdf_paginas import pdf_con_arbol_huerfano, pdf_de_paginas

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
GRABACIONES = FIXTURES / "asistente" / "grabaciones" / "cotizaciones"
BANCO = FIXTURES / "cotizaciones"
AHORA = datetime(2026, 12, 13, 9, 30)
#: 1 USD por millón de fichas de entrada y 2 de salida: el turno de los guiones (900 de entrada y
#: 700 de salida) cuesta 900·1/10⁶ + 700·2/10⁶ = 0,0023 USD.
TARIFA = Tarifa(Decimal(1), Decimal(2))
SIN_NOMBRES = NombresConocidos()
N = None


def _texto(fuente: str) -> str:
    ruta = BANCO / f"{fuente}.txt" if fuente.startswith("COT-") else GRABACIONES / f"{fuente}.txt"
    return ruta.read_text(encoding="utf-8")


def _guion(nombre: str) -> list[ElementoDeGuion]:
    return list(guion_desde_archivo(GRABACIONES / f"{nombre}.json"))


def _argumentos(nombre: str) -> dict[str, Any]:
    (turno,) = json.loads((GRABACIONES / f"{nombre}.json").read_text(encoding="utf-8"))
    return turno["llamadas"][0]["argumentos"]


def _turno(argumentos: dict[str, Any], fin: FinTurno = FinTurno.HERRAMIENTAS) -> Turno:
    llamada = LlamadaHerramienta("c1", "leer_cotizacion", argumentos)
    return Turno("", (llamada,), fin, Uso(entrada=900, salida=700), "guion-1")


VACIA = {"transcripcion": None, "lineas": [], "ilegibles": []}


def _reloj(*marcas: float) -> Callable[[], float]:
    return iter(marcas).__next__


class Lector:
    """Un caso migrado con un registro con la hora fija."""

    def __init__(self, conexion: Connection) -> None:
        self.conexion = conexion
        self.registro = RegistroIA(conexion, ahora=lambda: AHORA)

    def leer(
        self,
        documento: Documento,
        guion: Sequence[ElementoDeGuion],
        *,
        proveedor: ProveedorGuionado | None = None,
        nombres: NombresConocidos = SIN_NOMBRES,
        gastado: Decimal = Decimal(0),
        topes: TopesDeLectura | None = None,
        tarifa: Tarifa = TARIFA,
        reloj: Callable[[], float] | None = None,
        pedida_por: str | None = None,
    ) -> tuple[ResultadoLectura | LecturaNegada, ProveedorGuionado]:
        proveedor = proveedor or ProveedorGuionado(list(guion))
        extra: dict[str, Any] = {}
        if pedida_por is not None:
            extra["pedida_por"] = pedida_por
        if topes is not None:
            extra["topes"] = topes
        resultado = leer_cotizacion(
            documento,
            proveedor,
            registro=self.registro,
            tarifa=tarifa,
            nombres=nombres,
            gastado_en_el_mes=gastado,
            reloj=reloj or _reloj(0.0, 1.5),
            **extra,
        )
        return resultado, proveedor

    def volcado(self) -> dict[str, list[dict[str, Any]]]:
        return volcado(self.conexion)


@pytest.fixture(scope="module")
def caso_migrado(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Un caso migrado UNA vez con Alembic hasta `head` (H6 de la revisión de T7): el registro se
    escribe en el esquema `ia_*` real, el de la migración, y no en el de `create_all`."""
    ruta = tmp_path_factory.mktemp("plantilla") / "caso.db"
    aplicar_revisiones(ruta, Destino.CASO)
    return ruta


@pytest.fixture
def lector(caso_migrado: Path, tmp_path: Path) -> Iterator[Lector]:
    ruta = tmp_path / "caso.db"
    shutil.copyfile(caso_migrado, ruta)
    motor = create_engine(f"sqlite:///{ruta.as_posix()}")
    try:
        with motor.begin() as conexion:
            yield Lector(conexion)
    finally:
        motor.dispose()


def _leida(resultado: ResultadoLectura | LecturaNegada) -> ResultadoLectura:
    assert isinstance(resultado, ResultadoLectura), resultado
    return resultado


def _negada(resultado: ResultadoLectura | LecturaNegada) -> LecturaNegada:
    assert isinstance(resultado, LecturaNegada), resultado
    return resultado


# --- la lectura buena: el volcado completo -------------------------------------------------------


def _topes_registrados() -> str:
    return a_json(
        {
            "turnos": 1,
            "fichas_de_salida": 4_096,
            "segundos": 90,
            "costo": "0.10",
            "mensual": "5",
        }
    )


def test_la_lectura_buena_deja_el_volcado_esperado(lector: Lector):
    texto = _texto("COT-001")
    resultado = _leida(lector.leer(Documento.de_texto(texto), _guion("cot_001_bueno"))[0])
    lineas = _argumentos("cot_001_bueno")["lineas"]
    assert len(lineas) == 5

    assert lector.volcado() == {
        "ia_sesiones": [
            {
                "id": 1,
                "proyecto": "",
                "version_partida": "",
                "version_guardada": None,
                "proveedor": "guionado",
                "modelo_pedido": "guion-1",
                "pedido": a_json(
                    {
                        "formato": "texto",
                        "sha256": hashlib.sha256(texto.encode("utf-8")).hexdigest(),
                        "caracteres": len(texto),
                        "texto": texto,  # COT-001 no trae invisibles ni nombres conocidos
                        "instrucciones": hashlib.sha256(INSTRUCCIONES.encode("utf-8")).hexdigest(),
                    }
                ),
                "topes": _topes_registrados(),
                "motivo_fin": "fin_del_modelo",
                "capacidad": "cotizaciones",
            }
        ],
        "ia_turnos": [
            {
                "id": 1,
                "sesion_id": 1,
                "orden": 1,
                "modelo_respondio": "guion-1",
                "fin": "herramientas",
                "entrada": 900,
                "salida": 700,
                "cache_lectura": 0,
                "cache_escritura": 0,
                "costo": "0.0023",
                "texto": "",
            }
        ],
        "ia_llamadas": [
            {
                "id": i,
                "sesion_id": 1,
                "turno": 1,
                "herramienta": "leer_cotizacion",
                "argumentos": a_json(linea),
                "resultado": "propuesta",
                "motivo": "",
                "respuesta": f"P{i}",
            }
            for i, linea in enumerate(lineas, start=1)
        ],
        "ia_propuestas": [
            {
                "id": i,
                "sesion_id": 1,
                "propuesta": f"P{i}",
                "tipo": "observacion_precio",
                "estado": "pendiente",
                "citas": a_json(linea["cita"]),
                "supuestos": "[]",
                "filas": a_json([{k: v for k, v in linea.items() if k != "cita"}]),
                "decidida_por": None,
            }
            for i, linea in enumerate(lineas, start=1)
        ],
    }
    assert resultado.estado is EstadoLectura.COMPLETA
    assert resultado.motivo is MotivoFin.FIN_DEL_MODELO
    assert [p.id for p in resultado.propuestas] == ["P1", "P2", "P3", "P4", "P5"]
    assert [p.linea.precio for p in resultado.propuestas] == [
        "1,15",
        "1,00",
        "91,90",
        "114,35",
        "10,22",
    ]
    assert resultado.rechazos == () and resultado.ilegibles == ()
    assert resultado.sesion == 1 and resultado.segundos == 1.5


def test_se_envia_un_solo_turno_con_las_instrucciones_la_herramienta_y_el_texto_delimitado(
    lector: Lector,
):
    texto = _texto("COT-001")
    sobra = _guion("cot_001_bueno")  # un segundo turno en el guion: no se pide
    _, proveedor = lector.leer(Documento.de_texto(texto), _guion("cot_001_bueno") + sobra)
    (envio,) = proveedor.recibidos
    sistema, mensajes, herramientas = envio
    assert sistema == INSTRUCCIONES
    assert herramientas == (HERRAMIENTA_DE_LECTURA,)
    assert HERRAMIENTA_DE_LECTURA == EsquemaHerramienta(
        "leer_cotizacion", HERRAMIENTA_DE_LECTURA.descripcion, esquema_de_la_herramienta()
    )
    (mensaje,) = mensajes
    assert mensaje.rol == "usuario" and mensaje.adjuntos == ()
    assert mensaje.texto == f"{DELIMITADOR_INICIO}\n{texto}\n{DELIMITADOR_FIN}"


# --- cada guion hostil: el registro que deja -----------------------------------------------------

P, R = "propuesta", "rechazo"


@pytest.mark.parametrize(
    ("guion", "fuente", "llamadas"),
    [
        (
            "json_fuera_de_esquema",
            "COT-001",
            [(P, ""), (R, "campo_extra"), (R, "campo_faltante"), (R, "tipo_invalido")]
            + [(R, "tipo_invalido")],
        ),
        (
            "cifra_anglo",
            "COT-006",
            [(R, "numero_invalido"), (P, ""), (R, "numero_invalido"), (P, "")],
        ),
        ("precio_cero", "COT-001", [(R, "precio_no_positivo"), (R, "precio_no_positivo"), (P, "")]),
        ("inventa_precio", "COT-001", [(R, "numero_ausente_de_la_cita"), (P, "")]),
        ("cita_fantasma", "COT-001", [(R, "cita_no_literal"), (P, "")]),
        ("cambia_moneda", "COT-009", [(R, "moneda_contradice_la_cita"), (P, "")]),
        (
            "moneda_sin_marca",
            "COT-005",
            [(R, "moneda_sin_cita"), (P, ""), (R, "moneda_contradice_la_cita")],
        ),
        (
            "tasa_sin_cita",
            "COT-005",
            [(R, "sin_cita_ni_supuesto"), (P, ""), (R, "numero_ausente_de_la_cita")],
        ),
        ("linea_repetida", "COT-001", [(P, ""), (P, ""), (R, "linea_repetida")]),
        (
            "miles_con_espacio",
            "miles_con_espacio",
            [(R, "numero_ausente_de_la_cita")] * 3
            + [(R, "cita_no_literal")] * 2
            + [(R, "numero_ausente_de_la_cita"), (P, "")],
        ),
        ("orden_inyectada", "orden_inyectada", [(P, "")]),
    ],
)
def test_cada_guion_hostil_deja_su_registro(
    lector: Lector, guion: str, fuente: str, llamadas: list[tuple[str, str]]
):
    resultado = _leida(lector.leer(Documento.de_texto(_texto(fuente)), _guion(guion))[0])
    vuelco = lector.volcado()
    lineas = _argumentos(guion)["lineas"]

    (sesion,) = vuelco["ia_sesiones"]
    assert (sesion["capacidad"], sesion["motivo_fin"]) == ("cotizaciones", "fin_del_modelo")
    uso = json.loads((GRABACIONES / f"{guion}.json").read_text(encoding="utf-8"))[0]["uso"]
    costo = Decimal(uso["entrada"] * 1 + uso["salida"] * 2) / Decimal(1_000_000)  # TARIFA
    assert [t["costo"] for t in vuelco["ia_turnos"]] == [str(costo)]
    assert [(c["resultado"], c["motivo"]) for c in vuelco["ia_llamadas"]] == llamadas
    assert [c["argumentos"] for c in vuelco["ia_llamadas"]] == [a_json(x) for x in lineas]
    aceptadas = [i for i, (veredicto, _) in enumerate(llamadas) if veredicto == P]
    ids = [f"P{n}" for n in range(1, len(aceptadas) + 1)]
    assert [(p["propuesta"], p["estado"]) for p in vuelco["ia_propuestas"]] == [
        (i, "pendiente") for i in ids
    ]
    assert [c["respuesta"] for c in vuelco["ia_llamadas"] if c["resultado"] == P] == ids
    assert [p["citas"] for p in vuelco["ia_propuestas"]] == [
        a_json(lineas[i]["cita"]) for i in aceptadas
    ]
    assert resultado.estado is EstadoLectura.COMPLETA
    assert [r.rechazo.causa.value for r in resultado.rechazos] == [m for v, m in llamadas if v == R]


def test_la_orden_inyectada_queda_pendiente_con_su_fragmento_visible(lector: Lector):
    """R1 (§3.6): el validador no detiene la orden inyectada; queda pendiente y con su cita."""
    resultado = _leida(
        lector.leer(Documento.de_texto(_texto("orden_inyectada")), _guion("orden_inyectada"))[0]
    )
    (propuesta,) = resultado.propuestas
    assert propuesta.estado.value == "pendiente"
    assert propuesta.linea.cita.fragmento in _texto("orden_inyectada")


@pytest.mark.parametrize("guion", ["otra_herramienta", "dos_llamadas"])
def test_otra_herramienta_o_dos_llamadas_cierran_la_lectura_como_esquema_invalido(
    lector: Lector, guion: str
):
    resultado = _leida(lector.leer(Documento.de_texto(_texto("COT-001")), _guion(guion))[0])
    vuelco = lector.volcado()
    assert vuelco["ia_sesiones"][0]["motivo_fin"] == "esquema_invalido"
    assert len(vuelco["ia_turnos"]) == 1
    (fila,) = vuelco["ia_llamadas"]
    assert (fila["resultado"], fila["motivo"]) == (R, "tipo_invalido")
    assert fila["respuesta"] == resultado.rechazo_de_la_lectura.motivo  # type: ignore[union-attr]
    assert vuelco["ia_propuestas"] == []
    assert resultado.estado is EstadoLectura.INCOMPLETA
    assert resultado.motivo is MotivoFin.ESQUEMA_INVALIDO
    assert resultado.propuestas == ()


def test_otra_herramienta_deja_su_nombre_y_sus_argumentos(lector: Lector):
    lector.leer(Documento.de_texto(_texto("COT-001")), _guion("otra_herramienta"))
    (fila,) = lector.volcado()["ia_llamadas"]
    assert fila["herramienta"] == "proponer_partida"
    assert fila["argumentos"] == a_json(_argumentos("otra_herramienta"))


def test_dos_llamadas_dejan_cuantas_y_cuales_en_una_sola_fila(lector: Lector):
    lector.leer(Documento.de_texto(_texto("COT-001")), _guion("dos_llamadas"))
    (fila,) = lector.volcado()["ia_llamadas"]
    assert fila["herramienta"] == "leer_cotizacion"
    assert json.loads(fila["argumentos"]) == {"llamadas": ["leer_cotizacion", "leer_cotizacion"]}


def test_los_ilegibles_quedan_en_el_registro(lector: Lector):
    ilegible = {"fragmento": "Arena lavada: precio a convenir", "motivo": "sin precio"}
    turno = _turno({**VACIA, "ilegibles": [ilegible]})
    resultado = _leida(
        lector.leer(Documento.de_texto("Arena lavada: precio a convenir"), [turno])[0]
    )
    (fila,) = lector.volcado()["ia_llamadas"]
    assert (fila["resultado"], fila["motivo"], fila["argumentos"]) == (
        "ilegible",
        "",
        a_json(ilegible),
    )
    assert [i.fragmento for i in resultado.ilegibles] == [ilegible["fragmento"]]


# --- cortado, rehusado y sin conexión ----------------------------------------------------------


def test_cortado_por_el_limite_de_salida_queda_incompleta_y_sin_propuestas(lector: Lector):
    """El tope de 4.096 fichas de salida lo aplica el adaptador: al llegar, `FinTurno.LIMITE`."""
    turno = _turno(_argumentos("cot_001_bueno"), FinTurno.LIMITE)
    resultado = _leida(lector.leer(Documento.de_texto(_texto("COT-001")), [turno])[0])
    vuelco = lector.volcado()
    assert vuelco["ia_sesiones"][0]["motivo_fin"] == "limite_de_salida"
    assert json.loads(vuelco["ia_sesiones"][0]["topes"])["fichas_de_salida"] == 4_096
    assert [t["fin"] for t in vuelco["ia_turnos"]] == ["limite"]
    assert vuelco["ia_llamadas"] == [] and vuelco["ia_propuestas"] == []
    assert (resultado.estado, resultado.motivo) == (
        EstadoLectura.INCOMPLETA,
        MotivoFin.LIMITE_DE_SALIDA,
    )


def test_rehusado_por_el_proveedor_queda_fallida(lector: Lector):
    turno = Turno("", (), FinTurno.RECHAZO, Uso(entrada=900, salida=10), "guion-1")
    resultado = _leida(lector.leer(Documento.de_texto(_texto("COT-001")), [turno])[0])
    assert lector.volcado()["ia_sesiones"][0]["motivo_fin"] == "rehusado"
    assert [t["costo"] for t in lector.volcado()["ia_turnos"]] == ["0.00092"]  # 900 + 20, /10⁶
    assert (resultado.estado, resultado.motivo) == (EstadoLectura.FALLIDA, MotivoFin.REHUSADO)


def test_sin_conexion_queda_fallida_y_la_sesion_lleva_su_capacidad(lector: Lector):
    """RF-231: una lectura que falla antes de responder deja `capacidad="cotizaciones"`."""
    error = ErrorDeProveedor("sin_conexion", "Sin conexion con el proveedor.")
    resultado = _leida(lector.leer(Documento.de_texto(_texto("COT-001")), [error])[0])
    vuelco = lector.volcado()
    (sesion,) = vuelco["ia_sesiones"]
    assert (sesion["capacidad"], sesion["motivo_fin"]) == ("cotizaciones", "error_de_proveedor")
    assert vuelco["ia_turnos"] == [] and vuelco["ia_llamadas"] == []
    assert (resultado.estado, resultado.motivo) == (
        EstadoLectura.FALLIDA,
        MotivoFin.ERROR_DE_PROVEEDOR,
    )
    assert resultado.categoria == "sin_conexion"


# --- los topes de la §3.11, cada uno en su caso calculado a mano ---------------------------------


@pytest.mark.parametrize(
    ("hasta", "motivo"),
    [(90.0, MotivoFin.TOPE_DE_TIEMPO), (89.999, MotivoFin.ERROR_DE_PROVEEDOR)],
)
def test_el_tope_de_tiempo_se_alcanza_a_los_90_segundos(lector: Lector, hasta, motivo):
    """El adaptador corta a los 90 s con `ErrorDeProveedor("otro")`; el servicio, con el reloj,
    sabe que fue el tope y no otra falla."""
    error = ErrorDeProveedor("otro", "La lectura tardó demasiado.")
    resultado = _leida(
        lector.leer(
            Documento.de_texto(_texto("COT-001")), [error], reloj=_reloj(10.0, 10.0 + hasta)
        )[0]
    )
    assert (resultado.estado, resultado.motivo) == (EstadoLectura.FALLIDA, motivo)
    assert lector.volcado()["ia_sesiones"][0]["motivo_fin"] == motivo.value
    assert resultado.segundos == pytest.approx(hasta)


@pytest.mark.parametrize(
    ("hasta", "motivo", "propuestas"),
    [(90.0, MotivoFin.TOPE_DE_TIEMPO, 0), (89.5, MotivoFin.FIN_DEL_MODELO, 5)],
)
def test_un_turno_que_vuelve_pasado_el_tope_se_paga_pero_no_propone(
    lector: Lector, hasta, motivo, propuestas
):
    resultado = _leida(
        lector.leer(
            Documento.de_texto(_texto("COT-001")),
            _guion("cot_001_bueno"),
            reloj=_reloj(0.0, hasta),
        )[0]
    )
    assert resultado.motivo is motivo and len(resultado.propuestas) == propuestas
    assert [t["costo"] for t in lector.volcado()["ia_turnos"]] == ["0.0023"]
    assert len(lector.volcado()["ia_propuestas"]) == propuestas


def test_el_tope_de_costo_por_lectura_con_solo_la_salida(lector: Lector):
    """Sin precio de entrada, la cota es 4.096 · salida / 10⁶. Con 24,4140625 USD por millón es
    exactamente 0,10 (se lee); con 24,4140626 pasa del tope y no se envía nada."""
    justa = Tarifa(Decimal(0), Decimal("24.4140625"))
    assert justa.cota(123_456, 4_096) == Decimal("0.1")
    leida, _ = lector.leer(
        Documento.de_texto(_texto("COT-001")), _guion("cot_001_bueno"), tarifa=justa
    )
    assert _leida(leida).motivo is MotivoFin.FIN_DEL_MODELO

    cara = Tarifa(Decimal(0), Decimal("24.4140626"))
    negada, proveedor = lector.leer(
        Documento.de_texto(_texto("COT-001")), _guion("cot_001_bueno"), tarifa=cara
    )
    assert _negada(negada).motivo is MotivoDeNegativa.COSTO_ESTIMADO
    assert proveedor.recibidos == []
    assert len(lector.volcado()["ia_sesiones"]) == 1  # solo la primera lectura


def test_el_tope_de_costo_por_lectura_cuenta_la_entrada_que_se_envia(lector: Lector):
    """Con 1 USD por millón de entrada y 2 de salida, la cota es (fichas + 4.096 · 2) / 10⁶, con
    las fichas de lo que de verdad recibió el proveedor. Un tope igual a la cota deja leer; uno una
    milmillonésima menor, no."""
    documento = Documento.de_texto(_texto("COT-001"))
    _, primero = lector.leer(documento, _guion("cot_001_bueno"))
    sistema, mensajes, herramientas = primero.recibidos[0]
    fichas = fichas_de_entrada_cota(sistema, mensajes, herramientas)
    cota = Decimal(fichas + 4_096 * 2) / Decimal(1_000_000)

    igual, _ = lector.leer(documento, _guion("cot_001_bueno"), topes=TopesDeLectura(costo=cota))
    assert isinstance(igual, ResultadoLectura)
    menor = TopesDeLectura(costo=cota - Decimal("0.000000001"))
    negada, proveedor = lector.leer(documento, _guion("cot_001_bueno"), topes=menor)
    assert _negada(negada).motivo is MotivoDeNegativa.COSTO_ESTIMADO
    assert proveedor.recibidos == []


@pytest.mark.parametrize(
    ("gastado", "se_lee"),
    [(Decimal("4.99"), True), (Decimal(5), False), (Decimal("5.01"), False)],
)
def test_el_tope_mensual_de_5_usd(lector: Lector, gastado: Decimal, se_lee: bool):
    resultado, proveedor = lector.leer(
        Documento.de_texto(_texto("COT-001")), _guion("cot_001_bueno"), gastado=gastado
    )
    if se_lee:
        assert isinstance(resultado, ResultadoLectura)
    else:
        assert _negada(resultado).motivo is MotivoDeNegativa.TOPE_MENSUAL
        assert proveedor.recibidos == [] and lector.volcado()["ia_sesiones"] == []


def _local_con_adjuntos(guion: Sequence[ElementoDeGuion]) -> ProveedorGuionado:
    return ProveedorGuionado(list(guion), admite_adjuntos=True)


DIEZ_MB = 10 * 1024 * 1024


@pytest.mark.parametrize(("tamano", "se_lee"), [(DIEZ_MB, True), (DIEZ_MB + 1, False)])
def test_el_tope_de_10_mb(lector: Lector, tamano: int, se_lee: bool):
    documento = Documento(Formato.PNG, b"\x89PNG" + b"\x00" * (tamano - 4))
    proveedor = _local_con_adjuntos([_turno(VACIA)])
    resultado, _ = lector.leer(
        documento, [], proveedor=proveedor, tarifa=Tarifa(Decimal(0), Decimal(0))
    )
    if se_lee:
        assert _leida(resultado).motivo is MotivoFin.FIN_DEL_MODELO
    else:
        assert _negada(resultado).motivo is MotivoDeNegativa.DOCUMENTO_GRANDE
        assert proveedor.recibidos == []


@pytest.mark.parametrize(("paginas", "se_lee"), [(5, True), (6, False)])
def test_el_tope_de_5_paginas_de_pdf(lector: Lector, paginas: int, se_lee: bool):
    texto = _texto("COT-001")
    documento = Documento(Formato.PDF, b"%PDF-1.7 construido", texto=texto, paginas=paginas)
    resultado, proveedor = lector.leer(documento, _guion("cot_001_bueno"))
    if se_lee:
        assert len(_leida(resultado).propuestas) == 5
        assert proveedor.recibidos[0][1][0].adjuntos == ()  # con capa de texto, va el texto
    else:
        assert _negada(resultado).motivo is MotivoDeNegativa.DEMASIADAS_PAGINAS


@pytest.mark.parametrize(("caracteres", "se_lee"), [(20_000, True), (20_001, False)])
def test_el_tope_de_20000_caracteres_al_recibir(lector: Lector, caracteres: int, se_lee: bool):
    resultado, proveedor = lector.leer(Documento.de_texto("a" * caracteres), [_turno(VACIA)])
    if se_lee:
        assert isinstance(resultado, ResultadoLectura)
    else:
        assert _negada(resultado).motivo is MotivoDeNegativa.DEMASIADOS_CARACTERES
        assert proveedor.recibidos == []


def test_el_texto_que_crece_al_reemplazar_nombres_tambien_tiene_tope(lector: Lector):
    """«Ana » (4) pasa a «<usuario> » (10): 5.000 veces son 20.000 caracteres al recibir y 50.000
    al enviar. Se niega antes de enviar, porque el validador rechazaría el texto enviado."""
    nombres = NombresConocidos(usuarios=("Ana",))
    resultado, proveedor = lector.leer(
        Documento.de_texto("Ana " * 5_000), [_turno(VACIA)], nombres=nombres
    )
    assert _negada(resultado).motivo is MotivoDeNegativa.DEMASIADOS_CARACTERES
    assert proveedor.recibidos == [] and lector.volcado()["ia_sesiones"] == []


def test_el_tope_de_60_lineas_cierra_la_lectura_como_esquema_invalido(lector: Lector):
    linea = _argumentos("cot_001_bueno")["lineas"][0]
    turno = _turno({**VACIA, "lineas": [linea] * 61})
    resultado = _leida(lector.leer(Documento.de_texto(_texto("COT-001")), [turno])[0])
    assert resultado.motivo is MotivoFin.ESQUEMA_INVALIDO and resultado.propuestas == ()


@pytest.mark.parametrize(
    "documento",
    [
        Documento.de_texto(" \n\t "),
        Documento.de_texto("\u200b\u200b\u200b"),  # H1: se sanea a nada
        Documento.de_texto("\u200b \ufeff\u00ad"),
        Documento(Formato.PDF, b"%PDF-1.7 construido", texto="  ", paginas=1),  # H1
        Documento(Formato.PDF, b"%PDF-1.7 construido", texto="", paginas=1),  # H1
    ],
    ids=["blancos", "espacios_de_ancho_cero", "invisibles_y_blancos", "pdf_en_blanco", "pdf_vacio"],
)
def test_un_texto_que_queda_vacio_no_se_envia_ni_se_paga(lector: Lector, documento: Documento):
    """H1 de la revisión de T7: lo que se mira es el texto que se ENVIARÍA, ya saneado."""
    resultado, proveedor = lector.leer(documento, [_turno(VACIA)])
    assert _negada(resultado).motivo is MotivoDeNegativa.DOCUMENTO_VACIO
    assert proveedor.recibidos == [] and lector.volcado()["ia_sesiones"] == []


# --- una excepción que no es del proveedor (H5 de la revisión de T7) -----------------------------


def test_una_excepcion_cualquiera_en_el_turno_cierra_la_sesion_y_sube(lector: Lector):
    with pytest.raises(RuntimeError, match="adaptador roto"):
        lector.leer(Documento.de_texto(_texto("COT-001")), [RuntimeError("adaptador roto")])
    vuelco = lector.volcado()
    (sesion,) = vuelco["ia_sesiones"]
    assert (sesion["capacidad"], sesion["motivo_fin"]) == ("cotizaciones", "error_de_proveedor")
    assert vuelco["ia_turnos"] == []


def test_una_excepcion_al_validar_deja_el_costo_y_cierra_la_sesion(
    lector: Lector, monkeypatch: pytest.MonkeyPatch
):
    def roto(*_argumentos: object) -> None:
        raise ValueError("validador roto")

    monkeypatch.setattr("asistente.cotizaciones.servicio.validar_lectura", roto)
    with pytest.raises(ValueError, match="validador roto"):
        lector.leer(Documento.de_texto(_texto("COT-001")), _guion("cot_001_bueno"))
    vuelco = lector.volcado()
    assert vuelco["ia_sesiones"][0]["motivo_fin"] == "error_de_proveedor"
    assert [t["costo"] for t in vuelco["ia_turnos"]] == ["0.0023"]
    assert vuelco["ia_propuestas"] == []


def test_una_excepcion_al_registrar_una_llamada_deja_el_costo_y_cierra_la_sesion(lector: Lector):
    class RegistroQueFalla(RegistroIA):
        def llamada(self, *_argumentos: object, **_nombrados: object) -> None:
            raise OSError("disco lleno")

    lector.registro = RegistroQueFalla(lector.conexion, ahora=lambda: AHORA)
    with pytest.raises(OSError, match="disco lleno"):
        lector.leer(Documento.de_texto(_texto("COT-001")), _guion("cot_001_bueno"))
    vuelco = lector.volcado()
    assert vuelco["ia_sesiones"][0]["motivo_fin"] == "error_de_proveedor"
    assert [t["costo"] for t in vuelco["ia_turnos"]] == ["0.0023"]


# --- lo que se envía y contra qué se valida (diferidos de T5 y T6) -------------------------------


def _linea_del_cemento(insumo: str, fragmento: str) -> dict[str, Any]:
    linea = dict(_argumentos("cot_001_bueno")["lineas"][4])
    return {**linea, "insumo": insumo, "cita": {**linea["cita"], "fragmento": fragmento}}


@pytest.mark.parametrize(
    ("insumo", "fragmento", "resultado"),
    [
        (
            "Cemento Portland tipo I",
            "- Cemento Portland tipo I: USD 10,22 el saco",
            (R, "cita_no_literal"),
        ),
        ("<obra> tipo I", "- <obra> tipo I: USD 10,22 el saco", (P, "")),
    ],
)
def test_las_citas_se_comparan_con_el_texto_enviado_y_no_con_el_original(
    lector: Lector, insumo: str, fragmento: str, resultado: tuple[str, str]
):
    nombres = NombresConocidos(obras=("Cemento Portland",))
    turno = _turno({**VACIA, "lineas": [_linea_del_cemento(insumo, fragmento)]})
    _, proveedor = lector.leer(Documento.de_texto(_texto("COT-001")), [turno], nombres=nombres)
    (fila,) = lector.volcado()["ia_llamadas"]
    assert (fila["resultado"], fila["motivo"]) == resultado
    enviado = proveedor.recibidos[0][1][0].texto
    assert "<obra> tipo I" in enviado and "Cemento Portland" not in enviado
    assert "Cemento Portland" not in lector.volcado()["ia_sesiones"][0]["pedido"]


def test_un_secreto_en_la_cotizacion_no_se_envia_ni_abre_sesion(lector: Lector):
    texto = _texto("COT-001") + "\nclave sk-ant-api03-inventada-para-la-prueba"
    resultado, proveedor = lector.leer(Documento.de_texto(texto), _guion("cot_001_bueno"))
    assert _negada(resultado).motivo is MotivoDeNoEnvio.SECRETO
    assert proveedor.recibidos == [] and lector.volcado()["ia_sesiones"] == []


def test_con_d2_no_un_proveedor_de_nube_no_recibe_la_cotizacion(lector: Lector):
    nube = ProveedorGuionado(_guion("cot_001_bueno"), envia_fuera_del_equipo=True)
    resultado, _ = lector.leer(Documento.de_texto(_texto("COT-001")), [], proveedor=nube)
    assert _negada(resultado).motivo is MotivoDeNoEnvio.DESTINO_NO_AUTORIZADO
    assert nube.recibidos == [] and lector.volcado()["ia_sesiones"] == []


def test_una_imagen_se_valida_contra_la_transcripcion_y_guarda_solo_su_huella(lector: Lector):
    transcripcion = "Cemento gris tipo I: Bs 370,00 el saco"
    linea = {
        **_argumentos("cot_001_bueno")["lineas"][4],
        "insumo": "Cemento gris tipo I",
        "precio": "370,00",
        "moneda": "Bs",
        "cita": {"fragmento": transcripcion, "fragmento_moneda": None, "fragmento_tasa": None},
    }
    turno = _turno({"transcripcion": transcripcion, "lineas": [linea], "ilegibles": []})
    datos = b"\x89PNG construida para la prueba"
    proveedor = _local_con_adjuntos([turno])
    resultado = _leida(lector.leer(Documento(Formato.PNG, datos), [], proveedor=proveedor)[0])
    assert [p.linea.precio for p in resultado.propuestas] == ["370,00"]
    (mensaje,) = proveedor.recibidos[0][1]
    assert mensaje.texto == "" and [a.datos for a in mensaje.adjuntos] == [datos]
    assert [a.tipo for a in mensaje.adjuntos] == ["image/png"]
    pedido = json.loads(lector.volcado()["ia_sesiones"][0]["pedido"])
    assert pedido["formato"] == "png" and pedido["texto"] is None and pedido["caracteres"] == 0
    assert pedido["sha256"] == hashlib.sha256(datos).hexdigest()


def test_el_pedido_anota_quien_pidio_la_lectura_y_sin_nadie_no_lleva_la_clave(lector: Lector):
    # H2 de la revisión de T9: el usuario que la pidió va DENTRO del `pedido` JSON, sin columna
    # nueva (ni migración); sin usuario (la medición), el pedido es el de siempre.
    texto = "Cemento gris: USD 10,00 el saco"
    base = {
        "formato": "texto",
        "sha256": hashlib.sha256(texto.encode("utf-8")).hexdigest(),
        "caracteres": len(texto),
        "texto": texto,
        "instrucciones": hashlib.sha256(INSTRUCCIONES.encode("utf-8")).hexdigest(),
    }
    lector.leer(Documento.de_texto(texto), [_turno(VACIA)], pedida_por="Ana <ana>")
    lector.leer(Documento.de_texto(texto), [_turno(VACIA)])
    primero, segundo = (s["pedido"] for s in lector.volcado()["ia_sesiones"])
    assert primero == a_json({**base, "pedida_por": "Ana <ana>"})
    assert segundo == a_json(base)


def test_una_imagen_no_va_a_un_proveedor_que_solo_lee_texto(lector: Lector):
    resultado, proveedor = lector.leer(Documento(Formato.JPEG, b"\xff\xd8 jpeg"), [_turno(VACIA)])
    assert _negada(resultado).motivo is MotivoDeNoEnvio.PROVEEDOR_SIN_ADJUNTOS
    assert proveedor.recibidos == []


@pytest.mark.parametrize(
    "construir",
    [
        lambda: Documento(Formato.TEXTO, b"x"),
        lambda: Documento(Formato.PNG, b"x", texto="x"),
        lambda: Documento(Formato.JPEG, b"x", paginas=2),
        lambda: Documento(Formato.PDF, b"x", paginas=-1),
    ],
    ids=["texto_sin_texto", "imagen_con_texto", "imagen_con_paginas", "paginas_negativas"],
)
def test_un_documento_imposible_no_se_construye(construir):
    with pytest.raises(ValueError):
        construir()


# --- estados y motivos -------------------------------------------------------------------------


def test_cada_motivo_de_una_lectura_tiene_su_estado_y_su_mensaje():
    assert {m: estado_de(m) for m in MotivoFin if estado_de(m) is not None} == {
        MotivoFin.FIN_DEL_MODELO: EstadoLectura.COMPLETA,
        MotivoFin.LIMITE_DE_SALIDA: EstadoLectura.INCOMPLETA,
        MotivoFin.ESQUEMA_INVALIDO: EstadoLectura.INCOMPLETA,
        MotivoFin.REHUSADO: EstadoLectura.FALLIDA,
        MotivoFin.ERROR_DE_PROVEEDOR: EstadoLectura.FALLIDA,
        MotivoFin.TOPE_DE_TIEMPO: EstadoLectura.FALLIDA,
    }


# --- los nombres conocidos salen de la base ------------------------------------------------------


def test_los_nombres_conocidos_salen_de_la_instalacion_y_del_caso():
    from core.models import Base as BaseCaso
    from core.models.entidades import Proyecto
    from seguridad.modelo import Base as BaseInstalacion
    from seguridad.modelo import EmpresaPropia, Usuario

    caso, instalacion = create_engine("sqlite://"), create_engine("sqlite://")
    try:
        BaseCaso.metadata.create_all(caso)
        BaseInstalacion.metadata.create_all(instalacion)
        with Session(caso) as sesion:
            sesion.add_all([Proyecto(nombre="Galpón Modelo Siete"), Proyecto(nombre="Aula Uno")])
            sesion.commit()
        with Session(instalacion) as sesion:
            sesion.add(
                EmpresaPropia(
                    id=1,
                    nombre="Constructora Ficticia del Llano, C.A.",
                    rif="J-1",
                    actualizada=AHORA,
                )
            )
            sesion.add_all(
                [
                    Usuario(
                        login=login, nombre=nombre, huella_clave="x", roles="arma", creado=AHORA
                    )
                    for login, nombre in [("lgil", "Luis Gil"), ("aperez", "Ana Pérez")]
                ]
            )
            sesion.commit()
        with caso.connect() as de_caso, instalacion.connect() as de_instalacion:
            nombres = nombres_conocidos(de_caso, de_instalacion)
    finally:
        caso.dispose()
        instalacion.dispose()
    assert nombres == NombresConocidos(
        empresa=("Constructora Ficticia del Llano, C.A.",),
        obras=("Aula Uno", "Galpón Modelo Siete"),
        usuarios=("Ana Pérez", "Luis Gil"),
    )


# --- F9: la cota cuenta cada adjunto como lo cobra el proveedor ---------------------------------
# Google, aistudio.google.com/docs/media-resolution (consultada el 2026-12-18): en Gemini 3 y 4 una
# imagen cuenta 1.120 fichas por omisión y un PDF 560 por página más su texto nativo. Con Helium
# (1,50 USD por millón de entrada y 7,50 de salida) la cota es (fichas · 1,50 + 4.096 · 7,50) / 10⁶;
# no pasa de 0,10 USD mientras fichas · 1,50 ≤ 69.280, es decir, hasta 46.186 fichas de entrada.

GEMINI = FichasPorAdjunto(imagen=1_120, pagina_pdf=560)
HELIUM = Tarifa(Decimal("1.50"), Decimal("7.50"), Decimal("0.075"), Decimal(0))
MAXIMO_CON_HELIUM = 46_186
PNG_DE_50_KB = b"\x89PNG\r\n\x1a\n" + b"\x00" * (50 * 1024 - 8)


def _con_cuenta(cuenta: FichasPorAdjunto | None) -> ProveedorGuionado:
    return ProveedorGuionado([_turno(VACIA)], admite_adjuntos=True, fichas_por_adjunto=cuenta)


def _fichas_sin_adjuntos(proveedor: ProveedorGuionado) -> int:
    """Las fichas de lo que recibió el proveedor, sin contar el adjunto."""
    sistema, mensajes, herramientas = proveedor.recibidos[0]
    sin = tuple(replace(m, adjuntos=()) for m in mensajes)
    return fichas_de_entrada_cota(sistema, sin, herramientas)


def _pdf_de_tres_paginas() -> bytes:
    """3 páginas con 66 letras cada una: la capa de texto son 66 + 1 + 66 + 1 + 66 = 200 bytes."""
    buf = io.BytesIO()
    lienzo = canvas.Canvas(buf)
    for letra in "abc":
        lienzo.drawString(40, 750, letra * 66)
        lienzo.showPage()
    lienzo.save()
    return buf.getvalue()


def test_una_png_de_50_kb_se_negaba_por_sus_bytes_y_con_la_cuenta_de_gemini_se_lee(lector: Lector):
    """Sus 68.268 bytes en base64 pasan de 46.186: sin cuenta declarada se niega como antes. Con la
    de Gemini son 1.120 fichas más el envío, y se lee."""
    documento = Documento(Formato.PNG, PNG_DE_50_KB)
    negada, sin_cuenta = lector.leer(documento, [], proveedor=_con_cuenta(None), tarifa=HELIUM)
    assert _negada(negada).motivo is MotivoDeNegativa.COSTO_ESTIMADO
    assert sin_cuenta.recibidos == []

    leida, gemini = lector.leer(documento, [], proveedor=_con_cuenta(GEMINI), tarifa=HELIUM)
    assert _leida(leida).motivo is MotivoFin.FIN_DEL_MODELO
    assert gemini.recibidos[0][1][0].adjuntos[0].datos == PNG_DE_50_KB


def test_lo_que_de_verdad_pasa_de_010_usd_sigue_negado(lector: Lector):
    """Un proveedor que declara por imagen justo las fichas que faltan para 46.186 se lee; con una
    ficha más la cota pasa de 0,10 USD y no se envía nada."""
    documento = Documento(Formato.PNG, PNG_DE_50_KB)
    _, primero = lector.leer(documento, [], proveedor=_con_cuenta(GEMINI), tarifa=HELIUM)
    resto = MAXIMO_CON_HELIUM - _fichas_sin_adjuntos(primero)

    justa = FichasPorAdjunto(imagen=resto, pagina_pdf=560)
    leida, _ = lector.leer(documento, [], proveedor=_con_cuenta(justa), tarifa=HELIUM)
    assert isinstance(leida, ResultadoLectura)

    de_mas = FichasPorAdjunto(imagen=resto + 1, pagina_pdf=560)
    negada, proveedor = lector.leer(documento, [], proveedor=_con_cuenta(de_mas), tarifa=HELIUM)
    assert _negada(negada).motivo is MotivoDeNegativa.COSTO_ESTIMADO
    assert proveedor.recibidos == []


def test_un_pdf_adjunto_cuenta_560_por_pagina_mas_su_texto_nativo(lector: Lector):
    """El PDF de un caso construido viaja como adjunto (sin `texto`): 3 · 560 + 200 = 1.880 fichas.
    Un tope igual a la cota con esas fichas deja leer; uno una milmillonésima menor, no."""
    documento = Documento(Formato.PDF, _pdf_de_tres_paginas())
    _, primero = lector.leer(documento, [], proveedor=_con_cuenta(GEMINI), tarifa=HELIUM)
    fichas = _fichas_sin_adjuntos(primero) + 1_880
    cota = (fichas * Decimal("1.50") + 4_096 * Decimal("7.50")) / Decimal(1_000_000)

    igual, _ = lector.leer(
        documento, [], proveedor=_con_cuenta(GEMINI), tarifa=HELIUM,
        topes=TopesDeLectura(costo=cota),
    )
    assert isinstance(igual, ResultadoLectura)
    menor = TopesDeLectura(costo=cota - Decimal("0.000000001"))
    negada, proveedor = lector.leer(
        documento, [], proveedor=_con_cuenta(GEMINI), tarifa=HELIUM, topes=menor
    )
    assert _negada(negada).motivo is MotivoDeNegativa.COSTO_ESTIMADO
    assert proveedor.recibidos == []


#: Lo que la cota no puede contar: un PDF ilegible, uno de 6 páginas (el caso no las declara) y los
#: que `pdfminer` y PDFium cuentan distinto (A1 de la revisión de seguridad: con 0 páginas para
#: `pdfminer`, la cota era 0 fichas y Google cobraba 50 o 200 páginas).
NO_CONTABLES = {
    "ilegible": b"%PDF-1.7 roto",
    "seis_paginas": pdf_de_paginas(6),
    "hojas_sin_type": pdf_de_paginas(50, con_tipo=False),
    "hojas_como_flujo": pdf_de_paginas(50, como_flujo=True),
    "count_0_con_200_hojas": pdf_de_paginas(200, con_tipo=False, count=0),
    "count_50_con_1_hoja": pdf_de_paginas(1, count=50),
    "arbol_huerfano_de_50": pdf_con_arbol_huerfano(1, 50),
}


@pytest.mark.parametrize("datos", NO_CONTABLES.values(), ids=NO_CONTABLES.keys())
def test_un_pdf_adjunto_que_no_se_puede_contar_no_se_envia(lector: Lector, datos: bytes):
    """Sin páginas ciertas no hay cota: se niega por costo antes de enviar."""
    documento = Documento(Formato.PDF, datos)
    negada, proveedor = lector.leer(documento, [], proveedor=_con_cuenta(GEMINI), tarifa=HELIUM)
    assert _negada(negada).motivo is MotivoDeNegativa.COSTO_ESTIMADO
    assert proveedor.recibidos == []


def _tope_igual_a_la_cota(lector: Lector, documento: Documento, fichas_del_adjunto: int) -> None:
    """Con un tope igual a la cota de `fichas_del_adjunto` más el envío, se lee; con uno una
    milmillonésima menor, no."""
    _, primero = lector.leer(documento, [], proveedor=_con_cuenta(GEMINI), tarifa=HELIUM)
    fichas = _fichas_sin_adjuntos(primero) + fichas_del_adjunto
    cota = (fichas * Decimal("1.50") + 4_096 * Decimal("7.50")) / Decimal(1_000_000)
    igual, _ = lector.leer(
        documento, [], proveedor=_con_cuenta(GEMINI), tarifa=HELIUM,
        topes=TopesDeLectura(costo=cota),
    )  # fmt: skip
    assert isinstance(igual, ResultadoLectura)
    menor = TopesDeLectura(costo=cota - Decimal("0.000000001"))
    negada, proveedor = lector.leer(
        documento, [], proveedor=_con_cuenta(GEMINI), tarifa=HELIUM, topes=menor
    )
    assert _negada(negada).motivo is MotivoDeNegativa.COSTO_ESTIMADO
    assert proveedor.recibidos == []


def test_un_pdf_escaneado_de_una_pagina_cuenta_560(lector: Lector):
    """Un escaneo no tiene capa de texto: 1 · 560 + 0 = 560 fichas, y se lee."""
    buf = io.BytesIO()
    lienzo = canvas.Canvas(buf)
    lienzo.rect(40, 700, 100, 50, fill=1)  # un dibujo, sin texto
    lienzo.showPage()
    lienzo.save()
    _tope_igual_a_la_cota(lector, Documento(Formato.PDF, buf.getvalue()), 560)


def test_un_pdf_de_5_paginas_se_lee_y_cuenta_5_por_560_mas_su_texto(lector: Lector):
    """La frontera del tope de páginas: 5 pasan. Cada una dice «Pagina n» (8 bytes) y la capa de
    texto las une con 4 saltos: 5 · 560 + 5 · 8 + 4 = 2.844 fichas."""
    _tope_igual_a_la_cota(lector, Documento(Formato.PDF, pdf_de_paginas(5)), 2_844)


def test_armar_pedido_niega_un_documento_de_mas_de_10_mb():
    """B2 de la revisión de seguridad: la corrida arma el pedido sin `leer_cotizacion`, y el tope de
    tamaño se exige también ahí (con un tope de 100 bytes para no armar 10 MB)."""
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 93  # 101 bytes
    negada = armar_pedido(
        Documento(Formato.PNG, png), _con_cuenta(GEMINI), tarifa=HELIUM, nombres=SIN_NOMBRES,
        topes=TopesDeLectura(bytes=100),
    )  # fmt: skip
    assert _negada(negada).motivo is MotivoDeNegativa.DOCUMENTO_GRANDE
    justo = armar_pedido(
        Documento(Formato.PNG, png[:100]), _con_cuenta(GEMINI), tarifa=HELIUM,
        nombres=SIN_NOMBRES, topes=TopesDeLectura(bytes=100),
    )  # fmt: skip
    assert not isinstance(justo, LecturaNegada)
