"""La preparación del envío de una cotización al modelo (capacidad A, especificación §3.10, RNF-33).

`preparar_envio` es pura: no llama a la red ni lee la base. Recibe el texto y los adjuntos de la
cotización, el proveedor elegido y los nombres que la instalación conoce, y devuelve el `Mensaje`
que se puede enviar o un `EnvioNegado` con su motivo. En orden:

1. El texto pierde los caracteres invisibles con `saneado`, la misma función del validador, y se
   pasa a NFC (una tilde descompuesta, «e» + U+0301, es la misma letra que «é»). Si trae un secreto
   (`contiene_secreto`, que usa la tabla de `seguridad/formatos_de_clave.py`), no se envía (la ruta
   responde 422). Se busca después de sanear, así que un U+200B o un guion de Unicode no lo
   esconden.
2. Los nombres conocidos de empresa, obras y usuarios se reemplazan por `<empresa>`, `<obra>` y
   `<usuario>`: sin distinguir mayúsculas ni tildes, con cualquier blanco entre sus palabras, solo
   como palabra entera («Ana» no toca «Banana») y el más largo primero.
3. El destino sigue la tabla de D2 (§3.10). A un proveedor que no envía fuera del equipo va todo.
   Fuera del equipo va el texto con D2 «sí» o «solo texto», y un adjunto solo con D2 «sí», porque
   un adjunto no se puede limpiar de nombres.
4. Un adjunto va solo a un proveedor que los admite (`admite_adjuntos`).

**D2 vive en un solo lugar: `D2_VIGENTE`**, y nadie la elige al llamar: `preparar_envio` la lee
cada vez que se llama, y la fábrica (`asistente/fabrica.py`) no ofrece para «cotizaciones» un
proveedor que D2 no autoriza (`puede_leer_cotizaciones`). Las pruebas usan `_preparar_envio`, que
la recibe. Eugenio decidió el 2026-12-12 «No, hasta tener
facturación»: el proyecto de Google solo tiene la capa gratuita, en la que Google puede usar lo que
recibe. Con «No», nada de la empresa sale a un proveedor que envía fuera del equipo, y Gemini se usa
solo con casos construidos (la medición, ADR 15). Cuando haya proyecto con facturación y la empresa
lo autorice, el cambio es esta sola línea (`D2.SOLO_TEXTO`), con su acta en la §3.10. No es una
entrada de `ia_config.json` a propósito: es una decisión de privacidad con acta, no un ajuste de la
pantalla de Administración, y su historia queda en el repositorio.

El texto que devuelve el `Mensaje` es el que ve el modelo: las citas de su respuesta se comparan
con ese texto (el servicio de T7 se lo pasa a `validar_lectura`), no con el original.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from asistente.cotizaciones.validacion import saneado
from asistente.privacidad import contiene_secreto
from asistente.proveedores.base import Adjunto, Mensaje, ProveedorIA

__all__ = [
    "D2",
    "D2_VIGENTE",
    "EnvioNegado",
    "MotivoDeNoEnvio",
    "NombresConocidos",
    "preparar_envio",
    "puede_leer_cotizaciones",
    "puede_recibir_adjuntos",
    "sin_nombres_conocidos",
]


class D2(StrEnum):
    """¿Puede salir del equipo la cotización del proveedor? (tabla de la §3.10)."""

    SI = "si"
    SOLO_TEXTO = "solo_texto"
    NO = "no"


#: La decisión D2 vigente. Decisión de Eugenio del 2026-12-12: «No, hasta tener facturación».
D2_VIGENTE: Final[D2] = D2.NO


class MotivoDeNoEnvio(StrEnum):
    SECRETO = "secreto"
    DESTINO_NO_AUTORIZADO = "destino_no_autorizado"
    PROVEEDOR_SIN_ADJUNTOS = "proveedor_sin_adjuntos"


@dataclass(frozen=True, slots=True)
class EnvioNegado:
    motivo: MotivoDeNoEnvio
    mensaje: str


@dataclass(frozen=True, slots=True)
class NombresConocidos:
    """Los nombres que la instalación conoce y que no salen (diseño de la cadena, §13.2).

    Los arma el servicio de la lectura (T7) desde la base; aquí solo se reemplazan.
    """

    empresa: tuple[str, ...] = ()
    obras: tuple[str, ...] = ()
    usuarios: tuple[str, ...] = ()


_MENSAJES: Final = {
    MotivoDeNoEnvio.SECRETO: "La cotización trae algo que parece una clave; no se envía. Tecléela.",
    MotivoDeNoEnvio.DESTINO_NO_AUTORIZADO: (
        "La empresa no autorizó que esta cotización salga del equipo; léala con la lectura "
        "automática de este equipo o tecléela."
    ),
    MotivoDeNoEnvio.PROVEEDOR_SIN_ADJUNTOS: (
        "La lectura automática configurada solo lee texto; pegue el texto de la cotización o "
        "tecléela."
    ),
}


def _negado(motivo: MotivoDeNoEnvio) -> EnvioNegado:
    return EnvioNegado(motivo, _MENSAJES[motivo])


def _normalizado(texto: str) -> str:
    """Sin invisibles y en NFC: lo que se compara y lo que se envía (H2 de la revisión de T6)."""
    return unicodedata.normalize("NFC", saneado(texto))


def _plegada(caracter: str) -> str:
    """Un carácter sin tilde y en minúscula, y siempre UN carácter: las posiciones se conservan."""
    base = unicodedata.normalize("NFD", caracter)[0]
    minuscula = base.lower()
    return minuscula if len(minuscula) == 1 else base


def _plegado(texto: str) -> str:
    return "".join(_plegada(c) for c in texto)


def _con_reemplazos(nombres: NombresConocidos) -> Iterable[tuple[str, str]]:
    """Cada nombre plegado, con sus palabras separadas por un espacio, y su reemplazo."""
    for reemplazo, grupo in (
        ("<empresa>", nombres.empresa),
        ("<obra>", nombres.obras),
        ("<usuario>", nombres.usuarios),
    ):
        for nombre in grupo:
            palabras = _plegado(_normalizado(nombre)).split()
            if palabras:
                yield " ".join(palabras), reemplazo


def _sin_nombres(texto: str, nombres: NombresConocidos) -> str:
    reemplazos: dict[str, str] = {}
    for clave, reemplazo in _con_reemplazos(nombres):
        reemplazos.setdefault(clave, reemplazo)
    if not reemplazos:
        return texto
    alternativas = "|".join(
        r"\s+".join(re.escape(p) for p in clave.split())
        for clave in sorted(reemplazos, key=len, reverse=True)
    )
    patron = re.compile(rf"(?<!\w)(?:{alternativas})(?!\w)")
    partes: list[str] = []
    desde = 0
    for hallado in patron.finditer(_plegado(texto)):
        partes.append(texto[desde : hallado.start()])
        partes.append(reemplazos[" ".join(hallado.group().split())])
        desde = hallado.end()
    partes.append(texto[desde:])
    return "".join(partes)


def sin_nombres_conocidos(texto: str, nombres: NombresConocidos) -> str:
    """`texto` con cada nombre conocido reemplazado por su marca («<empresa>», «<obra>»,
    «<usuario>»): el mismo reemplazo de la preparación del envío, para la capacidad B."""
    return _sin_nombres(texto, nombres)


def _destino_autorizado(d2: D2, *, fuera_del_equipo: bool, con_adjuntos: bool) -> bool:
    """La tabla de la §3.10, una sola vez."""
    if not fuera_del_equipo:
        return True
    if con_adjuntos:
        return d2 is D2.SI
    return d2 in (D2.SI, D2.SOLO_TEXTO)


def puede_leer_cotizaciones(proveedor: ProveedorIA) -> bool:
    """Si D2, la vigente, deja que `proveedor` lea el texto de una cotización (para la fábrica)."""
    return _destino_autorizado(
        D2_VIGENTE, fuera_del_equipo=proveedor.envia_fuera_del_equipo, con_adjuntos=False
    )


def puede_recibir_adjuntos(proveedor: ProveedorIA) -> bool:
    """Si `proveedor` lee una imagen o un PDF sin capa de texto con la D2 vigente: los admite y D2
    deja que el adjunto vaya a donde está (para la disponibilidad de la lectura, T9)."""
    return proveedor.admite_adjuntos and _destino_autorizado(
        D2_VIGENTE, fuera_del_equipo=proveedor.envia_fuera_del_equipo, con_adjuntos=True
    )


def preparar_envio(
    texto: str,
    adjuntos: tuple[Adjunto, ...],
    proveedor: ProveedorIA,
    nombres: NombresConocidos,
) -> Mensaje | EnvioNegado:
    """El mensaje que puede recibir `proveedor`, o por qué no se envía nada, con la D2 vigente.

    `D2_VIGENTE` se lee al llamar, no al definir la función: nadie la elige desde fuera.
    """
    return _preparar_envio(texto, adjuntos, proveedor, nombres, d2=D2_VIGENTE)


def _preparar_envio(
    texto: str,
    adjuntos: tuple[Adjunto, ...],
    proveedor: ProveedorIA,
    nombres: NombresConocidos,
    *,
    d2: D2,
) -> Mensaje | EnvioNegado:
    """`preparar_envio` con D2 explícita: solo para las pruebas de la tabla de la §3.10."""
    limpio = _normalizado(texto)
    if contiene_secreto(limpio):
        return _negado(MotivoDeNoEnvio.SECRETO)
    if not _destino_autorizado(
        d2, fuera_del_equipo=proveedor.envia_fuera_del_equipo, con_adjuntos=bool(adjuntos)
    ):
        return _negado(MotivoDeNoEnvio.DESTINO_NO_AUTORIZADO)
    if adjuntos and not proveedor.admite_adjuntos:
        return _negado(MotivoDeNoEnvio.PROVEEDOR_SIN_ADJUNTOS)
    return Mensaje("usuario", _sin_nombres(limpio, nombres), adjuntos=adjuntos)
