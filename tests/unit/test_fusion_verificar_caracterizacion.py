"""Caracterización de `scripts/fusion_verificar.py::main` y `::_d_valores_guardados` (lote 5).

El script se corre a mano contra libros reales que no están en el repositorio; aquí se fijan sus
ramas con casos construidos: una carpeta vacía, colaboradores sustituidos por dobles que anotan lo
que reciben, y libros `.xlsx` mínimos escritos a mano (XML crudo) para las fórmulas con valor
guardado. Los resultados esperados están escritos a mano.
"""

from __future__ import annotations

import io
import json
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts import fusion_verificar as fv

# --- _d_valores_guardados ------------------------------------------------------------------------

_TIPOS = (
    '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/'
    '2006/content-types"><Default Extension="xml" ContentType="application/xml"/></Types>'
)
_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def _libro(hojas: dict[str, str], compartidas: list[str] | None = None) -> bytes:
    """Un `.xlsx` mínimo: `hojas` es nombre -> XML interior de `<sheetData>`."""
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w") as z:
        z.writestr("[Content_Types].xml", _TIPOS)
        sheets = "".join(
            f'<sheet name="{n}" sheetId="{i}" r:id="rId{i}"/>' for i, n in enumerate(hojas, 1)
        )
        z.writestr(
            "xl/workbook.xml",
            f'<workbook xmlns="{_NS}" xmlns:r="{_NS_R}"><sheets>{sheets}</sheets></workbook>',
        )
        rels = "".join(
            f'<Relationship Id="rId{i}" Target="worksheets/sheet{i}.xml"/>'
            for i in range(1, len(hojas) + 1)
        )
        z.writestr(
            "xl/_rels/workbook.xml.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f"{rels}</Relationships>",
        )
        for i, interior in enumerate(hojas.values(), 1):
            z.writestr(
                f"xl/worksheets/sheet{i}.xml",
                f'<worksheet xmlns="{_NS}"><sheetData>{interior}</sheetData></worksheet>',
            )
        if compartidas is not None:
            z.writestr(
                "xl/sharedStrings.xml",
                f'<sst xmlns="{_NS}">'
                + "".join(f"<si><t>{t}</t></si>" for t in compartidas)
                + "</sst>",
            )
    return salida.getvalue()


def _fila(*celdas: str) -> str:
    return "<row>" + "".join(celdas) + "</row>"


def _c(ref: str, formula: str | None = None, v: str | None = None, t: str = "") -> str:
    atributo = f' t="{t}"' if t else ""
    f = f"<f>{formula}</f>" if formula is not None else ""
    valor = f"<v>{v}</v>" if v is not None else ""
    return f'<c r="{ref}"{atributo}>{f}{valor}</c>'


def _ev(devolucion: bytes | None, recibido: bytes | None = None) -> SimpleNamespace:
    datos = _libro({"Otra": ""}) if recibido is None else recibido
    return SimpleNamespace(devolucion=devolucion, caso=SimpleNamespace(datos=datos))


def test_valores_guardados_con_todas_las_formulas_con_valor():
    hoja = _fila(_c("A1", "1+1", "2"), _c("B1", "A1*2", "4"), _c("C1", v="7"))
    ok, texto = fv._d_valores_guardados(_ev(_libro({"APU": hoja})))
    assert ok is True
    assert texto == (
        "2/2 formulas con valor guardado (0 texto vacio por su forma, 0 por referencia a texto "
        "vacio del recibido)"
    )


def test_valores_guardados_sin_ninguna_formula_falla():
    ok, texto = fv._d_valores_guardados(_ev(_libro({"APU": _fila(_c("A1", v="7"))})))
    assert ok is False
    assert texto.startswith("0/0 formulas con valor guardado (0 texto vacio")


def test_valores_guardados_sin_devolucion_no_es_un_zip():
    with pytest.raises(zipfile.BadZipFile):
        fv._d_valores_guardados(_ev(None))


