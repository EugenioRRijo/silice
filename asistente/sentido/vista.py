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
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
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
#: Hasta cuántos decimales se redondea cada monto (H16).
_DECIMALES: Final = 4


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

    1. Cada texto se normaliza primero (H11, H15 y H16, `_normal`): sin caracteres de control, de
       formato ni invisibles por omisión (U+200B, U+FE0F o U+3164 no parten una clave, un nombre
       ni un precio), en NFKC (una tilde descompuesta, «１０»), con las cifras de otros sistemas en
       ASCII («١٠» es 10) y con los grupos de miles separados por un blanco, un apóstrofo o un
       guion bajo juntados («4 358,21» es 4358,21).
    2. Si un texto trae algo que parece una clave (`privacidad.contiene_secreto`), crudo o
       normalizado, `LibroConSecreto` y no se envía nada.
    3. Los `nombres` conocidos y los de la PORTADA (cliente y contratista como empresa; obra y
       ubicación como obra) se reemplazan con `sin_nombres_conocidos`, el reemplazo de A; después,
       sobre un esqueleto sin separadores ni puntuación («Condominio-Ejemplo», «CondominioEjemplo»;
       H15), y por último cada palabra propia de un nombre de empresa o de persona (5 letras o más
       y fuera de `_PALABRAS_COMUNES`; decisión del 2026-12-14).
    4. Se tapa con `TAPA_DE_PRECIO` cada cifra igual a un precio del libro (`_precios`, con sus
       redondeos HALF_UP a 0, 1, 2, 3 y 4 decimales; H16) que va junto a una marca de moneda
       (`_es_moneda`: las de A y VES, VEF, Bs.D, BsS, EUR, €, U$S…; «Bs.S 30», «USD10», «15USD»)
       o que lleva decimales («14,49»). Una cifra escrita con miles a la anglosajona («USD 1,738»)
       se compara también como 1738. Un entero suelto sin moneda («15 cm», «4 pulgadas»)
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
    esqueletos = _esqueletos(todos)
    debe_tapar = _tapa_de_precio(frozenset(_precios(leido)))

    def limpio(texto: str) -> str:
        sin_nombres = _sin_esqueletos(sin_nombres_conocidos(_normal(texto), todos), esqueletos)
        return tapar_cifras(sin_nombres, debe_tapar, con_punto_decimal=True, tapa=TAPA_DE_PRECIO)

    return tuple(
        replace(
            p,
            descripcion=limpio(p.descripcion),
            unidad=limpio(p.unidad),
            componentes=tuple(
                replace(
                    c,
                    codigo=limpio(c.codigo),
                    descripcion=limpio(c.descripcion),
                    unidad=limpio(c.unidad),
                )
                for c in p.componentes
            ),
        )
        for p in vista
    )


#: Invisibles por omisión que no son `Cf` (H15): el grafema combinante (U+034F), los rellenos
#: hangul, los separadores de vocales jemer y mongoles y los selectores de variación.
_INVISIBLES: Final = frozenset(
    {0x034F, 0x115F, 0x1160, 0x17B4, 0x17B5, 0x3164, 0xFFA0}
    | set(range(0x180B, 0x1810))
    | set(range(0xFE00, 0xFE10))
    | set(range(0xE0100, 0xE01F0))
)
#: Unos miles separados por un blanco, un apóstrofo o un guion bajo, ya en NFKC (NBSP y U+202F
#: son un espacio): «4 358,21», «4'358,21», «4_358,21» (H16). Se escriben con punto, la regla de
#: la casa («4.358,21»), para que el separador se siga viendo (ampliación de H13).
_MILES_SEPARADOS: Final = re.compile(r"(?<=\d)[ '_](?=\d{3}(?!\d))")


def _normal(texto: str) -> str:
    """Lo que se compara y lo que se envía (H11, H15 y H16): sin `Cc`, `Cf` ni `_INVISIBLES`, en
    NFKC, con cada cifra decimal de Unicode en ASCII y con los miles separados juntados."""
    visible = "".join(
        c
        for c in texto
        if unicodedata.category(c) not in ("Cc", "Cf") and ord(c) not in _INVISIBLES
    )
    nfkc = unicodedata.normalize("NFKC", visible)
    ascii_ = "".join(
        str(unicodedata.decimal(c)) if c.isdecimal() and not c.isascii() else c for c in nfkc
    )
    return _MILES_SEPARADOS.sub(".", ascii_)


# --- los nombres sobre un esqueleto (H15) -------------------------------------------------------

#: Palabras de un nombre de empresa que son de uso común y no la identifican: no se tapan solas.
_PALABRAS_COMUNES: Final = frozenset(
    """asociados caracas comercial comerciales compania condominio conjunto consorcio
    construcciones constructor constructora corporacion desarrollos edificio empresa empresas
    grupo industrial industrias ingenieria ingenieros inversiones proyectos residencias servicios
    sociedad urbanizacion venezuela""".split()
)
#: Un nombre entero se busca en el esqueleto si tiene al menos esto (letras y cifras): «Ana» no.
_ESQUELETO_MINIMO: Final = 6
#: Una palabra propia de un nombre de empresa o de persona se tapa sola desde estas letras.
_PALABRA_MINIMA: Final = 5
_MARCAS: Final = (("<empresa>", "empresa"), ("<obra>", "obras"), ("<usuario>", "usuarios"))


def _plegada(caracter: str) -> str:
    return unicodedata.normalize("NFD", caracter)[0].lower()


def _esqueleto(texto: str) -> str:
    return "".join(_plegada(c) for c in texto if c.isalnum())


