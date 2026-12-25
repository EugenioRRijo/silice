"""El adaptador de Gemini (capacidad A, T12; diseño de la corrida, §2, §4 y §6). Ninguna prueba abre
la red: el transporte es falso o el `abrir` de `TransporteHTTP` es de mentira.

Contrato verificado el 2026-12-14 en la documentación oficial (bitácora del carril, «T12»):
- `POST https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent`, con la
  clave en la cabecera `x-goog-api-key` y nunca en el URL;
- la salida estructurada va en `generationConfig.responseFormat.text` (`mimeType` y `schema`);
- `usageMetadata` trae `promptTokenCount`, `cachedContentTokenCount`, `candidatesTokenCount` y
  `thoughtsTokenCount`; `finishReason` es `STOP`, `MAX_TOKENS`, `SAFETY`…

En `tests/fixtures/medicion_ia/respuestas_gemini/`, las `sintetica_*` son SINTÉTICAS (construidas
a mano con esa forma) y las `grabada_*` son respuestas reales de gemini-helium a casos construidos
(peldaño 1d, 2026-12-23, y ensayo en miniatura, 2026-12-25: una foto y un PDF enviado como
archivo); todas pasan por las mismas pruebas de contrato. Los oráculos de `Uso` son cuentas a mano:
entrada = prompt − caché y salida = candidatos + razonamiento.
"""

from __future__ import annotations

import http.client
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
    FIRMAS,
    Adjunto,
    ErrorDeProveedor,
    EsquemaHerramienta,
    FinTurno,
    Mensaje,
    Uso,
    fichas_de_entrada_cota,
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
        "modelo": "gemini-helium",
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
    """Helium sucede a Hydrogen (registro de cambios de Google, 2026-12-18); Eugenio decidió el
    cambio el 2026-12-21, antes de que el peldaño 1 recibiera una sola respuesta."""
    assert (MODELO, RAZONAMIENTO) == ("gemini-helium", "LOW")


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


def test_la_peticion_lleva_al_menos_una_herramienta_y_cada_una_con_su_nombre():
    """Una herramienta es la salida estructurada de A; varias, las funciones de B (T10 de B,
    `test_proveedor_gemini_sentido.py`)."""
    with pytest.raises(ValueError, match="al menos una herramienta"):
        peticion_gemini("s", (Mensaje("usuario", "t"),), ())
    with pytest.raises(ValueError, match="nombre"):
        peticion_gemini("s", (Mensaje("usuario", "t"),), (HERRAMIENTA, HERRAMIENTA))


def test_con_la_salida_estructurada_solo_arma_turnos_de_la_persona():
    """El turno 2 (con el turno del modelo y sus resultados) solo existe con funciones (B)."""
    with pytest.raises(ValueError, match="mensajes"):
        peticion_gemini("s", (), (HERRAMIENTA,))
    with pytest.raises(ValueError, match="persona"):
        peticion_gemini("s", (Mensaje("asistente", "x"),), (HERRAMIENTA,))
    with pytest.raises(ValueError, match="persona"):
        peticion_gemini("s", (Mensaje("usuario", "t"), Mensaje("asistente", "x")), (HERRAMIENTA,))


def test_la_peticion_de_la_lectura_lleva_su_esquema_y_sus_instrucciones():
    peticion = peticion_gemini(INSTRUCCIONES, (Mensaje("usuario", "t"),), (HERRAMIENTA_DE_LECTURA,))
    cuerpo = peticion["cuerpo"]
    assert cuerpo["systemInstruction"] == {"parts": [{"text": INSTRUCCIONES}]}  # type: ignore[index]
    formato = cuerpo["generationConfig"]["responseFormat"]["text"]  # type: ignore[index]
    esquema = formato["schema"]
    assert esquema["required"] == ["transcripcion", "lineas", "ilegibles"]
    assert esquema["properties"]["lineas"]["items"] == {"$ref": "#/$defs/LineaDeCotizacion"}
    linea = esquema["$defs"]["LineaDeCotizacion"]
    assert linea["properties"]["moneda"]["enum"] == ["Bs", "USD"]
    assert linea["properties"]["cita"] == {"$ref": "#/$defs/CitaDeLinea"}
    assert linea["additionalProperties"] is False