def test_valores_guardados_vacio_aceptado_por_la_forma_de_la_formula():
    hoja = _fila(
        _c("A1", 'IF(B1="","",B1)', ""),
        _c("A2", 'IFERROR(B2,"")', ""),
        _c("A3", '_xlfn.IFS(B3=1,"x",B3=2,"")', ""),
        _c("A4", "1+1", "2"),
    )
    ok, texto = fv._d_valores_guardados(_ev(_libro({"Hoja Uno": hoja})))
    assert ok is True
    assert texto == (
        "4/4 formulas con valor guardado (3 texto vacio por su forma, 0 por referencia a texto "
        "vacio del recibido)"
    )


def test_valores_guardados_vacio_sin_texto_vacio_en_las_ramas_falta():
    # el `""` solo está en la condición del IF: no es un resultado posible
    hoja = _fila(_c("A1", 'IF(B1="",B1,B1+1)', ""), _c("A2", "B2+1", ""))
    ok, texto = fv._d_valores_guardados(_ev(_libro({"APU": hoja})))
    assert ok is False
    assert texto == (
        "0/2 formulas con valor guardado (0 texto vacio por su forma, 0 por referencia a texto "
        "vacio del recibido); sin valor: APU!A1, APU!A2"
    )


def test_valores_guardados_formula_sin_v_nunca_se_acepta():
    hoja = _fila(_c("A1", '""', None), _c("A2", "1+1", "2"))
    ok, texto = fv._d_valores_guardados(_ev(_libro({"APU": hoja})))
    assert ok is False
    assert texto == (
        "1/2 formulas con valor guardado (0 texto vacio por su forma, 0 por referencia a texto "
        "vacio del recibido); sin valor: APU!A1"
    )


def test_valores_guardados_referencia_pura_a_una_aceptada_se_acepta_en_cadena():
    hoja = _fila(
        _c("A1", 'IF(Z1=1,"",5)', ""),  # aceptada por su forma
        _c("A2", "A1", ""),  # referencia pura a una aceptada
        _c("A3", "+$A$2", ""),  # cadena: acepta a A2 en otra vuelta (aunque aparezca antes)
        _c("A4", "A9", ""),  # referencia a una celda que no es texto vacío
    )
    ok, texto = fv._d_valores_guardados(_ev(_libro({"APU": hoja})))
    assert ok is False
    assert texto == (
        "3/4 formulas con valor guardado (3 texto vacio por su forma, 0 por referencia a texto "
        "vacio del recibido); sin valor: APU!A4"
    )


def test_valores_guardados_referencia_a_texto_vacio_del_recibido():
    recibido = _libro(
        {"Presupuesto": _fila(_c("B2", v="0", t="s"), _c("B3", v="", t="str"), _c("B4", v="1"))},
        compartidas=[""],
    )
    hoja = _fila(
        _c("A1", "PRESUPUESTO!B2", ""),  # por la cadena compartida vacía del recibido
        _c("A2", "'Presupuesto'!$B$3", ""),  # por t="str" vacío
        _c("A3", "B3", ""),  # misma hoja: no es de la hoja APU
        _c("A4", "PRESUPUESTO!B4", ""),  # el recibido tiene un 1: no vale
    )
    ok, texto = fv._d_valores_guardados(_ev(_libro({"APU": hoja}), recibido))
    assert ok is False
    assert texto == (
        "2/4 formulas con valor guardado (2 texto vacio por su forma, 2 por referencia a texto "
        "vacio del recibido); sin valor: APU!A3, APU!A4"
    )


def test_valores_guardados_lista_de_faltantes_recorta_a_seis():
    celdas = [_c(f"A{i}", f"B{i}+1", "") for i in range(1, 10)]
    ok, texto = fv._d_valores_guardados(_ev(_libro({"APU": _fila(*celdas)})))
    assert ok is False
    assert texto.endswith("sin valor: APU!A1, APU!A2, APU!A3, APU!A4, APU!A5, APU!A6 (+3)")
    assert texto.startswith("0/9 formulas con valor guardado")


# --- main ----------------------------------------------------------------------------------------


