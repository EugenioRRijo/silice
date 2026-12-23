"""La clave de cada petición, el contrato de la grabación y `ProveedorGrabado` (capacidad A, T11;
diseño de la corrida, §4 y §9).

Dos oráculos independientes para el contrato: el JSON Schema (`grabacion.schema.json`, con su
validador mínimo de `tests/fixtures/medicion_ia/esquema_json.py`) y el análisis estricto de
`Grabacion.de_linea`. Cada línea mala de la tabla las tiene que rechazar a las dos.

Los vectores de la clave se calcularon FUERA del código bajo prueba, con `hashlib` sobre el texto
exacto que dice cada comentario (`a_json(cuerpo) + "|" + r`); no los produce `clave_de_peticion`.
"""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from asistente.proveedores.base import (
    EsquemaHerramienta,
    Mensaje,
    Tarifa,
    Uso,
)
from scripts.medicion_ia.corrida import ProveedorGrabado, SinGrabacion
from scripts.medicion_ia.grabaciones import (
    GRATIS,
    PAGADA,
    Grabacion,
    GrabacionInvalida,
    anexar_grabacion,
    clave_de_peticion,
    leer_grabaciones,
    respuestas_por_clave,
)
from tests.fixtures.medicion_ia.esquema_json import cumple, errores, esquema_de_grabacion
from tests.fixtures.medicion_ia.peticiones import (
    cuerpo_de_mentira,
    lector_de_mentira,
    respuesta_de_lineas,
)

ESQUEMA = esquema_de_grabacion()
EJEMPLOS = Path(__file__).resolve().parents[1] / "fixtures" / "medicion_ia" / "grabaciones"
CLAVE = "a" * 64
USO = {"entrada": 900, "salida": 700, "cache_lectura": 0, "cache_escritura": 0}


# --- la clave ------------------------------------------------------------------------------------
# Vectores: sha256 de '{"a":1}|1', '{"a":1}|2', '{"a":2,"b":1}|1' y '{"x":"ñ"}|1' (sin escapar).


@pytest.mark.parametrize(
    ("cuerpo", "r", "esperada"),
    [
        ({"a": 1}, 1, "96d9e48967125106f6efc7324f534b722cacbdab7e641d05a6f02ea1e94d7a86"),
        ({"a": 1}, 2, "a29cf0f3b222383b1a95f75d7def189efc6d9470509519bf417b76185b5151d0"),
        ({"b": 1, "a": 2}, 1, "c47ce4fa8285f358fbc7800a21bf02867147968c0c10a3e6752e66b03eeecacc"),
        ({"x": "ñ"}, 1, "cda5b781a99cbafc72fff58cdf3bd974a9c0f4791283d824ed1a19288ebbbb43"),
    ],
)
def test_la_clave_es_el_sha256_del_cuerpo_canonico_mas_la_repeticion(cuerpo, r, esperada):
    assert clave_de_peticion(cuerpo, r) == esperada


def test_la_clave_cambia_con_cualquier_cosa_que_cambie_la_respuesta():
    base = cuerpo_de_mentira("sistema", [Mensaje("usuario", "texto")], [])
    claves = {
        clave_de_peticion(base, 1),
        clave_de_peticion(base, 2),
        clave_de_peticion({**base, "temperatura": 1}, 1),
        clave_de_peticion({**base, "razonamiento": "high"}, 1),
        clave_de_peticion({**base, "sistema": "otro sistema"}, 1),
        clave_de_peticion(cuerpo_de_mentira("sistema", [Mensaje("usuario", "otro")], []), 1),
        clave_de_peticion(
            cuerpo_de_mentira(
                "sistema", [Mensaje("usuario", "texto")], [EsquemaHerramienta("h", "", {})]
            ),
            1,
        ),
    }
    assert len(claves) == 7


def test_la_repeticion_debe_ser_un_entero_desde_1():
    for r in (0, -1):
        with pytest.raises(ValueError, match="repetici"):
            clave_de_peticion({"a": 1}, r)


# --- el contrato: la tabla de líneas buenas y malas ----------------------------------------------


def _buena(**cambios: Any) -> dict[str, Any]:
    linea: dict[str, Any] = {
        "clave": CLAVE,
        "r": 1,
        "respuesta_cruda": {"fin": "herramientas"},
        "uso": dict(USO),
        "tarifa": "gemini-helium",
        "clave_de_google": GRATIS,
    }
    linea.update(cambios)
    return {k: v for k, v in linea.items() if v is not ...}


