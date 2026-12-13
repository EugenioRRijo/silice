"""Decidir una propuesta de la lectura de cotizaciones (capacidad A, §3.7 y §3.8; RF-228 y RF-229).

La aceptación de una persona es **la única puerta** por la que un precio leído por la IA entra al
estudio de mercado y, de ahí, al cálculo (ADR 13): `aceptar_propuesta` registra la observación con
`registrar_observacion`, la misma función y la misma validación que al teclear, y no hay otro
camino de una propuesta a `mp_observacion`.

**Una sola transacción**, que esta función confirma (§3.8, paso 4):
1. lee la propuesta: de una sesión con `capacidad="cotizaciones"`, de tipo `observacion_precio` y
   pendiente. Si no existe, `NoExiste` (404); si ya está decidida, `YaDecidida` (409);
2. registra la observación (`compra`, `fuente_tipo="cotizacion"`) con lo que decidió la persona;
3. marca la propuesta con `decidir_con_conteo` (`UPDATE … WHERE estado = 'pendiente'`). Si no
   cambió exactamente una fila, otra decisión ganó: `YaDecidida`;
4. confirma. Ante cualquier error deshace todo: la observación y el estado quedan juntos o no queda
   ninguno, y la propuesta sigue pendiente.

`aceptada` si precio, moneda y fecha son los propuestos (el precio se compara leído con
`cifra_escrita`); `editada` si alguno cambió (§3.3). Elegir el insumo no es editar, ni cambiar la
nota, ni poner fecha a una cotización que no la traía. Lo propuesto queda en `ia_propuestas.filas`
y lo que entró, en `mp_observacion`. `rechazar_propuesta` marca `rechazada` con la misma guarda y
no escribe en `mp_observacion`.

**La tasa declarada es un dato** (§3.7, RF-228): va en la `nota` y ningún cálculo la lee; la
conversión es la del BCV del día de la observación. `aviso_de_tasa` la compara con la del BCV y
avisa por encima del 1 % relativo (P5); el aviso nunca bloquea.

De `asistente` solo importa `asistente.registro` (ampliación de la guardia de capas, ruling junto
a RP9-3 en `docs/arquitectura.md`).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Final, Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from aplicacion.cifras import cifra_escrita, texto_de_cifra
from aplicacion.hoja import PREFIJO_ORIGEN_IA
from aplicacion.mercado import NoExiste, registrar_observacion, sin_tasa_del
from aplicacion.tasa_del_dia import SinTasaDelDia, tasa_del_dia
from asistente import registro as registro_ia

__all__ = [
    "TIPO_OBSERVACION_PRECIO",
    "TOLERANCIA_DE_TASA",
    "Aceptada",
    "LoDecidido",
    "YaDecidida",
    "aceptar_propuesta",
    "aviso_de_tasa",
    "rechazar_propuesta",
]

#: `TipoPropuesta.OBSERVACION_PRECIO` (`asistente/propuestas.py`, que `aplicacion/` no importa:
#: importa la Hoja); una prueba comprueba que es el mismo texto.
TIPO_OBSERVACION_PRECIO: Final = "observacion_precio"
#: P5, decidida por Eugenio el 2026-12-02: la diferencia relativa con la tasa del BCV por encima de
#: la cual se avisa.
TOLERANCIA_DE_TASA: Final = Decimal("0.01")
ACEPTADA: Final = "aceptada"
EDITADA: Final = "editada"
RECHAZADA: Final = "rechazada"


class YaDecidida(ValueError):  # noqa: N818 (identificadores en español, NORMAS.md §3)
    """La propuesta ya se aceptó, se editó o se rechazó (409); el mensaje es el que ve la
    persona."""


@dataclass(frozen=True, slots=True)
class LoDecidido:
    """Lo que la persona decide al aceptar: el insumo de la carpeta que eligió a mano y el precio,
    la moneda y la fecha (los propuestos o los suyos). `nota` en `None` es la de la cotización."""

    codigo: str
    precio: str
    moneda: str
    fecha: date
    nota: str | None = None


@dataclass(frozen=True, slots=True)
class Aceptada:
    observacion_id: int
    estado: Literal["aceptada", "editada"]
    #: El aviso de la tasa declarada (RF-228), o `None`.
    aviso_de_tasa: str | None


def _no_existe(sesion_ia: int, propuesta: str) -> NoExiste:
    return NoExiste(
        f"No hay ninguna propuesta {propuesta} de la lectura de cotización n.º {sesion_ia}."
    )


def _linea_pendiente(sesion: Session, sesion_ia: int, propuesta: str) -> dict[str, Any]:
    """La línea propuesta, si es una observación de precio de una lectura y está pendiente."""
    propuestas, sesiones = registro_ia.ia_propuestas, registro_ia.ia_sesiones
    fila = sesion.execute(
        select(propuestas.c.estado, propuestas.c.filas)
        .join(sesiones, sesiones.c.id == propuestas.c.sesion_id)
        .where(
            propuestas.c.sesion_id == sesion_ia,
            propuestas.c.propuesta == propuesta,
            propuestas.c.tipo == TIPO_OBSERVACION_PRECIO,
            sesiones.c.capacidad == registro_ia.CapacidadIA.COTIZACIONES.value,
        )
    ).one_or_none()
    if fila is None:
        raise _no_existe(sesion_ia, propuesta)
    if fila.estado != registro_ia.PENDIENTE:
        raise YaDecidida(
            f"La propuesta {propuesta} de la lectura de cotización n.º {sesion_ia} ya está "
            f"{fila.estado}."
        )
    (linea,) = json.loads(fila.filas)
    return dict(linea)


def _marcar(
    sesion: Session, sesion_ia: int, propuesta: str, estado: str, quien: str, ahora: datetime
) -> None:
    registro = registro_ia.RegistroIA(sesion.connection(), ahora=lambda: ahora)
    if registro.decidir_con_conteo(sesion_ia, propuesta, estado, quien) != 1:
        raise YaDecidida(
            f"La propuesta {propuesta} de la lectura de cotización n.º {sesion_ia} ya se decidió."
        )


def _estado_al_aceptar(
    linea: dict[str, Any], decidido: LoDecidido
) -> Literal["aceptada", "editada"]:
    cambio_el_precio = cifra_escrita(decidido.precio) != cifra_escrita(linea["precio"])
    cambio_la_fecha = linea["fecha"] is not None and decidido.fecha != date.fromisoformat(
        linea["fecha"]
    )
    editada = cambio_el_precio or decidido.moneda != linea["moneda"] or cambio_la_fecha
    return EDITADA if editada else ACEPTADA


def _fuente(linea: dict[str, Any], sesion_ia: int, propuesta: str) -> str:
    """«Cotización de {proveedor} (ia:{sesión}:{propuesta})» (§3.4); como mucho 150 caracteres."""
    de = f" de {linea['proveedor']}" if linea["proveedor"] else ""
    return f"Cotización{de} ({PREFIJO_ORIGEN_IA}{sesion_ia}:{propuesta})"


def _si_no(valor: bool) -> str:
    return "sí" if valor else "no"


def nota_de_la_cotizacion(linea: dict[str, Any]) -> str:
    """«Tasa declarada: …; IVA incluido: …; flete aparte: …; validez: … días; condiciones: …»
    (§3.4), solo con lo que trae la cotización; como mucho unos 300 caracteres. Ningún cálculo la
    lee (F3)."""
    partes = []
    if linea["tasa_declarada"] is not None:
        partes.append(f"tasa declarada: {linea['tasa_declarada']} Bs/USD")
    if linea["iva_incluido"] is not None:
        partes.append(f"IVA incluido: {_si_no(linea['iva_incluido'])}")
    if linea["flete_aparte"] is not None:
        partes.append(f"flete aparte: {_si_no(linea['flete_aparte'])}")
    if linea["validez_dias"] is not None:
        dias = linea["validez_dias"]
        partes.append(f"validez: {dias} {'día' if dias == 1 else 'días'}")
    if linea["condiciones"]:
        partes.append(f"condiciones: {linea['condiciones']}")
    texto = "; ".join(partes)
    return texto[:1].upper() + texto[1:]


def aviso_de_tasa(sesion: Session, tasa_declarada: str | None, fecha: date) -> str | None:
    """El aviso de la tasa que declara la cotización (§3.7, RF-228), comparada con la del BCV de
    `fecha` (la de la cotización o, si no trae, la de la observación): `None` sin tasa declarada o
    dentro de la tolerancia. Solo lee; nunca bloquea."""
    if tasa_declarada is None:
        return None
    declarada = cifra_escrita(tasa_declarada)
    try:
        oficial = tasa_del_dia(sesion, fecha, "Bs").valor
    except SinTasaDelDia:
        return f"{sin_tasa_del(fecha)} para comparar"
    if abs(declarada - oficial) / oficial <= TOLERANCIA_DE_TASA:
        return None
    return (
        f"La cotización declara {texto_de_cifra(declarada)} Bs/USD; la del BCV del "
        f"{fecha:%d/%m/%Y} es {texto_de_cifra(oficial)}. Sílice usa la del BCV."
    )


def aceptar_propuesta(
    sesion: Session,
    *,
    sesion_ia: int,
    propuesta: str,
    decidido: LoDecidido,
    responsable: str,
    ahora: datetime,
) -> Aceptada:
    """Registra la observación de la propuesta y la marca `aceptada` o `editada`, en una sola
    transacción que confirma (ver el módulo). Los errores de `registrar_observacion` pasan tal
    cual (`CifraInvalida`, `ReglaDeMercado`, `NoExiste`, `CarpetaSinMoneda`), y entonces no queda
    nada escrito."""
    try:
        linea = _linea_pendiente(sesion, sesion_ia, propuesta)
        nota = nota_de_la_cotizacion(linea) if decidido.nota is None else decidido.nota
        ident = registrar_observacion(
            sesion,
            lado="compra",
            codigo=decidido.codigo,
            fuente_tipo="cotizacion",
            fuente=_fuente(linea, sesion_ia, propuesta),
            fecha=decidido.fecha,
            precio=decidido.precio,
            nota=nota,
            responsable=responsable,
            ahora=ahora,
            moneda=decidido.moneda,
        )
        estado = _estado_al_aceptar(linea, decidido)
        _marcar(sesion, sesion_ia, propuesta, estado, responsable, ahora)
        fecha_de_la_tasa = (
            decidido.fecha if linea["fecha"] is None else date.fromisoformat(linea["fecha"])
        )
        aviso = aviso_de_tasa(sesion, linea["tasa_declarada"], fecha_de_la_tasa)
        sesion.commit()
    except BaseException:
        sesion.rollback()
        raise
    return Aceptada(ident, estado, aviso)


def rechazar_propuesta(
    sesion: Session, *, sesion_ia: int, propuesta: str, responsable: str, ahora: datetime
) -> str:
    """Marca la propuesta `rechazada` (con la misma guarda que aceptar) y confirma; no escribe en
    `mp_observacion`. Devuelve el estado."""
    try:
        _linea_pendiente(sesion, sesion_ia, propuesta)
        _marcar(sesion, sesion_ia, propuesta, RECHAZADA, responsable, ahora)
        sesion.commit()
    except BaseException:
        sesion.rollback()
        raise
    return RECHAZADA