class _Registro:
    """Anota lo que `main` hace con sus colaboradores, que se sustituyen por dobles."""

    def __init__(self) -> None:
        self.salida: list[str] = []
        self.evaluados: list[tuple[str, bytes | None]] = []
        self.congelados: list[object] = []
        self.resumenes: list[tuple[list[str], list[str], Path]] = []


def _preparar(monkeypatch, *, casos=None, pdfs=(), versionable=False, estados=None):
    reg = _Registro()
    monkeypatch.setattr(fv, "_versionable", lambda ruta: versionable)
    monkeypatch.setattr(fv, "_pdfs", lambda carpeta, exp: list(pdfs))
    monkeypatch.setattr(fv, "_casos", lambda carpeta, exp, p: (dict(casos or {}), ["aviso previo"]))

    def evaluar(caso, procesar, devolver, args, otro=None):
        reg.evaluados.append((caso.etiqueta, otro))
        return SimpleNamespace(etiqueta=caso.etiqueta, caso=caso)

    monkeypatch.setattr(fv, "_evaluar_libro", evaluar)
    monkeypatch.setattr(fv, "_congelar", lambda exp, evs, p: reg.congelados.append(exp.ruta))
    estados = estados or {}
    monkeypatch.setattr(
        fv,
        "_filas_de",
        lambda ev: [
            fv.Fila(f"{ev.etiqueta}.X", "titulo", estados.get(ev.etiqueta, fv.Estado.OK), "SECRETO")
        ],
    )
    monkeypatch.setattr(
        fv, "_metas_pdf_entregados", lambda p: [fv.Fila("PDF", "t", fv.Estado.OK, "")]
    )
    monkeypatch.setattr(fv, "_metas_pdf_simples", lambda r: [])
    monkeypatch.setattr(fv, "_prohibidos", lambda carpeta, evs: ["SECRETO"])

    def resumen(evs, avisos, salida):
        reg.resumenes.append(([e.etiqueta for e in evs], list(avisos), salida))
        return "RESUMEN SECRETO"

    monkeypatch.setattr(fv, "_resumen", resumen)
    monkeypatch.setattr(fv, "imprimir_salida", reg.salida.append)
    monkeypatch.setattr(
        fv, "render_tabla", lambda filas: "TABLA:" + "|".join(f.codigo for f in filas)
    )
    monkeypatch.setattr(
        fv, "_filas_a_json", lambda filas: json.dumps([[f.codigo, f.evidencia] for f in filas])
    )
    return reg


def _caso(etiqueta: str, datos: bytes = b"") -> SimpleNamespace:
    return SimpleNamespace(etiqueta=etiqueta, datos=datos)


def test_main_sin_carpeta_devuelve_2(tmp_path, capsys):
    assert fv.main([str(tmp_path / "no_existe")]) == 2
    assert capsys.readouterr().err == f"No existe la carpeta de libros: {tmp_path / 'no_existe'}\n"


def test_main_sin_fusion_proceso_devuelve_2(tmp_path, capsys, monkeypatch):
    monkeypatch.setitem(sys.modules, "fusion.proceso", None)
    assert fv.main([str(tmp_path)]) == 2
    err = capsys.readouterr().err
    assert err.startswith(
        "Falta fusion.proceso: corre esto cuando V2 este integrada (ModuleNotFoundError: "
    )


def test_main_congelar_en_ruta_versionable_devuelve_2(tmp_path, capsys, monkeypatch):
    _preparar(monkeypatch, versionable=True)
    assert fv.main([str(tmp_path), "--congelar"]) == 2
    err = capsys.readouterr().err
    assert err.startswith("--congelar no escribe en una ruta que Git podria versionar (esta dentro")
    assert err.endswith("o ignorala en .gitignore.\n")


@pytest.mark.parametrize(
    "contenido",
    ["{no es json", '{"libros": {"a.xlsx": "Z-9"}}'],
    ids=["json roto", "etiqueta desconocida"],
)
def test_main_con_expectativas_invalidas_devuelve_2(tmp_path, capsys, monkeypatch, contenido):
    _preparar(monkeypatch)
    (tmp_path / "expectativas.json").write_text(contenido, encoding="utf-8")
    assert fv.main([str(tmp_path)]) == 2
    assert capsys.readouterr().err.startswith("expectativas.json invalido: ")


