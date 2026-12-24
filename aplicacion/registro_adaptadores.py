"""Qué adaptador lee la fuente de cada dominio (UC-01): un solo registro (plan D-1, tarea 27; R10,
H16).

La clave es `(dominio, extensión)`; `None` como extensión es «cualquier otra». El civil tiene dos
entradas (sección 7 de la spec de F.1): `.ifc` (compuerta G1: `Pset_APU` ya trae el código de
partida) y tabular (CSV, exige el mapeo `codigos` de tipo de elemento a código de partida). Cada
fábrica importa su adaptador al llamarse: el extra de IFC es opcional y los demás dominios no
tienen por qué cargarse para leer uno. `tests/unit/test_registro_adaptadores.py` exige que cada
`Dominio` tenga su entrada.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from types import MappingProxyType

from core.contracts import AdaptadorDominio, Dominio

MENSAJE_SIN_IFC = "no se pudo leer el archivo .ifc: instala el extra civil (ifcopenshell)"

type Codigos = Mapping[str, str] | None
type Fabrica = Callable[[Codigos], AdaptadorDominio]


class SinElExtraDeIfc(RuntimeError):  # noqa: N818 (nombre del dominio)
    """La instalación no trae `ifcopenshell` (extra `civil`): un `.ifc` no se puede leer."""


def _civil_ifc(_codigos: Codigos) -> AdaptadorDominio:
    try:
        from adapters.civil.ifc import AdaptadorCivilIFC
    except ImportError as error:
        raise SinElExtraDeIfc(MENSAJE_SIN_IFC) from error
    return AdaptadorCivilIFC()


def _civil_tabular(codigos: Codigos) -> AdaptadorDominio:
    if codigos is None:
        raise ValueError(
            "el dominio civil exige 'codigos' (mapeo de tipo de elemento a codigo_partida) "
            "cuando el archivo no es .ifc"
        )
    from adapters.civil.tabular import AdaptadorCivilTabular

    return AdaptadorCivilTabular(codigos)


def _telecom(_codigos: Codigos) -> AdaptadorDominio:
    from adapters.telecom.adaptador import AdaptadorTelecom

    return AdaptadorTelecom()


def _industrial(_codigos: Codigos) -> AdaptadorDominio:
    from adapters.industrial.adaptador import AdaptadorIndustrial

    return AdaptadorIndustrial()


def _sistemas(_codigos: Codigos) -> AdaptadorDominio:
    from adapters.sistemas.adaptador import AdaptadorSistemas

    return AdaptadorSistemas()


# La clave admite `str`: `Dominio` es un StrEnum y `adaptador_para` busca con el texto del dominio.
REGISTRO: Mapping[tuple[str, str | None], Fabrica] = MappingProxyType(
    {
        (Dominio.CIVIL, ".ifc"): _civil_ifc,
        (Dominio.CIVIL, None): _civil_tabular,
        (Dominio.TELECOM, None): _telecom,
        (Dominio.INDUSTRIAL, None): _industrial,
        (Dominio.SISTEMAS, None): _sistemas,
    }
)


def adaptador_para(dominio: str, nombre_archivo: str, codigos: Codigos) -> AdaptadorDominio:
    """El adaptador del dominio para ese archivo: la entrada de su extensión si la hay, si no la
    de «cualquier otra». `ValueError` si el dominio no tiene entrada; `SinElExtraDeIfc` si el
    archivo es `.ifc` y falta el extra."""
    nombre = nombre_archivo.lower()
    for (de, extension), fabrica in REGISTRO.items():
        if de == dominio and extension is not None and nombre.endswith(extension):
            return fabrica(codigos)
    de_otra = REGISTRO.get((dominio, None))  # `Dominio` es un StrEnum: «civil» da su entrada
    if de_otra is None:
        raise ValueError(f"dominio no reconocido: {dominio!r}")
    return de_otra(codigos)
