"""El adaptador de Gemini (capacidad A, T12; diseño de la corrida, §2, §4 y §6). Ninguna prueba abre
la red: el transporte es falso o el `abrir` de `TransporteHTTP` es de mentira.

Contrato verificado el 2026-12-14 en la documentación oficial (bitácora del carril, «T12»):
- `POST https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent`, con la
  clave en la cabecera `x-goog-api-key` y nunca en el URL;
- la salida estructurada va en `generationConfig.responseFormat.text` (`mimeType` y `schema`);
- `usageMetadata` trae `promptTokenCount`, `cachedContentTokenCount`, `candidatesTokenCount` y
  `thoughtsTokenCount`; `finishReason` es `STOP`, `MAX_TOKENS`, `SAFETY`…

Las respuestas de `tests/fixtures/medicion_ia/respuestas_gemini/` son SINTÉTICAS (construidas a
mano con esa forma). Las grabadas del peldaño 1 se suman a la carpeta y pasan por las mismas
pruebas de contrato. Los oráculos de `Uso` son cuentas a mano: entrada = prompt − caché y salida =
candidatos + razonamiento.
"""

from __future__ import annotations

import io
import json
import urllib.error
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

from asistente.cotizaciones.casos_construidos import CasoConstruido, preparar_envio_de_caso
from asistente.cotizaciones.envio import D2, D2_VIGENTE, NombresConocidos
from asistente.cotizaciones.servicio import HERRAMIENTA_DE_LECTURA, INSTRUCCIONES, TOPES
from asistente.proveedores.base import (
    Adjunto,
    ErrorDeProveedor,
    EsquemaHerramienta,
    FinTurno,
    Mensaje,
    Uso,
)
from asistente.proveedores.gemini import (
    MODELO,
    RAZONAMIENTO,
    TEMPERATURA,
    ProveedorGemini,
    TransporteHTTP,
    peticion_gemini,
    turno_de_respuesta,
)
from asistente.proveedores.trabajos import ErrorDeTransporte
from scripts.medicion_ia.grabaciones import clave_de_peticion

RESPUESTAS = Path(__file__).resolve().parents[1] / "fixtures" / "medicion_ia" / "respuestas_gemini"
BANCO = Path(__file__).resolve().parents[1] / "fixtures" / "cotizaciones"
#: Una clave con la forma de las de Google, ficticia: sirve para ver que nunca se filtra.
CLAVE = "AIzaFICTICIA-de-prueba_0123456789abcdefghij"
HERRAMIENTA = EsquemaHerramienta(
    "leer_cotizacion", "Lee la cotización.", {"type": "object", "properties": {}}
)


def _respuestas() -> list[Path]:
    return sorted(RESPUESTAS.glob("*.json"))


def _mensaje_de_caso() -> Mensaje:
    caso = CasoConstruido.cargar(BANCO / "COT-001.txt")
    mensaje = preparar_envio_de_caso(caso, ProveedorGemini(None), NombresConocidos())
    assert isinstance(mensaje, Mensaje)
    return mensaje


# --- peticion_gemini: el cuerpo exacto -----------------------------------------------------------


def test_la_peticion_es_el_cuerpo_de_generate_content_con_el_modelo_aparte():
    adjunto = Adjunto("image/png", b"\x89PNG\r\n\x1a\n")
    peticion = peticion_gemini(
        "Las instrucciones.",
        (Mensaje("usuario", "El texto.", adjuntos=(adjunto,)),),
        (HERRAMIENTA,),
    )
    assert peticion == {
        "modelo": "gemini-4-hydrogen",
        "cuerpo": {
            "systemInstruction": {"parts": [{"text": "Las instrucciones."}]},
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {"inlineData": {"mimeType": "image/png", "data": "iVBORw0KGgo="}},
                        {"text": "El texto."},
                    ],
                }
            ],
            "generationConfig": {
                "temperature": TEMPERATURA,
                "maxOutputTokens": 4096,
                "thinkingConfig": {"thinkingLevel": RAZONAMIENTO},
                "responseFormat": {
                    "text": {
                        "mimeType": "APPLICATION_JSON",
                        "schema": {"type": "object", "properties": {}},
                    }
                },
            },
        },
    }