MALAS = {
    "sin clave": _buena(clave=...),
    "clave corta": _buena(clave="a" * 63),
    "clave en mayusculas": _buena(clave="A" * 64),
    "r en cero": _buena(r=0),
    "r como bool": _buena(r=True),
    "r como texto": _buena(r="1"),
    "sin respuesta ni falla": _buena(respuesta_cruda=...),
    "respuesta y falla": _buena(falla_tecnica="503"),
    "respuesta que no es objeto": _buena(respuesta_cruda="texto"),
    "falla vacia": _buena(respuesta_cruda=..., falla_tecnica=""),
    "falla larguisima": _buena(respuesta_cruda=..., falla_tecnica="x" * 201),
    "sin uso": _buena(uso=...),
    "uso sin cache": _buena(uso={"entrada": 1, "salida": 1}),
    "uso negativo": _buena(uso={**USO, "salida": -1}),
    "uso con un campo de mas": _buena(uso={**USO, "razonamiento": 3}),
    "sin tarifa": _buena(tarifa=...),
    "tarifa vacia": _buena(tarifa=""),
    "clave de google desconocida": _buena(clave_de_google="otra"),
    "sin clave de google": _buena(clave_de_google=...),
    "campo de mas": _buena(extra=1),
}


def test_la_linea_buena_cumple_el_esquema_y_el_analisis():
    assert errores(_buena(), ESQUEMA) == []
    assert Grabacion.de_linea(_buena()).clave == CLAVE
    falla = _buena(respuesta_cruda=..., falla_tecnica="503: servicio no disponible")
    assert errores(falla, ESQUEMA) == []
    assert Grabacion.de_linea(falla).falla_tecnica == "503: servicio no disponible"


@pytest.mark.parametrize("nombre", sorted(MALAS))
def test_cada_linea_mala_la_rechazan_el_esquema_y_el_analisis(nombre: str):
    linea = MALAS[nombre]
    assert not cumple(linea, ESQUEMA), "el JSON Schema la aceptó"
    with pytest.raises(GrabacionInvalida):
        Grabacion.de_linea(linea)


def test_una_linea_que_no_es_objeto_se_rechaza():
    with pytest.raises(GrabacionInvalida):
        Grabacion.de_linea([1, 2])  # type: ignore[arg-type]


def test_el_validador_del_esquema_no_acepta_en_silencio_una_palabra_que_no_entiende():
    with pytest.raises(NotImplementedError):
        errores({}, {"type": "object", "patternProperties": {}})


def test_una_grabacion_escrita_cumple_el_esquema():
    for grabacion in (
        Grabacion(CLAVE, 1, Uso(10, 20), "t", PAGADA, respuesta_cruda={"a": 1}),
        Grabacion(CLAVE, 2, Uso(), "t", GRATIS, falla_tecnica="sin conexion"),
    ):
        assert errores(grabacion.a_linea(), ESQUEMA) == []
        assert Grabacion.de_linea(grabacion.a_linea()) == grabacion


def test_las_grabaciones_de_ejemplo_del_repositorio_cumplen_el_contrato():
    archivos = sorted(EJEMPLOS.glob("*.jsonl"))
    assert archivos, "debe haber al menos una grabación de ejemplo"
    for archivo in archivos:
        lineas = [json.loads(x) for x in archivo.read_text(encoding="utf-8").splitlines() if x]
        assert lineas
        assert all(errores(linea, ESQUEMA) == [] for linea in lineas), archivo.name


# --- lo gastado de una grabación -----------------------------------------------------------------


def test_el_costo_de_una_grabacion_usa_la_tarifa_que_se_le_da():
    # 900·1 + 700·2 + 100·0,5 + 40·4 = 900 + 1400 + 50 + 160 = 2510 → 2510 / 10⁶ = 0,00251 USD
    grabacion = Grabacion(CLAVE, 1, Uso(900, 700, 100, 40), "t", PAGADA, respuesta_cruda={})
    tarifa = Tarifa(Decimal(1), Decimal(2), Decimal("0.5"), Decimal(4))
    assert grabacion.costo(tarifa) == Decimal("0.00251")


# --- el archivo de grabaciones -------------------------------------------------------------------


def test_anexar_y_leer_conserva_el_orden_y_no_repite_una_linea_igual(tmp_path: Path):
    ruta = tmp_path / "grabaciones.jsonl"
    primera = Grabacion("1" * 64, 1, Uso(1, 1), "t", GRATIS, respuesta_cruda={"a": 1})
    segunda = Grabacion("2" * 64, 1, Uso(), "t", GRATIS, falla_tecnica="503")

    assert anexar_grabacion(ruta, primera) is True
    assert anexar_grabacion(ruta, segunda) is True
    assert anexar_grabacion(ruta, primera) is False  # la misma línea, ya está

    assert leer_grabaciones(ruta) == [primera, segunda]
    assert len(ruta.read_text(encoding="utf-8").splitlines()) == 2


def test_un_archivo_que_no_existe_no_tiene_grabaciones(tmp_path: Path):
    assert leer_grabaciones(tmp_path / "nada.jsonl") == []


