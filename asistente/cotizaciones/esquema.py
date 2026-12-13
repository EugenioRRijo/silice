"""El esquema estricto de la lectura de una cotización (capacidad A, especificación §3.5).

Son los argumentos de la herramienta `leer_cotizacion`. Hereda las reglas de las herramientas de hoy
(`asistente/herramientas.py`): `extra="forbid"`, todos los campos obligatorios (los opcionales
admiten `null`, pero no se omiten) y las cifras como TEXTO, nunca `float` (NORMAS §2.3).

Tiene dos niveles: la envoltura (`LecturaDeCotizacion`) se valida entera, y cada línea
(`LineaDeCotizacion`) por separado, para que una línea mala no tumbe a las demás; por eso
`lineas` llega como una lista de objetos sin tipar. Los 10 primeros campos de la línea son los de
la verdad del banco de medición (`CAMPOS_VERDAD`); lo comprueba una prueba, porque el producto no
importa `scripts/`.

El precio que propone el modelo es un dato leído de la cotización, no una cifra del cálculo: entra
al estudio de mercado solo por `registrar_observacion`, después de que una persona lo acepta (F1).
Se escribe en la forma de la casa («1.250,00»), aunque la cotización no lo haga: «1,250.00» y
«7.5» son `numero_invalido` (P6 a). Que esté escrito en su fragmento lo comprueba el validador.

Los errores propios del esquema llevan el nombre de su causa del catálogo (`numero_invalido`,
`precio_no_positivo`), para que el validador no tenga que adivinarla.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Final, Literal

from pydantic import AfterValidator, Field, StrictBool, StrictInt, StringConstraints
from pydantic_core import PydanticCustomError

from aplicacion.cifras import CifraInvalida, cifra_escrita
from asistente.herramientas import _Estricto

__all__ = [
    "CARACTERES_DEL_DOCUMENTO",
    "CitaDeLinea",
    "Ilegible",
    "LecturaDeCotizacion",
    "LineaDeCotizacion",
    "cifra_positiva",
    "esquema_de_la_herramienta",
    "fecha_iso",
]


def cifra_positiva(texto: str) -> str:
    """La cifra tal como llegó, si `cifra_escrita` la lee y es mayor que cero."""
    try:
        valor = cifra_escrita(texto)
    except CifraInvalida as error:
        raise PydanticCustomError("numero_invalido", "{motivo}", {"motivo": str(error)}) from error
    if valor <= 0:
        raise PydanticCustomError("precio_no_positivo", "La cifra tiene que ser mayor que cero.")
    return texto


def fecha_iso(texto: str) -> str:
    """La fecha tal como llegó, si es una fecha real del calendario («2026-02-30» no lo es)."""
    date.fromisoformat(texto)
    return texto


#: El tope de texto de una cotización (§3.11): el de la transcripción del modelo y el del texto
#: propio que valida `asistente/cotizaciones/validacion.py`. Un solo número.
CARACTERES_DEL_DOCUMENTO: Final = 20_000
#: Las líneas y los ilegibles que admite una lectura (§3.11, RNF-32).
LINEAS_DE_LA_LECTURA: Final = 60

Moneda = Literal["Bs", "USD"]
Fragmento = Annotated[str, StringConstraints(min_length=1, max_length=300)]
Cifra = Annotated[
    str, StringConstraints(min_length=1, max_length=30), AfterValidator(cifra_positiva)
]
#: `[0-9]` y no `\d`, como `PATRON_NUMERO` de `asistente/herramientas.py`: `\d` acepta cifras
#: arábigas o de ancho completo, que no son las de la regla única de `aplicacion/cifras.py`.
FechaISO = Annotated[
    str, StringConstraints(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"), AfterValidator(fecha_iso)
]
Texto = Annotated[str, StringConstraints(min_length=1, max_length=120)]


class CitaDeLinea(_Estricto):
    #: La línea de la cotización donde está el precio, copiada tal cual.
    fragmento: Fragmento
    #: Dónde dice la moneda, si no lo dice `fragmento`.
    fragmento_moneda: Fragmento | None
    #: Dónde dice la tasa; obligatorio con `tasa_declarada` (lo exige el validador).
    fragmento_tasa: Fragmento | None


class LineaDeCotizacion(_Estricto):
    """Los 10 campos de la verdad, en su orden, más las condiciones y la cita."""

    insumo: Texto
    unidad: Annotated[str, StringConstraints(min_length=1, max_length=20)] | None
    precio: Cifra
    moneda: Moneda
    #: Bs por USD, tal como la escribe la cotización. Es un dato: ningún cálculo la usa (F3).
    tasa_declarada: Cifra | None
    fecha: FechaISO | None
    validez_dias: Annotated[StrictInt, Field(ge=1, le=365)] | None
    proveedor: Texto | None
    iva_incluido: StrictBool | None
    flete_aparte: StrictBool | None
    #: Lo que la cotización dice del pago o de la tasa, como «a BCV del día».
    condiciones: Annotated[str, StringConstraints(max_length=200)] | None
    cita: CitaDeLinea


class Ilegible(_Estricto):
    """Un tramo de la cotización que el modelo no pudo leer, y por qué."""

    fragmento: Fragmento
    motivo: Annotated[str, StringConstraints(min_length=1, max_length=120)]


class LecturaDeCotizacion(_Estricto):
    """La envoltura: los argumentos de `leer_cotizacion`. Cada línea se valida aparte."""

    #: Solo de una imagen o de un PDF sin capa de texto: contra ella se comprueban las citas.
    transcripcion: Annotated[str, StringConstraints(max_length=CARACTERES_DEL_DOCUMENTO)] | None
    lineas: Annotated[list[dict[str, object]], Field(max_length=LINEAS_DE_LA_LECTURA)]
    ilegibles: Annotated[list[Ilegible], Field(max_length=LINEAS_DE_LA_LECTURA)]


def esquema_de_la_herramienta() -> dict[str, object]:
    """El esquema JSON de `leer_cotizacion` que recibe el modelo (T7).

    La envoltura valida `lineas` como objetos sin tipar, para que una línea mala no tumbe a las
    demás; pero el modelo tiene que ver los campos de cada línea. Aquí cada elemento de `lineas`
    apunta a `LineaDeCotizacion`. Cada llamada arma una copia nueva.
    """
    envoltura = LecturaDeCotizacion.model_json_schema()
    linea = LineaDeCotizacion.model_json_schema()
    definiciones = {**envoltura.get("$defs", {}), **linea.pop("$defs", {})}
    definiciones["LineaDeCotizacion"] = linea
    envoltura["$defs"] = definiciones
    envoltura["properties"]["lineas"]["items"] = {"$ref": "#/$defs/LineaDeCotizacion"}
    return envoltura
