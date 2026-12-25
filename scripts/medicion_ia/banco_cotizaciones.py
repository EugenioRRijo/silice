"""Banco FICTICIO de cotizaciones de proveedores para medir la capacidad A (C3, tarjeta E0-03).

Todo es inventado: los proveedores (`PROVEEDORES`), los insumos, los montos, las tasas y las
fechas. Son verosímiles para una obra vial en Venezuela, pero no salen de ninguna empresa ni de
ningún proveedor (NORMAS §1). El generador es determinista: la misma semilla da el mismo banco.

Cada cotización llega en uno de tres formatos, como llegan en el oficio:

- **texto** tipo WhatsApp (la mayoría): un chat exportado, un mensaje pegado o una nota formal;
- **PDF** (con `reportlab`, del extra `informes`): una cotización formal con su tabla;
- **imagen** (una PNG, con `matplotlib`): la foto de una lista escrita.

Las variaciones: «$», «USD», «Bs», «Bs.S», «a tasa BCV», «a BCV del día», «tasa 36,5», cifras con
punto de miles y coma decimal y también en formato anglosajón («1,250.00»), IVA incluido o no,
flete aparte o incluido, validez en días o en horas, y de dos a seis líneas por cotización. Las
variaciones que el encargo nombra se reparten en ciclo, para que todas aparezcan con cualquier
semilla; el resto lo decide la semilla. Además, parte de los chats trae las escrituras informales
de `ESCRITURAS_INFORMALES` (el flete cobrado en su propia línea, abreviaturas, cantidad por precio
con su total, «dls», una fila partida en dos mensajes): el mismo autor escribió este generador y
la línea base por reglas, y sin ellas el texto solo traería lo que las reglas ya prevén.

**La verdad** de cada cotización va en `<id>.json` junto a ella. Por línea: `insumo`, `unidad`,
`precio` (texto con coma decimal), `moneda` («Bs» o «USD»), `tasa_declarada` («BCV», la cifra
escrita o `null`), `fecha` (ISO), `validez_dias` (entero o `null`), `proveedor`, `iva_incluido` y
`flete_aparte` (booleano o `null` si la cotización no lo dice). Todo dato de la verdad está escrito
en la cotización; lo que la cotización no dice es `null` (el insumo, el precio y la moneda nunca:
sin ellos no hay línea que leer). Una verdad puede llevar además `ilegibles`: cuántas líneas de la
cotización no se pueden leer ni para una persona («precio a convenir», protocolo §3.4). No van en
`lineas`, porque lo correcto es no proponerlas. Este generador no escribe ninguna.

**Los PDF y las PNG no se versionan.** `scripts/meta_datos.py` (D4) no admite un PDF versionado
fuera de su lista blanca, así que `tests/fixtures/cotizaciones/` guarda el texto, la verdad y el
índice (`--sin-binarios`), y el banco completo se genera fuera del repositorio:

    uv run python scripts/medicion_ia/banco_cotizaciones.py --destino D:/medicion/banco
    uv run python scripts/medicion_ia/banco_cotizaciones.py --destino tests/fixtures/cotizaciones \\
        --sin-binarios
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from aplicacion.cifras import texto_de_cifra  # noqa: E402
from scripts.medicion_ia import (  # noqa: E402
    MESES,
    DestinoInvalido,
    Formato,
    destino_seguro,
    leer_cifra,
)

__all__ = [
    "CAMPOS_VERDAD",
    "CANTIDAD",
    "CARPETA_FIXTURE",
    "FORMATOS",
    "PROVEEDORES",
    "SEMILLA",
    "Cotizacion",
    "VerdadInvalida",
    "construir_banco",
    "generar_banco",
    "main",
    "validar_linea_verdad",
]

#: La semilla del banco versionado (la fecha del encargo).
SEMILLA = 20261129
#: Cotizaciones del banco: 36 en texto, 6 en PDF y 6 en imagen.
CANTIDAD = 48
FORMATOS = tuple(Formato)
#: La extensión con que este generador escribe cada formato.
_EXTENSION = {Formato.TEXTO: "txt", Formato.PDF: "pdf", Formato.IMAGEN: "png"}
CARPETA_FIXTURE = RAIZ / "tests" / "fixtures" / "cotizaciones"

#: Los campos de cada línea de la verdad, en este orden (el de la tarjeta E0-03).
CAMPOS_VERDAD = (
    "insumo",
    "unidad",
    "precio",
    "moneda",
    "tasa_declarada",
    "fecha",
    "validez_dias",
    "proveedor",
    "iva_incluido",
    "flete_aparte",
)

#: Proveedores inventados para este banco: ninguno es una empresa conocida por el proyecto.
PROVEEDORES: tuple[str, ...] = (
    "Agregados Turbián C.A.",
    "Asfaltos Miravel C.A.",
    "Ferrevial Quenaro",
    "Distribuidora Calderal",
    "Concretos Ostravel",
    "Suministros Pirindó",
    "Maquinarias Arévima",
    "Tubos Trocanal C.A.",
)

#: (insumo, unidad canónica, precio mínimo y máximo en USD). Precios inventados y verosímiles.
INSUMOS: tuple[tuple[str, str, str, str], ...] = (
    ("Cemento Portland tipo I", "saco", "9", "13"),
    ('Piedra picada 3/4"', "m3", "25", "40"),
    ("Arena lavada", "m3", "18", "30"),
    ("Base granular", "m3", "16", "26"),
    ("Sub-base granular", "m3", "14", "22"),
    ("Cemento asfáltico AC-20", "kg", "0.70", "1.10"),
    ("Mezcla asfáltica en caliente", "t", "80", "125"),
    ("Emulsión asfáltica RC-250", "l", "0.90", "1.50"),
    ("Imprimación asfáltica MC-30", "l", "0.90", "1.40"),
    ('Cabilla de 1/2"', "kg", "1.10", "1.60"),
    ('Tubo de concreto de 36"', "ml", "110", "180"),
    ('Tubo de concreto de 48"', "ml", "250", "350"),
    ("Geotextil no tejido", "m2", "1.20", "2.20"),
    ("Pintura de tráfico blanca", "galón", "24", "40"),
    ("Gasoil", "l", "0.45", "0.60"),
    ("Alquiler de vibrocompactador", "día", "150", "260"),
    ("Alquiler de motoniveladora", "día", "650", "950"),
    ("Brocal prefabricado de concreto", "ml", "14", "22"),
)

#: Cómo se escribe cada unidad en una cotización.
UNIDADES_ESCRITAS: dict[str, tuple[str, ...]] = {
    "m3": ("m3", "m³", "metro cúbico"),
    "saco": ("saco",),
    "kg": ("kg", "kilo"),
    "t": ("t", "ton", "tonelada"),
    "l": ("l", "lt", "litro"),
    "ml": ("ml", "metro lineal"),
    "m2": ("m2", "m²"),
    "día": ("día",),
    "galón": ("galón", "gal"),
}


# --- las variaciones (cada una con lo que dice la verdad) ---------------------------------------

#: (escritura, tasa de la verdad); la cifra se rellena con la tasa de la cotización.
_TASAS: tuple[tuple[str | None, str | None], ...] = (
    ("Precios a tasa BCV", "BCV"),
    ("tasa 36,5", "36,5"),
    ("Se cancela a BCV del día", "BCV"),
    (None, None),
    ("Calculado a tasa {t} Bs/$", "{t}"),
    ("Tasa BCV del día de pago", "BCV"),
    (None, None),
)
_IVA: tuple[tuple[str | None, bool | None], ...] = (
    ("IVA incluido", True),
    ("+ IVA", False),
    (None, None),
    ("más IVA", False),
    ("precios con IVA incluido", True),
    ("no incluye IVA", False),
    (None, None),
    ("incluye IVA", True),
)
_FLETE: tuple[tuple[str | None, bool | None], ...] = (
    ("flete aparte", True),
    ("flete incluido", False),
    (None, None),
    ("el flete va aparte", True),
    ("puesto en obra", False),
    ("flete no incluido", True),
    (None, None),
)
_VALIDEZ: tuple[tuple[str | None, int | None], ...] = (
    ("válido por 3 días", 3),
    (None, None),
    ("validez: 5 días", 5),
    ("oferta válida 48 horas", 2),
    ("precios válidos por 15 días", 15),
    (None, None),
    ("válido por 7 días", 7),
    ("oferta válida 72 horas", 3),
)
#: Cómo se escribe cada cifra: «es» (1.250,00), «sin_miles» (1250,00), «entero» (1250) y
#: «anglo» (1,250.00, que la regla de cifras de Sílice no lee).
_ESTILOS_CIFRA = ("es", "anglo", "sin_miles", "es", "entero", "anglo", "es")
#: Dónde va la moneda: junto a cada precio, o una sola vez para toda la cotización.
_USD_JUNTO = ("$ {p}", "${p}", "{p} $", "{p} USD", "USD {p}", "{p}$")
_BS_JUNTO = ("Bs. {p}", "Bs {p}", "Bs.S {p}", "{p} Bs", "{p} Bs.S", "Bs.S. {p}")
_MONEDA_GLOBAL = {"USD": ("Precios en USD", "Precios en dólares"), "Bs": ("Montos en Bs.",)}

#: Escrituras informales de un chat, una por cotización en texto (en ciclo, `None` = ninguna):
#: - «flete_cobrado»: el flete no se dice como condición, se cobra en su propia línea («Flete hasta
#:   la obra: $ 80 por viaje»); esa línea no es un insumo y la verdad dice `flete_aparte` = sí;
#: - «abreviaturas»: «IVA incl.», «s/IVA», «valido x 3 dias»;
#: - «cantidad_y_total»: «Arena lavada: 12 m3 x $ 22,50 = $ 270,00» (el precio es el unitario);
#: - «dls»: el dólar escrito «22,50 dls»;
#: - «linea_partida»: el insumo en un mensaje y su precio en el siguiente (solo en un chat).
ESCRITURAS_INFORMALES: tuple[str | None, ...] = (
    None, "flete_cobrado", "abreviaturas", None, "cantidad_y_total", "dls", "linea_partida",
)  # fmt: skip


@dataclass(frozen=True)
class _Fila:
    """Una fila de la cotización tal como se escribe (`literal`, si no sigue las plantillas)."""

    insumo: str
    unidad: str
    precio: str
    literal: str | None = None


@dataclass(frozen=True)
class Cotizacion:
    """Una cotización del banco: su texto (lo que se ve en el chat, el PDF o la imagen) y su
    verdad, una línea por insumo con los diez campos de `CAMPOS_VERDAD`."""

    id: str
    formato: Formato
    proveedor: str
    fecha: str
    texto: str
    lineas: tuple[dict, ...]

    @property
    def archivo(self) -> str:
        return f"{self.id}.{_EXTENSION[self.formato]}"

    @property
    def verdad(self) -> str:
        return f"{self.id}.json"


# --- cifras -------------------------------------------------------------------------------------

_CENTIMO = Decimal("0.01")


def _cifra(valor: Decimal, estilo: str) -> str:
    """El precio como lo escribe el proveedor."""
    if estilo == "anglo":
        return f"{valor:,.2f}"
    if estilo == "sin_miles":
        return format(valor.quantize(_CENTIMO), "f").replace(".", ",")
    if estilo == "entero" and valor == valor.to_integral_value():
        return str(int(valor))
    return texto_de_cifra(valor.quantize(_CENTIMO))


def _precio(rng: random.Random, minimo: str, maximo: str, moneda: str, tasa: Decimal,
            estilo: str) -> Decimal:  # fmt: skip
    centimos = rng.randint(int(Decimal(minimo) * 100), int(Decimal(maximo) * 100))
    valor = Decimal(centimos) / 100
    if moneda == "Bs":
        valor = (valor * tasa).quantize(_CENTIMO, rounding=ROUND_HALF_UP)
    if estilo == "entero" and valor >= 10:  # bajo 10 nadie redondea a la unidad
        valor = valor.quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return valor


# --- el texto de cada formato --------------------------------------------------------------------


def _fecha_escrita(f: date, estilo: int) -> str:
    return (
        f"Fecha: {f.day:02d}/{f.month:02d}/{f.year}",
        f"Fecha: {f.day:02d}-{f.month:02d}-{f.year}",
        f"Caracas, {f.day} de {MESES[f.month - 1]} de {f.year}",
    )[estilo % 3]


def _whatsapp(f: date, rng: random.Random, ios: bool) -> Callable[[str, int], str]:
    hora, minuto = rng.randint(7, 11), rng.randint(0, 50)

    def encabezado(quien: str, paso: int) -> str:
        m = minuto + paso
        if ios:
            return f"[{f.day:02d}/{f.month:02d}/{f.year % 100:02d}, {hora:02d}:{m:02d}] {quien}: "
        return f"{f.day:02d}/{f.month:02d}/{f.year}, {hora}:{m:02d} a. m. - {quien}: "

    return encabezado


def _texto_lineas(rng: random.Random, filas: Sequence[_Fila], plantilla: int) -> list[str]:
    """Cada fila escrita como en un mensaje; una fila con `literal` se escribe tal cual."""
    salida = []
    for n, fila in enumerate(filas, start=1):
        forma = (plantilla + n) % 5
        vineta = ("- ", "• ", f"{n}) ", "", "* ")[(plantilla + n) % 5]
        insumo, unidad, precio = fila.insumo, fila.unidad, fila.precio
        if fila.literal is not None:
            salida.append(f"{vineta}{fila.literal}")
        elif forma == 0:
            salida.append(f"{vineta}{insumo}: {precio} el {unidad}")
        elif forma == 1:
            salida.append(f"{vineta}{insumo} {precio} x {unidad}")
        elif forma == 2:
            salida.append(f"{vineta}{insumo} ({unidad}) ..... {precio}")
        elif forma == 3:
            salida.append(f"{vineta}{insumo} {unidad}: {precio}")
        else:
            salida.append(f"{vineta}{insumo} a {precio} por {unidad}")
    if rng.random() < 0.15:
        rng.shuffle(salida)
    return salida


_SALUDOS = ("Buenos días, ing. Le paso los precios", "Saludos, le envío lo solicitado:",
            "Buenas tardes. Cotización:", "Buen día, estos son los precios de hoy")  # fmt: skip
_CIERRES = ("Quedo atento.", "Cualquier cosa me avisa.", "Gracias por su preferencia.")
_RUIDO = "Tenemos disponibilidad de 200 m3 esta semana."


def _componer_texto(rng: random.Random, i: int, prov: str, f: date, filas, condiciones,
                    cabecera_moneda: str | None) -> str:  # fmt: skip
    estilo = i % 4
    cuerpo = _texto_lineas(rng, filas, i)
    previas = [cabecera_moneda] if cabecera_moneda else []
    if cabecera_moneda and i % 3 == 0:
        previas.append(_RUIDO)  # un número sin precio: una regla lo puede tomar por una línea
    if _es_chat(i):  # chat exportado de WhatsApp (Android o iOS)
        enc = _whatsapp(f, rng, ios=estilo == 1)
        mensajes = []
        if i % 5 == 0:
            mensajes.append(enc("Ing. Obra", 0) + "Buenos días, me cotiza por favor?")
        mensajes.append(enc(prov, 2) + _SALUDOS[i % len(_SALUDOS)])
        # una fila partida en dos líneas va en dos mensajes
        mensajes += [enc(prov, 3) + parte for linea in [*previas, *cuerpo]
                     for parte in linea.split("\n")]  # fmt: skip
        if condiciones:
            mensajes.append(enc(prov, 4) + ". ".join(condiciones))
        mensajes.append(enc(prov, 5) + _CIERRES[i % len(_CIERRES)])
        return "\n".join(mensajes) + "\n"
    if estilo == 2:  # mensaje pegado, con el proveedor arriba
        partes = [f"Proveedor: {prov}", _fecha_escrita(f, i), "", *previas, *cuerpo, ""]
    else:  # nota formal firmada
        partes = [_fecha_escrita(f, i + 1), _SALUDOS[i % len(_SALUDOS)], *previas, *cuerpo, ""]
    partes += condiciones
    if estilo == 3:
        partes.append(f"Atte. {prov}")
    return "\n".join(partes) + "\n"


def _componer_documento(i: int, prov: str, f: date, filas, condiciones, moneda: str) -> str:
    """Lo que se dibuja en el PDF o en la imagen: un encabezado, la tabla y las condiciones."""
    partes = [prov, f"COTIZACIÓN N° {1000 + i}", _fecha_escrita(f, i), f"Moneda: {moneda}", ""]
    partes += [f"{fila.insumo} | {fila.unidad} | {fila.precio}" for fila in filas]
    return "\n".join([*partes, "", *condiciones]) + "\n"


# --- el banco ----------------------------------------------------------------------------------


def _formato(i: int, cantidad: int) -> Formato:
    # Uno de cada ocho en PDF y uno de cada ocho en imagen; el resto en texto.
    if cantidad <= 1:
        return Formato.TEXTO
    return {3: Formato.PDF, 7: Formato.IMAGEN}.get(i % 8, Formato.TEXTO)


def _es_chat(i: int) -> bool:
    return i % 4 in (0, 1)


def _informal(i: int, formato: Formato) -> str | None:
    """La escritura informal de la cotización `i` (solo en texto; ver `ESCRITURAS_INFORMALES`)."""
    if formato is not Formato.TEXTO:
        return None
    elegida = ESCRITURAS_INFORMALES[(3 * i) % len(ESCRITURAS_INFORMALES)]
    if elegida == "linea_partida" and not _es_chat(i):
        return None  # una fila partida en dos mensajes solo pasa en un chat
    return elegida


def _con_moneda(cifra: str, moneda: str, posicion: int, informal: str | None) -> str:
    if moneda == "USD" and informal == "dls":
        return f"{cifra} dls"
    junto = _USD_JUNTO if moneda == "USD" else _BS_JUNTO
    return junto[posicion % len(junto)].format(p=cifra)


@dataclass(frozen=True)
class _Plan:
    """Lo que vale para toda una cotización: lo que se escribe y lo que dice su verdad."""

    i: int
    formato: Formato
    proveedor: str
    fecha: date
    tasa: Decimal
    moneda: str
    estilo: str
    moneda_global: bool
    informal: str | None
    condiciones: tuple[str, ...]
    verdad_comun: dict


def _condiciones(rng: random.Random, i: int, tasa_texto: str, informal: str | None):
    """(condiciones escritas, su verdad) de la cotización `i`: tasa, IVA, flete y validez."""
    escrito_tasa, verdad_tasa = _TASAS[i % len(_TASAS)]
    escrito_iva, verdad_iva = _IVA[i % len(_IVA)]
    escrito_flete, verdad_flete = _FLETE[i % len(_FLETE)]
    escrito_validez, verdad_validez = _VALIDEZ[(i + rng.randrange(2)) % len(_VALIDEZ)]
    if verdad_tasa == "{t}":
        verdad_tasa = tasa_texto
    if informal == "abreviaturas":
        escrito_iva = {True: "IVA incl.", False: "s/IVA", None: None}[verdad_iva]
        if verdad_validez is not None:
            escrito_validez = f"valido x {verdad_validez} dias"
    if informal == "flete_cobrado":  # el flete no se dice: se cobra en su propia línea
        escrito_flete, verdad_flete = None, True
    escritas = tuple(
        texto.replace("{t}", tasa_texto)
        for texto in (escrito_tasa, escrito_iva, escrito_flete, escrito_validez)
        if texto is not None
    )
    verdad = {"tasa_declarada": verdad_tasa, "validez_dias": verdad_validez,
              "iva_incluido": verdad_iva, "flete_aparte": verdad_flete}  # fmt: skip
    return escritas, verdad


def _plan(rng: random.Random, i: int, cantidad: int) -> _Plan:
    formato = _formato(i, cantidad)
    proveedor = PROVEEDORES[rng.randrange(len(PROVEEDORES))]
    fecha = date(2026, 9, 1) + timedelta(days=rng.randint(0, 88))
    tasa = Decimal(rng.randint(3600, 4800)) / 100 if i % len(_TASAS) != 1 else Decimal("36.5")
    moneda = "USD" if rng.random() < 0.55 else "Bs"
    informal = _informal(i, formato)
    condiciones, verdad = _condiciones(rng, i, texto_de_cifra(tasa.normalize()), informal)
    verdad = {**verdad, "fecha": fecha.isoformat(), "proveedor": proveedor}
    estilo = _ESTILOS_CIFRA[i % len(_ESTILOS_CIFRA)]
    moneda_global = formato is Formato.TEXTO and i % 6 == 4
    return _Plan(i, formato, proveedor, fecha, tasa, moneda, estilo, moneda_global, informal,
                 condiciones, verdad)  # fmt: skip


def _fila_y_verdad(rng: random.Random, plan: _Plan, n: int, insumo_def) -> tuple[_Fila, dict]:
    """La fila `n` como se escribe y su línea de la verdad."""
    insumo, unidad, minimo, maximo = insumo_def
    i, estilo, informal = plan.i, plan.estilo, plan.informal
    moneda = plan.moneda
    if not plan.moneda_global and plan.formato is Formato.TEXTO and i % 9 == 2 and n == 0:
        moneda = "Bs" if moneda == "USD" else "USD"  # una cotización con dos monedas
    valor = _precio(rng, minimo, maximo, moneda, plan.tasa, estilo)
    sin_marca = plan.formato is not Formato.TEXTO or plan.moneda_global

    def escribir(cifra: str) -> str:
        return cifra if sin_marca else _con_moneda(cifra, moneda, i + n, informal)

    con_moneda = escribir(_cifra(valor, estilo))
    escrita = UNIDADES_ESCRITAS[unidad][(i + n) % len(UNIDADES_ESCRITAS[unidad])]
    literal = None
    if n == 0 and informal == "linea_partida":
        literal = f"{insumo}\n{con_moneda} el {escrita}"
    elif n == 0 and informal == "cantidad_y_total":
        piezas = rng.randint(2, 30)
        total = escribir(_cifra(valor * piezas, estilo))
        literal = f"{insumo}: {piezas} {escrita} x {con_moneda} = {total}"
    verdad = {"insumo": insumo, "unidad": unidad, "precio": texto_de_cifra(valor), "moneda": moneda,
              **plan.verdad_comun}  # fmt: skip
    return _Fila(insumo, escrita, con_moneda, literal), {c: verdad[c] for c in CAMPOS_VERDAD}


def _fila_del_flete(rng: random.Random, plan: _Plan) -> _Fila:
    """La línea «Flete hasta la obra»: se cobra, pero no es un insumo de la verdad."""
    flete = _cifra(_precio(rng, "40", "120", plan.moneda, plan.tasa, plan.estilo), plan.estilo)
    if not plan.moneda_global:
        flete = _con_moneda(flete, plan.moneda, plan.i, plan.informal)
    return _Fila("", "", "", f"Flete hasta la obra: {flete} por viaje")


def _cotizacion(rng: random.Random, plan: _Plan) -> Cotizacion:
    elegidos = rng.sample(INSUMOS, rng.randint(2, 6))
    pares = [_fila_y_verdad(rng, plan, n, definicion) for n, definicion in enumerate(elegidos)]
    filas = [fila for fila, _ in pares]
    lineas = tuple(linea for _, linea in pares)
    for linea in lineas:
        validar_linea_verdad(linea)  # el generador cumple la misma forma que exige la medición
    if plan.informal == "flete_cobrado":
        filas.append(_fila_del_flete(rng, plan))
    if plan.formato is Formato.TEXTO:
        cabecera = _MONEDA_GLOBAL[plan.moneda][plan.i % len(_MONEDA_GLOBAL[plan.moneda])]
        texto = _componer_texto(rng, plan.i, plan.proveedor, plan.fecha, filas, plan.condiciones,
                                cabecera if plan.moneda_global else None)  # fmt: skip
    else:
        texto = _componer_documento(plan.i, plan.proveedor, plan.fecha, filas, plan.condiciones,
                                    plan.moneda)  # fmt: skip
    return Cotizacion(f"COT-{plan.i + 1:03d}", plan.formato, plan.proveedor,
                      plan.fecha.isoformat(), texto, lineas)  # fmt: skip


def construir_banco(semilla: int = SEMILLA, cantidad: int = CANTIDAD) -> list[Cotizacion]:
    """Las `cantidad` cotizaciones del banco con su verdad. Determinista: no consulta el reloj."""
    rng = random.Random(semilla)
    return [_cotizacion(rng, _plan(rng, i, cantidad)) for i in range(cantidad)]


# --- la forma de la verdad (la usan el generador y la medición) ---------------------------------


class VerdadInvalida(ValueError):  # noqa: N818 (nombre de dominio)
    """Una línea de la verdad no tiene la forma del banco; el mensaje nombra el campo."""


def _texto_no_vacio(valor: object) -> bool:
    return isinstance(valor, str) and valor.strip() != ""


def _o_no_lo_dice(cumple: Callable[[object], bool]) -> Callable[[object], bool]:
    """`cumple`, o `None`: lo que la cotización no dice."""
    return lambda valor: valor is None or cumple(valor)


def _cifra_positiva(valor: object) -> bool:
    cifra = leer_cifra(valor)
    return cifra is not None and cifra > 0


def _fecha_iso(valor: object) -> bool:
    try:
        return isinstance(valor, str) and date.fromisoformat(valor).isoformat() == valor
    except ValueError:
        return False


#: Qué vale en cada campo de una línea de la verdad.
_FORMA_VERDAD: dict[str, Callable[[object], bool]] = {
    "insumo": _texto_no_vacio,
    "unidad": _o_no_lo_dice(_texto_no_vacio),
    "precio": _cifra_positiva,
    "moneda": lambda v: v in ("Bs", "USD"),
    "tasa_declarada": _o_no_lo_dice(lambda v: v == "BCV" or _cifra_positiva(v)),
    "fecha": _o_no_lo_dice(_fecha_iso),
    "validez_dias": _o_no_lo_dice(lambda v: type(v) is int and v > 0),
    "proveedor": _o_no_lo_dice(_texto_no_vacio),
    "iva_incluido": _o_no_lo_dice(lambda v: type(v) is bool),
    "flete_aparte": _o_no_lo_dice(lambda v: type(v) is bool),
}


def validar_linea_verdad(linea: Mapping) -> None:
    """`VerdadInvalida` si `linea` no tiene exactamente los campos de `CAMPOS_VERDAD`, cada uno con
    su forma: el precio y la tasa, cifras positivas que lee `cifra_escrita` (la tasa, también
    «BCV»); la moneda, «Bs» o «USD»; la fecha, ISO; la validez, un entero positivo; el IVA y el
    flete, booleanos. Todos admiten `null` (la cotización no lo dice) menos el insumo, el precio y
    la moneda."""
    faltan = [c for c in CAMPOS_VERDAD if c not in linea]
    sobran = [c for c in linea if c not in CAMPOS_VERDAD]
    if faltan or sobran:
        raise VerdadInvalida(f"campos que faltan: {faltan}; campos de más: {sobran}")
    for campo, cumple in _FORMA_VERDAD.items():
        if not cumple(linea[campo]):
            raise VerdadInvalida(f"el campo «{campo}» no puede valer {linea[campo]!r}")


# --- PDF e imagen ------------------------------------------------------------------------------


def _escribir_pdf(ruta: Path, cot: Cotizacion) -> None:
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas

    # `invariant` quita la fecha de creación y el identificador aleatorio: el mismo banco da los
    # mismos bytes. Sin compresión, el texto del PDF se puede buscar en las pruebas.
    lienzo = canvas.Canvas(str(ruta), pagesize=letter, invariant=1, pageCompression=0)
    lienzo.setTitle(f"Cotización {cot.id} (ficticia)")
    y = 740
    for numero, linea in enumerate(cot.texto.splitlines()):
        lienzo.setFont("Helvetica-Bold" if numero < 2 else "Helvetica", 13 if numero == 0 else 10)
        lienzo.drawString(60, y, linea)
        y -= 18
    lienzo.showPage()
    lienzo.save()


def _escribir_png(ruta: Path, cot: Cotizacion) -> None:
    from matplotlib.figure import Figure

    figura = Figure(figsize=(6.4, 4.8), dpi=100)
    figura.patch.set_facecolor("#f4efe1")
    figura.text(0.05, 0.95, cot.texto, va="top", ha="left", fontsize=9, family="DejaVu Sans",
                rotation=1.5)  # fmt: skip
    figura.savefig(ruta, format="png", metadata={"Software": None})


# --- escribir el banco ---------------------------------------------------------------------------


def _json(datos: object) -> bytes:
    return (json.dumps(datos, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def generar_banco(
    destino: Path,
    *,
    semilla: int = SEMILLA,
    cantidad: int = CANTIDAD,
    binarios: bool = True,
    raiz_repo: Path = RAIZ,
) -> list[Cotizacion]:
    """Escribe el banco en `destino`: `<id>.txt` (texto), `<id>.pdf` y `<id>.png` (si `binarios`),
    `<id>.json` (la verdad) e `indice.json`. Los textos van con fin de línea LF.

    Con `binarios`, el banco completo sigue la regla de toda medición (`destino_seguro`): fuera de
    todo repositorio (un PDF versionado fuera de la lista blanca rompe `scripts/meta_datos.py`, D4)
    y sin sobrescribir un banco anterior. Se comprueba sobre `indice.json`, lo último que se
    escribe, antes de escribir nada; si no, `DestinoInvalido`. Sin binarios se puede regenerar la
    fixture versionada dentro del repositorio."""
    destino = Path(destino)
    if binarios:
        destino_seguro(destino / "indice.json", Path(raiz_repo))
    banco = construir_banco(semilla, cantidad)
    destino.mkdir(parents=True, exist_ok=True)
    for cot in banco:
        if cot.formato is Formato.TEXTO:
            (destino / cot.archivo).write_bytes(cot.texto.encode("utf-8"))
        elif binarios:
            (_escribir_pdf if cot.formato is Formato.PDF else _escribir_png)(
                destino / cot.archivo, cot
            )
        verdad = {"id": cot.id, "formato": cot.formato, "archivo": cot.archivo,
                  "lineas": list(cot.lineas)}  # fmt: skip
        (destino / cot.verdad).write_bytes(_json(verdad))
    indice = {
        "descripcion": "Banco ficticio de cotizaciones de proveedores (tarjeta E0-03)",
        "generador": "scripts/medicion_ia/banco_cotizaciones.py",
        "semilla": semilla,
        "cotizaciones": [
            {"id": c.id, "formato": c.formato, "archivo": c.archivo, "verdad": c.verdad}
            for c in banco
        ],
    }
    (destino / "indice.json").write_bytes(_json(indice))
    return banco


def main(argv: list[str] | None = None) -> int:
    analizador = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    analizador.add_argument("--destino", required=True, help="carpeta donde se escribe el banco")
    analizador.add_argument("--semilla", type=int, default=SEMILLA, help="semilla determinista")
    analizador.add_argument("--cantidad", type=int, default=CANTIDAD, help="cotizaciones")
    analizador.add_argument(
        "--sin-binarios", action="store_true",
        help="solo texto, verdad e índice (la fixture versionada, sin PDF ni PNG)",
    )  # fmt: skip
    analizador.add_argument("--raiz-repo", default=str(RAIZ))
    args = analizador.parse_args(argv)
    try:
        banco = generar_banco(
            Path(args.destino),
            semilla=args.semilla,
            cantidad=args.cantidad,
            binarios=not args.sin_binarios,
            raiz_repo=Path(args.raiz_repo),
        )
    except DestinoInvalido as error:
        print(f"{error} Use otra carpeta, o --sin-binarios para regenerar la fixture versionada.")
        return 2
    cuenta = {f: sum(1 for c in banco if c.formato == f) for f in FORMATOS}
    print(
        f"Banco de {len(banco)} cotizaciones ({cuenta['texto']} texto, {cuenta['pdf']} PDF, "
        f"{cuenta['imagen']} imagen) escrito en {args.destino}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
