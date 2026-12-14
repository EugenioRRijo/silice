"""La vista de cada partida de un libro leído (especificación de B, §3.2): lo que recibe el revisor
de sentido, sin precios, cada dato con su celda `HOJA!REF`.

Una sola traducción del libro a la vista: la usan el servicio de B y el banco de desarrollo
(`scripts/medicion_ia/banco_sentido.py`). El libro se lee antes con el único lector
(`adapters.hoja_empresa.lector.leer_libro`). La `Portada` y los `ParametrosLibro` nunca entran, y
el `precio` de cada línea del APU no se copia (`Componente` no tiene ese campo).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Iterable
from dataclasses import replace
from decimal import ROUND_HALF_UP, Decimal
from typing import Final

from adapters.hoja_empresa.modelo import LibroLeido, Rotulo
from adapters.hoja_empresa.perfil import cargar_perfil
from aplicacion.cifras import tapar_cifras
from asistente.cotizaciones.envio import NombresConocidos, sin_nombres_conocidos
from asistente.cotizaciones.monedas import es_marca
from asistente.privacidad import contiene_secreto
from asistente.sentido.contrato import Componente, PartidaVista

__all__ = ["TAPA_DE_PRECIO", "LibroConSecreto", "vista_de_libro", "vista_saneada"]

#: Lo que queda en un texto en lugar de una cifra igual a un precio del libro.
TAPA_DE_PRECIO: Final = "<cifra>"
#: Los rótulos de un APU que no son dinero: no se tapan.
_SIN_DINERO: Final = frozenset({Rotulo.REND, Rotulo.ESC})
_CENTIMO: Final = Decimal("0.01")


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
    """La vista que se envía al modelo (revisión de seguridad, H3, H11 a H13): la de
    `vista_de_libro` con cada texto (descripciones y unidades de partidas e insumos) normalizado,
    sin nombres y sin precios.

    1. Cada texto se normaliza primero (H11): sin caracteres de control ni de formato (U+200B no
       parte una clave, un nombre ni un precio) y en NFKC (una tilde descompuesta, «１０»).
    2. Si un texto trae algo que parece una clave (`privacidad.contiene_secreto`), crudo o
       normalizado, `LibroConSecreto` y no se envía nada.
    3. Los `nombres` conocidos y los de la PORTADA (cliente y contratista como empresa; obra y
       ubicación como obra) se reemplazan con `sin_nombres_conocidos`, el reemplazo de A.
    4. Se tapa con `TAPA_DE_PRECIO` cada cifra igual a un precio del libro (`_precios`, con su
       redondeo a dos decimales) que va junto a una marca de moneda («Bs.30», «USD10», «15USD»,
       «$ 30») o que lleva decimales («14,49»). Un entero suelto sin moneda («15 cm», «4 pulgadas»)
       y una cifra pegada a una letra que no es moneda («m3») no se tapan: decisión del orquestador
       del 2026-12-14 (H13).

    El validador compara contra esta misma vista: «lo citado» es lo que vio el modelo. Las celdas
    (`HOJA!REF`) no cambian, para que cada aviso siga llevando a su celda.
    """
    vista = vista_de_libro(leido)
    textos = [texto for p in vista for texto in _textos(p)]
    if any(contiene_secreto(t) or contiene_secreto(_normal(t)) for t in textos):
        raise LibroConSecreto("un texto del libro trae algo que parece una clave")
    portada = leido.portada
    todos = NombresConocidos(
        empresa=tuple(_normal(n) for n in (*nombres.empresa, portada.cliente, portada.contratista)),
        obras=tuple(_normal(n) for n in (*nombres.obras, portada.obra, portada.ubicacion)),
        usuarios=tuple(_normal(n) for n in nombres.usuarios),
    )
    debe_tapar = _tapa_de_precio(frozenset(_precios(leido)))

    def limpio(texto: str) -> str:
        sin_nombres = sin_nombres_conocidos(_normal(texto), todos)
        return tapar_cifras(sin_nombres, debe_tapar, con_punto_decimal=True, tapa=TAPA_DE_PRECIO)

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


def _normal(texto: str) -> str:
    """Sin caracteres de control ni de formato (`Cc`, `Cf`) y en NFKC (H11)."""
    visible = "".join(c for c in texto if unicodedata.category(c) not in ("Cc", "Cf"))
    return unicodedata.normalize("NFKC", visible)


#: La palabra (o la marca) justo antes y justo después de una cifra, para ver si es una moneda.
_PALABRA_ANTES: Final = re.compile(r"([^\W\d_]+\.?|[$€])\s*$")
_PALABRA_DESPUES: Final = re.compile(r"^\s*([^\W\d_]+|[$€])")


def _tapa_de_precio(precios: frozenset[Decimal]) -> Callable[[str, Decimal, str, str], bool]:
    """La regla de la tapa (H12 y H13) para `tapar_cifras`."""

    def debe_tapar(candidato: str, valor: Decimal, antes: str, despues: str) -> bool:
        if valor not in precios:
            return False
        previa, siguiente = _PALABRA_ANTES.search(antes), _PALABRA_DESPUES.match(despues)
        if any(m is not None and es_marca(m.group(1)) for m in (previa, siguiente)):
            return True
        pegada = antes[-1:].isalpha() or despues[:1].isalpha() or antes[-1:] == "."
        con_decimales = "," in candidato or valor != valor.to_integral_value()
        return con_decimales and not pegada

    return debe_tapar


def _textos(partida: PartidaVista) -> Iterable[str]:
    yield partida.descripcion
    yield partida.unidad
    yield from partida.celdas.values()
    for c in partida.componentes:
        yield from (c.codigo, c.descripcion, c.unidad, c.celda)


def _precios(leido: LibroLeido) -> Iterable[Decimal]:
    """Los montos del libro (H12): insumos, líneas y subtotales de cada APU, lo guardado en cada
    partida del PRESUPUESTO (también las que no tienen APU) y los totales; cada uno, también
    redondeado a dos decimales con HALF_UP, como lo muestra el libro («14,486725» se ve «14,49»)."""
    montos = [i.precio for i in leido.insumos]
    for apu in leido.apus:
        montos += [linea.precio for linea in apu.lineas]
        montos += [valor for rotulo, valor in apu.guardados.items() if rotulo not in _SIN_DINERO]
    for partida in leido.partidas:
        montos += list(partida.guardados.values())
    montos += list(leido.totales.values())
    for monto in montos:
        if monto:
            yield monto
            yield monto.quantize(_CENTIMO, rounding=ROUND_HALF_UP)
