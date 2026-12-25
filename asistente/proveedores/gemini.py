"""El adaptador de Gemini y el cliente de la corrida en la capa gratuita (capacidad A, T12;
diseño de la corrida, §2 a §7). Solo biblioteca estándar: `urllib`, sin SDK.

**El contrato de la API** (verificado el 2026-12-14 en la documentación oficial; las URL y lo que
dice cada una están en la bitácora del carril, sección «T12»):
- `POST https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent`, con la
  clave en la cabecera `x-goog-api-key`. La clave nunca va en el URL, en un error ni en un archivo.
- La salida estructurada va en `generationConfig.responseFormat.text` (`mimeType` y `schema`, con
  los topes escritos y no exigidos: `asistente/esquema_gemini.py`, peldaño 1, 2026-12-21; la
  forma REST de la página de salida estructurada; verificada para `gemini-4-hydrogen`, el modelo
  hasta el 2026-12-21, y que el peldaño 1 confirma para `gemini-helium`); el razonamiento en
  `generationConfig.thinkingConfig.thinkingLevel`.
- `usageMetadata` trae `promptTokenCount`, `cachedContentTokenCount`, `candidatesTokenCount` y
  `thoughtsTokenCount`; el razonamiento se cobra como salida.
- 429 es un límite (por minuto o por día); 5xx, una falla pasajera; 400, 401 y 403 no se arreglan
  esperando.

**Las piezas** (diseño de la corrida, §6):
- `peticion_gemini` y `turno_de_respuesta`, puras: lo que se mide es lo que el producto envía. La
  petición es `{"modelo", "cuerpo"}`: el cuerpo exacto de `generateContent` y el modelo, que viaja
  en el URL pero entra en la clave (§4).
- **La revisión de sentido (B, T10)** lleva dos herramientas, y la salida estructurada de Gemini es
  una sola: con varias herramientas, `peticion_gemini` usa las llamadas a funciones de Gemini
  (`tools.functionDeclarations`, modo `ANY`) y `turno_de_llamadas` lee cada `functionCall`. El
  turno 2 lleva el turno del modelo tal como llegó (`crudo`, con su `thoughtSignature`) y una
  `functionResponse` por llamada, en su orden: lo que agrega el `RevisorIA`
  (`historial_de_correccion`). Verificado en el peldaño 1d (2026-12-23): Google acepta
  `parametersJsonSchema` con los `$defs` de Pydantic, cada `functionCall` trae su `id` y la firma
  va en la primera parte. Y en el 1e (2026-12-25): acepta el turno 2 así armado, con un `error`.
- `ProveedorGemini`, el adaptador (`ProveedorIA`). Su `turno` **nunca reintenta** (RNF-32: un 503
  deja la lectura `fallida`) y, mientras D2 sea «No», **rechaza todo mensaje sin la marca de caso
  construido** (`MensajeDeCaso`): una cotización de la empresa no sale aunque alguien lo llame
  directamente (§3.13 de A). La revisión de sentido solo sale atada a un caso construido
  (`ProveedorGemini(..., sentido=...)`), con todo su cuerpo rehecho y comparado.
- `TransporteHTTP`, el único que conoce la clave; no sigue redirecciones (urllib copiaría la
  cabecera con la clave a otro anfitrión).
- `ClienteUnoPorUno`, el único cliente de la corrida: la clave de la tesis es solo de la capa
  gratuita. Cumple `ClienteDeLotes` (`scripts/medicion_ia/corrida.py`) y guarda cada respuesta al
  recibirla en su archivo local; `listar` y `resultados` leen de ese archivo.

`ClienteDeLotesGemini` no se construye (decisión del orquestador del 2026-12-14, por la capa
gratuita): la API por lotes no está al alcance de la capa gratuita y el plan B pagado no existe.
"""

from __future__ import annotations

import base64
import http.client
import json
import logging
import math
import re
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import IO, Any, Final, Protocol
from urllib.parse import quote

from asistente.cotizaciones import envio
from asistente.cotizaciones.casos_construidos import (
    SentidoDeCaso,
    es_peticion_de_caso,
    es_peticion_de_sentido,
)
from asistente.cotizaciones.guarda_de_casos import (
    Autorizada,
    lectura_rehecha,
    respuestas_de_un_cliente,
    revision_rehecha,
)
from asistente.cotizaciones.servicio import HERRAMIENTA_DE_LECTURA, INSTRUCCIONES, TOPES
from asistente.esquema_gemini import esquema_para_gemini
from asistente.jsonl import anexar_linea, lineas_del_archivo
from asistente.proveedores.base import (
    Disponibilidad,
    ErrorDeProveedor,
    EsquemaHerramienta,
    FichasPorAdjunto,
    FinTurno,
    LlamadaHerramienta,
    Mensaje,
    ResultadoHerramienta,
    Turno,
    Uso,
    a_json,
)
from asistente.proveedores.trabajos import (
    ErrorDeTransporte,
    EstadoDeTrabajo,
    ResultadoDeLinea,
    TrabajoListado,
    clave_de_peticion,
    en_vuelo,
)
from asistente.sentido.revisor import HERRAMIENTAS as HERRAMIENTAS_DE_SENTIDO
from asistente.sentido.revisor import INSTRUCCIONES as INSTRUCCIONES_DE_SENTIDO
from asistente.sentido.revisor import (
    TopesDeRevision,
)
from seguridad import formatos_de_clave

__all__ = [
    "FALTA_LA_CLAVE",
    "FICHAS_POR_MINUTO",
    "LIMITE_DIARIO",
    "MODELO",
    "PETICIONES_POR_MINUTO",
    "RAZONAMIENTO",
    "SOLO_CASOS_CONSTRUIDOS",
    "TEMPERATURA",
    "ClienteUnoPorUno",
    "PeticionNoAutorizada",
    "ProveedorGemini",
    "Transporte",
    "TransporteHTTP",
    "abrir_sin_redirecciones",
    "peticion_gemini",
    "turno_de_llamadas",
    "turno_de_respuesta",
    "uso_de_respuesta",
]

