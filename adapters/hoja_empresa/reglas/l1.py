"""L1 Referencia desalineada: una celda lee de un APU un dato que no es el que su rótulo dice
(en PRESUPUESTO, en el cronograma, en AUX y en las otras hojas). El complemento del BUSCARV vive en
`reglas_calculo.py` (`l1_buscarv`).
"""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal

from adapters.hoja_empresa.modelo import ApuLeido, Celda, Rotulo
from adapters.hoja_empresa.perfil import normalizar
from adapters.hoja_empresa.reglas_contexto import (
    _CERO,
    _NOMBRE_ROTULO,
    _ORDEN_DESGLOSE,
    _Contexto,
    _filas,
    _n0,
    _num,
    _partir,
    _valor,
)
from core.contracts.verificacion import Hallazgo, Severidad

# --- L1 Referencia desalineada --------------------------------------------------------------------


def _rotulo_de_columna(ctx: _Contexto) -> dict[str, Rotulo]:
    cp = ctx.perfil.columnas_presupuesto
    out = {cp["rendimiento"]: Rotulo.REND}
    out.update(dict(zip(ctx.perfil.columnas_desglose, _ORDEN_DESGLOSE, strict=False)))
    return out


def _l1_comparar(
    ctx: _Contexto,
    origen: Celda,
    leida: Celda,
    apu: ApuLeido,
    r: Rotulo,
    quien: str,
    efecto: str,
    apu_leido: str | None = None,
) -> Hallazgo | None:
    """Compara la celda leída con la clase del rótulo `r` en `apu`; hallazgo si no coincide."""
    correcta, equivalentes = ctx.equivalentes(apu, r)
    v_leido = ctx.an.valor(leida)
    if apu_leido is None and str(leida) in equivalentes:
        return None
    nombre = _NOMBRE_ROTULO[r]
    if correcta is None:
        if _n0(v_leido) == 0:
            return None
        return Hallazgo(
            regla="L1",
            severidad=Severidad.ERROR,
            descripcion=(
                f"{origen} ({quien}) lee {leida} (valor {_valor(v_leido)}) como {nombre}, pero "
                f"{apu.hoja} no tiene ese rótulo: el valor correcto es 0. {efecto}"
            ),
            origen_ids=(str(origen), str(leida)),
            valor_observado=_num(v_leido),
            valor_esperado=_CERO,
        )
    v_ok = ctx.an.valor(correcta)
    if apu_leido is not None:
        motivo = (
            f"lee la hoja {apu_leido}, pero la partida está unida a {apu.hoja}: el {nombre} "
            f"correcto está en {correcta}"
        )
    else:
        motivo = f"el {nombre} de {apu.hoja} está en {correcta}"
    return Hallazgo(
        regla="L1",
        severidad=Severidad.ERROR,
        descripcion=(
            f"{origen} ({quien}) lee {leida} (valor {_valor(v_leido)}) como {nombre}; {motivo} "
            f"(valor {_valor(v_ok)}). {efecto}"
        ),
        origen_ids=(str(origen), str(leida), str(correcta)),
        valor_observado=_num(v_leido),
        valor_esperado=_num(v_ok),
    )


def _l1_presupuesto(ctx: _Contexto) -> list[Hallazgo]:
    mapa = _rotulo_de_columna(ctx)
    out: list[Hallazgo] = []
    for p in ctx.libro.partidas:
        if p.hoja_apu is None or p.hoja_apu not in ctx.apus:
            continue
        apu = ctx.apus[p.hoja_apu]
        for letra, r in mapa.items():
            origen = Celda(ctx.h_pres, f"{letra}{p.fila}")
            f = ctx.an.formula(origen)
            if not f:
                continue
            for lec in ctx.an.lecturas(f, ctx.h_pres):
                if lec.destino.hoja not in ctx.hojas_apu:
                    continue
                otro = lec.destino.hoja if lec.destino.hoja != apu.hoja else None
                efecto = (
                    "Efecto: la columna REND. muestra un rendimiento que no es el de la partida."
                    if r is Rotulo.REND
                    else f"Efecto: el {_NOMBRE_ROTULO[r]} de la fila no es el de su APU."
                )
                h = _l1_comparar(
                    ctx, origen, lec.destino, apu, r, f"partida {p.numero}", efecto, otro
                )
                if h is not None:
                    out.append(h)
    return out


