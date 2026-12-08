"""L3 Valor guardado ≠ fórmula: el valor que una celda guarda no es el que su lectura pura da, y
el precio unitario de una partida cuya fórmula se cambió a mano respecto de la plantilla.
"""

from __future__ import annotations

from adapters.hoja_empresa.modelo import Celda, clave
from adapters.hoja_empresa.reglas_contexto import (
    _centavos,
    _Contexto,
    _fmt,
    _iguales,
    _lectura_precios,
    _n0,
    _num,
    _partir,
    _valor,
)
from core.contracts.verificacion import Hallazgo, Severidad

# --- L3 Valor guardado ≠ fórmula ------------------------------------------------------------------


def _l3(ctx: _Contexto) -> list[Hallazgo]:
    out: list[Hallazgo] = []
    col_pu = ctx.perfil.columnas_presupuesto["precio_unitario"]
    col_monto = ctx.perfil.columnas_presupuesto["monto"]
    for k in ctx.orden:
        f = ctx.libro.formulas[k]
        hoja, ref = k.split("!", 1)
        lec = ctx.an.lectura_pura(f, hoja)
        destino = lec.destino if lec is not None else None
        if destino is None and hoja in ctx.hojas_apu:
            destino = _lectura_precios(ctx, f, hoja)
        if destino is None or str(destino) == k:
            continue
        guardado = ctx.libro.valores.get(k)
        leido = ctx.an.valor(destino)
        if isinstance(leido, str) and leido.startswith("#"):
            continue  # error leído: lo informa L5 y el IFERROR de la fórmula lo tapa
        if lec is not None and lec.numerica:
            leido = _n0(leido)
        if _iguales(guardado, leido):
            continue
        letras, fila = _partir(ref)
        p = ctx.partida_por_fila.get(fila) if hoja == ctx.h_pres else None
        if hoja in ctx.hojas_apu:
            p = ctx.partida_de_apu.get(hoja)
        dif = _num(leido)
        g = _num(guardado)
        impacto = None
        mueve = p is not None and p.cantidad != 0
        if hoja == ctx.h_pres and letras == col_pu and mueve and dif is not None and g is not None:
            impacto = _centavos(p.cantidad * (dif - g))
        elif hoja == ctx.h_pres and letras == col_monto and dif is not None and g is not None:
            impacto = _centavos(dif - g)
            mueve = True
        elif hoja == ctx.h_pres and letras not in (col_pu, col_monto):
            mueve = False
        sev = Severidad.ERROR if mueve else Severidad.ADVERTENCIA
        efecto = (
            "Efecto: el monto de la partida cambia al recalcular el libro."
            if mueve
            else "Efecto: el libro no estaba recalculado; al abrirlo en Excel el valor cambia"
            + (" (la partida tiene cantidad 0, no mueve el total)." if p is not None else ".")
        )
        out.append(
            Hallazgo(
                regla="L3",
                severidad=sev,
                descripcion=(
                    f"{k} guarda {_valor(guardado)}, pero su fórmula lee {destino}, que vale "
                    f"{_valor(leido)}. {efecto}"
                ),
                impacto=impacto,
                origen_ids=(k, str(destino)),
                valor_observado=g,
                valor_esperado=dif,
            )
        )
    return out + _l3_plantilla(ctx)


def _l3_plantilla(ctx: _Contexto) -> list[Hallazgo]:
    """P.U. de PRESUPUESTO parcheado a mano contra la fórmula de la plantilla (por número): L2.

    Ruling del líder (2026-10-13, bitácora 1.5): esto NO es L3. Los valores guardados de estos
    libros coinciden con sus fórmulas (Excel los guardó recalculados); lo que hay es un ENLACE
    parcheado a
    mano y atado al nombre de la hoja. Por eso se informa como L2 (enlace partida-APU frágil),
    ADVERTENCIA y sin impacto: la cifra es el riesgo si la fórmula volviera a la de la plantilla, no
    un error del total entregado.

    La fórmula de la plantilla lee el P.U. con `INDIRECT("'APU-"&TEXT($Bnn,"00")&"'!…")`: la hoja
    del NÚMERO de la partida. En los libros C esa fórmula se sustituyó a mano por una referencia
    directa a una hoja con otro nombre (`='APU-08'!G44` en la partida 6). El valor guardado sale del
    parche; la fórmula de la plantilla, recalculada sobre el mismo libro, daría otro (es lo que pasa
    si se recalcula con la plantilla, se renombran o se reordenan las hojas: hallazgo H5, causa C2).
    Solo se compara la columna del P.U. (la que mueve el monto) y solo si la hoja del número existe.
    """
    out: list[Hallazgo] = []
    col_pu = ctx.perfil.columnas_presupuesto["precio_unitario"]
    for p in ctx.libro.partidas:
        k = clave(ctx.h_pres, f"{col_pu}{p.fila}")
        f = ctx.libro.formulas.get(k)
        lec = ctx.an.lectura_pura(f, ctx.h_pres) if f else None
        if lec is None or lec.via_indirect or lec.destino.hoja not in ctx.hojas_apu:
            continue
        por_numero = ctx.an.hoja(f"{ctx.perfil.prefijo_apu}-{p.numero:02d}")
        if por_numero is None or por_numero == lec.destino.hoja:
            continue
        plantilla = Celda(por_numero, lec.destino.ref)
        guardado = ctx.libro.valores.get(k)
        segun_plantilla = _n0(ctx.an.valor(plantilla))
        if _iguales(guardado, segun_plantilla):
            continue
        g = _n0(guardado)
        riesgo = _centavos(p.cantidad * (segun_plantilla - g)) if p.cantidad != 0 else None
        efecto = (
            f"el monto de la partida cambiaría en {_fmt(riesgo)} USD sin IVA."
            if riesgo is not None
            else "la partida tiene cantidad 0 y no mueve el total, pero su P.U. cambiaría."
        )
        out.append(
            Hallazgo(
                regla="L2",
                severidad=Severidad.ADVERTENCIA,
                descripcion=(
                    f"{k} (partida {p.numero}) guarda {_valor(guardado)}, coherente con su "
                    "fórmula, pero esa "
                    f"fórmula se cambió a mano para leer {lec.destino}; la de la plantilla lee la "
                    f"hoja del número de partida, {plantilla}, que vale {_valor(segun_plantilla)}. "
                    "El enlace depende del nombre de la hoja: si el libro se recalcula con la "
                    f"fórmula de la plantilla o se renombran o reordenan las hojas, {efecto}"
                ),
                origen_ids=(k, str(lec.destino), str(plantilla)),
                valor_observado=g,
                valor_esperado=segun_plantilla,
            )
        )
    return out
