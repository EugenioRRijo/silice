"""Caracterización de `escritor/procura.py`: fija la salida de `insertar_filas`, `_secciones` y
`ajustar_procura` antes de partirlas en piezas.

Todo con libros construidos en memoria (contexto simulado); los valores esperados están escritos a
mano. Caso ficticio: INSUMOS tiene MT-01..MT-04 en las filas 7..10 (columna B), MO-01 y MO-02 en las
filas 20 y 21; los APU unidos son «APU-01» y «APU-02».
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from adapters.hoja_empresa.escritor import procura
from adapters.hoja_empresa.escritor.estilos import Estilo
from adapters.hoja_empresa.escritor.hoja import CeldaSalida, HojaSalida, Imagen, LibroSalida
from adapters.hoja_empresa.escritor.procura import ajustar_procura, insertar_filas
from adapters.hoja_empresa.modelo import TipoInsumo

MT, MO = TipoInsumo.MATERIAL, TipoInsumo.MANO_OBRA


def _insumo(codigo: str, tipo: TipoInsumo, fila: int):
    return SimpleNamespace(codigo=codigo, tipo=tipo, celda=SimpleNamespace(ref=f"B{fila}"))


def _perfil():
    return SimpleNamespace(
        hoja=lambda logica: logica,
        columnas_insumos={"codigo": "B"},
        es_codigo_insumo=lambda t: isinstance(t, str) and t.strip()[:3] in ("MT-", "MO-"),
    )


def _ctx(procura_hoja: HojaSalida | None, usos: dict[str, list[tuple[str, TipoInsumo]]]):
    """Contexto simulado: `usos` es hoja de APU -> [(código, tipo)] de sus líneas."""
    salida = LibroSalida()
    if procura_hoja is not None:
        salida.agregar(procura_hoja)
    insumos = [
        _insumo("MT-01", MT, 7),
        _insumo("MT-02", MT, 8),
        _insumo("MT-03", MT, 9),
        _insumo("MT-04", MT, 10),
        _insumo("MO-01", MO, 20),
        _insumo("MO-02", MO, 21),
    ]
    apus = {
        h: SimpleNamespace(rotulos={}, lineas=[SimpleNamespace(codigo=c, tipo=t) for c, t in ls])
        for h, ls in usos.items()
    }
    return SimpleNamespace(
        salida=salida,
        perfil=_perfil(),
        libro=SimpleNamespace(insumos=insumos, formulas={}),
        unidos={h: None for h in usos},
        nombres={},
        pendientes=[],
        apu=lambda hoja: apus.get(hoja),
        es=lambda nombre, logica: nombre == logica,
    )


# --- insertar_filas ----------------------------------------------------------------------------


def test_insertar_filas_desplaza_todo_y_copia_la_fila_modelo():
    est = Estilo()
    h = HojaSalida("PROCURA")
    h.celdas[(5, 1)] = CeldaSalida(valor="a")
    h.celdas[(6, 1)] = CeldaSalida(valor="b", estilo=est)
    h.celdas[(6, 2)] = CeldaSalida(formula="=A6*2", estilo=est)
    h.celdas[(7, 2)] = CeldaSalida(formula="=SUM(B5:B6)")
    h.combinadas = [(4, 1, 4, 3), (6, 1, 7, 2)]
    h.altos = {5: (20.0, True), 6: (30.0, False)}
    h.validaciones = [("A5 A6:A7", {"validate": "list"})]
    h.condicionales = [("B6:B7", {"type": "cell"}, None)]
    h.impresion = {"area": "A1:C7", "otro": 1}
    img_arriba, img_abajo = Imagen(2, 1, b"x"), Imagen(6, 1, b"y")
    h.imagenes = [img_arriba, img_abajo]
    otra = HojaSalida("RESUMEN")
    otra.celdas[(1, 1)] = CeldaSalida(formula="=PROCURA!B7+PROCURA!B5+B7")
    otra.celdas[(2, 1)] = CeldaSalida(valor=3)
    otra.graficos = [
        SimpleNamespace(
            series=[
                {"name": "=PROCURA!$A$6", "values": "=PROCURA!$B$5:$B$7", "otro": "=PROCURA!A9"}
            ]
        ),
        SimpleNamespace(series=[{"values": "texto", "categories": "=RESUMEN!A6"}]),
    ]
    ctx = _ctx(h, {})
    ctx.salida.agregar(otra)
    ctx.nombres = {"Total": "=PROCURA!$B$7", "Local": "=RESUMEN!$A$6"}
    ctx.pendientes = [
        ("PROCURA", 6, 1, "o", "m"),
        ("PROCURA", 5, 1, "o", "m"),
        ("RESUMEN", 9, 2, "o", "m"),
    ]

    insertar_filas(ctx, h, 6, 2)

    assert sorted(h.celdas) == [(5, 1), (6, 1), (6, 2), (7, 1), (7, 2), (8, 1), (8, 2), (9, 2)]
    assert h.celdas[(5, 1)].valor == "a"
    assert h.celdas[(8, 1)].valor == "b"
    assert h.celdas[(9, 2)].formula == "=SUM(B5:B8)"
    # La fila modelo (ahora la 8) se copia en 6 y 7: estilo, fórmula trasladada y sin respaldo.
    assert h.celdas[(6, 1)].valor == "b" and h.celdas[(6, 1)].estilo is est
    assert h.celdas[(7, 1)].valor == "b"
    assert h.celdas[(6, 2)].formula == "=A6*2" and h.celdas[(6, 2)].estilo is est
    assert h.celdas[(7, 2)].formula == "=A7*2"
    assert h.celdas[(8, 2)].formula == "=A8*2"
    assert h.celdas[(6, 2)].respaldo is None and h.celdas[(6, 2)].comentario is None
    assert h.combinadas == [(4, 1, 4, 3), (8, 1, 9, 2)]
    assert h.altos == {5: (20.0, True), 6: (30.0, False), 7: (30.0, False), 8: (30.0, False)}
    assert h.validaciones == [("A5 A8:A9", {"validate": "list"})]
    assert h.condicionales == [("B8:B9", {"type": "cell"}, None)]
    assert h.impresion == {"area": "A1:C9", "otro": 1}
    assert img_arriba.fila == 2 and img_abajo.fila == 8
    assert otra.celdas[(1, 1)].formula == "=PROCURA!B9+PROCURA!B5+B7"
    assert otra.celdas[(2, 1)].formula is None
    assert otra.graficos[0].series == [
        {"name": "=PROCURA!$A$8", "values": "=PROCURA!$B$5:$B$9", "otro": "=PROCURA!A9"}
    ]
    assert otra.graficos[1].series == [{"values": "texto", "categories": "=RESUMEN!A6"}]
    assert ctx.nombres == {"Total": "=PROCURA!$B$9", "Local": "=RESUMEN!$A$6"}
    assert ctx.pendientes == [
        ("PROCURA", 8, 1, "o", "m"),
        ("PROCURA", 5, 1, "o", "m"),
        ("RESUMEN", 9, 2, "o", "m"),
    ]


def test_insertar_filas_sin_area_ni_fila_modelo_ni_alto():
    h = HojaSalida("PROCURA")
    h.celdas[(3, 1)] = CeldaSalida(valor=1)
    ctx = _ctx(h, {})
    insertar_filas(ctx, h, 3, 1)
    # La fila 3 pasa a la 4 y la fila nueva (3) es copia suya.
    assert sorted(h.celdas) == [(3, 1), (4, 1)]
    assert h.celdas[(3, 1)].valor == 1 and h.celdas[(4, 1)].valor == 1
    assert h.impresion == {} and h.altos == {}


# --- ajustar_procura ----------------------------------------------------------------------------


def _fila_procura(h: HojaSalida, fila: int, codigo_ref: str, apu: str = "'APU-01'"):
    h.celdas[(fila, 1)] = CeldaSalida(formula=f"=INSUMOS!$B${codigo_ref}", respaldo="viejo")
    h.celdas[(fila, 2)] = CeldaSalida(
        formula=f"=SUMIF({apu}!$B:$B,A{fila},{apu}!$F:$F)", estilo=Estilo()
    )


def _procura_materiales() -> HojaSalida:
    h = HojaSalida("PROCURA")
    _fila_procura(h, 5, "7")
    _fila_procura(h, 6, "8")
    h.celdas[(7, 2)] = CeldaSalida(formula="=SUM(B5:B6)")
    return h


def test_ajustar_procura_sin_hoja_no_hace_nada():
    ctx = _ctx(None, {"APU-01": [("MT-01", MT)]})
    ajustar_procura(ctx)
    assert ctx.salida.hojas == {} and ctx.salida.notas == []


def test_ajustar_procura_crece_la_seccion_y_ordena_los_usados_primero():
    h = _procura_materiales()
    ctx = _ctx(
        h,
        {
            "APU-01": [("MT-02", MT), ("MT-04", MT)],
            "APU-02": [("MT-03", MT), ("MT-04", MT), ("XX-99", MT)],
        },
    )
    ajustar_procura(ctx)
    # Usados MT-02, MT-03, MT-04 (orden de INSUMOS) + el resto MT-01: tres filas, MT-01 no cabe.
    assert [h.celdas[(f, 1)].formula for f in (5, 6, 7)] == [
        "=INSUMOS!$B$8",
        "=INSUMOS!$B$9",
        "=INSUMOS!$B$10",
    ]
    assert [h.celdas[(f, 1)].respaldo for f in (5, 6, 7)] == ["MT-02", "MT-03", "MT-04"]
    assert h.celdas[(7, 2)].formula == "=SUMIF('APU-01'!$B:$B,A7,'APU-01'!$F:$F)"
    assert h.celdas[(8, 2)].formula == "=SUM(B5:B7)"
    assert [(n.dato, n.valor, n.origen, n.nota) for n in ctx.salida.notas] == [
        (
            "Filas añadidas a PROCURA",
            "1",
            "PROCURA!A6",
            "los APU usan 3 códigos de material y la sección tenía 2 filas",
        )
    ]


def test_ajustar_procura_sobrantes_se_vacian_y_el_resto_sigue_a_los_usados(monkeypatch):
    monkeypatch.setattr(procura, "filas_base_mo", lambda a, libro: None)
    monkeypatch.setattr(procura, "es_destajo", lambda linea, libro, base: False)
    h = HojaSalida("PROCURA")
    for f, ref in ((5, "20"), (6, "21"), (7, "21")):
        _fila_procura(h, f, ref)
    h.celdas[(8, 2)] = CeldaSalida(formula="=SUM(B5:B7)")
    ctx = _ctx(h, {"APU-01": [("MO-02", MO)]})
    ajustar_procura(ctx)
    # Un usado (MO-02) y el resto (MO-01); la tercera fila sobra y queda vacía.
    assert [h.celdas[(f, 1)].respaldo for f in (5, 6)] == ["MO-02", "MO-01"]
    assert [h.celdas[(f, 1)].formula for f in (5, 6)] == ["=INSUMOS!$B$21", "=INSUMOS!$B$20"]
    assert h.celdas[(7, 1)].formula is None and h.celdas[(7, 1)].valor == ""
    # Solo se vacía la celda del código; la explosión de la fila queda como estaba.
    assert h.celdas[(7, 2)].formula == "=SUMIF('APU-01'!$B:$B,A7,'APU-01'!$F:$F)"
    assert h.celdas[(8, 2)].formula == "=SUM(B5:B7)"
    assert ctx.salida.notas == []


def test_ajustar_procura_celda_ausente_hereda_estilo_del_modelo_y_sin_formula_deja_el_codigo():
    est = Estilo()
    h = HojaSalida("PROCURA")
    # Fila 5: código con fórmula; fila 6: el código falta (celda ausente); la fórmula SUMIF existe.
    h.celdas[(5, 1)] = CeldaSalida(formula="=INSUMOS!$B$7", estilo=est)
    h.celdas[(5, 2)] = CeldaSalida(formula="=SUMIF('APU-01'!$B:$B,A5,'APU-01'!$F:$F)")
    h.celdas[(6, 2)] = CeldaSalida(formula="=SUMIF('APU-01'!$B:$B,A6,'APU-01'!$F:$F)")
    h.celdas[(6, 1)] = CeldaSalida(valor="MT-02")
    ctx = _ctx(h, {"APU-01": [("MT-02", MT)]})
    ajustar_procura(ctx)
    assert h.celdas[(5, 1)].respaldo == "MT-02" and h.celdas[(5, 1)].formula == "=INSUMOS!$B$8"
    # Sin fórmula propia, la fila 6 toma la del modelo (la fila 5) con la fila de INSUMOS de MT-01.
    assert h.celdas[(6, 1)].formula == "=INSUMOS!$B$7" and h.celdas[(6, 1)].respaldo == "MT-01"


def test_ajustar_procura_sin_modelo_escribe_el_codigo_como_valor():
    h = HojaSalida("PROCURA")
    h.celdas[(5, 1)] = CeldaSalida(valor="MT-01")
    h.celdas[(5, 2)] = CeldaSalida(formula="=SUMIF('APU-01'!$B:$B,A5,'APU-01'!$F:$F)")
    ctx = _ctx(h, {"APU-01": [("MT-03", MT)]})
    ajustar_procura(ctx)
    assert h.celdas[(5, 1)].formula is None
    assert h.celdas[(5, 1)].valor == "MT-03" and h.celdas[(5, 1)].respaldo == "MT-03"


def test_ajustar_procura_mano_de_obra_por_destajo_sin_fcas(monkeypatch):
    h = HojaSalida("PROCURA")
    for f, ref in ((5, "20"), (6, "21")):
        _fila_procura(h, f, ref)
        h.celdas[(f, 3)] = CeldaSalida(formula=f"=B{f}*IF(X1>0,FCAS,1)*G{f}")
    h.celdas[(7, 3)] = CeldaSalida(formula="=FCAS*2")  # otra fila: no se toca
    monkeypatch.setattr(procura, "filas_base_mo", lambda a, libro: None)
    monkeypatch.setattr(procura, "es_destajo", lambda linea, libro, base: linea.codigo == "MO-02")
    ctx = _ctx(h, {"APU-01": [("MO-01", MO), ("MO-02", MO)]})
    ajustar_procura(ctx)
    assert [h.celdas[(f, 1)].respaldo for f in (5, 6)] == ["MO-01", "MO-02"]
    # Jornal: la fórmula con FCAS queda igual; destajo: IF(...,FCAS,1) pasa a 1 y se quita el *1.
    assert h.celdas[(5, 3)].formula == "=B5*FCAS*G5"
    assert h.celdas[(6, 3)].formula == "=B6*G6"
    assert h.celdas[(7, 3)].formula == "=FCAS*2"


def test_ajustar_procura_dos_secciones_se_procesan_de_abajo_hacia_arriba():
    h = HojaSalida("PROCURA")
    _fila_procura(h, 5, "7")
    _fila_procura(h, 6, "8")
    h.celdas[(7, 2)] = CeldaSalida(valor="Total")  # separa las secciones
    _fila_procura(h, 10, "20")
    ctx = _ctx(h, {"APU-01": [("MT-02", MT), ("MT-03", MT), ("MT-04", MT), ("MO-02", MO)]})
    monkeypatch_destajo = pytest.MonkeyPatch()
    monkeypatch_destajo.setattr(procura, "filas_base_mo", lambda a, libro: None)
    monkeypatch_destajo.setattr(procura, "es_destajo", lambda linea, libro, base: False)
    try:
        ajustar_procura(ctx)
    finally:
        monkeypatch_destajo.undo()
    # Materiales crecen una fila (se inserta antes de la 6): la sección de mano de obra baja a 11.
    assert [h.celdas[(f, 1)].respaldo for f in (5, 6, 7)] == ["MT-02", "MT-03", "MT-04"]
    assert h.celdas[(8, 2)].valor == "Total"
    assert h.celdas[(11, 1)].respaldo == "MO-02"
    assert h.celdas[(11, 1)].formula == "=INSUMOS!$B$21"
    assert (10, 1) not in h.celdas
    assert [n.origen for n in ctx.salida.notas] == ["PROCURA!A6"]


def test_secciones_por_tipo_de_la_formula_o_del_respaldo():
    h = HojaSalida("PROCURA")
    # Sección 1: tipo por la fila de INSUMOS (MT); sección 2: por el valor (código escrito, MO).
    _fila_procura(h, 5, "7")
    _fila_procura(h, 6, "8")
    h.celdas[(9, 1)] = CeldaSalida(valor="mo-05")
    h.celdas[(9, 2)] = CeldaSalida(formula="=SUMIF('APU-02'!$B:$B,A9,'APU-02'!$F:$F)")
    # Fila sin SUMIF, con SUMIF de otra hoja o con criterio de otra fila: no es de ninguna sección.
    h.celdas[(11, 2)] = CeldaSalida(formula="=SUM(B5:B6)")
    h.celdas[(12, 2)] = CeldaSalida(formula="=SUMIF(Otra!$B:$B,A12,Otra!$F:$F)")
    h.celdas[(13, 2)] = CeldaSalida(formula="=SUMIF('APU-01'!$B:$B,A99,'APU-01'!$F:$F)")
    ctx = _ctx(h, {"APU-01": [], "APU-02": []})
    ctx.perfil.es_codigo_insumo = lambda t: isinstance(t, str) and t.strip()[:3].upper() == "MO-"
    assert procura._secciones(ctx, h) == [(MT, [(5, 1), (6, 1)]), (MO, [(9, 1)])]