#: Decidido por Eugenio el 2026-12-02 (diseño de la corrida, §2), el mismo para A y B. El 2026-12-21
#: Eugenio lo cambió a Gemini Helium, que sucede a Hydrogen (registro de cambios de Google del
#: 2026-12-18): Hydrogen respondió 503 a las 6 peticiones del peldaño 1, que no llegó a tener una
#: respuesta (bitácora 2026-12-21-modelo-helium).
MODELO: Final = "gemini-helium"
#: El nivel de razonamiento, con el valor del enum `thinkingLevel` de la referencia de la API.
RAZONAMIENTO: Final = "LOW"
#: La temperatura fija de las k corridas (protocolo §3.6). 1,0 es el valor por omisión de Gemini 3
#: en adelante; la página de Gemini 3.6 dice que los modelos nuevos la ignoran y que una generación
#: futura dará error con ella. El peldaño 1 confirma que Helium la acepta; si no, se quita del
#: cuerpo (cambia todas las claves, y por eso se decide ahí, antes de congelar).
TEMPERATURA: Final = 1.0
#: El máximo de salida de una petición con funciones: el de la revisión de sentido (RNF-34).
SALIDA_CON_FUNCIONES: Final = TopesDeRevision().salida
URL_BASE: Final = "https://generativelanguage.googleapis.com/v1beta"
#: Los límites de la capa gratuita para Helium en AI Studio (los que ve Eugenio con su clave,
#: 2026-12-21; los mismos que tenía Hydrogen el 2026-12-12): 5 peticiones y 250.000 fichas de
#: entrada por minuto, y 20 peticiones por día. La página de límites dice que el día se reinicia a
#: medianoche del Pacífico y que van por proyecto y por modelo.
PETICIONES_POR_MINUTO: Final = 5
FICHAS_POR_MINUTO: Final = 250_000
LIMITE_DIARIO: Final = 20
_MINUTO: Final = 60.0
#: Se cuentan las últimas 24 horas y no el día del Pacífico: nunca pasa del límite de Google, que
#: cabe en cualquier ventana de 24 horas, y no depende de la zona horaria del equipo.
_DIA: Final = 24 * 60 * 60.0

SOLO_CASOS_CONSTRUIDOS: Final = (
    "Con D2 = «No», Gemini solo recibe los casos construidos de la medición: las cotizaciones de "
    "la empresa no salen del equipo."
)
#: La clave de la instalación es la de Claude: nunca se le da a Google.
FALTA_LA_CLAVE: Final = "Falta registrar la clave de Gemini (una propia, distinta de la de Claude)."
#: Los `finishReason` y `blockReason` con que Google rehúsa responder.
_RECHAZOS: Final = frozenset(
    {
        "SAFETY",
        "RECITATION",
        "LANGUAGE",
        "BLOCKLIST",
        "PROHIBITED_CONTENT",
        "SPII",
        "IMAGE_SAFETY",
        "IMAGE_PROHIBITED_CONTENT",
        "IMAGE_RECITATION",
    }
)
_ESTADO_DE_ERROR: Final = re.compile(r"[A-Za-z_]{1,40}")
#: Lo más que se lee de una respuesta (H4): una lectura de A con 4.096 fichas de salida cabe de
#: sobra; una respuesta mayor es un error, no se carga entera en memoria.
_MAXIMO_DE_RESPUESTA: Final = 4 * 1024 * 1024
#: Lo más que se lee del cuerpo de un error: solo se busca su nombre (`status` o `code`).
_MAXIMO_DE_ERROR: Final = 64 * 1024
_REGISTRO: Final = logging.getLogger(__name__)
_FALLA_MAXIMA: Final = 200

#: Envía el cuerpo de `generateContent` al modelo y devuelve la respuesta JSON; si falla, lanza
#: `ErrorDeTransporte`. En las pruebas es uno falso: ninguna abre la red.
Transporte = Callable[[str, Mapping[str, Any]], Mapping[str, Any]]


# --- la petición ----------------------------------------------------------------------------------


def _temperatura(valor: object) -> float:
    """Siempre `float`: `0` y `0.0` dan el mismo JSON, y por tanto la misma clave."""
    if isinstance(valor, bool) or not isinstance(valor, int | float):
        raise ValueError(f"la temperatura es un número, no {valor!r}")
    temperatura = float(valor)
    if not math.isfinite(temperatura) or not 0 <= temperatura <= 2:
        raise ValueError(f"la temperatura va de 0 a 2, no {valor!r}")
    return temperatura


def _contenido(mensaje: Mensaje) -> dict[str, Any]:
    """El turno de la persona: los adjuntos primero (como recomienda Google) y después el texto."""
    if mensaje.rol != "usuario" or mensaje.llamadas or mensaje.resultados:
        raise ValueError(
            "este turno no es de la persona (texto y adjuntos); con la salida estructurada (una "
            "herramienta) la petición lleva solo turnos de la persona"
        )
    partes: list[dict[str, Any]] = [
        {"inlineData": {"mimeType": a.tipo, "data": base64.b64encode(a.datos).decode("ascii")}}
        for a in mensaje.adjuntos
    ]
    if mensaje.texto:
        partes.append({"text": mensaje.texto})
    if not partes:
        raise ValueError("un mensaje sin texto ni adjuntos no se envía")
    return {"role": "user", "parts": partes}


def _generacion(temperatura: object, salida: int) -> dict[str, Any]:
    return {
        "temperature": _temperatura(temperatura),
        "maxOutputTokens": salida,
        "thinkingConfig": {"thinkingLevel": RAZONAMIENTO},
    }


