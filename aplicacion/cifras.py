"""Las cifras que teclea la persona: coma para los decimales, punto para los miles.

Regla de producto de Eugenio (2026-10-25): «la coma para decimales y el punto para las decenas y
centenas (miles), para que no haya equivocaciones». Resuelve la decisión D-8 de la Hoja
(`docs/especificaciones/2026-10-19-hoja-react-design.md`) y el riesgo de Componer, que leía «1.000»
como uno (un precio mil veces menor).

Es el ÚNICO intérprete de lo que se escribe en un campo de cifra de la interfaz (Componer y la Hoja
lo llaman al recibir; `docs/bitacora/2026-10-25-coma-decimal-punto-miles.md` tiene el inventario).
Las pantallas cuyo contrato de API ya es un decimal con punto convierten en el navegador con
`frontend-desktop/src/indicadores/cifraEscrita.ts`, que cumple la misma tabla de oráculos
(`tests/fixtures/cifras_escritas.json`). Los archivos internos, los CSV de terceros, el `.silice` y
el contrato de la API siguen con el punto decimal: esto es solo para lo que la persona teclea.

Qué se acepta (después de quitar los blancos de los extremos):

- un signo menos opcional, pegado a la cifra («-0,5»); el «+» no;
- la parte entera sin separadores («1234») o agrupada de tres en tres con punto, sin cero a la
  izquierda del primer grupo («1.234», «12.345.678»);
- una parte decimal opcional tras UNA coma, con al menos una cifra («2,5», «0,005»).

Todo lo demás se rechaza con un mensaje llano, sin adivinar: «2.5» y «1.23» (decimal anglosajón),
«1,234.5», «1.2345», «0.123» (¿cero coma ciento veintitrés o ciento veintitrés?), «1,2,3», los
espacios entre las cifras (también «1 234»: el espacio de miles NO se acepta, para no confundirlo
con dos cifras pegadas), «,5», «5,», NaN, Infinity, exponentes («1e3»), «1_000» y las cifras que no
son 0-9 ASCII. Nunca pasa por coma flotante; el cero negativo se lee como cero.

Hay una segunda regla, la del contrato de la API (`decimal_de_maquina`): el decimal con punto y sin
separador de miles que escriben el navegador (`leerCifra`) y los clientes de la API. Las dos reglas
viven aquí, y ningún otro módulo de producción repite ninguna de las dos.

Y una tercera, que se apoya en las dos: `cifra_citada`, la cifra dentro de un texto citado (una
cotización, la respuesta de la IA), con sus oráculos en `tests/fixtures/cifras_citadas.json`.
`cifras_en` rastrea las cifras de un texto libre y lee cada una con `cifra_citada`;
`cifras_ilegibles_en` (estricta) y `cifras_sueltas_en`, con el mismo rastreo, dan lo que parece
cifra y la regla no lee.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Iterator
from decimal import Decimal
from typing import Final

__all__ = [
    "AYUDA_CIFRAS",
    "BLANCOS",
    "BandaIlegible",
    "MENSAJE_CIFRA",
    "MENSAJE_CIFRA_VACIA",
    "CifraInvalida",
    "MENSAJE_DECIMAL_DE_MAQUINA",
    "PUNTO_DECIMAL_EN_COTIZACIONES",
    "cifra_citada",
    "cifra_escrita",
    "cifras_en",
    "cifras_ilegibles_en",
    "cifras_sueltas_en",
    "decimal_de_maquina",
    "entero_con_miles",
    "leer_banda",
    "precision_para",
    "tapar_cifras",
    "texto_de_cifra",
]

#: Lo que se responde a una cifra mal escrita: la regla con sus dos ejemplos.
MENSAJE_CIFRA = (
    "Use la coma para los decimales: por ejemplo 2,5. El punto separa los miles: 1.234,56."
)
#: Lo que se responde a un campo de cifra vacío (quien llama decide si vacío vale cero).
MENSAJE_CIFRA_VACIA = f"Escriba un número. {MENSAJE_CIFRA}"
#: Lo que se recorta en los bordes, y nada más: el mismo conjunto en el navegador
#: (`cifraEscrita.ts`). `str.strip()` y `String.trim()` recortan conjuntos distintos (el BOM, NEL).
BLANCOS = " \t\n\r\x0b\x0c\xa0\x85\ufeff"
#: El texto de ayuda junto a los campos de cifra.
AYUDA_CIFRAS = "Escriba los decimales con coma: 2,5; el punto separa los miles: 1.234,56."

# `[0-9]` y no `\d`: en Python `\d` también acepta cifras arábigas o de ancho completo.
_CIFRA = re.compile(r"(-?)([0-9]+|[1-9][0-9]{0,2}(?:\.[0-9]{3})+)(?:,([0-9]+))?")
#: El decimal del contrato de la API: punto decimal, sin miles, sin exponente ni signo «+».
_DECIMAL_DE_MAQUINA = re.compile(r"-?[0-9]+(?:\.[0-9]+)?")
#: Miles con coma y decimales con punto, las dos cosas a la vez: «1,250.00» no tiene otra lectura.
_ANGLOSAJONA = re.compile(r"-?[0-9]{1,3}(?:,[0-9]{3})+\.[0-9]+")
#: Dónde hay una cifra en un texto libre (el rastreo de `cifras_en`, no la regla): cifras con sus
#: puntos y comas internos, que acaba en cifra. No empieza tras una cifra ni tras una coma («,5»
#: no es cinco); tras un punto, solo si ese punto va pegado a una letra, como el de «Bs.250»:
#: «$.5» (medio dólar) y «.5» no dan 5. `[^\W\d_]` es cualquier letra, también «Ñ» o «é».
_CANDIDATO = re.compile(r"(?<![0-9,])(?<!(?<![^\W\d_])\.)-?[0-9](?:[0-9.,]*[0-9])?")
#: Falso por la pregunta P6 (a) de la especificación de la capacidad A, decidida el 2026-12-02. Es
#: el único lugar donde se decide si la capacidad A (cotizaciones) acepta la vía del punto: la
#: capacidad A pasa siempre esta constante a `cifra_citada`, nunca un literal.
PUNTO_DECIMAL_EN_COTIZACIONES: Final[bool] = False
#: Lo que se responde a un decimal de máquina mal escrito.
MENSAJE_DECIMAL_DE_MAQUINA = (
    "Escriba un número decimal con punto, sin separador de miles: por ejemplo 1234.5."
)


class CifraInvalida(ValueError):  # noqa: N818 (identificadores en español, NORMAS.md §3)
    """El texto no es una cifra escrita con la regla; el mensaje es el que ve la persona."""


def cifra_escrita(texto: str) -> Decimal:
    """El `Decimal` exacto de una cifra tecleada con coma decimal y punto de miles.

    `CifraInvalida` (un `ValueError`) con `MENSAJE_CIFRA_VACIA` si el campo está en blanco y con
    `MENSAJE_CIFRA` si no sigue la regla. El mensaje no repite lo escrito: quien llama añade el
    lugar (la tabla, la fila, el campo) y, si quiere, el texto.
    """
    limpio = texto.strip(BLANCOS)
    if not limpio:
        raise CifraInvalida(MENSAJE_CIFRA_VACIA)
    partes = _CIFRA.fullmatch(limpio)
    if partes is None:
        raise CifraInvalida(MENSAJE_CIFRA)
    signo, entera, decimales = partes.groups()
    valor = Decimal(f"{signo}{entera.replace('.', '')}" + (f".{decimales}" if decimales else ""))
    return valor.copy_abs() if valor.is_zero() else valor


def decimal_de_maquina(texto: str) -> Decimal:
    """El `Decimal` exacto de un decimal del contrato de la API: «1234.5», «-0.5», «12».

    `CifraInvalida` con `MENSAJE_DECIMAL_DE_MAQUINA` si, sin los blancos de los extremos, no es un
    signo menos opcional, cifras 0-9 y una parte decimal opcional tras un punto: rechaza «1e3»,
    «1_000», «+5», «1,5», «.5», «5.», NaN e Infinity, que `Decimal(texto)` aceptaría. El cero
    negativo se lee como cero, igual que en `cifra_escrita`.
    """
    limpio = texto.strip(BLANCOS)
    if _DECIMAL_DE_MAQUINA.fullmatch(limpio) is None:
        raise CifraInvalida(MENSAJE_DECIMAL_DE_MAQUINA)
    valor = Decimal(limpio)
    return valor.copy_abs() if valor.is_zero() else valor


def cifra_citada(texto: str, *, con_punto_decimal: bool) -> Decimal:
    """El `Decimal` de una cifra dentro de un texto citado: la regla única (ADR 16).

    Primero `cifra_escrita` («1.200» es 1200, «1,234» es 1,234); si no cumple, la forma anglosajona
    inequívoca, miles con coma y decimales con punto («1,250.00» es 1250.00; P6 b de la
    especificación de la capacidad A); y solo con `con_punto_decimal`, `decimal_de_maquina` («7.5»
    es 7,5). El parámetro no tiene valor por omisión: cada llamada declara si acepta la vía del
    punto. `CifraInvalida` si ninguna regla la acepta.
    """
    try:
        return cifra_escrita(texto)
    except CifraInvalida:
        pass
    limpio = texto.strip(BLANCOS)
    if _ANGLOSAJONA.fullmatch(limpio) is not None:
        valor = Decimal(limpio.replace(",", ""))
        return valor.copy_abs() if valor.is_zero() else valor
    if con_punto_decimal:
        return decimal_de_maquina(texto)
    raise CifraInvalida(MENSAJE_CIFRA)


def cifras_en(texto: str, *, con_punto_decimal: bool) -> tuple[Decimal, ...]:
    """Las cifras de un texto libre citado, en el orden del texto (§3.6 de la especificación de la
    capacidad A): «25 sacos a 12,5» da (25, 12,5).

    El rastreo solo encuentra los candidatos: cada tramo de cifras con sus puntos y comas internos,
    limitado por algo que no es cifra, punto ni coma (o por el punto de una abreviatura, «Bs.250»);
    un punto o una coma final, como el de una frase, no entra. Cada candidato se lee con
    `cifra_citada` (no hay otra gramática), con `con_punto_decimal` tal cual; el que la regla no
    acepta («1.2345» sin la vía del punto) no aporta número ni da error. Un candidato repetido sale
    tantas veces como aparece.
    """
    lecturas = (_lectura(c, con_punto_decimal) for c in _CANDIDATO.findall(texto))
    return tuple(valor for valor in lecturas if valor is not None)


def cifras_ilegibles_en(texto: str, *, con_punto_decimal: bool) -> tuple[str, ...]:
    """Lo que en un texto libre parece cifra y `cifras_en` no lee, en el orden del texto: la regla
    estricta (capacidad B).

    Son los candidatos del rastreo que `cifra_citada` no acepta («1..5», «12,5,3», «25.000.5») y
    lo que da `cifras_sueltas_en`. Quien compara las cifras de un texto con otras rechaza el texto
    si esto no sale vacío: una cifra que no se puede leer tampoco se puede comprobar.
    """
    return tuple(
        tramo
        for tramo, candidato in _recorrido(texto)
        if not candidato or _lectura(tramo, con_punto_decimal) is None
    )


def cifras_sueltas_en(texto: str) -> tuple[str, ...]:
    """Las cifras que el rastreo de `cifras_en` no toma, en el orden del texto (capacidad A).

    Cada cifra decimal de Unicode (categoría Nd, `str.isdecimal`) fuera de los candidatos: las de
    ancho completo («１２»), las arábigo-índicas («١٢») y el «5» de «,5» o de «.5»; y cada carácter
    numérico de otra categoría (No, Nl, `unicodedata.numeric`) pegado a un candidato: «10½»,
    «¹10,22», «10,22²». Sueltos, «m²», «½ pulgada» o «Ⅳ» no cuentan. Un candidato ASCII que la
    regla no lee («42.5 kg») tampoco: eso lo decide `cifras_ilegibles_en`.
    """
    return tuple(tramo for tramo, candidato in _recorrido(texto) if not candidato)


def tapar_cifras(
    texto: str,
    debe_tapar: Callable[[str, Decimal, str, str], bool],
    *,
    con_punto_decimal: bool,
    tapa: str,
) -> str:
    """`texto` con `tapa` en lugar de cada cifra del rastreo que `debe_tapar` señala.

    Cada candidato se lee con `cifra_citada`, como en `cifras_en`; `debe_tapar(candidato, valor,
    antes, despues)` recibe además el texto anterior y el posterior, para que quien llama decida
    según lo que rodea a la cifra (una moneda, una unidad). Lo usa la capacidad B para que ningún
    precio del libro llegue al modelo dentro de un texto.
    """
    partes: list[str] = []
    desde = 0
    for candidato in _CANDIDATO.finditer(texto):
        valor = _lectura(candidato.group(), con_punto_decimal)
        antes, despues = texto[: candidato.start()], texto[candidato.end() :]
        if valor is not None and debe_tapar(candidato.group(), valor, antes, despues):
            partes += [texto[desde : candidato.start()], tapa]
            desde = candidato.end()
    return "".join([*partes, texto[desde:]])


def _recorrido(texto: str) -> Iterator[tuple[str, bool]]:
    """En el orden del texto, cada candidato del rastreo (`True`) y cada cifra suelta (`False`)."""
    candidatos = list(_CANDIDATO.finditer(texto))
    pegadas = {c.start() - 1 for c in candidatos} | {c.end() for c in candidatos}
    desde = 0
    for candidato in [*candidatos, None]:
        hasta = len(texto) if candidato is None else candidato.start()
        for i in range(desde, hasta):
            caracter = texto[i]
            if caracter.isdecimal() or (
                i in pegadas and unicodedata.numeric(caracter, None) is not None
            ):
                yield caracter, False
        if candidato is not None:
            yield candidato.group(), True
            desde = candidato.end()


def _lectura(candidato: str, con_punto_decimal: bool) -> Decimal | None:
    """El candidato leído con `cifra_citada`, o `None` si la regla no lo acepta."""
    try:
        return cifra_citada(candidato, con_punto_decimal=con_punto_decimal)
    except CifraInvalida:
        return None


def entero_con_miles(entero: int) -> str:
    """El entero con punto de miles: «1.234.567», «-1.000», «999».

    Es la única regla para escribir los miles en `aplicacion/` (R11, H17): `texto_de_cifra` y los
    textos que ve la persona (la tasa del BCV en `consulta`, los períodos del plan) la usan."""
    return f"{entero:,}".replace(",", ".")


def texto_de_cifra(valor: Decimal) -> str:
    """El `Decimal` como lo escribiría la persona en un campo: «1.234,5», «0,12», «3,000».

    Es lo que la API pone en un campo editable que luego vuelve tal cual (la precarga de Componer,
    las celdas de la Hoja): `cifra_escrita(texto_de_cifra(d)) == d` sin perder ni un decimal, de
    modo que «3.000» (tres con tres decimales) nunca regresa como tres mil. Sin exponente; el cero
    negativo se escribe «0». Un `Decimal` no finito es un error de programación (`ValueError`).
    """
    if not valor.is_finite():
        raise ValueError(f"{valor!r} no es un monto finito")
    if valor.is_zero():
        valor = valor.copy_abs()
    fijo = format(valor, "f")
    signo = "-" if fijo.startswith("-") else ""
    entera, _, decimales = fijo.lstrip("-").partition(".")
    return f"{signo}{entero_con_miles(int(entera))}" + (f",{decimales}" if decimales else "")


def precision_para(*valores: Decimal) -> int:
    """Las cifras de un `localcontext` con las que cuantizar a céntimos, multiplicar o sumar estos
    montos no lanza `InvalidOperation` ni redondea en silencio: 60 como piso, o las cifras del
    coeficiente más la magnitud (`adjusted()`) de cada uno, con 10 de holgura. La magnitud cuenta
    porque 1E+58 tiene una sola cifra escrita pero 61 a céntimos (el contexto por omisión tiene 28).

    Es para montos. Un porcentaje (el margen de `aplicacion.mercado`) no se amplía: uno que no cabe
    en 28 cifras es absurdo y su `InvalidOperation` se dice «sin margen»."""
    return max(60, sum(len(v.as_tuple().digits) + abs(v.adjusted()) for v in valores) + 10)


# --- la banda de distancia escrita en una descripción -------------------------------------------


class BandaIlegible(ValueError):  # noqa: N818
    """El texto sigue el patrón de la banda de distancia, pero una de sus cifras no sigue la regla;
    `pieza` es esa cifra tal como está escrita y el mensaje es el que ve la persona."""

    def __init__(self, pieza: str) -> None:
        super().__init__(
            f"«{pieza}» no es una cifra con coma decimal y punto de miles: Sílice no adivina la "
            "banda"
        )
        self.pieza = pieza


def leer_banda(patron: str, texto: str) -> tuple[Decimal, Decimal] | None:
    """La banda de distancia («mayor de 8 km y hasta 10 km») que `texto` escribe con `patron`, el
    `patron_banda` de un perfil con los grupos «minimo» y «maximo», buscado sin distinguir
    mayúsculas: (mínimo, máximo) en km, `None` si no la escribe, `BandaIlegible` si la escribe con
    una cifra que no sigue la regla («1.000» es mil; «1.5» no se adivina). No compara el mínimo
    con el máximo: lo decide quien la usa.

    Una sola lectura para el AH9 del libro con un APU por hoja (`fusion/apu_por_hoja.py`) y para
    VR4 de la Hoja (`aplicacion/vial.py` se la pasa a `adapters/vial/reglas.py`, que no puede
    importarla; prueba de punta a punta del 2026-11-13, D3)."""
    hallado = re.search(patron, texto, flags=re.IGNORECASE)
    if hallado is None:
        return None
    cifras = []
    for grupo in ("minimo", "maximo"):
        try:
            cifras.append(cifra_escrita(hallado[grupo]))
        except CifraInvalida:
            raise BandaIlegible(hallado[grupo]) from None
    minimo, maximo = cifras
    return minimo, maximo
