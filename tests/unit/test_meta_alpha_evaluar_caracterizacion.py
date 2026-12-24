"""Caracterización de `scripts/meta_alpha.py::_evaluar` (lote 5, ronda 3).

`_evaluar` reparte cada meta a su comprobación según el tipo. Los colaboradores se sustituyen por
dobles que devuelven una marca reconocible y anotan sus argumentos; el resultado esperado de cada
rama está escrito a mano.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from scripts import meta_alpha as ma
from scripts.meta_alpha import Estado, Fila, Meta, ResumenArchivo

METAS = (
    Meta("P1", "pruebas uno", "pruebas", ("tests/a.py",)),
    Meta("P2", "pruebas dos", "pruebas", ("tests/b.py", "tests/c.py")),
    Meta("G", "nucleo", "git"),
    Meta("C", "cobertura", "cobertura"),
    Meta("R", "ruff", "ruff"),
    Meta("S", "suite", "suite"),
)


class _Anotador:
    def __init__(self) -> None:
        self.llamadas: dict[str, tuple] = {}


def _doble(monkeypatch, *, xml="<xml/>", cobertura=Decimal("91"), codigo=0, rota=None):
    a = _Anotador()
    monkeypatch.setattr(ma, "_ejecutar_pytest", lambda d, con: (xml, cobertura, codigo))
    monkeypatch.setattr(ma, "estado_ejecucion_pytest", lambda c, x: rota)
    monkeypatch.setattr(ma, "_ejecutar_ruff", lambda: (3, 4))
    monkeypatch.setattr(ma, "_commits_nucleo_intacto", lambda base: [("c", ["core/x.py"])])
    monkeypatch.setattr(ma, "_ramas_adaptador", lambda base: [("r", [])])
    monkeypatch.setattr(ma, "_totales_suite", lambda x: (10, 2, 1))

    def junit(x, archivos):
        a.llamadas["junit"] = (x, tuple(archivos))
        return {f: ResumenArchivo(1, 0, 0, 0) for f in archivos}

    def pruebas(res, archivos):
        a.llamadas.setdefault("pruebas", []).append((dict(res), tuple(archivos)))
        if archivos == ("tests/b.py", "tests/c.py"):
            return Estado.PENDIENTE, "falta un archivo"
        return Estado.OK, "pruebas ok"

    monkeypatch.setattr(ma, "parsear_junit", junit)
    monkeypatch.setattr(ma, "estado_pruebas", pruebas)

    def nucleo(commits, ramas):
        a.llamadas["git"] = (commits, ramas)
        return Estado.OK, "git ok"

    def cobertura_(porcentaje, umbral):
        a.llamadas["cob"] = (porcentaje, umbral)
        return Estado.OK, f"cob {porcentaje} {umbral}"

    monkeypatch.setattr(ma, "estado_nucleo_intacto", nucleo)
    monkeypatch.setattr(ma, "estado_cobertura", cobertura_)
    monkeypatch.setattr(ma, "estado_ruff", lambda c, f: (Estado.FALLA, f"ruff {c} {f}"))
    monkeypatch.setattr(ma, "estado_suite", lambda t, f, e: (Estado.FALLA, f"suite {t} {f} {e}"))
    return a


def _filas(base="b", umbral=80, con=True, metas=METAS):
    return [
        (f.codigo, f.titulo, f.estado, f.evidencia) for f in ma._evaluar(base, umbral, con, metas)
    ]


def test_cada_tipo_de_meta_va_a_su_comprobacion(monkeypatch):
    a = _doble(monkeypatch)
    assert _filas() == [
        ("P1", "pruebas uno", Estado.OK, "pruebas ok"),
        ("P2", "pruebas dos", Estado.PENDIENTE, "falta un archivo"),
        ("G", "nucleo", Estado.OK, "git ok"),
        ("C", "cobertura", Estado.OK, "cob 91 80"),
        ("R", "ruff", Estado.FALLA, "ruff 3 4"),
        ("S", "suite", Estado.FALLA, "suite 10 2 1"),
    ]
    assert a.llamadas["junit"] == ("<xml/>", ("tests/a.py", "tests/b.py", "tests/c.py"))
    assert a.llamadas["git"] == ([("c", ["core/x.py"])], [("r", [])])
    assert a.llamadas["cob"] == (Decimal("91"), Decimal(80))


def test_sin_xml_cada_archivo_de_pruebas_cuenta_cero(monkeypatch):
    a = _doble(monkeypatch, xml="")
    _filas()
    ceros = ResumenArchivo(0, 0, 0, 0)
    assert a.llamadas["pruebas"][0][0] == {
        "tests/a.py": ceros,
        "tests/b.py": ceros,
        "tests/c.py": ceros,
    }
    assert "junit" not in a.llamadas


def test_una_corrida_rota_pisa_pruebas_que_no_estaban_pendientes_y_la_suite(monkeypatch):
    _doble(monkeypatch, rota=(Estado.FALLA, "pytest se rompio"))
    filas = _filas()
    assert filas[0] == ("P1", "pruebas uno", Estado.FALLA, "pytest se rompio")
    # un archivo faltante sigue PENDIENTE aunque pytest se haya roto
    assert filas[1] == ("P2", "pruebas dos", Estado.PENDIENTE, "falta un archivo")
    assert filas[5] == ("S", "suite", Estado.FALLA, "pytest se rompio")
    # lo demás no depende de la corrida
    assert filas[2][3] == "git ok" and filas[4][3] == "ruff 3 4"


def test_sin_cobertura_la_meta_queda_pendiente(monkeypatch):
    _doble(monkeypatch)
    filas = _filas(con=False)
    assert filas[3] == ("C", "cobertura", Estado.PENDIENTE, "cobertura omitida (--sin-cobertura)")


def test_sin_datos_de_cobertura_la_meta_queda_pendiente(monkeypatch):
    _doble(monkeypatch, cobertura=None)
    filas = _filas()
    assert filas[3] == ("C", "cobertura", Estado.PENDIENTE, "sin datos de cobertura de core/")


def test_el_umbral_llega_como_decimal(monkeypatch):
    a = _doble(monkeypatch)
    _filas(umbral=95)
    assert a.llamadas["cob"][1] == Decimal(95)


def test_sin_metas_no_hay_filas(monkeypatch):
    _doble(monkeypatch)
    assert _filas(metas=()) == []


def test_las_metas_por_defecto_son_las_de_alpha(monkeypatch):
    _doble(monkeypatch)
    filas = ma._evaluar("b", 80, True)
    assert [f.codigo for f in filas] == [m.codigo for m in ma.METAS]
    assert all(isinstance(f, Fila) for f in filas)


@pytest.mark.parametrize("tipo", ["suite", "otro"])
def test_cualquier_otro_tipo_se_trata_como_suite(monkeypatch, tipo):
    _doble(monkeypatch)
    filas = _filas(metas=(Meta("X", "x", tipo),))
    assert filas == [("X", "x", Estado.FALLA, "suite 10 2 1")]