def test_el_modelo_y_el_razonamiento_son_los_decididos():
    assert (MODELO, RAZONAMIENTO) == ("gemini-4-hydrogen", "LOW")


def test_el_maximo_de_salida_es_el_tope_de_la_lectura_y_entra_en_la_clave():
    peticion = peticion_gemini("s", (Mensaje("usuario", "t"),), (HERRAMIENTA,))
    salida = peticion["cuerpo"]["generationConfig"]["maxOutputTokens"]  # type: ignore[index]
    assert salida == TOPES.fichas_de_salida == 4096
    otra = json.loads(json.dumps(peticion))
    otra["cuerpo"]["generationConfig"]["maxOutputTokens"] = 8192
    assert clave_de_peticion(peticion, 1) != clave_de_peticion(otra, 1)


@pytest.mark.parametrize("temperatura", [0, 0.0, 1, 1.0])
def test_la_temperatura_tiene_un_solo_tipo_y_cero_y_cero_coma_cero_dan_la_misma_clave(
    temperatura: float,
):
    peticion = peticion_gemini(
        "s", (Mensaje("usuario", "t"),), (HERRAMIENTA,), temperatura=temperatura
    )
    valor = peticion["cuerpo"]["generationConfig"]["temperature"]  # type: ignore[index]
    assert type(valor) is float
    entera = peticion_gemini(
        "s", (Mensaje("usuario", "t"),), (HERRAMIENTA,), temperatura=int(temperatura)
    )
    assert clave_de_peticion(peticion, 1) == clave_de_peticion(entera, 1)


@pytest.mark.parametrize("mala", [True, float("nan"), float("inf"), -0.5, 2.5, "1"])
def test_una_temperatura_que_no_es_un_numero_de_0_a_2_no_se_envia(mala: Any):
    with pytest.raises(ValueError, match="temperatura"):
        peticion_gemini("s", (Mensaje("usuario", "t"),), (HERRAMIENTA,), temperatura=mala)


def test_la_salida_estructurada_exige_una_sola_herramienta():
    with pytest.raises(ValueError, match="una sola herramienta"):
        peticion_gemini("s", (Mensaje("usuario", "t"),), ())
    with pytest.raises(ValueError, match="una sola herramienta"):
        peticion_gemini("s", (Mensaje("usuario", "t"),), (HERRAMIENTA, HERRAMIENTA))


def test_solo_arma_el_turno_de_la_persona():
    """El turno 2 de B (con el turno del modelo y sus resultados) lo arma la T10 de B."""
    with pytest.raises(ValueError, match="mensajes"):
        peticion_gemini("s", (), (HERRAMIENTA,))
    with pytest.raises(ValueError, match="persona"):
        peticion_gemini("s", (Mensaje("asistente", "x"),), (HERRAMIENTA,))


def test_la_peticion_de_la_lectura_lleva_su_esquema_y_sus_instrucciones():
    peticion = peticion_gemini(INSTRUCCIONES, (Mensaje("usuario", "t"),), (HERRAMIENTA_DE_LECTURA,))
    cuerpo = peticion["cuerpo"]
    assert cuerpo["systemInstruction"] == {"parts": [{"text": INSTRUCCIONES}]}  # type: ignore[index]
    formato = cuerpo["generationConfig"]["responseFormat"]["text"]  # type: ignore[index]
    assert formato["schema"] == dict(HERRAMIENTA_DE_LECTURA.esquema)


# --- turno_de_respuesta: el contrato sobre las respuestas -----------------------------------------