def peticion_gemini(
    sistema: str,
    mensajes: Sequence[Mensaje],
    herramientas: Sequence[EsquemaHerramienta],
    *,
    temperatura: float = TEMPERATURA,
) -> dict[str, Any]:
    """La petición exacta: `{"modelo", "cuerpo"}`. Pura y sin red.

    Con UNA herramienta (la lectura de A), la salida estructurada: su esquema va en
    `responseFormat`, la respuesta vuelve como una llamada (`turno_de_respuesta`) y el máximo de
    salida es el tope de la lectura (revisión de T7, H3). Con varias (la revisión de B), las
    funciones de Gemini, con el máximo de salida de la revisión, y el turno 2 con el turno del
    modelo y sus respuestas (`_contenidos_con_funciones`). Todo va en el cuerpo, así que entra en
    la clave. `temperatura` solo la cambian las pruebas: el producto y la medición usan la
    constante."""
    if not herramientas:
        raise ValueError("la petición lleva al menos una herramienta")
    nombres = [h.nombre for h in herramientas]
    if len(set(nombres)) != len(nombres):
        raise ValueError("cada herramienta de la petición lleva un nombre distinto")
    if not mensajes:
        raise ValueError("la petición necesita mensajes")
    sistema_ = {"parts": [{"text": sistema}]}
    if len(herramientas) == 1:
        (herramienta,) = herramientas
        generacion = _generacion(temperatura, TOPES.fichas_de_salida)
        esquema = esquema_para_gemini(herramienta.esquema)
        generacion["responseFormat"] = {"text": {"mimeType": "APPLICATION_JSON", "schema": esquema}}
        return {
            "modelo": MODELO,
            "cuerpo": {
                "systemInstruction": sistema_,
                "contents": [_contenido(m) for m in mensajes],
                "generationConfig": generacion,
            },
        }
    funciones = [
        {
            "name": h.nombre,
            "description": h.descripcion,
            "parametersJsonSchema": esquema_para_gemini(h.esquema),
        }
        for h in herramientas
    ]
    return {
        "modelo": MODELO,
        "cuerpo": {
            "systemInstruction": sistema_,
            "contents": _contenidos_con_funciones(mensajes),
            "tools": [{"functionDeclarations": funciones}],
            "toolConfig": {"functionCallingConfig": {"mode": "ANY"}},
            "generationConfig": _generacion(temperatura, SALIDA_CON_FUNCIONES),
        },
    }


def _contenidos_con_funciones(mensajes: Sequence[Mensaje]) -> list[dict[str, Any]]:
    """Los turnos de una petición con funciones: el primero es de la persona; después, cada turno
    del modelo va seguido de las respuestas a TODAS sus llamadas, en su orden (Gemini exige una
    respuesta por llamada)."""
    if mensajes[0].rol != "usuario" or mensajes[0].resultados:
        raise ValueError("el primer turno es siempre de la persona")
    contenidos: list[dict[str, Any]] = []
    anterior: Mensaje | None = None
    for mensaje in mensajes:
        if mensaje.rol == "asistente":
            contenidos.append(_turno_del_modelo(mensaje))
        elif mensaje.resultados:
            contenidos.append(_respuestas(mensaje.resultados, anterior))
        else:
            contenidos.append(_contenido(mensaje))
        anterior = mensaje
    return contenidos


def _partes_del_modelo(crudo: object) -> list[Mapping[str, Any]] | None:
    """Las partes del turno del modelo en una respuesta de `generateContent`, o `None`."""
    if not isinstance(crudo, Mapping):
        return None
    candidatos = crudo.get("candidates")
    candidato = candidatos[0] if isinstance(candidatos, list) and candidatos else None
    contenido = candidato.get("content") if isinstance(candidato, Mapping) else None
    partes = contenido.get("parts") if isinstance(contenido, Mapping) else None
    if not isinstance(partes, list) or not all(isinstance(p, Mapping) for p in partes):
        return None
    return partes


def _llamadas_de(partes: Sequence[Mapping[str, Any]]) -> tuple[LlamadaHerramienta, ...]:
    """Cada `functionCall`, en su orden, con su `id` o, si no lo trae, «llamada-<n>»."""
    llamadas = []
    con_llamada = [p["functionCall"] for p in partes if isinstance(p.get("functionCall"), Mapping)]
    for n, llamada in enumerate(con_llamada, start=1):
        ident = llamada.get("id")
        argumentos = llamada.get("args")
        llamadas.append(
            LlamadaHerramienta(
                ident if isinstance(ident, str) and ident else f"llamada-{n}",
                _texto(llamada.get("name")),
                dict(argumentos) if isinstance(argumentos, Mapping) else {},
            )
        )
    return tuple(llamadas)


def _turno_del_modelo(mensaje: Mensaje) -> dict[str, Any]:
    """El turno del modelo, tal como llegó de Gemini (`crudo`): sus partes sin editar, con la
    firma del razonamiento donde vino. Sus llamadas tienen que ser las del mensaje."""
    partes = _partes_del_modelo(mensaje.crudo)
    if partes is None:
        raise ValueError("el turno del modelo se reenvía tal como llegó de Gemini (crudo)")
    if _llamadas_de(partes) != mensaje.llamadas:
        raise ValueError("las llamadas del turno del modelo no son las de su respuesta")
    return {"role": "model", "parts": [dict(p) for p in partes]}


def _respuestas(
    resultados: Sequence[ResultadoHerramienta], anterior: Mensaje | None
) -> dict[str, Any]:
    """Una `functionResponse` por llamada del turno anterior del modelo, en su orden: `output` o
    `error` (las claves que recomienda Google), con el `id` de la llamada si lo traía."""
    if anterior is None or anterior.rol != "asistente":
        raise ValueError("las respuestas a las llamadas van después del turno del modelo")
    if [r.llamada_id for r in resultados] != [ll.id for ll in anterior.llamadas]:
        raise ValueError("el turno 2 responde cada llamada del modelo, en su orden")
    partes = _partes_del_modelo(anterior.crudo) or []
    originales = [p["functionCall"] for p in partes if isinstance(p.get("functionCall"), Mapping)]
    respuestas = []
    for resultado, llamada, original in zip(resultados, anterior.llamadas, originales, strict=True):
        respuesta: dict[str, Any] = {
            "name": llamada.nombre,
            "response": {("error" if resultado.es_error else "output"): resultado.contenido},
        }
        if isinstance(original.get("id"), str) and original["id"]:
            respuesta["id"] = original["id"]
        respuestas.append({"functionResponse": respuesta})
    return {"role": "user", "parts": respuestas}


