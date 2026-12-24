"""Reglas L10 (PDF simple) y L11 (totales impresos contra el libro) sobre el PDF ya leído.

Reciben `PdfSimple` o `TotalesImpresos` (nunca abren un PDF) y devuelven `Hallazgo`. L10 son las
reglas del documento que no se contradice a sí mismo; L11, el cotejo del total impreso con el
libro que se audita.
"""

from __future__ import annotations

import difflib
from collections.abc import Iterable, Sequence
from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING

from adapters.hoja_empresa.pdf_base import (
    _RE_PORCENTAJE,
    _REGLA_COTEJO,
    _REGLA_PDF,
    _SUB_ARITMETICA,
    _SUB_COMPUTOS,
    _SUB_INCOHERENTE,
    _SUB_NOTA,
    _SUB_PENDIENTE,
    _SUB_SUMA,
    _SUB_UNIDADES,
    TOLERANCIA,
    UMBRAL_SIMILITUD,
    PdfSimple,
    RenglonPdf,
    TotalesImpresos,
    _es_longitud,
    _expresion,
    _fmt,
    _normalizar,
    _numero,
)
from core.contracts.verificacion import Hallazgo, Severidad

if TYPE_CHECKING:
    from adapters.hoja_empresa.modelo import LibroLeido

# --- L10: reglas del PDF simple -------------------------------------------------------------------


def _origen(pdf: PdfSimple, r: RenglonPdf) -> str:
    if r.item:
        return f"PDF:{pdf.nombre}:p{r.pagina}:item{r.item}"
    return f"PDF:{pdf.nombre}:p{r.pagina}:«{r.descripcion[:40]}»"


def _origen_total(pdf: PdfSimple, renglones: Sequence[RenglonPdf]) -> str:
    pagina = renglones[-1].pagina if renglones else 1
    return f"PDF:{pdf.nombre}:p{pagina}:total"


def _nombre_renglon(r: RenglonPdf) -> str:
    return f"ítem {r.item or '(sin número)'} «{r.descripcion}»"


def _hallazgo(
    subtipo: str,
    severidad: Severidad,
    detalle: str,
    origen_ids: Iterable[str],
    impacto: Decimal | None = None,
    observado: Decimal | None = None,
    esperado: Decimal | None = None,
) -> Hallazgo:
    return Hallazgo(
        regla=_REGLA_PDF,
        severidad=severidad,
        descripcion=f"{subtipo}: {detalle}",
        impacto=impacto,
        origen_ids=tuple(origen_ids),
        valor_observado=observado,
        valor_esperado=esperado,
    )


def _regla_unidades(pdf: PdfSimple) -> list[Hallazgo]:
    """H14: el "Total computos métricos" suma metros con piezas, una cifra sin unidad."""
    if pdf.total_computos is None:
        return []
    por_unidad: dict[str, Decimal] = {}
    for r in pdf.computos:
        if r.cantidad is not None and r.unidad:
            clave = r.unidad.strip()
            por_unidad[clave] = por_unidad.get(clave, Decimal(0)) + r.cantidad
    if len({_normalizar(u) for u in por_unidad}) < 2:
        return []
    partes = " + ".join(f"{u} {_fmt(v)}" for u, v in por_unidad.items())
    return [
        _hallazgo(
            _SUB_UNIDADES,
            Severidad.ADVERTENCIA,
            f"el «Total computos métricos» ({_fmt(pdf.total_computos)}) suma cantidades de "
            f"unidades distintas ({partes}); la cifra no mide nada",
            [_origen_total(pdf, pdf.computos)],
            observado=pdf.total_computos,
        )
    ]


