"""Banco FICTICIO de errores de sentido en APU para medir la capacidad B (C2, tarjeta E0-04).

**Es un banco de DESARROLLO.** La detección de cualquier revisor sobre él es una **COTA
OPTIMISTA**: el mismo autor escribió esta siembra y las palabras clave de la línea base
(`linea_base_sentido.py`). La cifra oficial de B sale de la siembra a ciegas de Nicolaz sobre
libros que él construye (protocolo de evaluación, §4.3).

**Cómo se arma.** Cada libro se construye con `tests/fixtures/libros_empresa.py` (la plantilla de la
empresa, con nombres, insumos y obra inventados) a partir de `PLANTILLAS`, nueve partidas típicas de
una obra civil con sus insumos y su rendimiento. Cada libro trae los nueve oficios y una
**variante** (un oficio repetido con otra redacción y otro rendimiento, con los mismos insumos: la
trampa de los falsos avisos de duplicada). El libro se lee con el ÚNICO lector
(`adapters.hoja_empresa.lector.leer_libro`) y de lo leído sale la **vista** de cada partida: lo que
C2 recibe (diseño §3, fila C2), es decir, la descripción, la unidad, el rendimiento y los insumos
con su cantidad, **sin precios**, cada dato con su celda `HOJA!REF`. La traducción del libro a la
vista es la del producto, `asistente.sentido.vista.vista_de_libro`.

**La siembra** (semilla fija, `SEMILLA`), un error por partida, de los cuatro tipos de
`TIPOS_SENTIDO` (del contrato de B, `asistente.sentido.contrato`, donde viven también la vista, el
aviso y el contrato `Revisor`; la clave vive en `scripts.medicion_ia`):

- `componente_faltante`: se quita el insumo obligatorio del oficio (el concreto sin cemento);
- `rendimiento_fuera_de_rango`: el rendimiento se multiplica por 0,1, 0,2, 5 o 10;
- `unidad_incorrecta`: la unidad pasa a una ajena al oficio (la pintura en m3);
- `partida_duplicada`: se inserta, después de otra partida, una copia exacta de sus insumos, su
  unidad y su rendimiento con otra redacción; `par` es la fila de la original.

Cada error deja su clave (`ErrorSembrado`): libro, fila del PRESUPUESTO, tipo, qué se cambió, el
valor original y las celdas. La variante y su hermana no se siembran, ni el original de una
duplicada.

**Redacciones fuera del léxico.** Cada oficio tiene tres redacciones y una de ellas no usa la
palabra del oficio («Vaciado de losa maciza» es concreto; «Picado de friso existente» es
demolición). Están para que el banco no traiga solo lo que las palabras clave ya prevén; aun así,
las escribió el mismo autor (por eso la cota es optimista).

**Qué se versiona.** `tests/fixtures/sentido/` guarda las vistas (`LIB-nn.json`), la clave
(`clave.json`) y el índice; los `.xlsx` no (`scripts/meta_datos.py`, D4) y se escriben fuera del
repositorio:

    uv run python scripts/medicion_ia/banco_sentido.py --destino D:/medicion/sentido
    uv run python scripts/medicion_ia/banco_sentido.py --destino tests/fixtures/sentido --sin-libros
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from decimal import Decimal
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from adapters.hoja_empresa.guardia import ArchivoRechazado  # noqa: E402
from adapters.hoja_empresa.lector import leer_libro  # noqa: E402
from aplicacion.cifras import texto_de_cifra  # noqa: E402
from asistente.cotizaciones.casos_construidos import MARCA_DE_EVALUACION  # noqa: E402
from asistente.sentido.vista import vista_de_libro  # noqa: E402
from scripts.medicion_ia import (  # noqa: E402
    TIPOS_SENTIDO,
    BancoInvalido,
    Componente,
    DestinoInvalido,
    ErrorSembrado,
    PartidaVista,
    TipoSentido,
    dentro_del_banco,
    destino_seguro,
    leer_cifra,
    leer_json,
)
from tests.fixtures.libros_empresa import (  # noqa: E402
    INSUMOS,
    ApuSint,
    Insumo,
    Siembra,
    construir_libro,
)

__all__ = [
    "CARPETA_FIXTURE",
    "LIBROS",
    "PLANTILLAS",
    "POR_TIPO",
    "SEMILLA",
    "Banco",
    "BancoCargado",
    "BancoInvalido",
    "LibroSentido",
    "Plantilla",
    "cargar_banco",
    "construir_banco",
    "generar_banco",
    "main",
    "vista_de_bytes",
    "vista_del_xlsx",
]

#: La semilla del banco versionado (la fecha del encargo).
SEMILLA = 20261201
#: Libros del banco y errores de cada tipo: 7 × 10 partidas + 8 duplicadas = 78 partidas y 32
#: errores (protocolo, Anexo P.4: 30 o más, en 3 libros o más, 6 o más de cada tipo), con cinco
#: partidas sanas o más en cada libro.
LIBROS = 7
POR_TIPO = 8
CARPETA_FIXTURE = RAIZ / "tests" / "fixtures" / "sentido"

_CELDA = re.compile(r"^[A-Z][A-Z0-9 \-]*![A-Z]{1,3}[0-9]+$")


# --- el banco -----------------------------------------------------------------------------------


@dataclass(frozen=True)
class LibroSentido:
    """Un libro del banco: su vista y los bytes del `.xlsx` de donde se leyó."""

    id: str
    partidas: tuple[PartidaVista, ...]
    datos: bytes = field(repr=False)


@dataclass(frozen=True)
class Banco:
    libros: tuple[LibroSentido, ...]
    clave: tuple[ErrorSembrado, ...]


@dataclass(frozen=True)
class BancoCargado:
    """El banco leído de su carpeta y validado: las vistas por libro y la clave. El de evaluación
    (`marca` = «evaluacion», el que arma Nicolaz) no trae semilla (F3 del peldaño 3)."""

    semilla: int | None
    libros: Mapping[str, tuple[PartidaVista, ...]]
    clave: tuple[ErrorSembrado, ...]
    ruta_indice: Path
    ruta_clave: Path
    marca: str | None = None


# --- los oficios (todo inventado) -----------------------------------------------------------------


def _d(x: str) -> Decimal:
    return Decimal(x)


#: Insumos ficticios: los de la fixture de libros y los que hacen falta para los demás oficios.
INSUMOS_BANCO: tuple[Insumo, ...] = (
    *INSUMOS,
    Insumo("MT-04", "Piedra picada 3/4 (ficticia)", "m3", _d("30"), "Cotización ficticia B"),
    Insumo("MT-05", "Cabilla corrugada 3/8 (ficticia)", "kg", _d("1.2"), "Cotización ficticia B"),
    Insumo("MT-06", "Alambre dulce N.° 18 (ficticio)", "kg", _d("2"), "Cotización ficticia B"),
    Insumo(
        "MT-07", "Pintura de caucho tipo A (ficticia)", "galón", _d("18"), "Cotización ficticia C"
    ),
    Insumo(
        "MT-08", "Tabla de madera para encofrado (ficticia)", "m2", _d("9"), "Cotización ficticia C"
    ),
    Insumo("MT-09", "Clavos de 2 1/2 (ficticios)", "kg", _d("3"), "Cotización ficticia C"),
    Insumo("MT-10", "Sellador de fondo (ficticio)", "galón", _d("15"), "Cotización ficticia C"),
    Insumo("MT-12", "Cerámica 30x30 (ficticia)", "m2", _d("11"), "Cotización ficticia D"),
    Insumo("MT-13", "Pego para cerámica (ficticio)", "saco", _d("8"), "Cotización ficticia D"),
    Insumo("MO-04", "Pintor (ficticio)", "día", _d("20"), "Tabulador ficticio"),
    Insumo("MO-05", "Cabillero (ficticio)", "día", _d("20"), "Tabulador ficticio"),
    Insumo("MO-06", "Carpintero de encofrado (ficticio)", "día", _d("20"), "Tabulador ficticio"),
    Insumo("MO-07", "Operador de equipo pesado (ficticio)", "día", _d("25"), "Tabulador ficticio"),
    Insumo("EQ-03", "Vibrador de concreto (ficticio)", "día", _d("12"), "Alquiler ficticio"),
    Insumo("EQ-04", "Retroexcavadora (ficticia)", "día", _d("180"), "Alquiler ficticio"),
    Insumo("EQ-05", "Cortadora de cabilla (ficticia)", "día", _d("10"), "Alquiler ficticio"),
    Insumo("EQ-06", "Martillo demoledor (ficticio)", "día", _d("15"), "Alquiler ficticio"),
)


@dataclass(frozen=True)
class Plantilla:
    """Una partida típica: sus tres redacciones (la última, sin la palabra del oficio), su unidad,
    su rendimiento típico (unidad por día), sus insumos, el insumo `obligatorio` que la siembra
    puede quitar (`None`: no hay uno) y las unidades ajenas que puede poner."""

    nombre: str
    capitulo: str
    redacciones: tuple[str, str, str]
    unidad: str
    rendimiento: Decimal
    materiales: tuple[tuple[str, Decimal], ...]
    mano_obra: tuple[tuple[str, Decimal], ...]
    equipos: tuple[tuple[str, Decimal], ...]
    obligatorio: str | None
    unidades_ajenas: tuple[str, ...]
    escombro: Decimal | None = None


PLANTILLAS: tuple[Plantilla, ...] = (
    Plantilla(
        "friso",
        "311",
        (
            "Friso liso en paredes",
            "Frisado rústico de paredes exteriores",
            "Revoque liso de paredes",
        ),
        "m2",
        _d("10"),
        (("MT-01", _d("0.2")), ("MT-02", _d("0.05"))),
        (("MO-01", _d("1")), ("MO-02", _d("1"))),
        (("EQ-01", _d("0.5")),),
        "MT-01",
        ("m3", "kg"),
    ),
    Plantilla(
        "bloque",
        "321",
        (
            "Pared de bloque de arcilla de 15 cm",
            "Levantamiento de bloques de arcilla e=15 cm",
            "Mampostería de arcilla de 15 cm",
        ),
        "m2",
        _d("8"),
        (("MT-01", _d("0.1")), ("MT-02", _d("0.02")), ("MT-03", _d("12.5"))),
        (("MO-01", _d("1")), ("MO-02", _d("2"))),
        (("EQ-02", _d("2")),),
        "MT-03",
        ("m3", "kg"),
    ),
    Plantilla(
        "demolicion",
        "041",
        ("Demolición de friso existente", "Demoler friso en paredes", "Picado de friso existente"),
        "m2",
        _d("20"),
        (),
        (("MO-02", _d("2")),),
        (("EQ-06", _d("1")),),
        None,
        ("kg", "und"),
        escombro=_d("0.03"),
    ),
    Plantilla(
        "concreto",
        "351",
        (
            "Concreto f'c 250 kgf/cm2 en losa",
            "Suministro y vaciado de concreto en vigas",
            "Vaciado de losa maciza e=10 cm",
        ),
        "m3",
        _d("6"),
        (("MT-01", _d("7")), ("MT-02", _d("0.55")), ("MT-04", _d("0.75"))),
        (("MO-01", _d("1")), ("MO-02", _d("4"))),
        (("EQ-01", _d("1")), ("EQ-03", _d("1"))),
        "MT-01",
        ("m2", "kg"),
    ),
    Plantilla(
        "acero",
        "352",
        (
            "Acero de refuerzo fy 4200 en losa",
            "Suministro y colocación de cabillas",
            "Armado de losa con barras corrugadas",
        ),
        "kg",
        _d("250"),
        (("MT-05", _d("1.05")), ("MT-06", _d("0.02"))),
        (("MO-05", _d("1")), ("MO-02", _d("1"))),
        (("EQ-05", _d("1")),),
        "MT-05",
        ("m3", "m2"),
    ),
    Plantilla(
        "encofrado",
        "353",
        (
            "Encofrado de madera para losa",
            "Encofrado recto en vigas",
            "Formaleta de madera para columnas",
        ),
        "m2",
        _d("12"),
        (("MT-08", _d("1.1")), ("MT-09", _d("0.15"))),
        (("MO-06", _d("1")), ("MO-02", _d("1"))),
        (),
        "MT-08",
        ("m3", "kg"),
    ),
    Plantilla(
        "pintura",
        "411",
        (
            "Pintura de caucho en paredes interiores",
            "Pintura de caucho en techos",
            "Aplicación de caucho en paredes",
        ),
        "m2",
        _d("40"),
        (("MT-07", _d("0.08")), ("MT-10", _d("0.03"))),
        (("MO-04", _d("1")), ("MO-02", _d("1"))),
        (),
        "MT-07",
        ("m3", "kg"),
    ),
    Plantilla(
        "excavacion",
        "021",
        (
            "Excavación a máquina en tierra",
            "Excavación mecánica para fundaciones",
            "Corte de terreno con equipo pesado",
        ),
        "m3",
        _d("120"),
        (),
        (("MO-07", _d("1")), ("MO-02", _d("1"))),
        (("EQ-04", _d("1")),),
        "EQ-04",
        ("m2", "kg"),
        escombro=_d("1.2"),
    ),
    Plantilla(
        "ceramica",
        "421",
        (
            "Revestimiento de cerámica en paredes",
            "Colocación de cerámica en pisos",
            "Enchape de paredes con baldosa",
        ),
        "m2",
        _d("8"),
        (("MT-12", _d("1.05")), ("MT-13", _d("0.25"))),
        (("MO-01", _d("1")), ("MO-02", _d("1"))),
        (),
        "MT-12",
        ("m3", "kg"),
    ),
)

#: Variación del rendimiento de una partida sana, de la variante y de una siembra (× el típico).
_FACTOR_SANO = (_d("0.8"), _d("1"), _d("1.25"))
_FACTOR_VARIANTE = (_d("0.7"), _d("1.4"))
_FACTOR_SEMBRADO = (_d("0.1"), _d("0.2"), _d("5"), _d("10"))
_CANTIDADES = tuple(_d(c) for c in ("20", "50", "80", "120", "200", "350"))


# --- el plan de un libro (puro: la semilla decide todo) ------------------------------------------


def _por(valor: Decimal, factor: Decimal) -> Decimal:
    """El producto sin ceros de más («150», no «150,00»): así lo escribiría una persona."""
    return (valor * factor).normalize()


@dataclass(eq=False)  # cada renglón es él mismo: se busca y se indexa por identidad
class _Renglon:
    """Una partida del plan antes de construir el libro. `par` apunta al renglón original de una
    duplicada; `error` es lo que se le sembró (tipo, cambio, original)."""

    oficio: Plantilla
    redaccion: str
    rendimiento: Decimal
    cantidad: Decimal
    unidad: str
    quitado: str | None = None
    par: _Renglon | None = None
    error: tuple[str, str, str] | None = None
    sembrable: bool = True


def _renglones_sanos(rng: random.Random) -> list[_Renglon]:
    oficios = list(PLANTILLAS)
    rng.shuffle(oficios)
    renglones = [
        _Renglon(
            o,
            rng.choice(o.redacciones),
            _por(o.rendimiento, rng.choice(_FACTOR_SANO)),
            rng.choice(_CANTIDADES),
            o.unidad,
        )
        for o in oficios
    ]
    hermana = rng.choice(renglones)
    otra = rng.choice([r for r in hermana.oficio.redacciones if r != hermana.redaccion])
    variante = _Renglon(
        hermana.oficio,
        otra,
        _por(hermana.oficio.rendimiento, rng.choice(_FACTOR_VARIANTE)),
        rng.choice(_CANTIDADES),
        hermana.oficio.unidad,
        sembrable=False,
    )
    hermana.sembrable = False
    renglones.insert(rng.randrange(len(renglones) + 1), variante)
    return renglones


def _nombre(insumo: str) -> str:
    return next(i.descripcion for i in INSUMOS_BANCO if i.codigo == insumo)


def _sembrar(rng: random.Random, renglones: list[_Renglon], tipo: str, r: _Renglon) -> None:
    """Siembra `tipo` en el renglón `r` (para la duplicada, `r` es el original)."""
    r.sembrable = False
    if tipo == TipoSentido.COMPONENTE_FALTANTE:
        r.quitado = r.oficio.obligatorio
        cantidad = next(c for cod, c in _lineas(r.oficio) if cod == r.quitado)
        r.error = (
            tipo,
            f"se quitó {r.quitado} ({_nombre(r.quitado)}) del APU",
            f"{r.quitado} {_nombre(r.quitado)}: {texto_de_cifra(cantidad)}",
        )
    elif tipo == TipoSentido.RENDIMIENTO_FUERA_DE_RANGO:
        original, r.rendimiento = r.rendimiento, _por(r.rendimiento, rng.choice(_FACTOR_SEMBRADO))
        r.error = (
            tipo,
            f"rendimiento {texto_de_cifra(original)} -> {texto_de_cifra(r.rendimiento)}",
            texto_de_cifra(original),
        )
    elif tipo == TipoSentido.UNIDAD_INCORRECTA:
        original, r.unidad = r.unidad, rng.choice(r.oficio.unidades_ajenas)
        r.error = (tipo, f"unidad {original} -> {r.unidad}", original)
    else:
        otra = rng.choice([x for x in r.oficio.redacciones if x != r.redaccion])
        copia = replace(r, redaccion=otra, cantidad=rng.choice(_CANTIDADES), par=r)
        copia.error = (tipo, f"copia de otra partida con la redacción «{otra}»", "")
        despues = renglones.index(r) + 1
        renglones.insert(rng.randrange(despues, len(renglones) + 1), copia)


def _repartir(rng: random.Random, libros: int, por_tipo: int) -> list[list[str]]:
    """Los tipos que lleva cada libro: el reparto es parejo y la semilla decide cuál a cuál."""
    tipos = [t for t in TIPOS_SENTIDO for _ in range(por_tipo)]
    rng.shuffle(tipos)
    return [sorted(tipos[i::libros], key=TIPOS_SENTIDO.index) for i in range(libros)]


def _plan(rng: random.Random, tipos: Sequence[str]) -> list[_Renglon]:
    renglones = _renglones_sanos(rng)
    for tipo in tipos:  # la falta primero: no cabe en todos los oficios
        candidatos = [
            r
            for r in renglones
            if r.sembrable
            and r.par is None
            and (tipo != TipoSentido.COMPONENTE_FALTANTE or r.oficio.obligatorio is not None)
        ]
        if not candidatos:
            raise BancoInvalido(
                f"no caben {len(tipos)} errores en un libro de {len(renglones)} partidas"
            )
        _sembrar(rng, renglones, tipo, rng.choice(candidatos))
    return renglones


def _lineas(o: Plantilla) -> Iterator[tuple[str, Decimal]]:
    yield from (*o.materiales, *o.mano_obra, *o.equipos)


# --- construir, leer y ver ------------------------------------------------------------------------


def _apu(numero: int, r: _Renglon) -> ApuSint:
    def sin(lineas: tuple[tuple[str, Decimal], ...]) -> tuple[tuple[str, Decimal], ...]:
        return tuple(x for x in lineas if x[0] != r.quitado)

    return ApuSint(
        numero=numero,
        codigo=f"E.{r.oficio.capitulo}.000.{numero:03d}",
        descripcion=r.redaccion,
        unidad=r.unidad,
        cantidad=r.cantidad,
        rendimiento=r.rendimiento,
        materiales=sin(r.oficio.materiales),
        mano_obra=sin(r.oficio.mano_obra),
        equipos=sin(r.oficio.equipos),
        escombro=r.oficio.escombro,
    )


def _libro(libro_id: str, renglones: list[_Renglon]) -> tuple[LibroSentido, list[ErrorSembrado]]:
    apus = tuple(_apu(n, r) for n, r in enumerate(renglones, start=1))
    siembra = Siembra(insumos=INSUMOS_BANCO, obra=f"Obra ficticia {libro_id} (banco de sentido)")
    construido = construir_libro(apus, siembra)
    vista = vista_de_libro(leer_libro(construido.datos, f"{libro_id}.xlsx"))
    fila = {
        id(r): construido.filas_partida[a.nombre_hoja] for r, a in zip(renglones, apus, strict=True)
    }
    por_fila = {p.fila: p for p in vista}
    clave = []
    for r in renglones:
        if r.error is None:
            continue
        tipo, cambio, original = r.error
        f = fila[id(r)]
        p = por_fila[f]
        if tipo == TipoSentido.COMPONENTE_FALTANTE:
            celdas = (p.celdas["descripcion"],)
        elif tipo == TipoSentido.RENDIMIENTO_FUERA_DE_RANGO:
            celdas = (p.celdas["rendimiento"],)
        elif tipo == TipoSentido.UNIDAD_INCORRECTA:
            celdas = (p.celdas["unidad"],)
        else:
            par = fila[id(r.par)]
            original = f"la partida de la fila {par} ({r.par.redaccion})"
            celdas = (p.celdas["descripcion"], por_fila[par].celdas["descripcion"])
        clave.append(
            ErrorSembrado(
                libro_id, f, tipo, cambio, original, celdas, fila[id(r.par)] if r.par else None
            )
        )
    return LibroSentido(libro_id, vista, construido.datos), clave


def construir_banco(
    semilla: int = SEMILLA, libros: int = LIBROS, por_tipo: int = POR_TIPO
) -> Banco:
    """El banco: `libros` libros y `por_tipo` errores de cada tipo. Determinista (la semilla decide
    todo). `BancoInvalido` si queda vacío o si los errores no caben en los libros."""
    if libros < 1 or por_tipo < 1:
        raise BancoInvalido("un banco necesita al menos un libro y un error de cada tipo")
    rng = random.Random(semilla)
    todos, clave = [], []
    for n, tipos in enumerate(_repartir(rng, libros, por_tipo), start=1):
        libro, errores = _libro(f"LIB-{n:02d}", _plan(rng, tipos))
        todos.append(libro)
        clave.extend(errores)
    return Banco(tuple(todos), tuple(clave))


# --- JSON: escribir y leer (la entrada se valida una vez, aquí) -----------------------------------


def _json(datos: object) -> bytes:
    return (json.dumps(datos, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def _partida_a_json(p: PartidaVista) -> dict:
    return {
        "fila": p.fila,
        "descripcion": p.descripcion,
        "unidad": p.unidad,
        "hoja": p.hoja,
        "rendimiento": None if p.rendimiento is None else texto_de_cifra(p.rendimiento),
        "componentes": [
            {
                "codigo": c.codigo,
                "descripcion": c.descripcion,
                "unidad": c.unidad,
                "cantidad": texto_de_cifra(c.cantidad),
                "celda": c.celda,
            }
            for c in p.componentes
        ],
        "celdas": dict(p.celdas),
    }


def _error_a_json(e: ErrorSembrado) -> dict:
    return {
        "libro": e.libro,
        "fila": e.fila,
        "tipo": e.tipo,
        "cambio": e.cambio,
        "original": e.original,
        "celdas": list(e.celdas),
        "par": e.par,
    }


def _texto(dato: Mapping, campo: str, donde: str) -> str:
    valor = dato.get(campo)
    if not isinstance(valor, str) or not valor.strip():
        raise BancoInvalido(f"{donde}: el campo «{campo}» falta o está vacío")
    return valor


def _entero(dato: Mapping, campo: str, donde: str) -> int:
    valor = dato.get(campo)
    if type(valor) is not int or valor < 1:
        raise BancoInvalido(f"{donde}: el campo «{campo}» debe ser un entero positivo")
    return valor


def _cifra(dato: Mapping, campo: str, donde: str) -> Decimal:
    valor = leer_cifra(dato.get(campo))
    if valor is None or valor <= 0:
        raise BancoInvalido(
            f"{donde}: el campo «{campo}» no es una cifra positiva con coma decimal"
        )
    return valor


def _celdas(valor: object, donde: str) -> tuple[str, ...]:
    if (
        not isinstance(valor, list)
        or not valor
        or not all(isinstance(c, str) and _CELDA.match(c) for c in valor)
    ):
        raise BancoInvalido(f"{donde}: «celdas» debe ser una lista no vacía de HOJA!CELDA")
    return tuple(valor)


def _componente(dato: object, donde: str) -> Componente:
    if not isinstance(dato, dict):
        raise BancoInvalido(f"{donde}: un componente no es un objeto")
    (celda,) = _celdas([dato.get("celda")], donde)
    return Componente(
        _texto(dato, "codigo", donde),
        _texto(dato, "descripcion", donde),
        _texto(dato, "unidad", donde),
        _cifra(dato, "cantidad", donde),
        celda,
    )


def _partida(dato: object, donde: str) -> PartidaVista:
    if not isinstance(dato, dict):
        raise BancoInvalido(f"{donde}: una partida no es un objeto")
    donde = f"{donde}, fila {dato.get('fila')}"
    hoja = dato.get("hoja")
    if hoja is not None and not isinstance(hoja, str):
        raise BancoInvalido(f"{donde}: «hoja» debe ser texto o null")
    componentes, celdas = dato.get("componentes"), dato.get("celdas")
    if not isinstance(componentes, list) or not isinstance(celdas, dict):
        raise BancoInvalido(f"{donde}: «componentes» debe ser una lista y «celdas» un objeto")
    rendimiento = dato.get("rendimiento")
    campos = {
        "fila": _entero(dato, "fila", donde),
        "descripcion": _texto(dato, "descripcion", donde),
        "unidad": _texto(dato, "unidad", donde),
        "hoja": hoja,
        "rendimiento": None if rendimiento is None else _cifra(dato, "rendimiento", donde),
        "componentes": tuple(_componente(c, donde) for c in componentes),
        "celdas": {k: _celdas([v], donde)[0] for k, v in celdas.items()},
    }
    try:  # las reglas de la partida viven en PartidaVista (rendimiento, componentes y celdas)
        return PartidaVista(**campos)
    except ValueError as error:
        raise BancoInvalido(f"{donde}: {error}") from None


def _vista_de(ruta: Path, libro_id: str) -> tuple[PartidaVista, ...]:
    partidas = leer_json(ruta).get("partidas")
    if not isinstance(partidas, list) or not partidas:
        raise BancoInvalido(f"{libro_id}: la vista no trae partidas")
    return _sin_filas_repetidas(tuple(_partida(p, libro_id) for p in partidas), libro_id)


def _sin_filas_repetidas(
    vista: tuple[PartidaVista, ...], libro_id: str
) -> tuple[PartidaVista, ...]:
    filas = [p.fila for p in vista]
    if len(filas) != len(set(filas)):
        raise BancoInvalido(f"{libro_id}: la vista repite una fila")
    return vista


def _vista_del_libro(carpeta: Path, libro_id: str) -> tuple[PartidaVista, ...]:
    """F4 del peldaño 3: la vista de un libro cuyo índice no la nombra (el banco de evaluación,
    que Nicolaz no puede escribir), derivada del `.xlsx` con el lector y la traducción del producto,
    las mismas que escriben las vistas de un banco generado."""
    ruta = dentro_del_banco(carpeta, f"{libro_id}.xlsx", "indice.json")
    if not ruta.is_file():
        raise BancoInvalido(f"{libro_id}: el índice no nombra su vista y falta «{ruta.name}»")
    try:
        leido = leer_libro(ruta.read_bytes(), ruta.name)
    except ArchivoRechazado as error:
        raise BancoInvalido(f"{libro_id}: el libro no se puede leer ({error})") from None
    vista = vista_de_libro(leido)
    if not vista:
        raise BancoInvalido(f"{libro_id}: el libro no trae partidas")
    return _sin_filas_repetidas(vista, libro_id)


def vista_de_bytes(datos: bytes, nombre: str, libro_id: str) -> tuple[PartidaVista, ...]:
    """La vista de un libro dado por sus bytes, con el lector y la traducción del producto (F4):
    el peldaño 1 la saca de los bytes ya cargados, los que se envían (M1 de la revisión de F11)."""
    try:
        leido = leer_libro(datos, nombre)
    except ArchivoRechazado as error:
        raise BancoInvalido(f"{libro_id}: el libro no se puede leer ({error})") from None
    vista = vista_de_libro(leido)
    if not vista:
        raise BancoInvalido(f"{libro_id}: el libro no trae partidas")
    return _sin_filas_repetidas(vista, libro_id)


def vista_del_xlsx(carpeta: Path, libro_id: str) -> tuple[PartidaVista, ...]:
    """La vista del libro `libro_id` del banco de `carpeta`, leída de su `.xlsx` con el lector y la
    traducción del producto (F4), aunque el índice nombre su vista: el peldaño 1 la compara con la
    versionada antes de enviar B (F11)."""
    return _vista_del_libro(Path(carpeta), libro_id)


def _libro_del_indice(carpeta: Path, entrada: object) -> tuple[str, tuple[PartidaVista, ...]]:
    """El libro de una entrada del índice con su vista: la que nombra, o la derivada del libro."""
    if not isinstance(entrada, dict):
        raise BancoInvalido("indice.json: un libro no es un objeto")
    libro_id = _texto(entrada, "id", "indice.json")
    if entrada.get("vista") is None:
        return libro_id, _vista_del_libro(carpeta, libro_id)
    ruta = dentro_del_banco(carpeta, entrada.get("vista"), "indice.json")
    return libro_id, _vista_de(ruta, libro_id)


def _semilla(indice: Mapping[str, object]) -> int | None:
    """La semilla de un banco generado, o ninguna en el de evaluación (F3 del peldaño 3)."""
    semilla = indice.get("semilla")
    if type(semilla) is int:
        return semilla
    if semilla is None and indice.get("banco") == MARCA_DE_EVALUACION:
        return None
    raise BancoInvalido(
        "indice.json: la semilla debe ser un entero (el banco de evaluación no la trae, pero "
        f"lleva la marca «banco»: «{MARCA_DE_EVALUACION}»)"
    )


def _error(dato: object, libros: Mapping[str, tuple[PartidaVista, ...]]) -> ErrorSembrado:
    if not isinstance(dato, dict):
        raise BancoInvalido("clave: un error no es un objeto")
    libro = _texto(dato, "libro", "clave")
    if libro not in libros:
        raise BancoInvalido(f"clave: el libro «{libro}» no está en el banco")
    fila = _entero(dato, "fila", f"clave, {libro}")
    donde = f"clave, {libro}, fila {fila}"
    filas = {p.fila for p in libros[libro]}
    if fila not in filas:
        raise BancoInvalido(f"{donde}: la fila {fila} no es una partida del libro")
    par = dato.get("par")
    if par is not None and (type(par) is not int or par not in filas or par == fila):
        raise BancoInvalido(f"{donde}: el par debe ser otra partida del libro")
    campos = (libro, fila, _texto(dato, "tipo", donde), _texto(dato, "cambio", donde),
              _texto(dato, "original", donde), _celdas(dato.get("celdas"), donde), par)  # fmt: skip
    try:  # el tipo y la regla del par (solo en la duplicada) viven en ErrorSembrado
        return ErrorSembrado(*campos)
    except ValueError as error:
        raise BancoInvalido(f"{donde}: {error}") from None


def _clave(ruta: Path, libros: Mapping[str, tuple[PartidaVista, ...]]) -> tuple[ErrorSembrado, ...]:
    """La clave validada: no vacía, cada error bien formado, una partida con un solo error y dos
    duplicadas nunca con el mismo par."""
    errores = leer_json(ruta).get("errores")
    if not isinstance(errores, list) or not errores:
        raise BancoInvalido("la clave no trae ningún error")
    clave = tuple(_error(e, libros) for e in errores)
    pares = Counter((e.libro, e.par) for e in clave if e.par is not None)
    if repetido := next((p for p, n in pares.items() if n > 1), None):
        raise BancoInvalido(
            f"clave: dos duplicadas con el mismo par ({repetido[0]}, fila {repetido[1]}); el "
            "emparejamiento no sabría a cuál acreditar un aviso sobre el original"
        )
    partidas = Counter((e.libro, e.fila) for e in clave)
    if repetida := next((p for p, n in partidas.items() if n > 1), None):
        raise BancoInvalido(
            f"clave: la partida {repetida[0]}, fila {repetida[1]}, aparece dos veces"
        )
    return clave


def cargar_banco(carpeta: Path) -> BancoCargado:
    """El banco de `carpeta` (índice, vistas y clave), validado; `BancoInvalido` si algo no cuadra:
    vacío, un archivo que falta o sale de la carpeta, una partida o un error mal formados, o dos
    errores en la misma partida. Un libro sin vista en el índice la toma de su `.xlsx` (F4), y el
    banco de evaluación no trae semilla (F3)."""
    carpeta = Path(carpeta)
    ruta_indice = carpeta / "indice.json"
    if not ruta_indice.is_file():
        raise BancoInvalido(
            f"«{carpeta}» no tiene indice.json: genere el banco con "
            "scripts/medicion_ia/banco_sentido.py --destino <carpeta>."
        )
    indice = leer_json(ruta_indice)
    entradas = indice.get("libros")
    if not isinstance(entradas, list) or not entradas:
        raise BancoInvalido("indice.json no lista ningún libro")
    libros = dict(_libro_del_indice(carpeta, entrada) for entrada in entradas)
    ruta_clave = dentro_del_banco(carpeta, indice.get("clave"), "indice.json")
    clave = _clave(ruta_clave, libros)
    marca = indice.get("banco")
    return BancoCargado(
        _semilla(indice), libros, clave, ruta_indice, ruta_clave,
        marca if isinstance(marca, str) else None,
    )  # fmt: skip


# --- escribir el banco ----------------------------------------------------------------------------


def generar_banco(
    destino: Path,
    *,
    semilla: int = SEMILLA,
    libros: int = LIBROS,
    por_tipo: int = POR_TIPO,
    binarios: bool = True,
    raiz_repo: Path = RAIZ,
) -> Banco:
    """Escribe el banco en `destino`: `LIB-nn.json` (la vista), `LIB-nn.xlsx` (si `binarios`),
    `clave.json` e `indice.json`, con fin de línea LF.

    Con `binarios` sigue la regla de toda medición (`destino_seguro`): fuera de todo repositorio
    (un `.xlsx` versionado rompe `scripts/meta_datos.py`, D4) y sin sobrescribir; se comprueba
    sobre `indice.json`, lo último que se escribe, antes de escribir nada. Sin binarios se puede
    regenerar la fixture versionada dentro del repositorio."""
    destino = Path(destino)
    if binarios:
        destino_seguro(destino / "indice.json", Path(raiz_repo))
    banco = construir_banco(semilla, libros, por_tipo)
    destino.mkdir(parents=True, exist_ok=True)
    for libro in banco.libros:
        vista = {"id": libro.id, "partidas": [_partida_a_json(p) for p in libro.partidas]}
        (destino / f"{libro.id}.json").write_bytes(_json(vista))
        if binarios:
            (destino / f"{libro.id}.xlsx").write_bytes(libro.datos)
    clave = {
        "descripcion": "Clave de la siembra de errores de sentido (tarjeta E0-04)",
        "errores": [_error_a_json(e) for e in banco.clave],
    }
    (destino / "clave.json").write_bytes(_json(clave))
    indice = {
        "descripcion": "Banco ficticio de DESARROLLO de errores de sentido en APU (tarjeta E0-04)",
        "generador": "scripts/medicion_ia/banco_sentido.py",
        "semilla": semilla,
        "libros": [{"id": lib.id, "vista": f"{lib.id}.json"} for lib in banco.libros],
        "clave": "clave.json",
    }
    (destino / "indice.json").write_bytes(_json(indice))
    return banco


def main(argv: list[str] | None = None) -> int:
    analizador = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    analizador.add_argument("--destino", required=True, help="carpeta donde se escribe el banco")
    analizador.add_argument("--semilla", type=int, default=SEMILLA, help="semilla determinista")
    analizador.add_argument("--libros", type=int, default=LIBROS, help="libros del banco")
    analizador.add_argument("--por-tipo", type=int, default=POR_TIPO, help="errores de cada tipo")
    analizador.add_argument(
        "--sin-libros",
        action="store_true",
        help="solo vistas, clave e índice (la fixture versionada, sin los .xlsx)",
    )
    analizador.add_argument("--raiz-repo", default=str(RAIZ))
    args = analizador.parse_args(argv)
    try:
        banco = generar_banco(
            Path(args.destino),
            semilla=args.semilla,
            libros=args.libros,
            por_tipo=args.por_tipo,
            binarios=not args.sin_libros,
            raiz_repo=Path(args.raiz_repo),
        )
    except DestinoInvalido as error:
        print(f"{error} Use otra carpeta, o --sin-libros para regenerar la fixture versionada.")
        return 2
    except BancoInvalido as error:
        print(error)
        return 2
    n = len(banco.libros)
    partidas = sum(len(lib.partidas) for lib in banco.libros)
    print(
        f"Banco de {len(banco.clave)} errores en {n} {'libro' if n == 1 else 'libros'} "
        f"({partidas} partidas) escrito en {args.destino}. Es de DESARROLLO: su cifra es una "
        "cota optimista."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