def test_una_linea_mala_en_el_archivo_nombra_la_linea(tmp_path: Path):
    ruta = tmp_path / "grabaciones.jsonl"
    ruta.write_text(json.dumps(_buena()) + "\n" + '{"clave": 1}\n', encoding="utf-8")
    with pytest.raises(GrabacionInvalida, match="línea 2"):
        leer_grabaciones(ruta)


def test_solo_las_respuestas_cuentan_como_respondidas():
    con = Grabacion("1" * 64, 1, Uso(), "t", GRATIS, respuesta_cruda={})
    falla = Grabacion("2" * 64, 1, Uso(), "t", GRATIS, falla_tecnica="503")
    assert set(respuestas_por_clave([con, falla])) == {"1" * 64}


# --- ProveedorGrabado ----------------------------------------------------------------------------


def _clave(texto: str, r: int) -> str:
    return clave_de_peticion(cuerpo_de_mentira("sistema", [Mensaje("usuario", texto)], []), r)


def _grabada(texto: str, r: int, entrada: int) -> Grabacion:
    """La respuesta de la petición (texto, r), con `entrada` fichas para saber cuál es cuál."""
    return Grabacion(
        _clave(texto, r), r, Uso(entrada, 5), "t", GRATIS,
        respuesta_cruda=respuesta_de_lineas([], entrada=entrada, salida=5),
    )  # fmt: skip


def _proveedor(grabaciones: list[Grabacion], r: int) -> ProveedorGrabado:
    return ProveedorGrabado(
        respuestas_por_clave(grabaciones),
        constructor=cuerpo_de_mentira,
        lector=lector_de_mentira,
        r=r,
    )


def _pedir(proveedor: ProveedorGrabado, texto: str):
    return proveedor.turno("sistema", [Mensaje("usuario", texto)], [])


def test_encuentra_dos_claves_desordenadas_con_k_2_y_anota_la_que_falta():
    # Cuatro peticiones: A y B, cada una con r = 1 y 2. Faltan las de B con r = 1; el resto llega
    # sin orden (B2 antes que A2 y A1).
    grabaciones = [_grabada("B", 2, 22), _grabada("A", 2, 12), _grabada("A", 1, 11)]
    primera, segunda = _proveedor(grabaciones, 1), _proveedor(grabaciones, 2)

    assert _pedir(primera, "A").uso.entrada == 11
    assert _pedir(segunda, "A").uso.entrada == 12
    assert _pedir(segunda, "B").uso.entrada == 22
    with pytest.raises(SinGrabacion):
        _pedir(primera, "B")

    assert primera.pendientes == [_clave("B", 1)]
    assert segunda.pendientes == []


def test_una_clave_pendiente_se_anota_una_sola_vez():
    proveedor = _proveedor([], 1)
    for _ in range(2):
        with pytest.raises(SinGrabacion):
            _pedir(proveedor, "A")
    assert proveedor.pendientes == [_clave("A", 1)]


def test_una_falla_tecnica_grabada_deja_la_clave_pendiente():
    falla = Grabacion(_clave("A", 1), 1, Uso(), "t", GRATIS, falla_tecnica="503")
    proveedor = _proveedor([falla], 1)
    with pytest.raises(SinGrabacion):
        _pedir(proveedor, "A")
    assert proveedor.pendientes == [_clave("A", 1)]


def test_la_falla_y_despues_la_respuesta_de_la_misma_clave_sirve_la_respuesta():
    falla = Grabacion(_clave("A", 1), 1, Uso(), "t", GRATIS, falla_tecnica="503")
    assert _pedir(_proveedor([falla, _grabada("A", 1, 31)], 1), "A").uso.entrada == 31


def test_cambiar_el_sistema_cambia_la_clave_y_ya_no_encuentra_la_grabacion():
    proveedor = _proveedor([_grabada("A", 1, 11)], 1)
    with pytest.raises(SinGrabacion):
        proveedor.turno("otro sistema", [Mensaje("usuario", "A")], [])


def test_el_proveedor_grabado_dice_lo_que_el_servicio_necesita_saber_de_el():
    proveedor = _proveedor([], 1)
    assert proveedor.envia_fuera_del_equipo is True  # reproduce a Gemini: pasa por la tabla de D2
    assert proveedor.admite_adjuntos is True
    assert proveedor.disponible().disponible is True
    assert proveedor.nombre == "grabado"


def test_el_grabado_reproduce_a_gemini_y_cuenta_sus_adjuntos_como_el():
    """F9: la cota de la corrida (`armar_pedido` con el grabado) cuenta cada adjunto como Gemini."""
    from asistente.proveedores.base import fichas_por_adjunto
    from asistente.proveedores.gemini import ProveedorGemini

    assert fichas_por_adjunto(_proveedor([], 1)) is ProveedorGemini.fichas_por_adjunto