def test_la_carpeta_de_respuestas_no_esta_vacia():
    assert len(_respuestas()) >= 6


@pytest.mark.parametrize("archivo", _respuestas(), ids=lambda p: p.stem)
def test_cada_respuesta_da_el_turno_esperado(archivo: Path):
    datos = json.loads(archivo.read_text(encoding="utf-8"))
    esperado = datos["esperado"]
    turno = turno_de_respuesta(datos["respuesta"], herramienta=datos["herramienta"])
    assert turno.fin is FinTurno(esperado["fin"])
    assert [
        {"id": c.id, "nombre": c.nombre, "argumentos": dict(c.argumentos)} for c in turno.llamadas
    ] == esperado["llamadas"]
    assert turno.uso == Uso(**esperado["uso"])
    assert turno.modelo_que_respondio == esperado["modelo"]
    assert turno.motivo == esperado["motivo"]
    assert turno.crudo == datos["respuesta"]


def test_el_uso_suma_el_razonamiento_a_la_salida_y_separa_la_cache():
    respuesta = {
        "candidates": [{"content": {"parts": [{"text": "{}"}]}, "finishReason": "STOP"}],
        "usageMetadata": {
            "promptTokenCount": 3000,
            "cachedContentTokenCount": 1024,
            "candidatesTokenCount": 500,
            "thoughtsTokenCount": 250,
        },
    }
    turno = turno_de_respuesta(respuesta, herramienta="leer_cotizacion")
    assert turno.uso == Uso(entrada=1976, salida=750, cache_lectura=1024)


def test_los_pensamientos_no_cuentan_como_texto_de_la_respuesta():
    respuesta = {
        "candidates": [
            {
                "content": {
                    "parts": [{"text": '{"no": 1}', "thought": True}, {"text": '{"si": 2}'}]
                },
                "finishReason": "STOP",
            }
        ]
    }
    (llamada,) = turno_de_respuesta(respuesta, herramienta="h").llamadas
    assert dict(llamada.argumentos) == {"si": 2}


@pytest.mark.parametrize(
    "rara",
    [{}, {"candidates": []}, {"candidates": "x"}, {"candidates": [{"content": "x"}]}, []],
)
def test_una_respuesta_sin_forma_no_rompe_y_no_trae_llamadas(rara: Any):
    turno = turno_de_respuesta(rara, herramienta="h")
    assert (turno.fin, turno.llamadas) == (FinTurno.FIN, ())
    assert turno.motivo == "respuesta_sin_candidatos"


# --- ProveedorGemini.turno ------------------------------------------------------------------------


class TransporteFalso:
    """Devuelve las respuestas o lanza los errores que se le programan, y anota cada llamada."""

    def __init__(self, *resultados: Mapping[str, Any] | Exception) -> None:
        self.resultados = list(resultados)
        self.llamadas: list[tuple[str, Mapping[str, Any]]] = []

    def __call__(self, modelo: str, cuerpo: Mapping[str, Any]) -> Mapping[str, Any]:
        self.llamadas.append((modelo, cuerpo))
        siguiente = self.resultados.pop(0)
        if isinstance(siguiente, Exception):
            raise siguiente
        return siguiente


def _completa() -> dict[str, Any]:
    datos = json.loads((RESPUESTAS / "sintetica_lectura_completa.json").read_text("utf-8"))
    return datos["respuesta"]


def test_el_adaptador_no_es_local_y_lee_adjuntos():
    assert ProveedorGemini.envia_fuera_del_equipo is True
    assert ProveedorGemini.admite_adjuntos is True
    assert (ProveedorGemini.nombre, ProveedorGemini(None).modelo) == ("gemini", MODELO)