def _regla_filas(pdf: PdfSimple) -> list[Hallazgo]:
    """H13 y H17: cada fila del presupuesto debe cumplir cantidad × precio = total.

    Si no lo cumple, primero se mira si el total corresponde a otra cantidad de unidades de precio
    (el precio viene como `3*99.75`, o la unidad es de longitud y total ÷ precio es un entero
    distinto de la cantidad): eso es una incoherencia de unidad, el monto es el que se quiso y no
    hay impacto. Si no, es un error de aritmética y el impacto es lo que el total cobra de más.
    """
    hallazgos: list[Hallazgo] = []
    for r in pdf.presupuesto:
        if r.total is None:
            continue
        origen = [_origen(pdf, r)]
        expresion = _expresion(r.precio_texto) if r.precio is None else None
        if expresion is not None:
            veces, unitario = expresion
            producto = veces * unitario
            if r.cantidad is not None and r.cantidad != veces:
                esperado = r.cantidad * unitario
                hallazgos.append(
                    _hallazgo(
                        _SUB_INCOHERENTE,
                        Severidad.ERROR,
                        f"{_nombre_renglon(r)}: el precio está escrito como «{r.precio_texto}» "
                        f"({_fmt(veces)} × {_fmt(unitario)}), así que el total "
                        f"{_fmt(r.total)} cobra {_fmt(veces)} unidades de precio y no "
                        f"{_fmt(r.cantidad)} {r.unidad}; con {_fmt(r.cantidad)} {r.unidad} a "
                        f"{_fmt(unitario)} serían {_fmt(esperado)}",
                        origen,
                        observado=r.total,
                        esperado=esperado,
                    )
                )
            diferencia = r.total - producto
            if abs(diferencia) > TOLERANCIA:
                hallazgos.append(
                    _hallazgo(
                        _SUB_ARITMETICA,
                        Severidad.ERROR,
                        f"{_nombre_renglon(r)}: «{r.precio_texto}» = {_fmt(producto)} y el PDF "
                        f"imprime {_fmt(r.total)} ({_fmt(diferencia, signo=True)})",
                        origen,
                        impacto=diferencia,
                        observado=r.total,
                        esperado=producto,
                    )
                )
            continue
        if r.cantidad is None or r.precio is None:
            continue
        calculado = r.cantidad * r.precio
        diferencia = r.total - calculado
        if abs(diferencia) <= TOLERANCIA:
            continue
        if _es_longitud(r.unidad) and r.precio > 0:
            veces = (r.total / r.precio).quantize(Decimal(1), rounding=ROUND_HALF_UP)
            if veces >= 1 and veces != r.cantidad and abs(veces * r.precio - r.total) <= TOLERANCIA:
                hallazgos.append(
                    _hallazgo(
                        _SUB_INCOHERENTE,
                        Severidad.ERROR,
                        f"{_nombre_renglon(r)}: {_fmt(r.cantidad)} {r.unidad} × "
                        f"{_fmt(r.precio)} = {_fmt(calculado)}, pero el total {_fmt(r.total)} "
                        f"es {_fmt(veces)} × {_fmt(r.precio)}: el precio es por pieza (rollo, "
                        f"tubo) y la cantidad está en {r.unidad}",
                        origen,
                        observado=r.total,
                        esperado=calculado,
                    )
                )
                continue
        hallazgos.append(
            _hallazgo(
                _SUB_ARITMETICA,
                Severidad.ERROR,
                f"{_nombre_renglon(r)}: {_fmt(r.cantidad)} × {_fmt(r.precio)} = "
                f"{_fmt(calculado)} y el PDF imprime {_fmt(r.total)} "
                f"({_fmt(diferencia, signo=True)})",
                origen,
                impacto=diferencia,
                observado=r.total,
                esperado=calculado,
            )
        )
    return hallazgos


def _similitud(a: str, b: str) -> Decimal:
    """1 si las descripciones normalizadas son iguales; 0,95 si una es prefijo de la otra (la
    página de presupuesto trunca la descripción al ancho de la celda); si no, la razón de
    `difflib`."""
    na, nb = _normalizar(a), _normalizar(b)
    if not na or not nb:
        return Decimal(0)
    if na == nb:
        return Decimal(1)
    if min(len(na), len(nb)) >= 8 and (na.startswith(nb) or nb.startswith(na)):
        return Decimal("0.95")
    return Decimal(str(round(difflib.SequenceMatcher(None, na, nb).ratio(), 4)))


def _emparejar(
    computos: Sequence[RenglonPdf], presupuesto: Sequence[RenglonPdf]
) -> list[tuple[int, int]]:
    """Emparejamiento uno a uno, voraz y determinista: primero los pares más parecidos; a igual
    parecido, el que aparece antes en cada tabla."""
    candidatos = sorted(
        (
            (-s, i, j)
            for i, c in enumerate(computos)
            for j, p in enumerate(presupuesto)
            if (s := _similitud(c.descripcion, p.descripcion)) >= UMBRAL_SIMILITUD
        ),
    )
    usados_c: set[int] = set()
    usados_p: set[int] = set()
    pares = []
    for _, i, j in candidatos:
        if i in usados_c or j in usados_p:
            continue
        usados_c.add(i)
        usados_p.add(j)
        pares.append((i, j))
    return sorted(pares)


