"""Huecos de la ronda 3 en el tramo vial: RF-191 (lo guardado antes y la columna `suministro` vacía
cuentan como «no») y RF-192 (VR4 lee la banda con el `patron_banda` del perfil LOCAL de la
instalación, no solo con el del paquete).

Datos FICTICIOS. Oráculos a mano, los de las pruebas vecinas:

- Tramo T1 de 0 a 1 km (1.000 m), ancho 1 m: un riego de adherencia deriva 1.000 × 1 = 1.000 m² y,
  con dosis 0,40 l/m², 400 l de ligante (`test_vial_suministro_captafaros.py`).
- Tramo B1, ancho 5 m, carpeta de 0,01 m a 2,4 t/m³: 1.000 × 5 × 0,01 × 2,4 = 120 t; la banda
  «de 8 a 10 km» deja bien a 9 km y fuera a 12 km (`test_vial_banda_descripcion.py`).
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import Engine, select

from adapters.vial.constantes import PARTIDAS_VIALES
from adapters.vial.derivacion import derivar_tramos
from adapters.vial.modelo import Capa, Tramo
from adapters.vial.reglas import ESPEC_BANDA_KM, auditar_vial
from adapters.vial.tabular import leer_tramos
from aplicacion import vial
from aplicacion.tablas_vial import TramoGuardado
from core import models
from core.catalog import abrir_sesion, crear_motor
from core.contracts import Dominio, ItemComputo, OrigenTipo
from core.contracts.apu import ComposicionAPU, ResultadoAPU
from core.contracts.presupuesto import PartidaPresupuestada, Presupuesto
from core.contracts.verificacion import Severidad
from operacion.base_datos import preparar_base
from tests.fixtures.carpeta_aprobaciones import sembrar_vivienda

D = Decimal
COD = {clave: datos[0] for clave, datos in PARTIDAS_VIALES.items()}
PAQUETE = Path(__file__).resolve().parents[2] / "adapters/hoja_empresa/perfiles/apu_por_hoja.json"
CABECERA = (
    "tramo;progresiva_ini_km;progresiva_fin_km;ancho_m;distancia_planta_km;elemento;tipo;"
    "espesor_m;densidad_t_m3;dosis_l_m2;lineas"
)

CAPA = "tramo:B1:capa:1"
BANDA = COD["transporte_mezcla_banda"]


def _tramo_de_banda(distancia: str | None = "9") -> Tramo:
    """Tramo B1 de 0 a 1 km, ancho 5 m, carpeta de 0,01 m a 2,4 t/m3 (120 t), con transporte por
    banda y, si se dice, a `distancia` km de la planta."""
    return Tramo(
        "B1",
        D("0"),
        D("1"),
        D("5"),
        (Capa("carpeta", D("0.01"), D("2.4"), None),),
        distancia_planta_km=None if distancia is None else D(distancia),
        transporte="banda",
    )


def _presupuesto(descripcion: str, banda: str | None = None) -> Presupuesto:
    """Un presupuesto de una sola partida de transporte por banda (120 t) cuyo APU dice
    `descripcion`; `banda` es la directiva del renglón, si la declara."""
    item = ItemComputo(
        BANDA,
        "Transporte de mezcla asfáltica desde la planta, por banda de distancia, tramo B1",
        "t",
        D("120"),
        CAPA,
        OrigenTipo.MANUAL,
        Dominio.CIVIL,
        especificaciones={} if banda is None else {ESPEC_BANDA_KM: banda},
    )
    cero = D("0")
    return Presupuesto(
        "VIA-TEST",
        date(2026, 11, 13),
        "Bs",
        (
            PartidaPresupuestada(
                item,
                ComposicionAPU(BANDA, descripcion, "t", D("1")),
                ResultadoAPU(cero, cero, cero, cero, cero, D("1")),
            ),
        ),
    )


FILA = "T1;0;1;1;;capa;riego_adherencia;;;0,40;"


@pytest.fixture
def motor(tmp_path: Path) -> Iterator[Engine]:
    ruta = tmp_path / "caso.db"
    preparar_base(ruta)
    motor = crear_motor(f"sqlite:///{ruta.as_posix()}")
    try:
        with abrir_sesion(motor) as s:
            sembrar_vivienda(s, usuario="Ana <ana>")
        yield motor
    finally:
        motor.dispose()


# --- RF-191: lo guardado antes y la columna vacía son «no» ---------------------------------------


def _csv(tmp_path: Path, cabecera: str, fila: str) -> Path:
    ruta = tmp_path / "via.csv"
    ruta.write_text(f"{cabecera}\n{fila}\n", encoding="utf-8")
    return ruta


def test_la_columna_suministro_vacia_es_no_y_el_csv_de_antes_se_lee_igual(tmp_path: Path) -> None:
    de_antes = leer_tramos(_csv(tmp_path, CABECERA, FILA))
    con_la_columna_vacia = leer_tramos(_csv(tmp_path, f"{CABECERA};suministro", f"{FILA};"))
    con_no = leer_tramos(_csv(tmp_path, f"{CABECERA};suministro", f"{FILA};no"))
    esperado = [
        Tramo("T1", D("0"), D("1"), D("1"), (Capa("riego_adherencia", None, None, D("0.4")),))
    ]
    assert de_antes == con_la_columna_vacia == con_no == esperado
    assert not esperado[0].capas[0].suministro
    # Y deriva lo de siempre: 1.000 m² de riego y 400 l de ligante (1.000 × 0,40).
    derivadas = [(i.codigo_partida, i.unidad, i.cantidad) for i in derivar_tramos(esperado)]
    assert derivadas == [
        (COD["riego_adherencia"], "m2", D("1000")),
        (COD["riego_adherencia_ligante"], "l", D("400.0")),
    ]


def test_con_la_columna_vacia_el_riego_sigue_exigiendo_la_dosis(tmp_path: Path) -> None:
    ruta = _csv(tmp_path, f"{CABECERA};suministro", "T1;0;1;1;;capa;riego_adherencia;;;;;")
    with pytest.raises(ValueError, match="la capa riego_adherencia exige dosis"):
        leer_tramos(ruta)


# Una capa guardada antes de la tarea del suministro (2026-11-13) solo traía estas cuatro claves.
CAPAS_DE_ANTES = (
    '[{"tipo": "riego_adherencia", "espesor_m": null, "densidad_t_m3": null, "dosis_l_m2": "0.4"}]'
)


def test_un_tramo_guardado_de_antes_sin_la_clave_suministro_se_lee_como_no(motor: Engine) -> None:
    with abrir_sesion(motor) as sesion:
        version = sesion.scalars(
            select(models.Presupuesto.id).where(models.Presupuesto.codigo == "VIV-001")
        ).one()
        nuevo = Tramo(
            "T1", D("0"), D("1"), D("1"), (Capa("riego_adherencia", None, None, D("0.4")),)
        )
        vial.guardar_tramos(
            sesion, version, [nuevo], usuario="Ana <ana>", ahora=datetime(2026, 11, 13)
        )
        fila = sesion.scalars(select(TramoGuardado)).one()
        # Lo que guarda hoy un riego sin suministro es EXACTAMENTE lo de antes: sin la clave.
        assert json.loads(fila.capas) == json.loads(CAPAS_DE_ANTES)
        # Y si la base trae el texto de antes, escrito a mano, se lee igual.
        fila.capas = CAPAS_DE_ANTES
        sesion.flush()
        sesion.expire_all()
        (leido,) = vial.tramos_de_version(sesion, version)
    assert leido == nuevo
    assert leido.capas[0].suministro is False
    assert [(i.codigo_partida, i.cantidad) for i in derivar_tramos([leido])][1] == (
        COD["riego_adherencia_ligante"],
        D("400.0"),
    )


def test_un_tramo_guardado_con_suministro_conserva_la_clave_y_se_lee_como_si(motor: Engine) -> None:
    """El contraste: con `suministro` la clave sí se guarda, así que la lectura la distingue."""
    with abrir_sesion(motor) as sesion:
        version = sesion.scalars(
            select(models.Presupuesto.id).where(models.Presupuesto.codigo == "VIV-001")
        ).one()
        con = Tramo(
            "T1",
            D("0"),
            D("1"),
            D("1"),
            (Capa("riego_adherencia", None, None, None, suministro=True),),
        )
        vial.guardar_tramos(
            sesion, version, [con], usuario="Ana <ana>", ahora=datetime(2026, 11, 13)
        )
        assert (
            json.loads(sesion.scalars(select(TramoGuardado)).one().capas)[0]["suministro"] is True
        )
        assert vial.tramos_de_version(sesion, version) == [con]


# --- RF-192: VR4 con el patron_banda del perfil local de la instalación --------------------------

#: «banda de 8 a 10 km»: otra forma que la del paquete («mayor de 8 km y hasta 10 km»).
PATRON_LOCAL = r"banda de (?P<minimo>[0-9]+(?:,[0-9]+)?) a (?P<maximo>[0-9]+(?:,[0-9]+)?) km"
DESCRIPCION_LOCAL = "Transporte de mezcla asfáltica, banda de 8 a 10 km"
DESCRIPCION_DEL_PAQUETE = "Transporte de mezcla asfáltica, mayor de 8 km y hasta 10 km"


@pytest.fixture
def perfil_local(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Una carpeta de perfiles de la instalación con `apu_por_hoja` que lee otra forma de banda."""
    carpeta = tmp_path / "perfiles_libros"
    carpeta.mkdir()
    crudo = json.loads(PAQUETE.read_text(encoding="utf-8"))
    (carpeta / "apu_por_hoja.json").write_text(
        json.dumps({**crudo, "patron_banda": PATRON_LOCAL}), encoding="utf-8"
    )
    monkeypatch.setenv("SILICE_PERFILES_LIBROS", str(carpeta))
    return carpeta