def _esqueletos(nombres: NombresConocidos) -> tuple[tuple[str, str], ...]:
    """(esqueleto, marca) de cada nombre entero y de cada palabra propia de una empresa o de una
    persona, los más largos primero."""
    pares: dict[str, str] = {}
    for marca, grupo in _MARCAS:
        for nombre in getattr(nombres, grupo):
            esqueleto = _esqueleto(nombre)
            if len(esqueleto) >= _ESQUELETO_MINIMO:
                pares.setdefault(esqueleto, marca)
            if grupo == "obras":
                continue
            for palabra in re.findall(r"[^\W_]+", nombre):
                propia = _esqueleto(palabra)
                if len(propia) >= _PALABRA_MINIMA and propia not in _PALABRAS_COMUNES:
                    pares.setdefault(propia, marca)
    return tuple(sorted(pares.items(), key=lambda par: -len(par[0])))


def _sin_esqueletos(texto: str, esqueletos: tuple[tuple[str, str], ...]) -> str:
    """`texto` con cada tramo cuyo esqueleto es el de un nombre reemplazado por su marca. El tramo
    tiene que empezar y acabar en un borde de palabra: «Ana» no se tapa dentro de «ventana»."""
    for esqueleto, marca in esqueletos:
        posiciones = [i for i, c in enumerate(texto) if c.isalnum()]
        plano = "".join(_plegada(texto[i]) for i in posiciones)
        tramos: list[tuple[int, int]] = []
        desde = plano.find(esqueleto)
        while desde >= 0:
            inicio, fin = posiciones[desde], posiciones[desde + len(esqueleto) - 1] + 1
            borde_antes = inicio == 0 or not texto[inicio - 1].isalnum()
            borde_despues = fin == len(texto) or not texto[fin].isalnum()
            if borde_antes and borde_despues:
                tramos.append((inicio, fin))
            desde = plano.find(esqueleto, desde + len(esqueleto))
        for inicio, fin in reversed(tramos):
            texto = texto[:inicio] + marca + texto[fin:]
    return texto


# --- los precios (H12, H13, H15, H16 y H21) ------------------------------------------------------

#: Monedas que B reconoce además de las de A (capa 4 de A, sin tocar): la tabla de A no las trae.
_MONEDAS_DE_B: Final = frozenset(
    _esqueleto(m) for m in ("VES", "VEF", "Bs.D", "BsD", "BsS", "Bs.F", "BsF", "EUR", "€", "U$S")
) | {"€"}
#: La palabra (o la marca) justo antes y justo después de una cifra: con un punto o un «$»
#: interno («Bs.S», «U$S») y hasta dos signos sueltos entre ella y la cifra («Bs٫ 120»).
_PALABRA_ANTES: Final = re.compile(r"([^\W\d_]+(?:[.$][^\W\d_]*)*|[$€])[^\w\s]{0,2}\s*$")
_PALABRA_DESPUES: Final = re.compile(r"^\s*([^\W\d_]+(?:[.$][^\W\d_]*)*|[$€])")
_MILES_ANGLO: Final = re.compile(r"\d{1,3}(?:,\d{3})+")


def _es_moneda(palabra: str) -> bool:
    return es_marca(palabra) or palabra in _MONEDAS_DE_B or _esqueleto(palabra) in _MONEDAS_DE_B


def _tapa_de_precio(precios: frozenset[Decimal]) -> Callable[[str, Decimal, str, str], bool]:
    """La regla de la tapa (H12, H13, H15 y H16) para `tapar_cifras`."""

    def debe_tapar(candidato: str, valor: Decimal, antes: str, despues: str) -> bool:
        valores = {valor}
        if _MILES_ANGLO.fullmatch(candidato):
            valores.add(Decimal(candidato.replace(",", "")))
        if not valores & precios:
            return False
        previa, siguiente = _PALABRA_ANTES.search(antes), _PALABRA_DESPUES.match(despues)
        if any(m is not None and _es_moneda(m.group(1)) for m in (previa, siguiente)):
            return True
        # Una cifra con decimales se tapa aunque vaya pegada («14,49c/u»), y un entero escrito con
        # separador de miles también («4.358», «1,738»; ampliación de H13 del 2026-12-14). Un entero
        # sin separador, solo junto a una moneda (H13): «15 cm», «4 pulgadas» y «m3» quedan.
        return "," in candidato or "." in candidato or valor != valor.to_integral_value()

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
    redondeado con HALF_UP como lo puede mostrar el libro (`_redondeos`: «14,486725» se ve «14,49»
    o «14,5»)."""
    montos = [i.precio for i in leido.insumos]
    for apu in leido.apus:
        montos += [linea.precio for linea in apu.lineas]
        montos += [valor for rotulo, valor in apu.guardados.items() if rotulo not in _SIN_DINERO]
    for partida in leido.partidas:
        montos += list(partida.guardados.values())
    montos += list(leido.totales.values())
    for monto in montos:
        if monto and monto.is_finite():
            yield monto
            yield from _redondeos(monto)


def _redondeos(monto: Decimal) -> Iterable[Decimal]:
    """`monto` redondeado HALF_UP a 0, 1, 2, 3 y 4 decimales, como lo puede mostrar el libro (H16).
    Con la precisión que haga falta (H21: un precio de 1E+30 no rompe la vista)."""
    with localcontext() as contexto:
        contexto.prec = max(28, monto.adjusted() + _DECIMALES + 2)
        for decimales in range(_DECIMALES + 1):
            try:
                yield monto.quantize(Decimal(1).scaleb(-decimales), rounding=ROUND_HALF_UP)
            except InvalidOperation:  # pragma: no cover (con la precisión de arriba no ocurre)
                continue