def test_un_mensaje_de_un_caso_construido_se_envia_y_vuelve_como_turno():
    transporte = TransporteFalso(_completa())
    turno = ProveedorGemini(None, transporte=transporte).turno(
        INSTRUCCIONES, (_mensaje_de_caso(),), (HERRAMIENTA_DE_LECTURA,)
    )
    assert turno.fin is FinTurno.HERRAMIENTAS
    ((modelo, cuerpo),) = transporte.llamadas
    peticion = peticion_gemini(INSTRUCCIONES, (_mensaje_de_caso(),), (HERRAMIENTA_DE_LECTURA,))
    assert (modelo, cuerpo) == (peticion["modelo"], peticion["cuerpo"])


def test_con_d2_no_un_mensaje_sin_la_marca_de_caso_no_sale():
    assert D2_VIGENTE is D2.NO
    transporte = TransporteFalso(_completa())
    with pytest.raises(ErrorDeProveedor, match="casos construidos") as error:
        ProveedorGemini(None, transporte=transporte).turno(
            INSTRUCCIONES,
            (Mensaje("usuario", "Cotización de la empresa"),),
            (HERRAMIENTA_DE_LECTURA,),
        )
    assert error.value.categoria == "otro"
    assert transporte.llamadas == []


def test_un_mensaje_marcado_junto_a_otro_sin_marca_tampoco_sale():
    transporte = TransporteFalso(_completa())
    with pytest.raises(ErrorDeProveedor):
        ProveedorGemini(None, transporte=transporte).turno(
            "s", (_mensaje_de_caso(), Mensaje("usuario", "otro")), (HERRAMIENTA_DE_LECTURA,)
        )
    assert transporte.llamadas == []


@pytest.mark.parametrize(
    ("codigo", "categoria"),
    [(503, "otro"), (500, "otro"), (429, "otro"), (None, "sin_conexion"), (401, "clave_invalida"),
     (403, "clave_invalida"), (400, "otro")],
)  # fmt: skip
def test_el_turno_nunca_reintenta_y_traduce_el_error(codigo: int | None, categoria: str):
    transporte = TransporteFalso(ErrorDeTransporte(codigo, "falla"), _completa())
    with pytest.raises(ErrorDeProveedor) as error:
        ProveedorGemini(None, transporte=transporte).turno(
            INSTRUCCIONES, (_mensaje_de_caso(),), (HERRAMIENTA_DE_LECTURA,)
        )
    assert error.value.categoria == categoria
    assert len(transporte.llamadas) == 1  # un 503 no se reintenta: la lectura termina fallida


def test_disponible_dice_por_que_no_con_d2_no():
    disponibilidad = ProveedorGemini(CLAVE).disponible()
    assert disponibilidad.disponible is False
    assert "casos construidos" in disponibilidad.motivo
    assert CLAVE not in repr(ProveedorGemini(CLAVE))


# --- TransporteHTTP: la clave va en la cabecera y nunca sale en un error --------------------------


class _Abrir:
    def __init__(self, resultado: bytes | Exception) -> None:
        self.resultado = resultado
        self.pedidos: list[Any] = []

    def __call__(self, pedido: Any, *, timeout: float) -> io.BytesIO:
        self.pedidos.append((pedido, timeout))
        if isinstance(self.resultado, Exception):
            raise self.resultado
        return io.BytesIO(self.resultado)


def test_el_transporte_envia_la_clave_en_la_cabecera_y_no_en_el_url():
    abrir = _Abrir(b'{"candidates": []}')
    respuesta = TransporteHTTP(CLAVE, abrir=abrir)("gemini-4-hydrogen", {"contents": []})
    assert respuesta == {"candidates": []}
    ((pedido, timeout),) = abrir.pedidos
    assert pedido.full_url == (
        "https://generativelanguage.googleapis.com/v1beta/models/gemini-4-hydrogen:generateContent"
    )
    assert CLAVE not in pedido.full_url
    assert pedido.get_method() == "POST"
    assert pedido.get_header("X-goog-api-key") == CLAVE
    assert pedido.get_header("Content-type") == "application/json"
    assert json.loads(pedido.data) == {"contents": []}
    assert timeout == TOPES.segundos