# --- El esquema que Gemini sí sirve (peldaño 1, 2026-12-21) ---------------------------------------
#
# La primera petición a gemini-helium volvió con 400 INVALID_ARGUMENT: «The specified schema
# produces a constraint that has too many states for serving… long array length limits…, integers
# or numbers with minimum/maximum bounds or strings with complex formats». Gemini recibe el
# esquema sin topes de largo, de cantidad, de rango ni de forma; Sílice los sigue exigiendo al
# validar la respuesta (`cotizaciones/validacion.py` y `sentido/validacion.py`).

#: Lo que Google no sirve. `maximum` también puede ser el nombre de una propiedad: ahí no se toca.
_TOPES = {
    "maxLength",
    "minLength",
    "maxItems",
    "minItems",
    "minimum",
    "maximum",
    "exclusiveMinimum",
    "exclusiveMaximum",
    "multipleOf",
    "pattern",
    "format",
}


def _palabras(nodo: Any) -> set[str]:
    """Las palabras clave de un esquema y de sus subesquemas (sin los nombres de propiedad)."""
    if isinstance(nodo, list):
        return {p for n in nodo for p in _palabras(n)}
    if not isinstance(nodo, dict):
        return set()
    palabras = set(nodo)
    for clave, valor in nodo.items():
        if clave in {"properties", "$defs"} and isinstance(valor, dict):
            palabras |= {p for sub in valor.values() for p in _palabras(sub)}
        else:
            palabras |= _palabras(valor)
    return palabras


def test_gemini_recibe_el_esquema_sin_topes_y_con_cada_tope_escrito():
    """Oráculo escrito a mano: la misma forma, sin los topes como restricción y con cada uno escrito
    al final de la `description` de su subesquema (peldaño 1c: sin el `pattern`, el modelo copió la
    fecha del documento, 18/11/26). Los nombres de propiedad quedan."""
    esquema = {
        "type": "object",
        "properties": {
            "maximum": {"type": "integer", "minimum": 1, "maximum": 365},
            "texto": {
                "anyOf": [
                    {"type": "string", "maxLength": 30, "minLength": 1, "pattern": "^a$"},
                    {"type": "null"},
                ],
                "title": "Texto",
            },
            "lista": {
                "type": "array",
                "maxItems": 60,
                "minItems": 1,
                "items": {"$ref": "#/$defs/X"},
            },
            "codigo": {"type": "string", "maxLength": 5, "description": "El código."},
        },
        "required": ["maximum", "texto", "lista", "codigo"],
        "additionalProperties": False,
        # R4: una definición que se llama como un tope es un nombre, no un tope
        "$defs": {
            "X": {"type": "string", "format": "date-time", "enum": ["a", "b"]},
            "pattern": {"type": "string", "maxLength": 3},
        },
    }
    original = json.loads(json.dumps(esquema))
    herramienta = EsquemaHerramienta("leer_cotizacion", "Lee.", esquema)
    peticion = peticion_gemini("s", (Mensaje("usuario", "t"),), (herramienta,))
    generacion = peticion["cuerpo"]["generationConfig"]  # type: ignore[index]
    assert generacion["responseFormat"]["text"]["schema"] == {
        "type": "object",
        "properties": {
            "maximum": {
                "type": "integer",
                "description": "Debe cumplir: valor mínimo 1; valor máximo 365.",
            },
            "texto": {
                "anyOf": [
                    {
                        "type": "string",
                        "description": (
                            "Debe cumplir: largo mínimo 1; largo máximo 30; "
                            "la expresión regular ^a$."
                        ),
                    },
                    {"type": "null"},
                ],
                "title": "Texto",
            },
            "lista": {
                "type": "array",
                "items": {"$ref": "#/$defs/X"},
                "description": "Debe cumplir: cantidad mínima 1; cantidad máxima 60.",
            },
            "codigo": {"type": "string", "description": "El código. Debe cumplir: largo máximo 5."},
        },
        "required": ["maximum", "texto", "lista", "codigo"],
        "additionalProperties": False,
        "$defs": {
            "X": {
                "type": "string",
                "enum": ["a", "b"],
                "description": "Debe cumplir: el formato date-time.",
            },
            "pattern": {"type": "string", "description": "Debe cumplir: largo máximo 3."},
        },
    }
    assert esquema == original, "el esquema de la herramienta no se toca"


