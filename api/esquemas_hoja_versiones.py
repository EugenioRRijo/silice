"""Guardar el borrador como versión, la cadena de versiones y las partidas a mano (3d y Tarea 9).

Guardar (S1), restaurar, cotizar, retirar la cotización y convertir una versión (S2 a S6), la
cadena de entrega, y agregar o quitar partidas a mano. Reexportados por `esquemas_hoja`.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator

from api.esquemas_hoja_base import (
    ResumenHojaRespuesta,
)
from aplicacion.entrega import EstadoDeLaCadena
from aplicacion.hoja_versiones import VersionNueva

# --- guardar el borrador como version (3d-1, S1) ----------------------------------------------
#
# Tope (D-9, SUPUESTO declarado): la fuente del cambio llega acotada a 300 caracteres, el ancho de
# `RegistroCambio.fuente`. `extra` prohibido: el responsable NO viaja en el cuerpo (RF-82).


class GuardarVersion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rev: Annotated[int, Field(strict=True, ge=0)]
    fuente: Annotated[str, Field(strict=True, max_length=300)]
    confirmar_version_mas_nueva: StrictBool = False
    #: Tarea 9: el código de la PRIMERA versión («VIV-001»; 40, el ancho de `presupuesto.codigo`):
    #: letras y dígitos ASCII, «.», «-» y «_». Sin él, el siguiente de la numeración; en una versión
    #: que no es la primera, 422.
    codigo: (
        Annotated[
            str, Field(strict=True, min_length=1, max_length=40, pattern=r"^[A-Za-z0-9._-]+$")
        ]
        | None
    ) = None


# --- S2 a S6 (3d-2): versiones nuevas desde una guardada y la cadena -----------------------------
#
# Topes (D-9, SUPUESTO declarado): `fuente` y `motivo` 300 (el ancho de `RegistroCambio.fuente`),
# `proveedor` 120 y `numero` 60 (las columnas de `cotizacion`) y `evidencia` 90, para que la fuente
# que arma el nucleo ("Cotizacion {numero} de {proveedor} ({fecha}). {evidencia}") no pase de 300.
# `extra` prohibido: el responsable NO viaja en el cuerpo (RF-82). Los textos van en `strict`: un
# numero donde se espera texto (un precio `12.5`) es de otra forma, no un dato.

Referencia = Annotated[str, Field(strict=True, min_length=1, max_length=500)]
_AAAA_MM_DD = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


class RestaurarVersion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proyecto: Referencia
    version: Referencia
    fuente: Annotated[str, Field(strict=True, max_length=300)]


class CotizarVersion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proyecto: Referencia
    version: Referencia
    insumo: Referencia
    precio: Annotated[str, Field(strict=True, max_length=500)]
    proveedor: Annotated[str, Field(strict=True, max_length=120)]
    numero: Annotated[str, Field(strict=True, max_length=60)]
    fecha: date
    evidencia: Annotated[str, Field(strict=True, max_length=90)] | None = None

    @field_validator("fecha", mode="before")
    @classmethod
    def _fecha_aaaa_mm_dd(cls, valor: object) -> date:
        """Solo `AAAA-MM-DD` y una fecha que exista (nada de marcas de tiempo ni enteros)."""
        if not isinstance(valor, str) or not _AAAA_MM_DD.fullmatch(valor):
            raise ValueError("fecha")
        return date.fromisoformat(valor)  # ValueError si el dia no existe


class RetirarCotizacion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proyecto: Referencia
    version: Referencia
    insumo: Referencia
    motivo: Annotated[str, Field(strict=True, max_length=300)]


class ConvertirVersion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proyecto: Referencia
    version: Referencia
    moneda: Annotated[str, Field(strict=True, min_length=1, max_length=20)]
    lado: Literal["venta", "compra"]
    fuente: Annotated[str, Field(strict=True, max_length=300)]


class VersionNuevaRespuesta(BaseModel):
    codigo: str
    proyecto: str
    mensaje: str


def version_nueva_a_respuesta(nueva: VersionNueva) -> VersionNuevaRespuesta:
    return VersionNuevaRespuesta(
        codigo=nueva.codigo, proyecto=nueva.proyecto, mensaje=nueva.mensaje
    )


class CadenaHojaRespuesta(BaseModel):
    integra: bool
    mensaje: str
    declaracion: str | None
    rota_en: str | None = Field(
        description="El código de la versión donde se rompió la cadena; null si está íntegra"
    )


def cadena_a_respuesta(estado: EstadoDeLaCadena) -> CadenaHojaRespuesta:
    return CadenaHojaRespuesta(
        integra=estado.integra,
        mensaje=estado.mensaje,
        declaracion=estado.declaracion,
        rota_en=estado.rota_en,
    )


# --- partidas agregadas y quitadas a mano (Tarea 9) ---------------------------------------------
#
# Topes (SUPUESTOS declarados): código, cantidad, cálculo y clave ≤ 500 caracteres (el cálculo,
# además, ≤ 300 con su mensaje propio, Tarea 8); la nota ≤ 500 (el plan; `mp_nota_medicion.nota`).
# Textos en `strict`: una cifra enviada como número es de otra forma, no un dato (la regla de las
# cifras se aplica al texto tecleado). `extra` prohibido.


class AgregarPartida(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rev: Annotated[int, Field(strict=True, ge=0)]
    codigo: Annotated[str, Field(strict=True, min_length=1, max_length=500)]
    cantidad: Annotated[str, Field(strict=True, max_length=500)] = ""
    calculo: Annotated[str, Field(strict=True, max_length=500)] = ""
    nota: Annotated[str, Field(strict=True, max_length=500)] = ""


class QuitarPartida(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rev: Annotated[int, Field(strict=True, ge=0)]
    clave: Annotated[str, Field(strict=True, min_length=1, max_length=500)]


class PartidaQuitadaRespuesta(BaseModel):
    rev: int
    resumen: ResumenHojaRespuesta