def _fila_cuadra(r: RenglonPdf) -> bool:
    return (
        r.cantidad is not None
        and r.precio is not None
        and r.total is not None
        and abs(r.cantidad * r.precio - r.total) <= TOLERANCIA
    )


def _regla_computos(pdf: PdfSimple) -> list[Hallazgo]:
    """H16: la página de cómputos y la de presupuesto del mismo PDF deben decir lo mismo.

    Cantidad distinta en un par emparejado: ERROR, con impacto (presupuesto − cómputos) × precio
    solo si la fila del presupuesto cuadra (si no cuadra, el precio no es por la unidad impresa y
    el producto no significaría nada). Unidad distinta o renglón sin pareja: ADVERTENCIA.
    """
    if not pdf.computos or not pdf.presupuesto:
        return []
    pares = _emparejar(pdf.computos, pdf.presupuesto)
    hallazgos: list[Hallazgo] = []
    for i, j in pares:
        c, p = pdf.computos[i], pdf.presupuesto[j]
        origen = [_origen(pdf, c), _origen(pdf, p)]
        if c.cantidad is not None and p.cantidad is not None and c.cantidad != p.cantidad:
            impacto = (
                (p.cantidad - c.cantidad) * p.precio
                if _fila_cuadra(p) and p.precio is not None
                else None
            )
            efecto = (
                f"; el presupuesto cobra {_fmt(impacto, signo=True)} respecto de lo medido"
                if impacto is not None
                else ""
            )
            hallazgos.append(
                _hallazgo(
                    _SUB_COMPUTOS,
                    Severidad.ERROR,
                    f"«{p.descripcion}»: {_fmt(c.cantidad)} {c.unidad} en cómputos (ítem "
                    f"{c.item}) y {_fmt(p.cantidad)} {p.unidad} en el presupuesto (ítem "
                    f"{p.item}){efecto}",
                    origen,
                    impacto=impacto,
                    observado=p.cantidad,
                    esperado=c.cantidad,
                )
            )
        if c.unidad and p.unidad and _normalizar(c.unidad) != _normalizar(p.unidad):
            hallazgos.append(
                _hallazgo(
                    _SUB_COMPUTOS,
                    Severidad.ADVERTENCIA,
                    f"«{p.descripcion}»: unidad «{c.unidad}» en cómputos y «{p.unidad}» en el "
                    f"presupuesto",
                    origen,
                )
            )
    emparejados_c = {i for i, _ in pares}
    emparejados_p = {j for _, j in pares}
    for i, c in enumerate(pdf.computos):
        if i not in emparejados_c:
            hallazgos.append(
                _hallazgo(
                    _SUB_COMPUTOS,
                    Severidad.ADVERTENCIA,
                    f"{_nombre_renglon(c)} de cómputos ({_fmt(c.cantidad) if c.cantidad else 's/c'}"
                    f" {c.unidad}) no tiene renglón en el presupuesto",
                    [_origen(pdf, c)],
                    observado=c.cantidad,
                )
            )
    for j, p in enumerate(pdf.presupuesto):
        if j not in emparejados_p:
            hallazgos.append(
                _hallazgo(
                    _SUB_COMPUTOS,
                    Severidad.ADVERTENCIA,
                    f"{_nombre_renglon(p)} del presupuesto (total "
                    f"{_fmt(p.total) if p.total is not None else 's/t'}) no tiene renglón en "
                    f"los cómputos",
                    [_origen(pdf, p)],
                    observado=p.total,
                )
            )
    return hallazgos


def _notas_unicas(pdf: PdfSimple) -> list[str]:
    """Las notas normalizadas, sin repetir (el PDF 002 repite notas copiadas del 001)."""
    vistas: dict[str, None] = {}
    for nota in pdf.notas:
        vistas.setdefault(_normalizar(nota), None)
    return list(vistas)


def _hallazgos_de_pendientes(pdf: PdfSimple, notas: list[str]) -> list[Hallazgo]:
    pendientes = [n for n in notas if "en veremos" in n or "pendiente" in n or "por confirmar" in n]
    resaltados = [r for r in pdf.presupuesto if r.resaltado] or [
        r for r in pdf.computos if r.resaltado
    ]
    if not pendientes:
        return [
            _hallazgo(
                _SUB_PENDIENTE,
                Severidad.INFO,
                f"{_nombre_renglon(r)} está resaltado y ninguna nota explica por qué",
                [_origen(pdf, r)],
            )
            for r in resaltados
        ]
    hallazgos = [
        _hallazgo(
            _SUB_PENDIENTE,
            Severidad.ADVERTENCIA,
            f"{_nombre_renglon(r)}{f' ({_fmt(r.total)})' if r.total is not None else ''} está "
            f"resaltado y una nota dice que ese precio está «en veremos»; el total lo suma como "
            f"precio firme",
            [_origen(pdf, r)],
            observado=r.total,
        )
        for r in resaltados
    ]
    if not resaltados:
        hallazgos.append(
            _hallazgo(
                _SUB_PENDIENTE,
                Severidad.ADVERTENCIA,
                "una nota dice que hay un precio «en veremos» y ningún renglón está "
                "resaltado: no se puede saber cuál es",
                [f"PDF:{pdf.nombre}:notas"],
            )
        )
    return hallazgos


