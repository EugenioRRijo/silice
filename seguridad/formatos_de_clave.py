"""Los formatos de clave y de secreto que Silice reconoce en un texto: una sola tabla.

La usan `asistente.clave.enmascarar` (registros del asistente), `operacion.registro.limpiar`
(`silice.log`) y quien decida si un texto lleva un secreto. Antes eran tres listas que solo
conocian `sk-ant-` y `-----BEGIN` (lote 16, A2). Vive en `seguridad/` porque es lo mas bajo que
`asistente/` y `operacion/` pueden importar (`tests/unit/test_arquitectura.py`). Solo usa la
biblioteca estandar.

Cada patron marca con el grupo `valor` la parte secreta; sin ese grupo, el secreto es todo lo que
coincide. Asi una cabecera conserva su nombre y solo se tapa lo que lleva.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial

#: Inicio de un bloque PEM; `operacion.registro.copiar_salida` lo busca linea a linea.
INICIO_PEM = "-----BEGIN"
FIN_PEM = "-----END"
#: La cabecera en que viaja la clave de Google: la envía el adaptador de Gemini
#: (`asistente/proveedores/gemini.py`) y la tapa el formato «cabecera de Google».
CABECERA_DE_GOOGLE = "x-goog-api-key"


@dataclass(frozen=True, slots=True)
class FormatoDeClave:
    nombre: str
    patron: re.Pattern[str]
    #: Lo que se deja ver delante del valor al enmascararlo (`sk-ant-…1234`).
    prefijo: str
    #: Si al enmascarar se dejan ver los ultimos 4 caracteres (no en un bloque PEM).
    muestra_final: bool = True


FORMATOS: tuple[FormatoDeClave, ...] = (
    FormatoDeClave(
        "bloque PEM",
        re.compile(
            rf"{INICIO_PEM} [A-Z0-9 ]+-----.*?(?:{FIN_PEM} [A-Z0-9 ]+-----|\Z)|{INICIO_PEM}",
            re.DOTALL,
        ),
        INICIO_PEM + " ",
        muestra_final=False,
    ),
    FormatoDeClave("clave de Anthropic", re.compile(r"sk-ant-[A-Za-z0-9_\-]+"), "sk-ant-"),
    FormatoDeClave("clave de Google", re.compile(r"AIza[0-9A-Za-z_\-]{35,}"), "AIza"),
    #: El formato nuevo de las claves de Google (`AQ.` y el valor); no una «AQ.» suelta en un texto
    #: (revision de seguridad de T6, H3).
    FormatoDeClave(
        "clave de Google (AQ.)", re.compile(r"(?<![A-Za-z0-9])AQ\.[A-Za-z0-9_\-]{20,}"), "AQ."
    ),
    FormatoDeClave(
        "cabecera de Google",
        re.compile(rf"(?i){CABECERA_DE_GOOGLE}[\"']?\s*[:=]\s*[\"']?(?P<valor>[^\s\"',}}]+)"),
        "",
    ),
)


#: Los formatos de una clave de Google (el de siempre y el nuevo `AQ.`).
_CLAVES_DE_GOOGLE = frozenset({"clave de Google", "clave de Google (AQ.)"})
#: Ninguna clave de Google conocida se acerca a este largo: un valor mas largo no es una clave.
_LARGO_MAXIMO_DE_CLAVE = 200


def es_clave_de_google(valor: str) -> bool:
    """Si `valor` entero es una clave de Google: ni un blanco, ni un salto de linea, ni nada antes o
    despues (revision de seguridad de T12, H1: un `\\n` en la cabecera sacaba la clave en el error
    de `http.client`)."""
    return len(valor) <= _LARGO_MAXIMO_DE_CLAVE and any(
        formato.patron.fullmatch(valor)
        for formato in FORMATOS
        if formato.nombre in _CLAVES_DE_GOOGLE
    )


def contiene(texto: str) -> bool:
    """Si `texto` lleva algun secreto con formato conocido."""
    return any(formato.patron.search(texto) for formato in FORMATOS)


def tapar(texto: str, sustituto: Callable[[FormatoDeClave, str], str]) -> str:
    """`texto` con cada secreto reemplazado por `sustituto(formato, valor)`, formato por formato."""
    for formato in FORMATOS:
        texto = formato.patron.sub(partial(_sustituir, formato=formato, sustituto=sustituto), texto)
    return texto


def _sustituir(
    coincidencia: re.Match[str],
    formato: FormatoDeClave,
    sustituto: Callable[[FormatoDeClave, str], str],
) -> str:
    if "valor" not in formato.patron.groupindex:
        return sustituto(formato, coincidencia.group(0))
    inicio, fin = coincidencia.span("valor")
    base = coincidencia.start()
    entero = coincidencia.group(0)
    return (
        entero[: inicio - base]
        + sustituto(formato, coincidencia.group("valor"))
        + entero[fin - base :]
    )


def enmascarar(formato: FormatoDeClave, valor: str) -> str:
    """El prefijo del formato y, si corresponde, los ultimos 4 caracteres (`AIza…9876`)."""
    return formato.prefijo + "…" + (valor[-4:] if formato.muestra_final else "")
