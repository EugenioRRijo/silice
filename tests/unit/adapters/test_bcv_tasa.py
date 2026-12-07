from datetime import date
from decimal import Decimal

import pytest

from adapters.bcv.formatos import cargar_formatos
from adapters.bcv.informe import FormatoNoReconocido
from adapters.bcv.libro import Hoja, abrir_libro
from adapters.bcv.tasa import leer_tasa
from tests.fixtures.bcv_cuadriculas import CARPETA, campo, hoja_tasa, libro, transcripcion

D = Decimal

FUENTE = "https://www.bcv.org.ve/estadisticas/tipo-cambio-de-referencia-smc"
DESCARGA = date(2026, 10, 8)
LETRAS = {"a": 1, "b": 2, "c": 3, "d": 4}


def _leer(lib, fuente=FUENTE):
    return leer_tasa(lib, fuente=fuente, fecha_descarga=DESCARGA, trimestre_por_letra=LETRAS)


def test_el_archivo_real_da_n_hojas_y_coincide_con_la_transcripcion_a_mano():
    real = abrir_libro(CARPETA / campo("Tasa", "Archivo"))
    informe = leer_tasa(
        real,
        fuente=campo("Tasa", "Dirección"),
        fecha_descarga=date.fromisoformat(campo("Tasa", "Fecha de descarga")),
        trimestre_por_letra=cargar_formatos().trimestre_por_letra,
    )
    compra, venta = informe.series
    assert len(venta.valores) == int(campo("Tasa", "Hojas (N)"))  # PRU‑H13: N transcrito
    por_hoja = {
        v.lugar.split("!")[0]: (c, v) for c, v in zip(compra.valores, venta.valores, strict=True)
    }
    for fila in transcripcion("Tasa"):
        c, v = por_hoja[fila["Hoja"]]
        assert (v.fecha.isoformat(), c.valor, v.valor) == (
            fila["Fecha valor"],
            D(fila["Compra"]),
            D(fila["Venta"]),
        )
    # El archivo guarda 8 decimales (860.1753); el literal 860,18 del BCV es su redondeo a 2.
    hoy = next(v for v in venta.valores if v.fecha == date(2026, 10, 1))
    assert hoy.valor == D("860.1753") and hoy.valor.quantize(D("0.01")) == D("860.18")


def test_hoja_nueva_o_renombrada_no_tumba_el_archivo():
    """[Foco 1] una hoja sin la etiqueta se rechaza; una renombrada vale por contenido."""
    resumen = libro(hoja_tasa("Resumen", etiqueta="Notas"), hoja_tasa("hoja renombrada"))
    informe = _leer(resumen)
    assert [r.lugar for r in informe.rechazos] == ["Resumen"]
    assert "Fecha Valor" in informe.rechazos[0].motivo
    assert informe.series[1].valores[0].valor == D("860.18")


@pytest.mark.parametrize(
    "hojas, motivo",
    [
        ((hoja_tasa("a"), hoja_tasa("b")), "repetida"),
        ((hoja_tasa("a", fecha="15/05/2026"),), "fuera del trimestre"),
        ((hoja_tasa("a", fecha="09/10/2026"),), "posterior a la descarga"),
        ((hoja_tasa("a", venta="860,18"),), "no numerico"),
        ((hoja_tasa("a", compra=D("0")),), "mayor que cero"),
        ((hoja_tasa("a", codigo="EUR"),), "fila USD"),
    ],
)
def test_cuadriculas_negativas_se_rechazan_con_su_motivo(hojas, motivo):
    rechazos = _leer(libro(*hojas)).rechazos
    assert rechazos and motivo in rechazos[-1].motivo


def test_sin_ninguna_etiqueta_se_rechaza_el_archivo_y_dominio_ajeno_tambien():
    with pytest.raises(FormatoNoReconocido, match="Fecha Valor"):
        _leer(libro(hoja_tasa("x", etiqueta="Otra")))
    with pytest.raises(FormatoNoReconocido, match="bcv.org.ve"):
        _leer(libro(hoja_tasa("x")), fuente="https://bcv.org.ve.ejemplo.com/x.xls")


def test_nombre_fuera_de_patron_advierte_y_compra_mayor_que_venta_advierte():
    informe = _leer(libro(hoja_tasa("x", compra=D("861")), archivo="tasas.xls"))
    assert any("2e" in a for a in informe.advertencias)
    assert any("compra" in a for a in informe.advertencias)


def _hoja_con_fila_usd(fila):
    return libro(Hoja("a", (("BANCO CENTRAL DE VENEZUELA",), ("Fecha Valor: 01/10/2026",), fila)))