def test_la_fecha_de_la_lectura_llega_a_gemini_con_su_forma_escrita():
    """La única pista del formato de la fecha era su `pattern` (las instrucciones no lo dicen)."""
    peticion = peticion_gemini("s", (Mensaje("usuario", "t"),), (HERRAMIENTA_DE_LECTURA,))
    generacion = peticion["cuerpo"]["generationConfig"]  # type: ignore[index]
    linea = generacion["responseFormat"]["text"]["schema"]["$defs"]["LineaDeCotizacion"]
    texto, nulo = linea["properties"]["fecha"]["anyOf"]
    assert texto == {
        "type": "string",
        "description": "Debe cumplir: la expresión regular ^[0-9]{4}-[0-9]{2}-[0-9]{2}$.",
    }
    assert nulo == {"type": "null"}


def test_el_esquema_de_la_lectura_sale_sin_topes_y_el_de_silice_los_conserva():
    peticion = peticion_gemini("s", (Mensaje("usuario", "t"),), (HERRAMIENTA_DE_LECTURA,))
    generacion = peticion["cuerpo"]["generationConfig"]  # type: ignore[index]
    assert _palabras(generacion["responseFormat"]["text"]["schema"]) & _TOPES == set()
    propio = _palabras(dict(HERRAMIENTA_DE_LECTURA.esquema))
    assert {"maxLength", "maxItems", "minimum", "maximum", "pattern"} <= propio


