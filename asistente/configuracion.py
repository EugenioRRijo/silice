"""Configuracion del asistente de la INSTALACION (S4 §3.1: la fija el administrador).

No guarda secretos: la clave de IA de la empresa vive en `asistente.clave`. El asistente viene
APAGADO (excepcion declarada a RNF-08, S4 §3.3); solo se activa cuando el administrador lo decide.
Archivo JSON en la carpeta de datos (`ia_config.json`).
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

#: «gemini» desde T12 de la capacidad A. Con D2 = «No» la fábrica no lo ofrece (solo lee los casos
#: construidos de la medición) y, cuando D2 cambie, necesita su propia clave (`fabrica.py`).
PROVEEDORES = ("claude", "ollama", "gemini")
NOMBRE_DEL_ARCHIVO = "ia_config.json"


@dataclass(frozen=True, slots=True)
class ConfiguracionIA:
    activo: bool = False
    proveedor: str = "claude"
    modelo_claude: str = "claude-opus-5-5"
    modelo_local: str = ""
    anfitrion_ollama: str = "http://127.0.0.1:11434"
    tope_usd: Decimal = Decimal(2)
    #: Prefijos de codigo de las partidas que vienen de MaPreX: en modo nube viajan SOLO con codigo
    #: y unidad (P7). Ninguna partida del catalogo actual lo es (`test_asistente_catalogo.py`).
    prefijos_de_maprex: tuple[str, ...] = ()
    #: Permiso de la empresa para que la revision de sentido (capacidad B, §3.5) envie la lista
    #: blanca ampliada a un proveedor que sale del equipo. Arranca apagado; encenderlo exige la
    #: fecha y la referencia de la carta. Aun encendido, D2 (`asistente/cotizaciones/envio.py`)
    #: tiene que dejar salir el texto: con D2 = «No», B no se ofrece en la nube.
    sentido_en_la_nube: bool = False
    sentido_permiso_fecha: str = ""
    sentido_permiso_carta: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.activo, bool) or not isinstance(self.sentido_en_la_nube, bool):
            raise ValueError("activo y sentido_en_la_nube son si o no (booleanos), no un texto")
        if self.sentido_en_la_nube:
            _exigir_la_carta(self.sentido_permiso_fecha, self.sentido_permiso_carta)
        if self.proveedor not in PROVEEDORES:
            raise ValueError(f"proveedor desconocido: {self.proveedor!r}")
        if self.tope_usd <= 0:
            raise ValueError("el tope de costo debe ser positivo")


#: Lo minimo que tiene una referencia de carta: tres letras o cifras («Carta 001», no «x»).
_CARTA_MINIMA = 3


def _exigir_la_carta(fecha: str, carta: str) -> None:
    """El permiso de sentido en la nube exige la fecha de la carta (ISO, «2026-12-14») y su
    referencia, con al menos `_CARTA_MINIMA` letras o cifras."""
    try:
        date.fromisoformat(fecha.strip())
    except (TypeError, ValueError, AttributeError):
        raise ValueError(
            "el permiso de sentido en la nube exige la fecha de la carta (AAAA-MM-DD)"
        ) from None
    if not isinstance(carta, str) or sum(c.isalnum() for c in carta) < _CARTA_MINIMA:
        raise ValueError("el permiso de sentido en la nube exige la referencia de la carta")


def leer(ruta: Path) -> ConfiguracionIA:
    """La configuracion guardada, o la de fabrica (apagada) si falta el archivo o no se lee."""
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        datos["tope_usd"] = Decimal(str(datos.get("tope_usd", "2")))
        datos["prefijos_de_maprex"] = tuple(datos.get("prefijos_de_maprex", ()))
        return ConfiguracionIA(**datos)
    except (OSError, ValueError, TypeError, AttributeError, ArithmeticError):
        # AttributeError: un JSON valido que no es un objeto (`[]`, `"texto"`) no tiene `.get`
        return ConfiguracionIA()


def de_maprex(codigo: str, configuracion: ConfiguracionIA) -> bool:
    """True si el codigo de la partida cae bajo un prefijo de MaPreX de la configuracion."""
    return any(codigo.startswith(p) for p in configuracion.prefijos_de_maprex)


def guardar(ruta: Path, configuracion: ConfiguracionIA) -> None:
    datos = asdict(configuracion)
    datos["tope_usd"] = str(configuracion.tope_usd)
    ruta.write_text(json.dumps(datos, indent=2, sort_keys=True) + "\n", encoding="utf-8")