@pytest.mark.parametrize(
    "fila",
    [
        ("USD", "EE.UU.", D("1.0"), D("1.0"), None, D("52.5")),  # falta la compra en Bs
        ("USD", "EE.UU.", D("1.0"), None, D("858.02"), D("860.18")),  # falta la venta M.E./US$
        ("USD", "EE.UU.", D("858.02"), D("860.18")),  # faltan dos columnas
    ],
)
def test_una_fila_usd_sin_sus_cuatro_cifras_se_rechaza_y_no_entra_en_la_serie(fila):
    """Verificacion 3b (F1): con una celda en Bs vacia, tomar «las dos ultimas cifras» metia la
    cotizacion M.E./US$ (1,0) como compra: una tasa de 1 Bs/USD entraba en la serie en silencio.
    Tras el pais van cuatro cifras en su posicion; si falta alguna, la hoja se rechaza."""
    informe = _leer(_hoja_con_fila_usd(fila))
    assert [len(s.valores) for s in informe.series] == [0, 0]
    assert [r.lugar for r in informe.rechazos] == ["a!3"]
    assert "falta una cifra" in informe.rechazos[0].motivo


def test_las_cifras_en_bs_se_leen_por_su_posicion_aunque_sobren_celdas():
    fila = ("USD", "E.U.A.", D("1.0"), D("1.0"), D("858.02"), D("860.18"), None, D("7"))
    compra, venta = _leer(_hoja_con_fila_usd(fila)).series
    assert (compra.valores[0].valor, venta.valores[0].valor) == (D("858.02"), D("860.18"))


@pytest.mark.parametrize("raro", [D("NaN"), D("Infinity"), D("sNaN")])
def test_una_cifra_no_finita_se_rechaza_con_su_motivo_y_no_tumba_la_importacion(raro):
    """Verificacion 3b (F9): un NaN lanzaba `InvalidOperation` (un 422 generico) al comparar, y un
    infinito entraba como tasa. Los dos se rechazan en su hoja como cualquier otra cifra mala."""
    fila = ("USD", "E.U.A.", D("1.0"), D("1.0"), D("858.02"), raro)
    informe = _leer(_hoja_con_fila_usd(fila))
    assert [len(s.valores) for s in informe.series] == [0, 0]
    assert [r.lugar for r in informe.rechazos] == ["a!3"]
    assert "no finito" in informe.rechazos[0].motivo


def test_motivos_de_hoja_por_orden_de_prioridad():
    """Ilegible > repetida > posterior a la descarga > fuera del trimestre; sin etiqueta aparte."""
    ilegible = hoja_tasa("a", fecha="sin fecha")
    assert [r.motivo for r in _leer(libro(ilegible)).rechazos] == ["fecha valor ilegible"]
    # Posterior a la descarga Y fuera del trimestre: gana «posterior».
    informe = _leer(libro(hoja_tasa("a", fecha="20/10/2026")))
    assert [r.motivo for r in informe.rechazos] == ["fecha posterior a la descarga"]
    # Repetida Y fuera de rango no se da (la repetida ya entro); la repetida gana al resto.
    informe = _leer(libro(hoja_tasa("a"), hoja_tasa("b")))
    assert [(r.lugar, r.motivo) for r in informe.rechazos] == [("b", "fecha repetida")]
    # Fecha imposible (31/02) es ilegible.
    assert _leer(libro(hoja_tasa("a", fecha="31/02/2026"))).rechazos[0].motivo == (
        "fecha valor ilegible"
    )


def test_nombre_fuera_de_patron_no_filtra_por_trimestre():
    informe = _leer(libro(hoja_tasa("a", fecha="15/05/2026"), archivo="tasas.xls"))
    assert informe.rechazos == () and len(informe.series[0].valores) == 1


def test_la_fecha_valor_puede_estar_en_la_celda_siguiente_y_la_propia_gana():
    hoja = Hoja(
        "a",
        (
            ("Fecha Valor", None, "01/10/2026"),
            ("USD", "E.U.A.", D("1.0"), D("1.0"), D("858.02"), D("860.18")),
        ),
    )
    informe = _leer(libro(hoja))
    assert informe.series[0].valores[0].fecha == date(2026, 10, 1)
    assert informe.series[0].valores[0].lugar == "a!2"
    propia = Hoja("b", (("Fecha Valor: 02/10/2026", None, "01/10/2026"), hoja.filas[1]))
    assert _leer(libro(propia)).series[0].valores[0].fecha == date(2026, 10, 2)


def test_las_otras_monedas_se_cuentan_y_se_advierte_una_vez():
    hoja = hoja_tasa("a")
    informe = _leer(libro(hoja))
    assert "1 filas de otras monedas no importadas (solo USD, H-D1)" in informe.advertencias


def test_los_avisos_del_libro_van_primero_y_sin_otras_monedas_no_hay_aviso():
    solo = Hoja("a", hoja_tasa("a").filas[:2] + hoja_tasa("a").filas[3:])
    lib = libro(solo)
    from dataclasses import replace

    informe = _leer(replace(lib, avisos=("aviso del libro",)))
    assert informe.advertencias == ("aviso del libro",)


def test_compra_mayor_que_venta_advierte_con_el_nombre_de_la_hoja():
    informe = _leer(libro(hoja_tasa("a", compra=D("861"), venta=D("860"))))
    assert "a: compra 861 mayor que venta 860 (expectativa, no regla)" in informe.advertencias
    assert len(informe.series[0].valores) == 1
