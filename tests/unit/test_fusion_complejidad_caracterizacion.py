"""Caracterización previa a bajar la complejidad de `fusion.apu_por_hoja._enlace`,
`fusion.mapeo._partes` y `fusion.proceso._procesar` (ola 3, lote 3): fija las ramas que las pruebas
de cada módulo no dicen con su texto exacto. Casos CONSTRUIDOS (libros ficticios); los valores
esperados están escritos a mano desde la memoria de cálculo de los fixtures."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from adapters.hoja_empresa.lector import leer_libro
from adapters.hoja_empresa.perfil_apu_por_hoja import VARIABLE_PERFILES
from fusion.apu_por_hoja import auditar_apu_por_hoja
from fusion.mapeo import calcular_partida, codigos_de_partida
from fusion.proceso import procesar_libro
from tests.fixtures.libro_apu_por_hoja import (
    RENGLONES,
    libro_apu,
    libro_presupuesto_por_hojas,
)
from tests.fixtures.libros_empresa import (
    APUS_LIMPIOS,
    MEMORIA,
    D,
    PartidaSinApu,
    Siembra,
    construir_libro,
)

PAQUETE = Path(__file__).resolve().parents[2] / "adapters/hoja_empresa/perfiles/apu_por_hoja.json"


# --- _enlace: varias hojas con el renglón en una sola -----------------------------------------


def test_enlace_con_varias_hojas_el_renglon_de_una_sola_hoja(tmp_path, monkeypatch):
    """Renglón 3 solo en FRENTE A (450 frente a 500 del APU): «la hoja FRENTE A … dice»; el
    renglón 1 en las dos hojas suma 1000 y casa; el 5 y el 6 nombran su hoja."""
    monkeypatch.delenv(VARIABLE_PERFILES, raising=False)
    crudo = json.loads(PAQUETE.read_text(encoding="utf-8"))
    crudo["nombre"] = "dos_hojas"
    crudo["presupuesto"] = {
        "hojas": ["FRENTE A", "FRENTE B"],
        "encabezado": crudo["presupuesto"]["encabezado"],
    }
    (tmp_path / "dos_hojas.json").write_text(json.dumps(crudo), encoding="utf-8")
    uno = RENGLONES[0]
    hojas = {
        "FRENTE A": RENGLONES,
        "FRENTE B": ((uno[0], uno[1], uno[2], uno[3], "0", uno[5]),),
    }
    resultado = auditar_apu_por_hoja(
        libro_apu(),
        "obra.xlsx",
        presupuesto=libro_presupuesto_por_hojas(hojas),
        presupuesto_nombre="p.xlsx",
        perfil="dos_hojas",
        carpeta_perfiles=tmp_path,
    )
    del_presupuesto = [
        (h.codigo, h.severidad, h.celda, h.descripcion)
        for h in resultado.hallazgos
        if h.celda.startswith("FRENTE ")
    ]
    assert del_presupuesto == [
        (
            "AH6",
            "ADVERTENCIA",
            "FRENTE A!E6",
            "Renglón 3 (VF-003): la hoja FRENTE A del presupuesto dice una cantidad de 450 y su "
            "APU (APU 3!D5) dice 500.",
        ),
        (
            "AH5",
            "ERROR",
            "FRENTE A!F8",
            "Renglón 5 (VF-005), hoja FRENTE A: el presupuesto dice un precio unitario de 0,25 y "
            "su APU (APU 5!G28) imprime 0,20.",
        ),
        (
            "AH7",
            "ADVERTENCIA",
            "FRENTE A!A9",
            "Renglón 6 (VF-006), hoja FRENTE A: el presupuesto no tiene hoja de APU con ese "
            "número.",
        ),
    ]


# --- _partes: la unidad y el orden de los avisos -------------------------------------------------


def _libro(**siembra):
    return leer_libro(construir_libro(APUS_LIMPIOS, Siembra(**siembra)).datos, "v.xlsx")


def _calculo(libro, hoja):
    p = next(p for p in libro.partidas if p.hoja_apu == hoja)
    return calcular_partida(p, libro.apu(hoja), libro, codigos_de_partida(libro)[p.fila])


def test_partes_sin_unidad_en_el_apu_toma_la_de_la_partida_sin_avisar():
    libro = _libro(parches={"APU-01!B5": (None, None)})
    calc = _calculo(libro, "APU-01")
    assert calc.composicion.unidad == "m2"
    assert calc.avisos == ()
    assert (
        calc.resultado.precio_unitario == MEMORIA["componentes"]["APU-01"]["PU"]
    )  # la memoria a mano, intacta


def test_partes_el_aviso_del_divisor_va_antes_que_los_de_las_lineas():
    """Divisor literal 12 en los equipos (aviso de G28) y un factor ×1,1 en MT-01 (aviso de G10):
    primero el del divisor, luego los de las líneas."""
    from tests.fixtures.libros_empresa import con

    a1, a2, a3 = APUS_LIMPIOS
    libro = leer_libro(
        construir_libro(
            (con(a1, divisor_equipos=D("12"), factores={"MT-01": "*1.1"}), a2, a3)
        ).datos,
        "v.xlsx",
    )
    calc = _calculo(libro, "APU-01")
    assert [a.origen for a in calc.avisos] == ["APU-01!G28", "APU-01!G10"]


# --- _procesar: partida sin APU y PDF ------------------------------------------------------------


def test_procesar_partida_sin_apu_entra_con_su_monto_y_lo_dice_la_trazabilidad():
    sin = PartidaSinApu(9, "S/C", "Limpieza final (ficticia)", "glb", D("1"), D("50"))
    c = construir_libro(APUS_LIMPIOS, Siembra(partidas_sin_apu=(sin,)))
    r = procesar_libro(c.datos, "x.xlsx", fecha_devolucion=date(2026, 10, 13))
    fila = next(t for t in r.trazabilidad if t.dato == "Monto guardado partida 9 (P9)")
    assert (fila.valor, fila.origen, fila.nota) == (
        "50.00",
        "PRESUPUESTO!Q8",
        "no tiene APU (L2): Silice no puede recalcular su P.U. y suma a los totales este monto",
    )
    assert set(r.calculos) == {"APU-01", "APU-02", "APU-03"}
    assert "sha256_pdf" not in r.metadatos


def test_procesar_origen_de_la_fecha_cuando_la_portada_no_se_lee_y_con_pdf_sin_nombre():
    from tests.unit.test_hoja_empresa_pdf import paginas_en_blanco

    c = construir_libro(siembra=Siembra(fecha_texto="por definir"))
    pdf = paginas_en_blanco(1)
    r = procesar_libro(c.datos, "x.xlsx", pdf=pdf, fecha_devolucion=date(2026, 10, 13))
    import hashlib

    assert r.metadatos["sha256_pdf"] == hashlib.sha256(pdf).hexdigest()
    assert r.metadatos["fecha_libro"] == ""
    fila = next(t for t in r.trazabilidad if t.dato == "Fecha del libro")
    assert fila.origen == "PORTADA: «por definir» (no legible)"
    assert [c for c, *_ in r.reglas_no_evaluadas] == ["R11", "R12", "L10"]


@pytest.mark.parametrize("fecha", [date(2026, 8, 15)])
def test_procesar_fecha_dada_con_el_libro_legible_no_cita_la_portada(fecha):
    c = construir_libro()
    r = procesar_libro(c.datos, "x.xlsx", fecha_libro=fecha, fecha_devolucion=date(2026, 10, 13))
    fila = next(t for t in r.trazabilidad if t.dato == "Fecha del libro")
    assert fila.origen == "dada por el usuario"
    assert r.presupuesto.fecha == fecha