def test_las_funciones_de_b_tambien_salen_sin_topes():
    from asistente.sentido.revisor import HERRAMIENTAS

    peticion = peticion_gemini("s", (Mensaje("usuario", "t"),), HERRAMIENTAS)
    funciones = peticion["cuerpo"]["tools"][0]["functionDeclarations"]  # type: ignore[index]
    assert [f["name"] for f in funciones] == ["avisar_sentido", "terminar_revision"]
    for funcion in funciones:
        assert _palabras(funcion["parametersJsonSchema"]) & _TOPES == set()
    assert {"maxLength", "maxItems", "minItems"} <= _palabras(dict(HERRAMIENTAS[0].esquema))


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
    respuesta = TransporteHTTP(CLAVE, abrir=abrir)("gemini-helium", {"contents": []})
    assert respuesta == {"candidates": []}
    ((pedido, timeout),) = abrir.pedidos
    assert pedido.full_url == (
        "https://generativelanguage.googleapis.com/v1beta/models/gemini-helium:generateContent"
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


def test_h7_gemini_es_un_proveedor_conocido_pero_con_d2_no_no_se_ofrece(
    monkeypatch: pytest.MonkeyPatch,
):
    """Decisión del orquestador (revisión de seguridad de T12, H7): mientras D2 sea «No»,
    Administración no ofrece ni guarda «gemini»."""
    from asistente.administracion import ETIQUETAS_DE_PROVEEDOR, proveedores_que_se_ofrecen
    from asistente.configuracion import PROVEEDORES
    from asistente.cotizaciones import envio

    assert "gemini" in PROVEEDORES and "gemini" in ETIQUETAS_DE_PROVEEDOR
    assert proveedores_que_se_ofrecen() == ("claude", "ollama")
    monkeypatch.setattr(envio, "D2_VIGENTE", D2.SOLO_TEXTO)
    assert proveedores_que_se_ofrecen() == ("claude", "ollama", "gemini")


# --- revisión de seguridad de T12 ----------------------------------------------------------------


@pytest.mark.parametrize(
    "mala", [CLAVE + "\n", CLAVE + "\r\n", " " + CLAVE + "\nX-Otra: 1", "corta", "", CLAVE + " "]
)
def test_h1_una_clave_mal_formada_no_se_acepta_y_el_error_no_la_repite(mala: str):
    import traceback

    with pytest.raises(ValueError, match="clave de Gemini") as error:
        TransporteHTTP(mala)
    texto = "".join(traceback.format_exception(error.value))
    assert CLAVE not in str(error.value) and CLAVE not in texto


def test_h1_una_clave_con_el_formato_nuevo_de_google_se_acepta():
    TransporteHTTP("AQ." + "A" * 40)


@pytest.mark.parametrize(
    "falla",
    [
        ValueError(f"Invalid header value {CLAVE!r}"),
        http.client.IncompleteRead(b'{"a":'),
        http.client.RemoteDisconnected(f"cerrada {CLAVE}"),
    ],
)
def test_h1_un_error_de_http_client_es_de_transporte_y_sin_la_clave(falla: Exception):
    import traceback

    with pytest.raises(ErrorDeTransporte) as error:
        TransporteHTTP(CLAVE, abrir=_Abrir(falla))("m", {})
    texto = "".join(traceback.format_exception(error.value))
    assert CLAVE not in texto
    assert error.value.__context__ is None


def test_h3_con_d2_no_un_mensaje_forjado_no_sale():
    import dataclasses

    from asistente.cotizaciones.casos_construidos import MensajeDeCaso

    forjado = object.__new__(MensajeDeCaso)
    for campo, valor in [("rol", "usuario"), ("texto", "Cotización real"), ("llamadas", ()),
                         ("resultados", ()), ("crudo", None), ("adjuntos", ())]:  # fmt: skip
        object.__setattr__(forjado, campo, valor)

    @dataclasses.dataclass(frozen=True, slots=True)
    class Falso(MensajeDeCaso):
        def __post_init__(self) -> None:
            pass

    transporte = TransporteFalso(_completa(), _completa())
    for mensaje in (forjado, Falso("usuario", "Otra cotización real")):
        with pytest.raises(ErrorDeProveedor, match="casos construidos"):
            ProveedorGemini(None, transporte=transporte).turno(
                INSTRUCCIONES, (mensaje,), (HERRAMIENTA_DE_LECTURA,)
            )
    assert transporte.llamadas == []


@pytest.mark.parametrize(
    ("sistema", "herramientas"),
    [
        ("El libro real de la empresa", (HERRAMIENTA_DE_LECTURA,)),
        (INSTRUCCIONES, (HERRAMIENTA,)),
    ],
)
def test_h3_con_d2_no_solo_salen_las_instrucciones_y_la_herramienta_de_la_lectura(
    sistema: str, herramientas: tuple[EsquemaHerramienta, ...]
):
    transporte = TransporteFalso(_completa())
    with pytest.raises(ErrorDeProveedor, match="casos construidos"):
        ProveedorGemini(None, transporte=transporte).turno(
            sistema, (_mensaje_de_caso(),), herramientas
        )
    assert transporte.llamadas == []


def test_h4_una_respuesta_de_mas_de_4_mib_no_se_lee_entera():
    enorme = b'{"a": "' + b"x" * (4 * 1024 * 1024) + b'"}'
    with pytest.raises(ErrorDeTransporte, match="MiB") as error:
        TransporteHTTP(CLAVE, abrir=_Abrir(enorme))("m", {})
    assert error.value.codigo == 502


def test_h4_un_json_muy_anidado_es_un_error_de_transporte():
    anidado = b"[" * 200_000 + b"]" * 200_000
    with pytest.raises(ErrorDeTransporte, match="JSON"):
        TransporteHTTP(CLAVE, abrir=_Abrir(anidado))("m", {})


class _CuerpoSinTope(io.BytesIO):
    def read(self, n: int | None = -1) -> bytes:  # type: ignore[override]
        if n is None or n < 0:
            raise AssertionError("leería el cuerpo del error sin tope")
        return super().read(n)


def test_h4_el_cuerpo_de_un_error_se_lee_con_tope():
    cuerpo = _CuerpoSinTope(json.dumps({"error": {"status": "UNAVAILABLE"}}).encode())
    error_http = urllib.error.HTTPError("https://x.invalido/", 503, "no", None, cuerpo)  # type: ignore[arg-type]
    with pytest.raises(ErrorDeTransporte, match="UNAVAILABLE"):
        TransporteHTTP(CLAVE, abrir=_Abrir(error_http))("m", {})


# --- F9: la cuenta por imagen y por página que cobra Google --------------------------------------


def test_gemini_declara_la_cuenta_de_google_por_imagen_y_por_pagina():
    """aistudio.google.com/docs/media-resolution (consultada el 2026-12-18): en Gemini 3 y 4, 1.120
    fichas por imagen por omisión y 560 por página de PDF más su texto nativo. La de 2.240
    (`ultra_high`) se pide por objeto; la petición no pide ninguna resolución (el cuerpo exacto de
    `test_la_peticion_es_el_cuerpo_de_generate_content_con_el_modelo_aparte`), así que vale la de
    por omisión. Claude no declara cuenta: no admite adjuntos y conserva la de antes."""
    from asistente.proveedores.base import FichasPorAdjunto, fichas_por_adjunto
    from asistente.proveedores.claude import ProveedorClaude

    google = FichasPorAdjunto(imagen=1_120, pagina_pdf=560)
    assert ProveedorGemini.fichas_por_adjunto == google
    assert fichas_por_adjunto(ProveedorGemini(None)) == google
    assert fichas_por_adjunto(ProveedorClaude("clave-de-prueba")) is None
    pdf = Adjunto("application/pdf", b"%PDF-1.7")
    cuerpo = peticion_gemini("s", (Mensaje("usuario", "t", adjuntos=(pdf,)),), (HERRAMIENTA,))
    assert "esolution" not in json.dumps(cuerpo)


@pytest.mark.parametrize(
    ("archivo", "adjunto"),
    [
        ("grabada_ensayo_foto_con_cache", Adjunto("image/png", FIRMAS["image/png"])),
        ("grabada_ensayo_pdf_como_archivo", Adjunto("application/pdf", FIRMAS["application/pdf"])),
    ],
    ids=["foto", "pdf"],
)
def test_la_cota_cubre_lo_que_google_conto_de_verdad(archivo: str, adjunto: Adjunto):
    """El ensayo del 2026-12-25: Google contó 1.064 fichas por la foto y 520 por la página del PDF;
    el resto son las instrucciones y el esquema. La página se cuenta aquí sin su texto, que es lo
    menos que puede dar la cota."""
    datos = json.loads((RESPUESTAS / f"{archivo}.json").read_text("utf-8"))
    uso = datos["respuesta"]["usageMetadata"]
    del_adjunto = [x["tokenCount"] for x in uso["promptTokensDetails"] if x["modality"] == "IMAGE"]
    cuenta = ProveedorGemini.fichas_por_adjunto.fichas(adjunto, lambda _: (1, ""))
    assert del_adjunto in ([1_064], [520]) and del_adjunto[0] <= cuenta
    assert uso["promptTokenCount"] <= fichas_de_entrada_cota(
        INSTRUCCIONES,
        (Mensaje("usuario", adjuntos=(adjunto,)),),
        (HERRAMIENTA_DE_LECTURA,),
        por_adjunto=lambda _: cuenta,
    )
