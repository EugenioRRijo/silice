"""Línea base por palabras clave de la capacidad B (C2, revisión de sentido; tarjeta E0-04).

Es el **competidor declarado** de la IA de B (protocolo de evaluación, §4.2, sistema (b)): un
conjunto de reglas razonable, escrito como lo escribiría un presupuestista, que se publica tal cual
en la tesis con su cobertura. No llama a ninguna IA ni a ninguna API.

**Las reglas** viven en `OFICIOS`, una fila por oficio (una sola decisión en un solo lugar). La
descripción de la partida se normaliza (minúsculas, sin tildes: `normalizar_texto` del núcleo) y
el PRIMER oficio cuya palabra aparezca decide; el orden importa («Demolición de friso» es
demolición, no friso; «Encofrado para losa de concreto» es encofrado). Con el oficio:

- `componente_faltante`: cada grupo de `requiere` necesita un componente cuya descripción tenga
  alguna de sus palabras («concreto» → «cemento» y «piedra»). Solo si la partida tiene hoja APU:
  sin APU no hay componentes que juzgar.
- `rendimiento_fuera_de_rango`: el rendimiento (unidad por día) cae fuera de `rango`, con los
  extremos dentro. Solo con hoja APU.
- `unidad_incorrecta`: la unidad normalizada («M2», «m²» → «m2») no está en `unidades`.

Y sin oficio:

- `partida_duplicada`: dos partidas con APU con la misma unidad, el mismo rendimiento y los mismos
  insumos con las mismas cantidades son la misma partida con otra redacción; se avisa la que viene
  después en el PRESUPUESTO, con la fila de la primera en la evidencia.

**La cobertura que se declara.** La búsqueda es por SUBCADENA del texto normalizado y gana el
primer oficio de `OFICIOS`: «Friso sobre bloque» se juzga como bloque y «Repintar» como pintura.
Una descripción sin la palabra de ningún oficio no se juzga por oficio («Vaciado de losa maciza»
no dice «concreto»). Los componentes también se buscan por subcadena, así que un insumo que nombra
el oficio tapa la falta del obligatorio («Pego para cerámica» basta para la cerámica).

**Por qué los oficios están dos veces.** La siembra tiene sus propias `PLANTILLAS`
(`banco_sentido.py`: redacciones, insumos y rendimientos típicos) y estas reglas tienen sus
`OFICIOS` (palabras, insumos exigidos y rangos). La duplicación es DELIBERADA: si las reglas
leyeran las plantillas de la siembra, la línea base acertaría por construcción y el oráculo dejaría
de ser independiente.

**Sobre el banco de desarrollo (`banco_sentido.py`) su detección es una COTA OPTIMISTA**: el mismo
autor escribió la siembra y estas reglas. La cifra que cuenta es la del banco sembrado a ciegas.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from aplicacion.cifras import texto_de_cifra
from core.verification.texto import normalizar_texto
from scripts.medicion_ia import Aviso, PartidaVista, TipoSentido

__all__ = ["OFICIOS", "OficioClave", "RevisorPorPalabrasClave", "oficio_de"]


@dataclass(frozen=True)
class OficioClave:
    """Las reglas de un oficio. Las palabras van normalizadas (minúsculas, sin tildes)."""

    nombre: str
    palabras: tuple[str, ...]
    requiere: tuple[tuple[str, ...], ...]
    unidades: frozenset[str]
    rango: tuple[Decimal, Decimal]


def _r(minimo: str, maximo: str) -> tuple[Decimal, Decimal]:
    return Decimal(minimo), Decimal(maximo)


#: Las reglas declaradas, en el orden en que se prueban. Rangos en unidad de la partida por día de
#: cuadrilla, amplios a propósito (de la mitad al doble o el triple de un rendimiento corriente):
#: la regla avisa lo absurdo, no lo discutible.
OFICIOS: tuple[OficioClave, ...] = (
    OficioClave(
        "demolicion", ("demolicion", "demoler"), (), frozenset({"m2", "m3"}), _r("8", "60")
    ),
    OficioClave(
        "excavacion",
        ("excavacion a maquina", "excavacion mecanica"),
        (("retroexcavadora", "excavadora"),),
        frozenset({"m3"}),
        _r("50", "300"),
    ),
    OficioClave(
        "acero",
        ("acero de refuerzo", "cabilla"),
        (("cabilla", "acero"),),
        frozenset({"kg"}),
        _r("100", "600"),
    ),
    OficioClave(
        "encofrado",
        ("encofrado",),
        (("madera", "tabla", "formaleta"),),
        frozenset({"m2"}),
        _r("5", "30"),
    ),
    OficioClave(
        "concreto",
        ("concreto", "hormigon"),
        (("cemento",), ("piedra", "grava")),
        frozenset({"m3"}),
        _r("2", "15"),
    ),
    OficioClave(
        "pintura", ("pintura", "pintar"), (("pintura",),), frozenset({"m2"}), _r("15", "120")
    ),
    OficioClave(
        "ceramica",
        ("ceramica", "porcelanato"),
        (("ceramica", "porcelanato"),),
        frozenset({"m2"}),
        _r("3", "20"),
    ),
    OficioClave("bloque", ("bloque",), (("bloque",),), frozenset({"m2"}), _r("4", "20")),
    OficioClave(
        "friso", ("friso", "frisado"), (("cemento",), ("arena",)), frozenset({"m2"}), _r("4", "30")
    ),
)

_UNIDAD = str.maketrans({"²": "2", "³": "3"})


def oficio_de(descripcion: str) -> OficioClave | None:
    """El primer oficio de `OFICIOS` cuya palabra aparece en la descripción, o `None`."""
    texto = normalizar_texto(descripcion)
    return next((o for o in OFICIOS if any(p in texto for p in o.palabras)), None)


def _unidad(texto: str) -> str:
    return normalizar_texto(texto.translate(_UNIDAD)).replace(" ", "")


def _faltantes(p: PartidaVista, o: OficioClave) -> list[Aviso]:
    insumos = [normalizar_texto(c.descripcion) for c in p.componentes]
    faltan = [g for g in o.requiere if not any(w in i for w in g for i in insumos)]
    if not faltan:
        return []
    que = " ni ".join(f"«{' o '.join(g)}»" for g in faltan)
    return [
        Aviso(
            p.fila,
            TipoSentido.COMPONENTE_FALTANTE,
            f"la partida es de {o.nombre} y ningún componente dice {que}",
            (p.celdas["descripcion"],),
        )
    ]


def _rendimiento(p: PartidaVista, o: OficioClave) -> list[Aviso]:
    minimo, maximo = o.rango
    if p.rendimiento is None or minimo <= p.rendimiento <= maximo:
        return []
    return [
        Aviso(
            p.fila,
            TipoSentido.RENDIMIENTO_FUERA_DE_RANGO,
            f"rendimiento {texto_de_cifra(p.rendimiento)} {p.unidad}/día fuera del rango de "
            f"{o.nombre}: de {texto_de_cifra(minimo)} a {texto_de_cifra(maximo)}",
            (p.celdas["rendimiento"],),
        )
    ]


def _unidad_ajena(p: PartidaVista, o: OficioClave) -> list[Aviso]:
    if _unidad(p.unidad) in o.unidades:
        return []
    return [
        Aviso(
            p.fila,
            TipoSentido.UNIDAD_INCORRECTA,
            f"unidad «{p.unidad}» en una partida de {o.nombre} (se espera "
            f"{' o '.join(sorted(o.unidades))})",
            (p.celdas["unidad"],),
        )
    ]


def _firma(p: PartidaVista) -> tuple:
    return (
        _unidad(p.unidad),
        p.rendimiento,
        frozenset(Counter((c.codigo, c.cantidad) for c in p.componentes).items()),
    )


def _duplicadas(partidas: Sequence[PartidaVista]) -> list[Aviso]:
    primera: dict[tuple, PartidaVista] = {}
    avisos = []
    for p in sorted(partidas, key=lambda x: x.fila):
        if p.hoja is None or not p.componentes:
            continue
        firma = _firma(p)
        if (original := primera.setdefault(firma, p)) is not p:
            avisos.append(
                Aviso(
                    p.fila,
                    TipoSentido.PARTIDA_DUPLICADA,
                    f"mismos insumos, cantidades, unidad y rendimiento que la fila {original.fila} "
                    f"(«{original.descripcion}»)",
                    (p.celdas["descripcion"], original.celdas["descripcion"]),
                )
            )
    return avisos


class RevisorPorPalabrasClave:
    """El revisor «palabras_clave»: cumple `scripts.medicion_ia.Revisor`."""

    nombre = "palabras_clave"

    def revisar(self, partidas: Sequence[PartidaVista]) -> list[Aviso]:
        avisos: list[Aviso] = []
        for p in partidas:
            if (o := oficio_de(p.descripcion)) is None:
                continue
            if p.hoja is not None:
                avisos += _faltantes(p, o) + _rendimiento(p, o)
            avisos += _unidad_ajena(p, o)
        return avisos + _duplicadas(partidas)
