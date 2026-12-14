"""La vista de cada partida de un libro leído (especificación de B, §3.2): lo que recibe el revisor
de sentido, sin precios, cada dato con su celda `HOJA!REF`.

Una sola traducción del libro a la vista: la usan el servicio de B y el banco de desarrollo
(`scripts/medicion_ia/banco_sentido.py`). El libro se lee antes con el único lector
(`adapters.hoja_empresa.lector.leer_libro`). La `Portada` y los `ParametrosLibro` nunca entran, y
el `precio` de cada línea del APU no se copia (`Componente` no tiene ese campo).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
from decimal import Decimal
from typing import Final

from adapters.hoja_empresa.modelo import LibroLeido, Rotulo
from adapters.hoja_empresa.perfil import cargar_perfil
from aplicacion.cifras import tapar_cifras
from asistente.cotizaciones.envio import NombresConocidos, sin_nombres_conocidos
from asistente.privacidad import contiene_secreto
from asistente.sentido.contrato import Componente, PartidaVista

__all__ = ["TAPA_DE_PRECIO", "LibroConSecreto", "vista_de_libro", "vista_saneada"]

#: Lo que queda en un texto en lugar de una cifra igual a un precio del libro.
TAPA_DE_PRECIO: Final = "<cifra>"
#: Los rótulos de un APU que no son dinero: no se tapan.
_SIN_DINERO: Final = frozenset({Rotulo.REND, Rotulo.ESC})


class LibroConSecreto(ValueError):  # noqa: N818 (nombre de dominio)
    """Un texto del libro trae algo que parece una clave: no se envía nada (como A, §3.10)."""


def vista_de_libro(leido: LibroLeido) -> tuple[PartidaVista, ...]:
    """La vista de cada partida del PRESUPUESTO de `leido`, en su orden (sin precios)."""
    perfil = cargar_perfil(leido.perfil)
    hoja_p = perfil.hoja("PRESUPUESTO")
    col = perfil.columnas_presupuesto
    vista = []
    for p in leido.partidas:
        apu = leido.apu(p.hoja_apu) if p.hoja_apu else None
        celdas = {
            "descripcion": f"{hoja_p}!{col['descripcion']}{p.fila}",
            "unidad": f"{hoja_p}!{col['unidad']}{p.fila}",
        }
        if apu is not None:
            celdas["rendimiento"] = str(apu.rotulos[Rotulo.REND])
        vista.append(
            PartidaVista(
                fila=p.fila,
                descripcion=p.descripcion,
                unidad=p.unidad,
                hoja=None if apu is None else apu.hoja,
                rendimiento=None if apu is None else apu.rendimiento,
                componentes=()
                if apu is None
                else tuple(
                    Componente(
                        ln.codigo, ln.descripcion, ln.unidad, ln.cantidad, str(ln.celda_cantidad)
                    )
                    for ln in apu.lineas
                ),
                celdas=celdas,
            )
        )
    return tuple(vista)


def vista_saneada(leido: LibroLeido, nombres: NombresConocidos) -> tuple[PartidaVista, ...]:
    """La vista que se envía al modelo (revisión de seguridad, H3): la de `vista_de_libro` con cada
    texto (descripciones y unidades de partidas e insumos) sin nombres ni precios.

    - Si un texto trae algo que parece una clave (`privacidad.contiene_secreto`), `LibroConSecreto`
      y no se envía nada.
    - Los `nombres` conocidos y los de la PORTADA (cliente y contratista como empresa; obra y
      ubicación como obra) se reemplazan con `sin_nombres_conocidos`, el reemplazo de A.
    - Toda cifra suelta igual a un precio del libro (insumos, líneas de APU, sus subtotales y los
      totales) se tapa con `TAPA_DE_PRECIO`.

    El validador compara contra esta misma vista: «lo citado» es lo que vio el modelo. Las celdas
    (`HOJA!REF`) no cambian, para que cada aviso siga llevando a su celda.
    """
    vista = vista_de_libro(leido)
    if any(contiene_secreto(texto) for p in vista for texto in _textos(p)):
        raise LibroConSecreto("un texto del libro trae algo que parece una clave")
    portada = leido.portada
    todos = NombresConocidos(
        empresa=(*nombres.empresa, portada.cliente, portada.contratista),
        obras=(*nombres.obras, portada.obra, portada.ubicacion),
        usuarios=nombres.usuarios,
    )
    precios = {p for p in _precios(leido) if p}

    def limpio(texto: str) -> str:
        sin_nombres = sin_nombres_conocidos(texto, todos)
        return tapar_cifras(sin_nombres, precios, con_punto_decimal=True, tapa=TAPA_DE_PRECIO)

    return tuple(
        replace(
            p,
            descripcion=limpio(p.descripcion),
            unidad=limpio(p.unidad),
            componentes=tuple(
                replace(c, descripcion=limpio(c.descripcion), unidad=limpio(c.unidad))
                for c in p.componentes
            ),
        )
        for p in vista
    )


def _textos(partida: PartidaVista) -> Iterable[str]:
    yield partida.descripcion
    yield partida.unidad
    yield from partida.celdas.values()
    for c in partida.componentes:
        yield from (c.codigo, c.descripcion, c.unidad, c.celda)


def _precios(leido: LibroLeido) -> Iterable[Decimal]:
    yield from (i.precio for i in leido.insumos)
    for apu in leido.apus:
        yield from (linea.precio for linea in apu.lineas)
        yield from (valor for rotulo, valor in apu.guardados.items() if rotulo not in _SIN_DINERO)
    yield from leido.totales.values()