def _l1_cronograma(ctx: _Contexto, hoja: str) -> list[Hallazgo]:
    out: list[Hallazgo] = []
    for k in ctx.formulas_de.get(hoja, ()):
        f = ctx.libro.formulas[k]
        origen = Celda(hoja, k.split("!", 1)[1])
        _, fila = _partir(origen.ref)
        for lec in ctx.an.lecturas(f, hoja):
            apu = ctx.apus.get(lec.destino.hoja)
            if apu is None:
                continue
            numero = next(
                (v for c, v in ctx.por_fila.get((hoja, fila), ()) if isinstance(v, Decimal)), None
            )
            quien = f"partida {int(numero)}" if numero is not None else f"fila {fila}"
            v = _n0(ctx.an.valor(lec.destino))
            efecto = (
                "Efecto: la duración de la partida da 0 días y la curva S, el avance planificado "
                "y la holgura quedan falseados."
                if v == 0
                else "Efecto: la duración de la partida se calcula con otro rendimiento y la "
                "curva S y el avance planificado quedan falseados."
            )
            h = _l1_comparar(ctx, origen, lec.destino, apu, Rotulo.REND, quien, efecto)
            if h is not None:
                out.append(h)
    return out


def _l1_aux(ctx: _Contexto, hoja: str) -> list[Hallazgo]:
    """AUX lee filas fijas de cada APU: una fila por línea de insumo y una celda de escombro."""
    filas_leidas: dict[str, set[int]] = defaultdict(set)
    primera: dict[str, str] = {}
    escombro: dict[str, tuple[Celda, Celda]] = {}
    for k in ctx.formulas_de.get(hoja, ()):
        origen = Celda(hoja, k.split("!", 1)[1])
        _, fila = _partir(origen.ref)
        for lec in ctx.an.lecturas(ctx.libro.formulas[k], hoja):
            if lec.destino.hoja not in ctx.apus:
                continue
            ah = lec.destino.hoja
            if lec.fila_variable:
                filas_leidas[ah].add(_partir(lec.destino.ref)[1])
                primera.setdefault(ah, str(origen))
            elif _seccion_escombro(ctx, hoja, fila):
                escombro.setdefault(ah, (origen, lec.destino))
    out: list[Hallazgo] = []
    for ah in sorted(set(filas_leidas) | set(escombro), key=ctx.libro.hojas.index):
        apu = ctx.apus[ah]
        col_cod = ctx.perfil.columnas_linea["codigo"]
        lineas = {_partir(ln.celda_codigo.ref)[1]: ln.codigo for ln in apu.lineas}
        partes: list[str] = []
        origenes: list[str] = []
        observado = esperado = None
        if ah in filas_leidas:
            leidas = filas_leidas[ah]
            faltan = sorted(set(lineas) - leidas)
            de_mas = sorted(
                f
                for f in leidas - set(lineas)
                if ctx.an.valor(Celda(ah, f"{col_cod}{f}")) not in (None, "")
            )
            if faltan:
                codigos = ", ".join(f"{lineas[f]} (fila {f})" for f in faltan)
                partes.append(f"deja sin leer {len(faltan)} línea(s) de insumo reales: {codigos}")
                origenes.extend(f"{ah}!{col_cod}{f}" for f in faltan)
            if de_mas:
                textos = ", ".join(
                    f"{f} ({_valor(ctx.an.valor(Celda(ah, f'{col_cod}{f}')))})" for f in de_mas
                )
                partes.append(f"lee filas que no son líneas de insumo: {textos}")
            if partes:
                origenes.insert(0, primera[ah])
                partes[0] = (
                    f"AUX lee de {ah} las filas fijas {_filas(leidas)} para la lista de compras; "
                    + partes[0]
                )
        if ah in escombro:
            origen, leida = escombro[ah]
            correcta, equivalentes = ctx.equivalentes(apu, Rotulo.ESC)
            v_leido = ctx.an.valor(leida)
            v_ok = ctx.an.valor(correcta) if correcta is not None else _CERO
            if str(leida) not in equivalentes and _n0(v_leido) != _n0(v_ok):
                donde = (
                    f"en vez de {correcta} (valor {_valor(v_ok)})"
                    if correcta is not None
                    else "pero ese APU no tiene bloque de escombro (debería ser 0)"
                )
                partes.append(
                    f"{origen} toma el escombro de {leida} (valor {_valor(v_leido)}) {donde}"
                )
                origenes.extend([str(origen), str(leida)])
                if correcta is not None:
                    origenes.append(str(correcta))
                observado, esperado = _num(v_leido), _n0(v_ok)
        if not partes:
            continue
        out.append(
            Hallazgo(
                regla="L1",
                severidad=Severidad.ERROR,
                descripcion=(
                    "; ".join(partes)
                    + ". Efecto: PROCURA (lista de compras y escombro) no corresponde al "
                    "presupuesto."
                ),
                origen_ids=tuple(dict.fromkeys(origenes)),
                valor_observado=observado,
                valor_esperado=esperado,
            )
        )
    return out