def test_el_lector_es_el_del_perfil_local_y_no_el_del_paquete(perfil_local: Path) -> None:
    local = vial.lector_de_banda((perfil_local,))
    del_paquete = vial.lector_de_banda(())
    assert local is not None and del_paquete is not None
    assert local(DESCRIPCION_LOCAL) == (D("8"), D("10"))
    assert del_paquete(DESCRIPCION_LOCAL) is None  # el paquete no la lee
    assert local(DESCRIPCION_DEL_PAQUETE) is None  # y el local ya no lee la del paquete
    assert del_paquete(DESCRIPCION_DEL_PAQUETE) == (D("8"), D("10"))


def test_sin_carpetas_el_lector_busca_en_la_carpeta_de_perfiles_de_la_instalacion(
    perfil_local: Path,
) -> None:
    lector = vial.lector_de_banda()
    assert lector is not None and lector(DESCRIPCION_LOCAL) == (D("8"), D("10"))


def test_vr4_con_el_perfil_local_lee_la_banda_a_la_que_el_paquete_no_llega(
    perfil_local: Path,
) -> None:
    lector = vial.lector_de_banda((perfil_local,))
    hallazgos = [
        (h.severidad, h.descripcion)
        for h in auditar_vial(
            [_tramo_de_banda("12")], _presupuesto(DESCRIPCION_LOCAL), lector_de_banda=lector
        )
        if h.regla == "VR4"
    ]
    assert hallazgos == [
        (
            Severidad.ADVERTENCIA,
            f"{CAPA}: el tramo está a 12 km de la planta y la partida {BANDA} cobra la banda de "
            "más de 8 km y hasta 10 km (leída de su descripción)",
        )
    ]
    # A 9 km cae dentro de la banda: no dice nada.
    dentro = auditar_vial(
        [_tramo_de_banda("9")], _presupuesto(DESCRIPCION_LOCAL), lector_de_banda=lector
    )
    assert [h for h in dentro if h.regla == "VR4"] == []