def _nota_de_mano_de_obra(pdf: PdfSimple, pct: Decimal) -> Hallazgo:
    impacto = observado = esperado = None
    cifra = ""
    if pdf.total_impreso is not None:
        impacto = (pdf.total_impreso * pct / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        observado, esperado = pdf.total_impreso, pdf.total_impreso + impacto
        cifra = (
            f"; el TOTAL PRESUPUESTO ({_fmt(pdf.total_impreso)}) no la incluye. Lectura "
            f"mínima: {_fmt(pct)} % del total impreso = {_fmt(impacto)} (si el % es sobre "
            f"el total con mano de obra, es más)"
        )
    return _hallazgo(
        _SUB_NOTA,
        Severidad.ERROR,
        f"una nota declara la mano de obra como el {_fmt(pct)} % del presupuesto total "
        f"y ningún renglón la incluye: la mano de obra declarada no está en el total"
        f"{cifra}",
        [f"PDF:{pdf.nombre}:notas", _origen_total(pdf, pdf.presupuesto)],
        impacto=impacto,
        observado=observado,
        esperado=esperado,
    )


def _regla_notas(pdf: PdfSimple) -> list[Hallazgo]:
    """H15: notas que cambian el sentido del total.

    - Precio "en veremos" (o pendiente) y un renglón resaltado: el total lo cuenta como firme.
    - La mano de obra declarada como un % del total sin un renglón de mano de obra: el total no la
      incluye. El impacto es la lectura mínima (el % sobre el total impreso).
    - Una nota sobre misceláneos sin renglón de misceláneos: nota copiada de otro presupuesto.
    """
    notas = _notas_unicas(pdf)
    hallazgos = _hallazgos_de_pendientes(pdf, notas)
    descripciones = [_normalizar(r.descripcion) for r in pdf.presupuesto]
    if not any("mano de obra" in d for d in descripciones):
        buscados = ((n, _RE_PORCENTAJE.search(n)) for n in notas if "mano de obra" in n)
        pcts = [_numero(m.group(1)) for _, m in buscados if m is not None]
        hallazgos += [_nota_de_mano_de_obra(pdf, pct) for pct in pcts if pct is not None]

    palabras = ("micelaneo", "miscelaneo")
    sin_renglon = not any(m in d for d in descripciones for m in palabras)
    if pdf.presupuesto and sin_renglon and any(m in n for n in notas for m in palabras):
        hallazgos.append(
            _hallazgo(
                _SUB_NOTA,
                Severidad.ADVERTENCIA,
                "una nota habla de los misceláneos y el presupuesto no tiene renglón de "
                "misceláneos (¿nota copiada de otro presupuesto?)",
                [f"PDF:{pdf.nombre}:notas"],
            )
        )
    return hallazgos


def _regla_sumas(pdf: PdfSimple) -> list[Hallazgo]:
    """La suma de los renglones debe dar el total impreso (y la de cantidades, el de cómputos)."""
    hallazgos: list[Hallazgo] = []
    if pdf.presupuesto:
        origen = [_origen_total(pdf, pdf.presupuesto)]
        if pdf.total_impreso is None:
            hallazgos.append(
                _hallazgo(
                    _SUB_SUMA,
                    Severidad.ADVERTENCIA,
                    "no se encontró la línea «TOTAL PRESUPUESTO»: la suma no se puede cotejar",
                    origen,
                )
            )
        else:
            suma = sum((r.total for r in pdf.presupuesto if r.total is not None), Decimal(0))
            diferencia = pdf.total_impreso - suma
            if abs(diferencia) > TOLERANCIA:
                hallazgos.append(
                    _hallazgo(
                        _SUB_SUMA,
                        Severidad.ERROR,
                        f"los renglones del presupuesto suman {_fmt(suma)} y el TOTAL "
                        f"PRESUPUESTO impreso es {_fmt(pdf.total_impreso)} "
                        f"({_fmt(diferencia, signo=True)})",
                        origen,
                        impacto=diferencia,
                        observado=pdf.total_impreso,
                        esperado=suma,
                    )
                )
    if pdf.computos and pdf.total_computos is not None:
        suma = sum((r.cantidad for r in pdf.computos if r.cantidad is not None), Decimal(0))
        diferencia = pdf.total_computos - suma
        if abs(diferencia) > TOLERANCIA:
            hallazgos.append(
                _hallazgo(
                    _SUB_SUMA,
                    Severidad.ERROR,
                    f"las cantidades de los cómputos suman {_fmt(suma)} y el «Total computos "
                    f"métricos» impreso es {_fmt(pdf.total_computos)}",
                    [_origen_total(pdf, pdf.computos)],
                    observado=pdf.total_computos,
                    esperado=suma,
                )
            )
    return hallazgos


def reglas_pdf_simple(pdf: PdfSimple) -> list[Hallazgo]:
    """Regla L10 (documento sin modelo): todo lo que el PDF dice de sí mismo y no cuadra.

    Orden fijo (determinista): unidades mezcladas en el total de cómputos, filas (incoherencia
    de unidad y aritmética), cómputos contra presupuesto, notas, sumas contra totales impresos.
    """
    return [
        *_regla_unidades(pdf),
        *_regla_filas(pdf),
        *_regla_computos(pdf),
        *_regla_notas(pdf),
        *_regla_sumas(pdf),
    ]


def _origen_libro(libro: LibroLeido, clave_total: str) -> str:
    """La celda del libro que guarda el total, por su nombre definido; si el libro no lo define,
    `<libro>:<nombre>`."""
    referencia = libro.nombres.get(clave_total, "")
    limpia = referencia.lstrip("=").replace("$", "").replace("'", "")
    return limpia or f"{libro.nombre}:{clave_total}"


def cotejar_con_libro(totales: TotalesImpresos, libro: LibroLeido) -> list[Hallazgo]:
    """Regla L11: el subtotal, el IVA y el total impresos en el PDF entregado deben ser los del
    libro (`SUBSINIVA`, `IVATOT`, `TOTALGEN`). Si no, el libro no es la versión entregada.

    Diferencia > 0,005: ERROR, con el valor del PDF como observado, el del libro como esperado e
    impacto = PDF − libro. Si un lado no tiene la cifra, ADVERTENCIA (no se pudo cotejar). Si todo
    coincide, lista vacía.
    """
    pagina = f":p{totales.pagina}" if totales.pagina else ""
    origen_pdf = f"PDF:{totales.nombre}{pagina}"
    contexto = f" (bloque «{totales.opcion}»)" if totales.bloques > 1 and totales.opcion else ""
    hallazgos: list[Hallazgo] = []
    for clave_total, etiqueta, valor_pdf in (
        ("SUBSINIVA", "subtotal sin IVA", totales.subtotal),
        ("IVATOT", "IVA", totales.iva),
        ("TOTALGEN", "total con IVA", totales.total),
    ):
        valor_libro = libro.totales.get(clave_total)
        origen = (origen_pdf, _origen_libro(libro, clave_total))
        if valor_pdf is None or valor_libro is None:
            falta = "el PDF" if valor_pdf is None else "el libro"
            hallazgos.append(
                Hallazgo(
                    regla=_REGLA_COTEJO,
                    severidad=Severidad.ADVERTENCIA,
                    descripcion=f"{etiqueta}: {falta} no trae la cifra; no se pudo cotejar el "
                    f"PDF entregado con el libro",
                    origen_ids=origen,
                    valor_observado=valor_pdf,
                    valor_esperado=valor_libro,
                )
            )
            continue
        diferencia = valor_pdf - valor_libro
        if abs(diferencia) <= TOLERANCIA:
            continue
        hallazgos.append(
            Hallazgo(
                regla=_REGLA_COTEJO,
                severidad=Severidad.ERROR,
                descripcion=(
                    f"{etiqueta}: el PDF entregado imprime {_fmt(valor_pdf)}{contexto} y el "
                    f"libro da {_fmt(valor_libro)} ({_fmt(diferencia, signo=True)}); el libro no "
                    f"es la versión entregada"
                ),
                impacto=diferencia,
                origen_ids=origen,
                valor_observado=valor_pdf,
                valor_esperado=valor_libro,
            )
        )
    return hallazgos