def test_main_carpeta_vacia_marca_cada_libro_ausente_y_devuelve_1(tmp_path, monkeypatch):
    reg = _preparar(monkeypatch)
    assert fv.main([str(tmp_path)]) == 1
    assert reg.evaluados == []
    assert reg.salida == [
        "TABLA:A.PRESENTE|B-1.PRESENTE|B-2.PRESENTE|C-1.PRESENTE|C-2.PRESENTE|PDF",
        "RESUMEN [...]",
    ]
    assert reg.resumenes == [([], ["aviso previo"], fv.SALIDA_POR_DEFECTO)]


def test_main_evalua_en_orden_con_la_otra_version_y_limpia_la_evidencia(tmp_path, monkeypatch):
    casos = {e: _caso(e, datos=e.encode()) for e in ("C-2", "B-2", "A", "B-1")}
    reg = _preparar(monkeypatch, casos=casos)
    assert fv.main([str(tmp_path), "--json"]) == 1  # C-1 no está: FALLA de presencia
    assert reg.evaluados == [("A", None), ("B-1", None), ("B-2", b"B-1"), ("C-2", None)]
    assert reg.salida == [
        json.dumps(
            [
                ["C-1.PRESENTE", "no se identifico en la carpeta"],
                ["A.X", "[...]"],
                ["B-1.X", "[...]"],
                ["B-2.X", "[...]"],
                ["C-2.X", "[...]"],
                ["PDF", ""],
            ]
        )
    ]
    assert reg.resumenes == []  # con --json no se imprime el resumen


def test_main_con_los_cinco_libros_y_todo_en_orden_devuelve_0(tmp_path, monkeypatch):
    casos = {e: _caso(e) for e in fv.ETIQUETAS}
    reg = _preparar(monkeypatch, casos=casos)
    assert fv.main([str(tmp_path)]) == 0
    assert [e for e, _ in reg.evaluados] == list(fv.ETIQUETAS)
    assert reg.salida[0] == "TABLA:A.X|B-1.X|B-2.X|C-1.X|C-2.X|PDF"


def test_main_un_libro_que_falla_devuelve_1(tmp_path, monkeypatch):
    casos = {e: _caso(e) for e in fv.ETIQUETAS}
    _preparar(monkeypatch, casos=casos, estados={"C-1": fv.Estado.FALLA})
    assert fv.main([str(tmp_path)]) == 1


def test_main_avisa_de_pdf_sin_literal_y_de_expectativas_versionables(tmp_path, monkeypatch):
    pdfs = [
        SimpleNamespace(clave=None, sha="abcdef0123456789", como="no se pudo leer (X)"),
        SimpleNamespace(clave="K", sha="ffffffff", como="sha256"),
    ]
    reg = _preparar(monkeypatch, pdfs=pdfs, versionable=True)
    (tmp_path / "expectativas.json").write_text("{}", encoding="utf-8")
    fv.main([str(tmp_path)])
    assert reg.resumenes[0][1] == [
        "aviso previo",
        "expectativas.json esta en una ruta que Git no ignora: no lo anadas al repositorio",
        "PDF sha abcdef01: sin literal documentado (no se pudo leer (X))",
    ]


def test_main_congelar_escribe_las_expectativas_y_lo_avisa(tmp_path, monkeypatch):
    casos = {"A": _caso("A")}
    reg = _preparar(monkeypatch, casos=casos)
    ruta = tmp_path / "otras" / "esp.json"
    assert fv.main([str(tmp_path), "--congelar", "--expectativas", str(ruta)]) == 1
    assert reg.congelados == [ruta]
    assert reg.resumenes[0][1] == [
        "aviso previo",
        f"conjunto de hallazgos congelado en {ruta} (LOCAL; revisarlo a mano antes de usarlo "
        "como oraculo)",
    ]