def _seccion_escombro(ctx: _Contexto, hoja: str, fila: int) -> bool:
    """¿La fila está bajo un encabezado de AUX que habla de escombro?"""
    pref = normalizar(ctx.perfil.prefijo_apu)
    for f in range(fila, 0, -1):
        t = normalizar(ctx.etiqueta(hoja, f, hasta_col=1))
        if t and not t.startswith(pref):
            return "escombro" in t
    return False


def _l1_otras(ctx: _Contexto, hoja: str) -> list[Hallazgo]:
    """Otras hojas: solo se juzga lo que el rótulo de la fila permite saber (escombro o
    rendimiento); cualquier otra lectura de un APU no tiene un rótulo esperado y no se adivina."""
    out: list[Hallazgo] = []
    for k in ctx.formulas_de.get(hoja, ()):
        f = ctx.libro.formulas[k]
        origen = Celda(hoja, k.split("!", 1)[1])
        _, fila = _partir(origen.ref)
        lecs = [x for x in ctx.an.lecturas(f, hoja) if x.destino.hoja in ctx.apus]
        if not lecs:
            continue
        t = normalizar(ctx.etiqueta(hoja, fila))
        if "escombro" in t:
            r = Rotulo.ESC
        elif "rendimiento" in t:
            r = Rotulo.REND
        else:
            continue
        for lec in lecs:
            h = _l1_comparar(
                ctx,
                origen,
                lec.destino,
                ctx.apus[lec.destino.hoja],
                r,
                f"«{ctx.etiqueta(hoja, fila)[:50]}»",
                f"Efecto: {hoja} usa otro dato del APU como {_NOMBRE_ROTULO[r]}.",
            )
            if h is not None:
                out.append(h)
    return out


def _l1(ctx: _Contexto) -> list[Hallazgo]:
    out = _l1_presupuesto(ctx)
    for hoja in ctx.libro.hojas:
        if hoja in ctx.hojas_apu or hoja == ctx.h_pres:
            continue
        if ctx.es_hoja(hoja, "CRONOGRAMA"):
            out.extend(_l1_cronograma(ctx, hoja))
        elif ctx.es_hoja(hoja, "AUX"):
            out.extend(_l1_aux(ctx, hoja))
        else:
            out.extend(_l1_otras(ctx, hoja))
    return out
