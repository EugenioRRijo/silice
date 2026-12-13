"""La ruta de la medición con casos construidos (capacidad A, §3.13, nota del 2026-12-13; T11).

Con D2 = «No» (`envio.D2_VIGENTE`), `preparar_envio` niega todo envío a un proveedor que envía fuera
del equipo, también el de la medición con Gemini. La medición necesita una ruta propia que **solo**
acepte casos construidos, los ficticios del banco:

- `CasoConstruido` solo se construye con `cargar(ruta)`. El archivo tiene que estar en la carpeta
  de las fixtures de la medición o en la carpeta del banco que fija la corrida; la del banco exige
  además su SHA-256 del manifiesto sellado. Un archivo de otra carpeta, o con otra huella, no se
  carga.
- `preparar_envio_de_caso` salta **solo** la tabla de D2. Sigue negando un secreto, sigue
  reemplazando los nombres conocidos y sigue exigiendo que el proveedor lea adjuntos. El mensaje que
  devuelve es un `MensajeDeCaso`: lleva la marca de caso construido.
- El adaptador real de Gemini (T12) rechaza en `turno` todo mensaje sin esa marca mientras D2 sea
  «No». Así una cotización de la empresa no sale aunque alguien llame al adaptador directamente.

**El producto no importa este módulo.** `api/`, `aplicacion/` y los `servicio*` del asistente no
pueden: lo vigila `tests/unit/test_arquitectura_casos_construidos.py`. El servicio de lectura
(`servicio.py`) recibe la preparación del envío como argumento y conserva el tipo del mensaje con
`dataclasses.replace`, así la marca llega al proveedor sin que el servicio conozca este módulo.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from asistente.cotizaciones.envio import D2, EnvioNegado, NombresConocidos, _preparar_envio
from asistente.cotizaciones.servicio import Documento, Formato
from asistente.proveedores.base import Adjunto, Mensaje, ProveedorIA

__all__ = [
    "CARPETAS_DE_FIXTURES",
    "CasoConstruido",
    "CasoInvalido",
    "MensajeDeCaso",
    "huella_de",
    "preparar_envio_de_caso",
]

_RAIZ: Final = Path(__file__).resolve().parents[2]
#: Las carpetas del repositorio donde viven los casos construidos de desarrollo: las grabaciones y
#: los contratos de la medición, y el banco ficticio de cotizaciones.
CARPETAS_DE_FIXTURES: Final = (
    _RAIZ / "tests" / "fixtures" / "medicion_ia",
    _RAIZ / "tests" / "fixtures" / "cotizaciones",
)
_LLAVE: Final = object()
_ADJUNTOS: Final = {
    ".pdf": (Formato.PDF, "application/pdf"),
    ".png": (Formato.PNG, "image/png"),
    ".jpg": (Formato.JPEG, "image/jpeg"),
    ".jpeg": (Formato.JPEG, "image/jpeg"),
}


class CasoInvalido(ValueError):  # noqa: N818 (nombre de dominio)
    """El archivo no es un caso construido que se pueda cargar (o no se puede leer como tal)."""


def huella_de(datos: bytes) -> str:
    """El SHA-256 de los bytes, el que lleva el manifiesto."""
    return hashlib.sha256(datos).hexdigest()


def _dentro_de(archivo: Path, carpeta: Path) -> str | None:
    """La ruta de `archivo` relativa a `carpeta`, con barras, o `None` si no está dentro."""
    try:
        return archivo.relative_to(carpeta.resolve()).as_posix()
    except ValueError:
        return None


class CasoConstruido:
    """Un archivo del banco ficticio, leído de una carpeta permitida y con su huella comprobada."""

    __slots__ = ("datos", "ruta", "sha256")

    ruta: Path
    datos: bytes
    sha256: str

    def __init__(self, ruta: Path, datos: bytes, sha256: str, *, _llave: object = None) -> None:
        if _llave is not _LLAVE:
            raise TypeError("un CasoConstruido se carga con CasoConstruido.cargar(ruta)")
        self.ruta = ruta
        self.datos = datos
        self.sha256 = sha256

    @classmethod
    def cargar(
        cls,
        ruta: Path,
        *,
        banco: Path | None = None,
        huellas: Mapping[str, str] | None = None,
    ) -> CasoConstruido:
        """El caso de `ruta`, o `CasoInvalido` si no se puede cargar.

        `banco` es la carpeta del banco que fija la corrida; `huellas` son los SHA-256 del
        manifiesto sellado, por ruta relativa a esa carpeta. Un archivo del banco exige su
        huella; uno de las fixtures la comprueba si el manifiesto la trae."""
        archivo = Path(ruta).resolve()
        if not archivo.is_file():
            raise CasoInvalido(f"«{ruta}» no es un archivo")
        relativa = _relativa_al_banco(archivo, banco)
        if relativa is not None:
            if huellas is None or relativa not in huellas:
                raise CasoInvalido(f"«{relativa}» no tiene su huella en el manifiesto sellado")
        else:
            relativa = next(
                (r for c in CARPETAS_DE_FIXTURES if (r := _dentro_de(archivo, c)) is not None), None
            )
            if relativa is None:
                raise CasoInvalido(
                    f"«{archivo.name}» está fuera de las carpetas de casos construidos"
                )
        datos = archivo.read_bytes()
        huella = huella_de(datos)
        if huellas is not None and relativa in huellas and huellas[relativa] != huella:
            raise CasoInvalido(f"«{relativa}» tiene otra huella que la del manifiesto")
        return cls(archivo, datos, huella, _llave=_LLAVE)

    def documento(self) -> Documento:
        """El documento que lee la medición: texto en UTF-8 (`.txt`) o un adjunto (PDF o imagen)."""
        sufijo = self.ruta.suffix.lower()
        if sufijo == ".txt":
            try:
                return Documento.de_texto(self.datos.decode("utf-8"))
            except UnicodeDecodeError:
                raise CasoInvalido(f"«{self.ruta.name}» no está en UTF-8") from None
        if sufijo in _ADJUNTOS:
            return Documento(_ADJUNTOS[sufijo][0], self.datos)
        raise CasoInvalido(f"«{self.ruta.name}»: la extensión «{sufijo}» no es de una cotización")

    def adjuntos(self) -> tuple[Adjunto, ...]:
        """El archivo como adjunto si no es texto propio; si no, ninguno."""
        sufijo = self.ruta.suffix.lower()
        if sufijo not in _ADJUNTOS:
            return ()
        return (Adjunto(_ADJUNTOS[sufijo][1], self.datos),)  # type: ignore[arg-type]


def _relativa_al_banco(archivo: Path, banco: Path | None) -> str | None:
    return None if banco is None else _dentro_de(archivo, banco)


@dataclass(frozen=True, slots=True)
class MensajeDeCaso(Mensaje):
    """Un `Mensaje` que salió de un caso construido: la marca que el adaptador de Gemini exige."""


def preparar_envio_de_caso(
    caso: CasoConstruido, proveedor: ProveedorIA, nombres: NombresConocidos
) -> MensajeDeCaso | EnvioNegado:
    """El mensaje de `caso` para `proveedor`, saltando SOLO la tabla de D2.

    Sigue negando un secreto, reemplazando los nombres conocidos y exigiendo que el proveedor lea
    adjuntos. El texto que devuelve es el que ve el modelo y el que valida `validar_lectura`."""
    documento = caso.documento()
    preparado = _preparar_envio(
        documento.texto or "", caso.adjuntos() if documento.texto is None else (), proveedor,
        nombres, d2=D2.SI,
    )  # fmt: skip
    if isinstance(preparado, EnvioNegado):
        return preparado
    return MensajeDeCaso(
        preparado.rol,
        preparado.texto,
        preparado.llamadas,
        preparado.resultados,
        preparado.crudo,
        preparado.adjuntos,
    )