def test_las_reglas_viales_de_la_instalacion_leen_el_patron_del_perfil_local(
    motor: Engine, perfil_local: Path
) -> None:
    """La ruta de la Hoja: `reglas_viales` arma su lector con la carpeta local de la instalación."""
    with abrir_sesion(motor) as sesion:
        version = sesion.scalars(
            select(models.Presupuesto.id).where(models.Presupuesto.codigo == "VIV-001")
        ).one()
        vial.guardar_tramos(
            sesion,
            version,
            [_tramo_de_banda("12")],
            usuario="Ana <ana>",
            ahora=datetime(2026, 11, 13),
        )
        (regla,) = vial.reglas_viales(sesion, version, hoy=date(2026, 11, 13))
        local = [h for h in regla.evaluar(_presupuesto(DESCRIPCION_LOCAL)) if h.regla == "VR4"]
        del_paquete = [
            h for h in regla.evaluar(_presupuesto(DESCRIPCION_DEL_PAQUETE)) if h.regla == "VR4"
        ]
    assert [(h.severidad, h.descripcion.endswith("(leída de su descripción)")) for h in local] == [
        (Severidad.ADVERTENCIA, True)
    ]
    # Con el perfil local, la forma del paquete ya no se entiende: VR4 lo dice como INFO.
    assert [h.severidad for h in del_paquete] == [Severidad.INFO]
    assert "no dice la banda de distancia" in del_paquete[0].descripcion
