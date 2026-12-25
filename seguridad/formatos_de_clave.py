"""Los formatos de clave y de secreto que Silice reconoce en un texto: una sola tabla.

La usan `asistente.clave.enmascarar` (registros del asistente), `operacion.registro.limpiar`
(`silice.log`) y quien decida si un texto lleva un secreto. Antes eran tres listas que solo
conocian `sk-ant-` y `-----BEGIN` (lote 16, A2). Vive en `seguridad/` porque es lo mas bajo que
`asistente/` y `operacion/` pueden importar (`tests/unit/test_arquitectura.py`). Solo usa la
biblioteca estandar.

Cada patron marca con el grupo `valor` la parte secreta; sin ese grupo, el secreto es todo lo que
coincide. Asi una cabecera conserva su nombre y solo se tapa lo que lleva.

`tapar` busca todos los formatos sobre el texto ORIGINAL y sustituye en una sola pasada: lo ya
sustituido no se vuelve a examinar («[clave tapada] tapada]», revision de seguridad del peldaño 1,
P8). Un formato puede tener un patron mas amplio para tapar que para detectar (`patron_al_tapar`):
detectar exige un borde antes de `AQ.`, tapar no (P2: «claveAQ.…» salia en claro en una traza).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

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
    #: El patron con que se tapa, si es mas amplio que el de detectar; si no, `patron`.
    patron_al_tapar: re.Pattern[str] | None = None

    @property
    def para_tapar(self) -> re.Pattern[str]:
        return self.patron_al_tapar or self.patron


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
    #: Al tapar no se exige el borde: una clave pegada a otra palabra tambien es una clave.
    FormatoDeClave(
        "clave de Google (AQ.)",
        re.compile(r"(?<![A-Za-z0-9])AQ\.[A-Za-z0-9_\-]{20,}"),
        "AQ.",
        patron_al_tapar=re.compile(r"AQ\.[A-Za-z0-9_\-]{20,}"),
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


def _secretos(texto: str) -> list[tuple[int, int, int, FormatoDeClave]]:
    """Los tramos secretos de `texto` de todos los formatos: `(inicio, -fin, orden, formato)`. El
    tramo es el grupo `valor` si el patron lo tiene; si no, toda la coincidencia."""
    tramos = []
    for orden, formato in enumerate(FORMATOS):
        patron = formato.para_tapar
        grupo = "valor" if "valor" in patron.groupindex else 0
        for coincidencia in patron.finditer(texto):
            inicio, fin = coincidencia.span(grupo)
            tramos.append((inicio, -fin, orden, formato))
    return sorted(tramos, key=lambda t: t[:3])


def tapar(texto: str, sustituto: Callable[[FormatoDeClave, str], str]) -> str:
    """`texto` con cada secreto reemplazado por `sustituto(formato, valor)`, en una sola pasada.

    Los tramos se buscan en el texto original. Si dos se solapan gana el que empieza antes, y a
    igual inicio el mas largo y despues el formato que va primero en `FORMATOS` (la clave de
    Google antes que la cabecera que la lleva)."""
    partes: list[str] = []
    hasta = 0
    for inicio, menos_fin, _orden, formato in _secretos(texto):
        if inicio < hasta:
            continue  # se solapa con uno ya tapado
        partes += [texto[hasta:inicio], sustituto(formato, texto[inicio:-menos_fin])]
        hasta = -menos_fin
    return "".join(partes) + texto[hasta:]


def enmascarar(formato: FormatoDeClave, valor: str) -> str:
    """El prefijo del formato y, si corresponde, los ultimos 4 caracteres (`AIza…9876`)."""
    return formato.prefijo + "…" + (valor[-4:] if formato.muestra_final else "")