# --- la respuesta ---------------------------------------------------------------------------------


def _entero(datos: Mapping[str, Any], campo: str) -> int:
    valor = datos.get(campo)
    return valor if isinstance(valor, int) and not isinstance(valor, bool) and valor > 0 else 0


def uso_de_respuesta(respuesta: Mapping[str, Any]) -> Uso:
    """El paso de `usageMetadata` a `Uso` (diseño de la corrida, §2): la entrada sin la parte en
    caché, la caché aparte y la salida con el razonamiento. Un campo que falta cuenta cero."""
    meta = respuesta.get("usageMetadata")
    if not isinstance(meta, Mapping):
        return Uso()
    entrada, cache = _entero(meta, "promptTokenCount"), _entero(meta, "cachedContentTokenCount")
    return Uso(
        entrada=max(entrada - cache, 0),
        salida=_entero(meta, "candidatesTokenCount") + _entero(meta, "thoughtsTokenCount"),
        cache_lectura=cache,
    )


def _texto(valor: object) -> str:
    return valor if isinstance(valor, str) else ""


def _texto_del_candidato(candidato: Mapping[str, Any]) -> str | None:
    """El texto de la respuesta sin los pensamientos; `None` si el contenido no tiene forma."""
    contenido = candidato.get("content")
    if contenido is None:
        return ""
    partes = contenido.get("parts", []) if isinstance(contenido, Mapping) else None
    if not isinstance(partes, list):
        return None
    return "".join(
        p["text"]
        for p in partes
        if isinstance(p, Mapping) and isinstance(p.get("text"), str) and not p.get("thought")
    )


def _objeto_json(texto: str) -> dict[str, Any] | None:
    try:
        objeto = json.loads(texto)
    except ValueError:
        return None
    return objeto if isinstance(objeto, dict) else None


def turno_de_respuesta(respuesta: Mapping[str, Any], *, herramienta: str) -> Turno:
    """Un `Turno` desde la respuesta de `generateContent`, tal como llegó (o grabada). Pura.

    `STOP` con un objeto JSON es UNA llamada a `herramienta` con ese objeto; `MAX_TOKENS` es
    `LIMITE`; un bloqueo o un rechazo de Google es `RECHAZO`, con su motivo en minúsculas. Lo demás
    (otro motivo, un texto que no es un objeto JSON, una respuesta sin forma) es un turno sin
    llamadas: el validador lo rechaza como `esquema_invalido`, que es un resultado de la medición.
    """
    datos: Mapping[str, Any] = respuesta if isinstance(respuesta, Mapping) else {}
    uso = uso_de_respuesta(datos)
    modelo = _texto(datos.get("modelVersion"))

    def turno(texto: str, fin: FinTurno, motivo: str) -> Turno:
        return Turno(texto, (), fin, uso, modelo, respuesta, motivo)

    candidatos = datos.get("candidates")
    candidato = candidatos[0] if isinstance(candidatos, list) and candidatos else None
    texto = _texto_del_candidato(candidato) if isinstance(candidato, Mapping) else None
    if candidato is None or texto is None:
        bloqueo = datos.get("promptFeedback")
        razon = _texto(bloqueo.get("blockReason")) if isinstance(bloqueo, Mapping) else ""
        if razon:
            return turno("", FinTurno.RECHAZO, razon.lower())
        return turno("", FinTurno.FIN, "respuesta_sin_candidatos")
    razon = _texto(candidato.get("finishReason"))
    if razon == "MAX_TOKENS":
        return turno(texto, FinTurno.LIMITE, "max_tokens")
    if razon in _RECHAZOS:
        return turno(texto, FinTurno.RECHAZO, razon.lower())
    if razon != "STOP":
        return turno(texto, FinTurno.FIN, razon.lower() or "sin_motivo")
    argumentos = _objeto_json(texto)
    if argumentos is None:
        return turno(texto, FinTurno.FIN, "salida_no_es_un_objeto_json")
    llamada = LlamadaHerramienta(
        _texto(datos.get("responseId")) or "gemini", herramienta, argumentos
    )
    return Turno("", (llamada,), FinTurno.HERRAMIENTAS, uso, modelo, respuesta)


def turno_de_llamadas(respuesta: Mapping[str, Any]) -> Turno:
    """Un `Turno` desde la respuesta de `generateContent` con funciones (B, T10). Pura.

    `STOP` con `functionCall` es un turno de herramientas, una llamada por `functionCall` (con su
    `id` o «llamada-<n>»; unos argumentos que no son objeto quedan vacíos y el validador los
    rechaza); `MAX_TOKENS` es `LIMITE`; un bloqueo o un rechazo de Google es `RECHAZO`. Lo demás
    (sin llamadas, `MALFORMED_FUNCTION_CALL`, una respuesta sin forma) es un turno sin llamadas: el
    revisor termina con `fin_del_modelo`."""
    datos: Mapping[str, Any] = respuesta if isinstance(respuesta, Mapping) else {}
    uso = uso_de_respuesta(datos)
    modelo = _texto(datos.get("modelVersion"))

    def turno(texto: str, fin: FinTurno, motivo: str) -> Turno:
        return Turno(texto, (), fin, uso, modelo, respuesta, motivo)

    candidatos = datos.get("candidates")
    candidato = candidatos[0] if isinstance(candidatos, list) and candidatos else None
    texto = _texto_del_candidato(candidato) if isinstance(candidato, Mapping) else None
    partes = _partes_del_modelo(datos)
    if candidato is None or texto is None:
        bloqueo = datos.get("promptFeedback")
        razon = _texto(bloqueo.get("blockReason")) if isinstance(bloqueo, Mapping) else ""
        if razon:
            return turno("", FinTurno.RECHAZO, razon.lower())
        return turno("", FinTurno.FIN, "respuesta_sin_candidatos")
    razon = _texto(candidato.get("finishReason"))
    if razon == "MAX_TOKENS":
        return turno(texto, FinTurno.LIMITE, "max_tokens")
    if razon in _RECHAZOS:
        return turno(texto, FinTurno.RECHAZO, razon.lower())
    llamadas = _llamadas_de(partes or [])
    if razon != "STOP" or not llamadas:
        return turno(texto, FinTurno.FIN, razon.lower() or "sin_motivo")
    return Turno(texto, llamadas, FinTurno.HERRAMIENTAS, uso, modelo, respuesta)