def _http_error(codigo: int, cuerpo: bytes) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(
        f"https://x.invalido/?key={CLAVE}",
        codigo,
        f"error {CLAVE}",
        None,
        io.BytesIO(cuerpo),  # type: ignore[arg-type]
    )


@pytest.mark.parametrize("codigo", [400, 401, 403, 429, 500, 503])
def test_un_error_http_da_su_codigo_y_nunca_la_clave(codigo: int):
    cuerpo = json.dumps(
        {"error": {"code": "quota_exceeded", "message": f"la clave {CLAVE} se agotó"}}
    ).encode()
    with pytest.raises(ErrorDeTransporte) as error:
        TransporteHTTP(CLAVE, abrir=_Abrir(_http_error(codigo, cuerpo)))("m", {})
    assert error.value.codigo == codigo
    assert CLAVE not in str(error.value)
    assert "quota_exceeded" in str(error.value)
    # Ni encadenado: el error de urllib lleva el URL y su mensaje, que podrían traer la clave.
    assert error.value.__cause__ is None and error.value.__context__ is None


def test_un_codigo_de_error_raro_no_se_copia_al_mensaje():
    cuerpo = json.dumps({"error": {"code": f"raro {CLAVE}"}}).encode()
    with pytest.raises(ErrorDeTransporte) as error:
        TransporteHTTP(CLAVE, abrir=_Abrir(_http_error(500, cuerpo)))("m", {})
    assert CLAVE not in str(error.value)


@pytest.mark.parametrize(
    "falla",
    [urllib.error.URLError(f"sin red {CLAVE}"), TimeoutError(f"tarde {CLAVE}"), OSError(CLAVE)],
)
def test_sin_conexion_es_un_error_sin_codigo_y_sin_la_clave(falla: Exception):
    with pytest.raises(ErrorDeTransporte) as error:
        TransporteHTTP(CLAVE, abrir=_Abrir(falla))("m", {})
    assert error.value.codigo is None
    assert CLAVE not in str(error.value)
    assert error.value.__context__ is None


def test_una_respuesta_que_no_es_un_objeto_json_es_un_error_de_transporte():
    with pytest.raises(ErrorDeTransporte, match="JSON"):
        TransporteHTTP(CLAVE, abrir=_Abrir(b"<html>"))("m", {})


def test_el_transporte_no_sigue_redirecciones():
    """Una redirección llevaría la cabecera con la clave a otro anfitrión (urllib la copia)."""
    from asistente.proveedores.gemini import _SinRedirecciones

    assert _SinRedirecciones().redirect_request(None, None, 302, "", {}, "https://otro") is None  # type: ignore[arg-type]
    assert CLAVE not in repr(TransporteHTTP(CLAVE))


def test_cuando_d2_cambie_un_mensaje_sin_marca_si_sale(monkeypatch: pytest.MonkeyPatch):
    """La regla lee `D2_VIGENTE` al llamar: el día que la empresa autorice, no hay otro cambio."""
    from asistente.cotizaciones import envio

    monkeypatch.setattr(envio, "D2_VIGENTE", D2.SOLO_TEXTO)
    transporte = TransporteFalso(_completa())
    ProveedorGemini(None, transporte=transporte).turno(
        "s", (Mensaje("usuario", "texto"),), (HERRAMIENTA_DE_LECTURA,)
    )
    assert len(transporte.llamadas) == 1


def test_gemini_es_un_proveedor_que_el_administrador_puede_elegir():
    from asistente.administracion import ETIQUETAS_DE_PROVEEDOR
    from asistente.configuracion import PROVEEDORES, ConfiguracionIA

    assert "gemini" in PROVEEDORES and "gemini" in ETIQUETAS_DE_PROVEEDOR
    assert ConfiguracionIA(proveedor="gemini").proveedor == "gemini"