# --- el transporte HTTP ---------------------------------------------------------------------------


class _SinRedirecciones(urllib.request.HTTPRedirectHandler):
    """Una redirección es un error: urllib copiaría la cabecera con la clave al nuevo destino."""

    def redirect_request(  # noqa: PLR0913 (la firma es la de urllib)
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> None:
        return None


def abrir_sin_redirecciones(pedido: urllib.request.Request, *, timeout: float) -> IO[bytes]:
    respuesta: IO[bytes] = urllib.request.build_opener(_SinRedirecciones).open(
        pedido, timeout=timeout
    )
    return respuesta


def _mensaje_http(error: urllib.error.HTTPError) -> str:
    """«Gemini respondió 429 (quota_exceeded).»: el código y, si tiene forma de nombre, el del
    error que da Google. Nunca su mensaje, que podría repetir la petición o la clave."""
    try:
        detalle = json.loads(error.read(_MAXIMO_DE_ERROR)).get("error", {})
        estado = detalle.get("status") or detalle.get("code")
    except Exception:  # noqa: BLE001 (un cuerpo ilegible solo deja el mensaje sin el nombre)
        estado = None
    if isinstance(estado, str) and _ESTADO_DE_ERROR.fullmatch(estado):
        return f"Gemini respondió {error.code} ({estado})."
    return f"Gemini respondió {error.code}."


class TransporteHTTP:
    """El único que conoce la clave de Google. Cada llamada es UNA petición: no reintenta."""

    def __init__(
        self,
        clave: str,
        *,
        segundos: float = TOPES.segundos,
        abrir: Callable[..., IO[bytes]] = abrir_sin_redirecciones,
    ) -> None:
        if not formatos_de_clave.es_clave_de_google(clave):
            # El mensaje nunca lleva el valor: un salto de línea en la cabecera lo sacaba entero
            # en el error de `http.client` (revisión de seguridad de T12, H1).
            raise ValueError("la clave de Gemini no tiene el formato de una clave de Google")
        self._clave = clave
        self._segundos = segundos
        self._abrir = abrir

    def __repr__(self) -> str:  # nunca la clave
        return f"TransporteHTTP(segundos={self._segundos})"

    def __call__(self, modelo: str, cuerpo: Mapping[str, Any]) -> Mapping[str, Any]:
        pedido = urllib.request.Request(
            f"{URL_BASE}/models/{quote(modelo, safe='')}:generateContent",
            data=json.dumps(cuerpo, ensure_ascii=False).encode("utf-8"),
            method="POST",
            headers={
                formatos_de_clave.CABECERA_DE_GOOGLE: self._clave,
                "Content-Type": "application/json",
            },
        )
        falla: ErrorDeTransporte | None = None
        crudo = b""
        try:
            with self._abrir(pedido, timeout=self._segundos) as respuesta:
                crudo = respuesta.read(_MAXIMO_DE_RESPUESTA + 1)
        except urllib.error.HTTPError as error:
            falla = ErrorDeTransporte(error.code, _mensaje_http(error))
        except OSError:  # URLError, TimeoutError y los de la conexión
            falla = ErrorDeTransporte(None, "Sin conexión con Gemini (o no respondió a tiempo).")
        except (ValueError, http.client.HTTPException):
            # Una cabecera inválida o una respuesta cortada: sus mensajes pueden traer la clave
            # (H1), así que no se copian.
            falla = ErrorDeTransporte(None, "La conexión con Gemini falló a mitad de la petición.")
        if falla is not None:
            raise falla  # fuera del `except`: el error de urllib (con su URL) no queda encadenado
        if len(crudo) > _MAXIMO_DE_RESPUESTA:
            raise ErrorDeTransporte(502, "La respuesta de Gemini pasa de 4 MiB: no se lee.")
        try:
            datos = json.loads(crudo)
        except (ValueError, RecursionError):
            datos = None
        if not isinstance(datos, dict):
            raise ErrorDeTransporte(502, "La respuesta de Gemini no es un objeto JSON.")
        return datos


# --- el adaptador ---------------------------------------------------------------------------------


def _traducir(error: ErrorDeTransporte) -> ErrorDeProveedor:
    if error.codigo is None:
        return ErrorDeProveedor("sin_conexion", "Sin conexión con Gemini.")
    if error.codigo in (401, 403):
        return ErrorDeProveedor("clave_invalida", "Google rechazó la clave de Gemini.")
    return ErrorDeProveedor("otro", f"Error de Gemini (estado {error.codigo}).")


class ProveedorGemini:
    nombre = "gemini"
    envia_fuera_del_equipo = True
    admite_adjuntos = True
    # F9: aistudio.google.com/docs/media-resolution (2026-12-18), sin pedir `mediaResolution`.
    fichas_por_adjunto: Final = FichasPorAdjunto(imagen=1_120, pagina_pdf=560)

    def __init__(
        self,
        clave: str | None,
        *,
        transporte: Transporte | None = None,
        sentido: SentidoDeCaso | None = None,
    ) -> None:
        """`sentido` ata el adaptador a la revisión de sentido de UN caso construido (B, T10): con
        D2 = «No» es lo único de B que sale, y el turno 2 solo con una respuesta que recibió este
        mismo adaptador."""
        self.modelo = MODELO
        if transporte is None and clave:
            transporte = TransporteHTTP(clave)
        self._transporte = transporte
        self._sentido = sentido
        self._recibidas: set[str] = set()

    def __repr__(self) -> str:  # nunca la clave
        return f"ProveedorGemini(modelo={self.modelo!r})"

    def disponible(self) -> Disponibilidad:
        if envio.D2_VIGENTE is envio.D2.NO:
            return Disponibilidad(False, SOLO_CASOS_CONSTRUIDOS)
        if self._transporte is None:
            return Disponibilidad(False, FALTA_LA_CLAVE)
        return Disponibilidad(True)

    def turno(
        self,
        sistema: str,
        mensajes: Sequence[Mensaje],
        herramientas: Sequence[EsquemaHerramienta],
    ) -> Turno:
        """Un turno, sin reintento. Con D2 = «No» solo salen los mensajes de casos construidos.

        `D2_VIGENTE` se lee al llamar (como `preparar_envio`): nadie la elige desde fuera. Con
        «No», además, solo salen las instrucciones y la herramienta de la lectura: un mensaje
        marcado no lleva otro sistema (revisión de seguridad de T12, H3). Y lo que sale es lo
        REHECHO por la guarda (`_lectura_rehecha` o `_revision_rehecha`), nunca lo que trae
        quien llama (revisión de seguridad de T10, G2)."""
        if envio.D2_VIGENTE is envio.D2.NO:
            autorizada = lectura_rehecha(sistema, mensajes, herramientas) or revision_rehecha(
                self._sentido, sistema, mensajes, herramientas, self._recibio, turno_de_llamadas
            )
            if autorizada is None:
                raise ErrorDeProveedor("otro", SOLO_CASOS_CONSTRUIDOS)
            sistema, mensajes, herramientas = (
                autorizada.sistema,
                autorizada.mensajes,
                autorizada.herramientas,
            )
        if self._transporte is None:
            raise ErrorDeProveedor("clave_invalida", FALTA_LA_CLAVE)
        peticion = peticion_gemini(sistema, mensajes, herramientas)
        try:
            respuesta = self._transporte(peticion["modelo"], peticion["cuerpo"])
        except ErrorDeTransporte as error:
            raise _traducir(error) from None
        if len(herramientas) == 1:
            return turno_de_respuesta(respuesta, herramienta=herramientas[0].nombre)
        if self._sentido is not None:
            self._recibidas.add(a_json(respuesta))
        return turno_de_llamadas(respuesta)

    def _recibio(self, crudo: object) -> bool:
        return a_json(crudo) in self._recibidas


# --- el cliente de la corrida en la capa gratuita -------------------------------------------------


class PeticionDeEnvio(Protocol):
    """Lo que `ClienteUnoPorUno` lee de una `Peticion` de la corrida (`scripts/`)."""

    @property
    def clave(self) -> str: ...
    @property
    def cuerpo(self) -> Mapping[str, object]: ...
    @property
    def fichas(self) -> int: ...


def _modelo_y_cuerpo(peticion: Mapping[str, object]) -> tuple[str, Mapping[str, Any]]:
    modelo, cuerpo = peticion.get("modelo"), peticion.get("cuerpo")
    if not isinstance(modelo, str) or not isinstance(cuerpo, Mapping):
        raise ValueError("la petición no es la que arma peticion_gemini ({modelo, cuerpo})")
    return modelo, cuerpo


class PeticionNoAutorizada(ValueError):  # noqa: N818 (nombre de dominio)
    """Con D2 = «No», una petición que no es la lectura de un caso construido no sale."""


def _autorizada(peticion: object, recibida: Callable[[object], bool]) -> Autorizada:
    """Con D2 = «No» (H2; revisión de seguridad de T10, G2): lo que sale de una `PeticionDeCaso` o
    de una `PeticionDeSentido`, REHECHO desde sus casos construidos y lo que Google ya dio a este
    cliente; `PeticionNoAutorizada` si no es ninguna de las dos o si no se puede rehacer."""
    if es_peticion_de_sentido(peticion):
        autorizada = revision_rehecha(
            getattr(peticion, "sentido", None),
            INSTRUCCIONES_DE_SENTIDO,
            getattr(peticion, "mensajes", ()),
            HERRAMIENTAS_DE_SENTIDO,
            recibida,
            turno_de_llamadas,
        )
    elif es_peticion_de_caso(peticion):
        autorizada = lectura_rehecha(
            INSTRUCCIONES, getattr(peticion, "mensajes", ()), (HERRAMIENTA_DE_LECTURA,)
        )
    else:
        raise PeticionNoAutorizada(
            "Con D2 = «No», ClienteUnoPorUno solo envía peticiones de casos construidos."
        )
    if autorizada is None:
        raise PeticionNoAutorizada(
            "El cuerpo de la petición no es el de la lectura o la revisión de su caso construido."
        )
    return autorizada


def _con_miles(numero: int) -> str:
    return f"{numero:,}".replace(",", ".")


def _eventos_del_archivo(archivo: Path) -> list[dict[str, Any]]:
    """Los eventos del archivo de un `ClienteUnoPorUno` (ninguno si no existe)."""
    eventos = []
    for numero, texto in lineas_del_archivo(archivo):
        evento = json.loads(texto)
        if not isinstance(evento, dict) or "evento" not in evento:
            raise ValueError(f"{archivo.name}, línea {numero}: no es un evento")
        eventos.append(evento)
    return eventos


class ClienteUnoPorUno:
    """Envía cada petición en modo normal, una por una, con el ritmo y el límite de la capa
    gratuita. Cumple `ClienteDeLotes` (`scripts/medicion_ia/corrida.py`) con `uno_por_uno = True`.

    Su archivo (`archivo`, en la carpeta de la corrida; uno por clave de Google) solo crece, con
    `asistente/jsonl.py`. Cada trabajo deja `trabajo` al empezar; por petición, `enviando` ANTES de
    llamar a Google y una `respuesta` (con el instante en que llegó, `recibida`) o una `falla` al
    recibirla; y `fin` al terminar. Así:
    - el ritmo y el límite diario cuentan los `enviando`: una petición cortada en vuelo (Google
      pudo recibirla) cuenta, y al reanudar se avisa antes de reenviarla (H5);
    - con D2 = «No», solo sale una `PeticionDeCaso` con el cuerpo de la lectura de sus mensajes
      (`PeticionNoAutorizada` antes de enviar nada; H2);
    - `listar` da solo los trabajos con `fin`: uno cortado a mitad no aparece. El conductor lo
      cierra con lo que llegó (`crear` con el mismo nombre y sin peticiones: solo anota `fin`) y lo
      que falta va en un trabajo nuevo. `crear` nunca reenvía lo ya contestado en ese trabajo;
    - en el límite diario, o con un 429, `crear` termina normalmente con menos líneas (ni lanza el
      429 ni las marca como falla técnica) y la corrida queda `EN_PAUSA`;
    - un 5xx o la falta de conexión es una falla técnica de esa petición, que vuelve en la ronda
      siguiente; un 400, 401 o 403 se lanza y detiene la corrida;
    - si `es_del_equipo` dice que la falla es del internet del equipo y no de Google, no cuenta
      como falla: se anota `sin_conexion`, se avisa y `crear` termina como en el límite diario.

    El cliente no ve la clave: la tiene el transporte. Lo que guarda es la respuesta de Google.
    """

    tarifa = MODELO
    uno_por_uno = True

    def __init__(
        self,
        transporte: Transporte,
        *,
        archivo: Path,
        limite_diario: int = LIMITE_DIARIO,
        por_minuto: int = PETICIONES_POR_MINUTO,
        fichas_por_minuto: int = FICHAS_POR_MINUTO,
        separacion: float = 0.0,
        reloj: Callable[[], float] = time.time,
        esperar: Callable[[float], None] = time.sleep,
        avisar: Callable[[str], None] = _REGISTRO.warning,
        otros: Sequence[Path] = (),
        es_del_equipo: Callable[[ErrorDeTransporte, float], bool] = lambda _error, _segundos: False,
    ) -> None:
        self._transporte = transporte
        self._avisar = avisar
        #: Si un error, con los segundos que tardó, es del internet del equipo y no de Google.
        self._es_del_equipo = es_del_equipo
        self._archivo = archivo
        #: Los archivos de otras carpetas que enviaron con la misma clave: sus `enviando` cuentan
        #: para el ritmo y el límite diario, que son de la clave y no de la carpeta (S4).
        self._otros = tuple(otros)
        self._limite_diario = limite_diario
        self._por_minuto = por_minuto
        self._fichas_por_minuto = fichas_por_minuto
        if not 0 <= separacion <= _MINUTO:
            raise ValueError(f"la separación va de 0 a {_MINUTO:.0f} segundos, no {separacion!r}")
        self._separacion = separacion
        self._reloj = reloj
        self._esperar = esperar

    def __repr__(self) -> str:
        return f"ClienteUnoPorUno(archivo={self._archivo.name!r})"

    # --- el archivo ---

    def _eventos(self) -> list[dict[str, Any]]:
        return _eventos_del_archivo(self._archivo)

    def _anotar(self, evento: str, **datos: object) -> None:
        anexar_linea(self._archivo, a_json({"evento": evento, **datos}))

    def _enviadas(self, desde: float) -> list[tuple[float, int]]:
        """Las peticiones que salieron (`enviando`) después de `desde`, con su cota: también las
        cortadas en vuelo, que Google pudo recibir."""
        return sorted(
            (float(e["enviada"]), int(e["fichas"]))
            for archivo in (self._archivo, *self._otros)
            for e in _eventos_del_archivo(archivo)
            if e["evento"] == "enviando" and float(e["enviada"]) > desde
        )

    def enviadas_en_24_horas(self) -> int:
        """Las peticiones que cuentan hoy para el límite diario."""
        return len(self._enviadas(self._reloj() - _DIA))

    def cabe_otra_desde(self) -> float | None:
        """El instante en que el límite diario vuelve a dejar salir una petición (cuando la más
        vieja que sobra sale de las últimas 24 horas); `None` si ya cabe."""
        recientes = self._enviadas(self._reloj() - _DIA)
        sobran = len(recientes) - self._limite_diario
        return None if sobran < 0 else recientes[sobran][0] + _DIA

    def _terminados(self) -> dict[str, str]:
        """`{nombre: display_name}` de los trabajos con `fin`."""
        eventos = self._eventos()
        con_fin = {e["trabajo"] for e in eventos if e["evento"] == "fin"}
        return {
            e["nombre"]: e["display_name"]
            for e in eventos
            if e["evento"] == "trabajo" and e["nombre"] in con_fin
        }

    # --- el ritmo y el límite ---

    def _cabe_hoy(self) -> bool:
        return self.enviadas_en_24_horas() < self._limite_diario

    def _esperar_turno(self, fichas: int) -> None:
        """Espera hasta que en el último minuto quepan una petición más y sus fichas, y hasta que
        hayan pasado `separacion` segundos desde la última (0 por omisión: sin separación). Va
        ANTES de anotar `enviando`: un corte en la espera no deja un envío que no salió (P3 de la
        revisión de seguridad del peldaño 1)."""
        while True:
            ahora = self._reloj()
            recientes = self._enviadas(ahora - _MINUTO)
            usadas = sum(f for _, f in recientes)
            cabe = len(recientes) < self._por_minuto and usadas + fichas <= self._fichas_por_minuto
            separada = recientes[-1][0] + self._separacion - ahora if recientes else 0.0
            if cabe and separada <= 0:
                return
            self._esperar(separada if cabe else max(separada, recientes[0][0] + _MINUTO - ahora))

    # --- el Protocol ClienteDeLotes ---

    def _lista_para_enviar(
        self, peticion: PeticionDeEnvio, recibidas: set[str]
    ) -> tuple[str, Mapping[str, Any], int]:
        """(modelo, cuerpo, fichas) de lo que se enviará, fijado AL CREAR (G2): con D2 = «No», lo
        rehecho por la guarda, con su clave comprobada y su cota recalculada; si no, una copia
        plana del cuerpo de la petición. Lo que la petición cambie después no sale (A6, B1)."""
        if envio.D2_VIGENTE is not envio.D2.NO:
            modelo, cuerpo = _modelo_y_cuerpo(json.loads(a_json(peticion.cuerpo)))
            return modelo, cuerpo, peticion.fichas
        autorizada = _autorizada(peticion, lambda crudo: a_json(crudo) in recibidas)
        rehecha = peticion_gemini(autorizada.sistema, autorizada.mensajes, autorizada.herramientas)
        r = getattr(peticion, "r", None)
        if not isinstance(r, int) or clave_de_peticion(rehecha, r) != peticion.clave:
            raise PeticionNoAutorizada(
                "La clave de la petición no es la de su cuerpo rehecho: no se envía."
            )
        return rehecha["modelo"], rehecha["cuerpo"], max(peticion.fichas, autorizada.fichas)

    def crear(self, display_name: str, peticiones: Sequence[PeticionDeEnvio]) -> str:
        nombre = f"uno_por_uno/{display_name}"
        eventos = self._eventos()
        recibidas = respuestas_de_un_cliente(eventos)
        # Una sola vuelta sobre lo que llega (C4) y una sola vez cada clave (G10: en la capa
        # gratuita cada envío gasta cuota diaria; una repetida no se paga dos veces).
        unicas: dict[str, PeticionDeEnvio] = {}
        for peticion in peticiones:
            unicas.setdefault(peticion.clave, peticion)
        listas: dict[str, tuple[str, Mapping[str, Any], int]] = {}
        for peticion in unicas.values():
            listas[peticion.clave] = self._lista_para_enviar(peticion, recibidas)
            fichas = listas[peticion.clave][2]
            if fichas > self._fichas_por_minuto:
                raise ValueError(
                    f"una petición de {_con_miles(fichas)} fichas de cota pasa de las "
                    f"{_con_miles(self._fichas_por_minuto)} por minuto de la capa gratuita"
                )
        if not any(e["evento"] == "trabajo" and e["nombre"] == nombre for e in eventos):
            self._anotar("trabajo", display_name=display_name, nombre=nombre)
        del_trabajo = [e for e in eventos if e.get("trabajo") == nombre]
        hechas = {e["clave"] for e in del_trabajo if e["evento"] in ("respuesta", "falla")}
        # En todo el archivo: la que quedó en vuelo se reenvía en otro trabajo.
        abiertas = en_vuelo(eventos).abiertas
        for peticion in unicas.values():
            if peticion.clave in hechas:
                continue
            if peticion.clave in abiertas:
                self._avisar(
                    f"La petición {peticion.clave[:12]}… quedó en vuelo en un corte: Google pudo "
                    "recibirla (ya cuenta para el límite) y se envía de nuevo."
                )
            if not self._cabe_hoy():
                break
            if not self._enviar(nombre, peticion.clave, *listas[peticion.clave]):
                break
        self._anotar("fin", trabajo=nombre)
        return nombre

    def _enviar(  # noqa: PLR0913 (lo fijado al crear)
        self, nombre: str, clave: str, modelo: str, cuerpo: Mapping[str, Any], fichas: int
    ) -> bool:
        """Envía y guarda UNA petición, con lo fijado al crear; `False` si no se sigue: Google dijo
        429 (otro día) o el equipo no tiene internet (cuando vuelva)."""
        self._esperar_turno(fichas)
        enviada = self._reloj()
        base = {"trabajo": nombre, "clave": clave, "enviada": enviada}
        self._anotar("enviando", **base, fichas=fichas)
        try:
            respuesta = self._transporte(modelo, cuerpo)
        except ErrorDeTransporte as error:
            if error.codigo == 429:
                # Nota de la revisión de #261: también el 429 anota cuándo llegó, para que la
                # medición sepa si el producto lo habría cortado (`latencias_de_google`).
                self._anotar("cupo", **base, fichas=fichas, recibida=self._reloj())
                return False
            if not error.pasajera:
                # N1: un 400, 401 o 403 detiene la corrida (la clave o el contrato, no el modelo).
                # Se anota su cierre para que al reanudar no pase por una petición en vuelo.
                recibida = self._reloj()
                aviso = str(error)[:_FALLA_MAXIMA]
                self._anotar(
                    "rechazo", **base, fichas=fichas, recibida=recibida, codigo=error.codigo,
                    error=aviso,
                )  # fmt: skip
                raise
            # P1 de la revisión de plazo-300: la falla también lleva su hora de llegada, para que
            # la medición sepa si el producto la habría cortado (`latencias_de_google`).
            recibida = self._reloj()
            if self._es_del_equipo(error, recibida - enviada):
                self._anotar("sin_conexion", **base, fichas=fichas, recibida=recibida)
                self._avisar(
                    "No hay conexión con Google desde este equipo: se dejó de enviar, y no cuenta "
                    "como una falla de Google. Revise su internet y vuelva a correr la misma orden."
                )
                return False
            falla = str(error)[:_FALLA_MAXIMA] or "falla sin texto"
            self._anotar("falla", **base, fichas=fichas, recibida=recibida, error=falla)
            return True
        # `recibida` (F10 del peldaño 3): la latencia de Google es `recibida - enviada`.
        recibida = self._reloj()
        self._anotar(
            "respuesta", **base, fichas=fichas, recibida=recibida, respuesta=dict(respuesta)
        )
        return True

    def estado(self, nombre: str) -> EstadoDeTrabajo:
        if nombre not in self._terminados():
            raise ErrorDeTransporte(404, "No hay un trabajo uno por uno terminado con ese nombre.")
        return EstadoDeTrabajo.CON_EXITO

    def resultados(self, nombre: str) -> str:
        lineas = [
            a_json(e)
            for e in self._eventos()
            if e["evento"] in ("respuesta", "falla") and e["trabajo"] == nombre
        ]
        return "".join(f"{linea}\n" for linea in lineas)

    def listar(self) -> Sequence[TrabajoListado]:
        return [
            TrabajoListado(display, nombre, EstadoDeTrabajo.CON_EXITO)
            for nombre, display in self._terminados().items()
        ]

    def analizar(self, linea: str) -> ResultadoDeLinea:
        evento = json.loads(linea)
        if evento["evento"] == "falla":
            return ResultadoDeLinea(evento["clave"], None, str(evento["error"]), Uso())
        respuesta = evento["respuesta"]
        return ResultadoDeLinea(evento["clave"], respuesta, None, uso_de_respuesta(respuesta))
