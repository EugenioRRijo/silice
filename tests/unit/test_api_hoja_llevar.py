"""Elaborar lleva sus ítems a la Hoja de la obra (Tarea 12 del plan de montar un presupuesto).

Contrato (plan `docs/planes/PLAN_MONTAR_PRESUPUESTO.md`, Tarea 12):

- `POST /v1/hoja/llevar` (`editar_hoja`, solo con una cuenta) cuerpo `{proyecto, partidas: [{codigo,
  cantidad, calculo: ""}]}` → 200 `{borrador_id}`: usa el borrador vivo de esa ficha y obra o abre
  uno sobre la versión vigente (o en blanco), y agrega cada ítem con `agregar` de la Tarea 9, todo
  o nada; no guarda versión.
- La cantidad viaja como sale del cómputo de Elaborar (texto de máquina con punto decimal, como
  `POST /presupuestos/calcular`): «1.125» es uno coma ciento veinticinco, nunca mil ciento
  veinticinco (bitácora de la coma decimal). En la Hoja se ve con coma.

Datos FICTICIOS: la carpeta en Bs de `tests/fixtures/carpeta_bs_con_obras.py` (OBRA-01 a OBRA-06,
la obra VIVIENDA en Bs y CASA_USD en USD). Oráculos a mano: los textos del plan y de la Tarea 9, las
claves `a-mano:n` de la Tarea 8 y los recuentos con `sqlite3`.
"""

from __future__ import annotations

import shutil
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from api import caso_web, dependencias
from api.rutas import computos as rutas_computos
from api.rutas import hoja as rutas_hoja
from api.rutas import hoja_lecturas as rutas_lecturas
from api.rutas import hoja_llevar as rutas_llevar
from api.rutas import hoja_partidas as rutas_partidas
from aplicacion import elaboracion, hoja, hoja_borradores, hoja_edicion
from aplicacion.proyectos import resolver_proyecto
from core.catalog import abrir_sesion, crear_motor
from core.contracts import Dominio, ItemComputo
from core.contracts.apu import ParametrosCosto
from core.contracts.item_computo import OrigenTipo
from operacion import config
from tests.fixtures.app_de_prueba import app_con
from tests.fixtures.carpeta_bs_con_obras import CASA_USD, VIVIENDA, carpeta_en_bs
from tests.fixtures.carrera import con_cerrojo_que_cambia
from tests.fixtures.claves_api import CABECERA, crear_clave_de_prueba
from tests.fixtures.sesion_web import (
    MENSAJE_PERMISO,
    cliente,
    con_cuenta,
    copiar_instalacion,
    plantilla_con_cuentas,
    protegida,
)

# Las vistas y los cambios viven en `hoja_lecturas` desde la tarea 4.2 del desenredo, y agregar una
# partida en `hoja_partidas` desde el lote 12 de validación.
APP = app_con(rutas_hoja.router, rutas_partidas.router, rutas_lecturas.router, rutas_llevar.router)
RUTA = "/v1/hoja/llevar"
HOY = date(2026, 10, 25)
ORIGEN = "http://127.0.0.1:8000"
CENTINELA = "VALOR-CENTINELA"

FUERA_DEL_CATALOGO = "La partida «OBRA-99» no está en el catálogo: compóngala primero en Componer."
SIN_TASA = "No hay tasa del BCV de los últimos 7 días: cárguela en Índices y vuelva a intentar."
NO_COINCIDE = "El cálculo da 16 y la cantidad es 15: corrija uno de los dos."
SOLO_CUENTA = "La hoja de la obra se edita y se guarda con una cuenta; la clave de API no sirve."
SIN_OBRA = "Esa obra no está en esta carpeta de trabajo: elíjala de nuevo en el selector de obra."
FORMA_LLEVAR = (
    "Lo que se lleva a la Hoja no tiene la forma esperada: envíe la obra y de 1 a 2000 partidas, "
    "cada una con su código y su cantidad tal como salen del cómputo."
)


@pytest.fixture(scope="module")
def _casos(tmp_path_factory) -> dict[str, Path]:
    carpeta = tmp_path_factory.mktemp("api_hoja_llevar")
    return {
        "instalacion": plantilla_con_cuentas(carpeta),
        "bs": carpeta_en_bs(carpeta / "bs.db", con_tasa=False),
        "bs_con_tasa": carpeta_en_bs(carpeta / "bs_con_tasa.db", con_tasa=True),
    }


@pytest.fixture(autouse=True)
def _entorno(_casos: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """La instalación con cuentas y la carpeta en Bs con tasa como caso por defecto; hoy es el
    25/10/2026 para la Hoja y para llevar."""
    monkeypatch.delenv(dependencias.VARIABLE_BASE, raising=False)
    monkeypatch.setattr(rutas_hoja, "_hoy", lambda: HOY)
    monkeypatch.setattr(rutas_llevar, "_hoy", lambda: HOY)
    copiar_instalacion(_casos["instalacion"])
    ruta = config.ruta_caso_por_defecto()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(_casos["bs_con_tasa"], ruta)
    caso_web.olvidar_todo()
    hoja_borradores.olvidar_todo()
    yield ruta
    caso_web.olvidar_todo()
    hoja_borradores.olvidar_todo()
    dependencias.cerrar_motores()


def _poner(origen: Path) -> Path:
    dependencias.cerrar_motores()
    ruta = config.ruta_caso_por_defecto()
    shutil.copyfile(origen, ruta)
    return ruta


def _volcado(ruta: Path) -> dict[str, list[tuple]]:
    with closing(sqlite3.connect(f"file:{ruta.as_posix()}?mode=ro", uri=True)) as bd:
        tablas = [f[0] for f in bd.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        return {t: sorted(bd.execute(f'SELECT * FROM "{t}"').fetchall(), key=repr) for t in tablas}


def _consulta(ruta: Path, sql: str, *parametros) -> list[tuple]:
    with closing(sqlite3.connect(f"file:{ruta.as_posix()}?mode=ro", uri=True)) as bd:
        return bd.execute(sql, parametros).fetchall()


def _codigo_de(ruta: Path, nombre: str) -> str:
    """El código de la obra que da `GET /v1/proyectos` (el que guarda el selector de obra)."""
    ((id_,),) = _consulta(ruta, "SELECT id FROM proyecto WHERE nombre = ?", nombre)
    return str(id_)


def _ana() -> tuple[TestClient, str]:
    return con_cuenta(APP, "ana")


def _llevar(navegador: TestClient, ficha: str, proyecto: str, partidas: list[dict]):
    return navegador.post(
        RUTA, json={"proyecto": proyecto, "partidas": partidas}, headers=protegida(ficha)
    )


def _partida(codigo: str, cantidad: str) -> dict:
    return {"codigo": codigo, "cantidad": cantidad, "calculo": ""}


def _borradores(navegador: TestClient) -> list[dict]:
    respuesta = navegador.get("/v1/hoja/borradores")
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()["borradores"]


def _filas(navegador: TestClient, id_: str) -> list[tuple[str, str]]:
    respuesta = navegador.get(f"/v1/hoja/borradores/{id_}/vistas/presupuesto")
    assert respuesta.status_code == 200, respuesta.text
    return [(f["clave"], f["cantidad"]) for f in respuesta.json()["filas"]]


def _resumen(navegador: TestClient, id_: str) -> dict:
    respuesta = navegador.get(f"/v1/hoja/borradores/{id_}")
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()["resumen"]


def _abierto(navegador: TestClient, ficha: str, version: str | None = None) -> str:
    respuesta = navegador.post(
        "/v1/hoja/borradores",
        json={"proyecto": VIVIENDA, "version": version},
        headers=protegida(ficha),
    )
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()["id"]


def _agregar(navegador: TestClient, ficha: str, id_: str, rev: int, codigo: str, cantidad: str):
    return navegador.post(
        f"/v1/hoja/borradores/{id_}/partidas",
        json={"rev": rev, "codigo": codigo, "cantidad": cantidad, "calculo": "", "nota": ""},
        headers=protegida(ficha),
    )


# --- lleva las partidas al borrador, sin guardar versión ----------------------------------------


def test_llevar_dos_partidas_a_una_obra_sin_versiones_abre_un_borrador_con_dos_altas(
    _entorno: Path,
) -> None:
    navegador, ficha = _ana()
    antes = _volcado(_entorno)

    respuesta = _llevar(
        navegador,
        ficha,
        _codigo_de(_entorno, VIVIENDA),
        [_partida("OBRA-04", "210"), _partida("OBRA-06", "1.125")],
    )

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.headers["cache-control"] == "no-store"
    cuerpo = respuesta.json()
    assert list(cuerpo) == ["borrador_id"]
    id_ = cuerpo["borrador_id"]
    ((borrador,),) = [[b] for b in _borradores(navegador)]
    assert (borrador["id"], borrador["proyecto"], borrador["version"]) == (id_, VIVIENDA, None)
    assert (borrador["cambios"], borrador["rev"]) == (2, 2)
    # «1.125» del cómputo es uno coma ciento veinticinco: en la Hoja se ve con coma
    assert _filas(navegador, id_) == [("OBRA-04|a-mano:1", "210"), ("OBRA-06|a-mano:2", "1,125")]
    cambios = navegador.get(f"/v1/hoja/borradores/{id_}/cambios").json()["cambios"]
    assert [(c["objeto"], c["clave"], c["campo"]) for c in cambios] == [
        ("cantidad", "OBRA-04|a-mano:1", "alta"),
        ("cantidad", "OBRA-06|a-mano:2", "alta"),
    ]
    assert _resumen(navegador, id_)["moneda"] == "Bs"
    assert _volcado(_entorno) == antes  # ninguna versión, ninguna fila: solo el borrador en memoria


def test_llevar_usa_el_borrador_vivo_de_la_obra_y_sigue_su_numeracion() -> None:
    navegador, ficha = _ana()
    id_ = _abierto(navegador, ficha)
    assert _agregar(navegador, ficha, id_, 0, "OBRA-01", "80").status_code == 200

    respuesta = _llevar(navegador, ficha, VIVIENDA, [_partida("OBRA-04", "140")])

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json() == {"borrador_id": id_}
    assert [b["id"] for b in _borradores(navegador)] == [id_]
    assert _filas(navegador, id_) == [("OBRA-01|a-mano:1", "80"), ("OBRA-04|a-mano:2", "140")]
    resumen = _resumen(navegador, id_)
    assert (resumen["rev"], resumen["cambios"]) == (2, 2)


def test_con_versiones_abre_la_vigente_y_no_guarda_otra(_entorno: Path) -> None:
    navegador, ficha = _ana()
    id_ = _abierto(navegador, ficha)
    assert _agregar(navegador, ficha, id_, 0, "OBRA-04", "140").status_code == 200
    guardado = navegador.post(
        f"/v1/hoja/borradores/{id_}/guardar",
        json={"rev": 1, "fuente": "Medición del 24/10/2026", "codigo": "VIV-001"},
        headers=protegida(ficha),
    )
    assert guardado.status_code == 200, guardado.text

    respuesta = _llevar(navegador, ficha, VIVIENDA, [_partida("OBRA-06", "280")])

    assert respuesta.status_code == 200, respuesta.text
    nuevo = respuesta.json()["borrador_id"]
    assert nuevo != id_
    ((borrador,),) = [[b] for b in _borradores(navegador)]
    assert (borrador["id"], borrador["version"]) == (nuevo, "VIV-001")
    cambios = navegador.get(f"/v1/hoja/borradores/{nuevo}/cambios").json()["cambios"]
    assert (cambios[0]["objeto"], cambios[0]["clave"], cambios[0]["campo"]) == (
        "cantidad",
        "OBRA-06|a-mano:2",
        "alta",
    )
    # la lista completa (el plan de la versión también recibe la partida) es la misma que deja
    # agregar OBRA-06 a mano en la Hoja (Tarea 9) sobre VIV-001, en otra ficha de Ana
    otro, ficha_otra = _ana()
    a_mano = _abierto(otro, ficha_otra, "VIV-001")
    assert _agregar(otro, ficha_otra, a_mano, 0, "OBRA-06", "280").status_code == 200
    assert cambios == otro.get(f"/v1/hoja/borradores/{a_mano}/cambios").json()["cambios"]
    assert [clave for clave, _ in _filas(navegador, nuevo)] == [
        "OBRA-04|a-mano:1",
        "OBRA-06|a-mano:2",
    ]
    assert _consulta(
        _entorno,
        "SELECT pr.codigo FROM presupuesto pr JOIN proyecto p ON p.id = pr.proyecto_id "
        "WHERE p.nombre = ?",
        VIVIENDA,
    ) == [("VIV-001",)]


# --- todo o nada --------------------------------------------------------------------------------


def test_un_codigo_que_no_esta_en_el_catalogo_es_404_y_no_deja_borrador(_entorno: Path) -> None:
    navegador, ficha = _ana()
    antes = _volcado(_entorno)

    respuesta = _llevar(
        navegador, ficha, VIVIENDA, [_partida("OBRA-04", "210"), _partida("OBRA-99", "1")]
    )

    assert respuesta.status_code == 404
    assert respuesta.json() == {"detalle": FUERA_DEL_CATALOGO}
    assert respuesta.headers["cache-control"] == "no-store"
    assert _borradores(navegador) == []
    assert _volcado(_entorno) == antes


def test_un_codigo_que_no_esta_deja_el_borrador_vivo_como_estaba_y_con_su_rev() -> None:
    navegador, ficha = _ana()
    id_ = _abierto(navegador, ficha)
    assert _agregar(navegador, ficha, id_, 0, "OBRA-01", "80").status_code == 200

    respuesta = _llevar(
        navegador, ficha, VIVIENDA, [_partida("OBRA-04", "140"), _partida("OBRA-99", "1")]
    )

    assert respuesta.status_code == 404
    assert respuesta.json() == {"detalle": FUERA_DEL_CATALOGO}
    resumen = _resumen(navegador, id_)
    assert (resumen["rev"], resumen["cambios"]) == (1, 1)
    assert _filas(navegador, id_) == [("OBRA-01|a-mano:1", "80")]
    # la ventana que vio el rev 1 sigue pudiendo editar: nada cambió para ella
    siguiente = _agregar(navegador, ficha, id_, 1, "OBRA-06", "280")
    assert siguiente.status_code == 200, siguiente.text
    assert siguiente.json()["clave"] == "OBRA-06|a-mano:2"


def test_un_calculo_que_no_coincide_dice_la_partida_y_no_deja_borrador() -> None:
    navegador, ficha = _ana()

    respuesta = _llevar(
        navegador,
        ficha,
        VIVIENDA,
        [_partida("OBRA-01", "80"), {"codigo": "OBRA-04", "cantidad": "15", "calculo": "6*3-2"}],
    )

    assert respuesta.status_code == 422
    assert respuesta.json() == {"detalle": f"OBRA-04: {NO_COINCIDE}"}
    assert _borradores(navegador) == []


@pytest.mark.parametrize(
    ("partidas", "estado"),
    [
        ([_partida("OBRA-04", "210"), _partida("OBRA-99", "1")], 404),
        ([{"codigo": "OBRA-04", "cantidad": "15", "calculo": "6*3-2"}], 422),
        ([_partida("OBRA-04", "210")], 409),  # CASA_USD sin tasa del BCV
    ],
    ids=["fuera_del_catalogo", "calculo", "sin_tasa"],
)
def test_un_llevar_que_falla_no_expulsa_ningun_otro_borrador(
    _casos: dict[str, Path], partidas: list[dict], estado: int
) -> None:
    """Ronda 2 (C2): Ana ya tiene los 4 borradores que caben por ficha, el más viejo con un alta
    sin guardar. Llevar a otra obra abriría un quinto (y expulsaría al más viejo): si falla, no
    se abre ninguno y los cuatro siguen ahí."""
    _poner(_casos["bs"])
    navegador, ficha = _ana()
    ids = [_abierto(navegador, ficha) for _ in range(hoja_borradores.POR_FICHA)]
    assert _agregar(navegador, ficha, ids[0], 0, "OBRA-01", "80").status_code == 200
    for id_ in ids[1:]:  # el del alta queda como el menos usado
        assert navegador.get(f"/v1/hoja/borradores/{id_}").status_code == 200

    respuesta = _llevar(navegador, ficha, CASA_USD, partidas)

    assert respuesta.status_code == estado, respuesta.text
    assert [navegador.get(f"/v1/hoja/borradores/{id_}").status_code for id_ in ids] == [200] * 4
    assert _filas(navegador, ids[0]) == [("OBRA-01|a-mano:1", "80")]


def test_llevar_acepta_2000_partidas() -> None:
    navegador, ficha = _ana()

    respuesta = _llevar(navegador, ficha, VIVIENDA, [_partida("OBRA-04", "1")] * 2000)

    assert respuesta.status_code == 200, respuesta.text
    vivo = hoja_borradores.REGISTRO._vivos[respuesta.json()["borrador_id"]]
    assert vivo.rev == 2000
    assert len(vivo.borrador.items_base) == 2000


def test_si_falla_a_mitad_el_borrador_que_existia_recupera_tambien_su_tamano(
    _entorno: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ronda 2: a los 20 cambios el registro vuelve a medir el borrador (`RE_ESTIMAR_CADA`); si
    falla la partida 21 (aquí, la base), el borrador vuelve también a su tamaño."""
    huella, caso = "h" * 64, "caso-de-prueba"
    vivo = hoja_borradores.crear(
        huella, caso, VIVIENDA, None, hoja.Borrador(fecha=HOY, moneda="Bs"), None
    )
    antes = (vivo.borrador, vivo.rev, vivo.tamano)
    original, llamadas = hoja_edicion.agregar, []

    def agregar_que_falla(*args, **kwargs):
        llamadas.append(None)
        if len(llamadas) > hoja_borradores.RE_ESTIMAR_CADA:
            raise OperationalError("UPDATE", {}, Exception("disco lleno"))
        return original(*args, **kwargs)

    monkeypatch.setattr(hoja_edicion, "agregar", agregar_que_falla)
    motor = crear_motor(f"sqlite:///{_entorno.as_posix()}")
    try:
        with abrir_sesion(motor) as sesion:
            proyecto = resolver_proyecto(sesion, VIVIENDA)
            with pytest.raises(OperationalError):
                elaboracion.llevar_a_la_hoja(
                    sesion,
                    huella,
                    caso,
                    proyecto,
                    [elaboracion.PartidaParaLlevar("OBRA-04", Decimal("1"))] * 21,
                    responsable="Ana <ana>",
                    hoy=HOY,
                )
    finally:
        motor.dispose()

    assert len(llamadas) == 21
    assert (vivo.borrador, vivo.rev, vivo.tamano) == antes
    # la caché de la vista, si la hay, es la del rev 0 (la llena al listar la búsqueda del borrador)
    assert vivo.calculo is None or vivo.calculo[0] == 0


def test_el_computo_da_sus_cifras_en_notacion_fija_y_llevar_las_acepta() -> None:
    """Ronda 2: `/computos` escribía `str(Decimal)` («1E-7»), que llevar rechaza; ahora da notación
    fija, la misma que acepta `POST /v1/hoja/llevar`."""
    item = ItemComputo(
        codigo_partida="OBRA-04",
        descripcion="Paredes de bloque de arcilla",
        unidad="m2",
        cantidad=Decimal("1E-7"),
        origen_id="FILA-1",
        origen_tipo=OrigenTipo.TABULAR,
        dominio=Dominio.CIVIL,
        parametros={"largo": Decimal("2E+1")},
    )

    respuesta = rutas_computos._a_respuesta(item)

    assert (respuesta.cantidad, respuesta.parametros) == ("0.0000001", {"largo": "20"})
    navegador, ficha = _ana()
    llevada = _llevar(navegador, ficha, VIVIENDA, [_partida("OBRA-04", respuesta.cantidad)])
    assert llevada.status_code == 200, llevada.text


def test_sin_tasa_una_obra_en_usd_es_409_y_no_deja_nada(_casos: dict[str, Path]) -> None:
    ruta = _poner(_casos["bs"])
    navegador, ficha = _ana()
    antes = _volcado(ruta)

    respuesta = _llevar(navegador, ficha, CASA_USD, [_partida("OBRA-04", "210")])

    assert respuesta.status_code == 409
    assert respuesta.json() == {"detalle": SIN_TASA}
    assert _borradores(navegador) == []
    assert _volcado(ruta) == antes


def test_una_obra_que_no_existe_es_404_sin_eco() -> None:
    navegador, ficha = _ana()

    respuesta = _llevar(navegador, ficha, CENTINELA, [_partida("OBRA-04", "210")])

    assert respuesta.status_code == 404
    assert respuesta.json() == {"detalle": SIN_OBRA}
    assert CENTINELA not in respuesta.text
    assert _borradores(navegador) == []


@pytest.mark.parametrize(
    "cuerpo",
    [
        {"proyecto": VIVIENDA, "partidas": []},
        {"proyecto": "", "partidas": [_partida("OBRA-04", "1")], "x": CENTINELA},
        {"proyecto": VIVIENDA, "partidas": [_partida(CENTINELA, "2,5")]},
        {"proyecto": VIVIENDA, "partidas": [_partida(CENTINELA, "-1")]},
        {"proyecto": VIVIENDA, "partidas": [_partida(CENTINELA, "1e3")]},
        {"proyecto": VIVIENDA, "partidas": [_partida(CENTINELA, " 2")]},
        {"proyecto": VIVIENDA, "partidas": [_partida(CENTINELA, "")]},
        {"proyecto": VIVIENDA, "partidas": [{"codigo": CENTINELA, "cantidad": 2}]},
        {"proyecto": VIVIENDA, "partidas": [{**_partida("", "1"), "nota": CENTINELA}]},
        {"proyecto": CENTINELA, "partidas": [_partida("OBRA-04", "1")] * 2001},
    ],
    ids=[
        "sin_partidas",
        "sin_obra",
        "coma",
        "negativa",
        "exponente",
        "blanco",
        "vacia",
        "numero",
        "campo_de_mas",
        "demasiadas",
    ],
)
def test_la_forma_mala_es_422_sin_eco(cuerpo: dict) -> None:
    navegador, ficha = _ana()

    respuesta = navegador.post(RUTA, json=cuerpo, headers=protegida(ficha))

    assert respuesta.status_code == 422
    assert respuesta.json() == {"detalle": FORMA_LLEVAR}
    assert CENTINELA not in respuesta.text
    assert _borradores(navegador) == []


# --- acceso: solo una cuenta con editar_hoja, CSRF y Origin -------------------------------------

CUERPO = {"proyecto": VIVIENDA, "partidas": [_partida("OBRA-04", "210")]}


def test_sin_sesion_es_401_y_quien_revisa_no_puede() -> None:
    anonimo = cliente(APP).post(RUTA, json=CUERPO, headers={"Origin": ORIGEN})
    assert anonimo.status_code == 401
    rita, ficha = con_cuenta(APP, "rita")
    revisa = rita.post(RUTA, json=CUERPO, headers=protegida(ficha))
    assert revisa.status_code == 403 and revisa.json() == {"detalle": MENSAJE_PERMISO}


def test_la_clave_de_api_no_lleva_nada() -> None:
    respuesta = cliente(APP).post(
        RUTA, json=CUERPO, headers={CABECERA: crear_clave_de_prueba(), "Origin": ORIGEN}
    )
    assert respuesta.status_code == 403 and respuesta.json() == {"detalle": SOLO_CUENTA}


def test_llevar_exige_csrf_y_origen_propio() -> None:
    navegador, ficha = _ana()
    assert navegador.post(RUTA, json=CUERPO, headers={"Origin": ORIGEN}).status_code == 403
    ajeno = protegida(ficha, origen="http://evil.example")
    assert navegador.post(RUTA, json=CUERPO, headers=ajeno).status_code == 403
    assert navegador.post(RUTA, json=CUERPO, headers=protegida(ficha, None)).status_code == 403
    assert _borradores(navegador) == []


# --- prueba en vivo del 2026-11-18 (frente B): el cómputo llega con su trazabilidad ------------

#: La regla del concreto de una tanquilla (`adapters/civil/reglas.py`), con sus parámetros como
#: los manda `/computos` (texto de máquina): 2 × (1,2² − (1,2 − 2 × 0,15)²) × 1,5 = 1,89 m3.
TANQUILLA = {
    "codigo": "OBRA-03",
    "cantidad": "1.89",
    "calculo": "",
    "unidad": "m3",
    "origen": "TQ-01",
    "regla": "n * (a**2 - (a - 2*e)**2) * h",
    "parametros": {"n": "2", "a": "1.2", "e": "0.15", "h": "1.5"},
}
CHOQUE_DE_UNIDADES = (
    "OBRA-04: el cómputo la mide en «m» y su APU está en «m2»: no son la misma unidad, así que "
    "su precio no aplicaría a esa cantidad. Elija una partida que se mida en «m» o corrija el "
    "cómputo."
)


def _fila_completa(navegador: TestClient, id_: str, clave: str) -> dict:
    respuesta = navegador.get(f"/v1/hoja/borradores/{id_}/vistas/presupuesto")
    assert respuesta.status_code == 200, respuesta.text
    return next(f for f in respuesta.json()["filas"] if f["clave"] == clave)


def test_el_computo_llega_con_su_calculo_y_su_origen_no_como_escrito_a_mano() -> None:
    """Antes la fila entraba «Sin cálculo» (R1 avisaba) y sin decir de dónde venía."""
    navegador, ficha = _ana()

    respuesta = _llevar(navegador, ficha, VIVIENDA, [TANQUILLA])

    assert respuesta.status_code == 200, respuesta.text
    fila = _fila_completa(navegador, respuesta.json()["borrador_id"], "OBRA-03|a-mano:1")
    assert (fila["cantidad"], fila["calculo"], fila["nota"]) == (
        "1,89",
        "2*((1,2*1,2)-((1,2-2*0,15)*(1,2-2*0,15)))*1,5",
        "Del cómputo: TQ-01.",
    )


def test_una_regla_que_no_es_aritmetica_deja_la_regla_en_la_nota() -> None:
    """Sin un cálculo de las cuatro operaciones no se inventa uno: la regla y su origen quedan
    escritos en la nota, para que se sepa de dónde salió la cantidad."""
    navegador, ficha = _ana()
    partida = {**TANQUILLA, "regla": "n * a**e", "cantidad": "2.0547"}

    respuesta = _llevar(navegador, ficha, VIVIENDA, [partida])

    assert respuesta.status_code == 200, respuesta.text
    fila = _fila_completa(navegador, respuesta.json()["borrador_id"], "OBRA-03|a-mano:1")
    assert (fila["calculo"], fila["nota"]) == (
        None,
        "Del cómputo: TQ-01, con la regla n * a**e.",
    )


def test_un_choque_de_unidades_se_dice_antes_de_llevar_y_no_lleva_nada() -> None:
    """LB-02-TUB llegó en m y quedó «50,925 pieza» sin aviso: ahora es 422 con las dos unidades
    y no se abre ningún borrador."""
    navegador, ficha = _ana()
    tuberia = {
        "codigo": "OBRA-04",
        "cantidad": "50.925",
        "calculo": "",
        "unidad": "m",
        "origen": "LB-02",
        "regla": "longitud * (1 + desperdicio)",
        "parametros": {"longitud": "48.5", "desperdicio": "0.05"},
    }

    respuesta = _llevar(navegador, ficha, VIVIENDA, [TANQUILLA, tuberia])

    assert respuesta.status_code == 422
    assert respuesta.json() == {"detalle": CHOQUE_DE_UNIDADES}
    assert _borradores(navegador) == []


#: Dos partidas compuestas en Componer hoy, después de guardar VIV-001 (ficticias).
NUEVAS = (
    ("OBRA-07", "Pintura de caucho en paredes", "m2", "Pintura de caucho"),
    ("OBRA-08", "Sellador de juntas", "m", "Sellador acrílico"),
)
LLEVAR_SIN_PRECIO = (
    "No se llevó nada: 2 partidas quedarían pendientes en el Presupuesto, sin precio, porque el "
    "Presupuesto arma cada APU con la lista «Lista Bs de prueba» de la versión VIV-001, al "
    "25/10/2026, y con ella no se pueden valorar. Insumos sin precio en «Lista Bs de prueba»: "
    "«OBRA-07» («Pintura de caucho»); «OBRA-08» («Sellador acrílico»). Esos precios están en "
    "«Lista Bs de prueba al 25/10/2026». Qué hacer: en Componer, guarde esas partidas con fecha "
    "01/10/2026: solo se agregan a «Lista Bs de prueba» los precios que le faltan; los que ya "
    "tiene no cambian. Luego vuelva a llevar."
)


def _componer_hoy(ruta: Path, dia: date = HOY) -> None:
    """Componer guarda OBRA-07 y OBRA-08 hoy (o a `dia`): sus precios van a «… al 25/10/2026»."""
    from aplicacion.composicion import guardar_composicion
    from core.contracts.apu import ComposicionAPU, LineaMaterial

    motor = crear_motor(f"sqlite:///{ruta.as_posix()}")
    try:
        with abrir_sesion(motor) as sesion:
            for codigo, descripcion, unidad, material in NUEVAS:
                linea = LineaMaterial(material, "gal", Decimal("0.05"), Decimal("30"))
                apu = ComposicionAPU(
                    codigo, descripcion, unidad, Decimal("40"), materiales=(linea,)
                )
                guardado = guardar_composicion(sesion, apu, Dominio.CIVIL, dia, "prueba")
                assert guardado.motivo is None
            sesion.commit()
    finally:
        motor.dispose()


def test_llevar_partidas_sin_precio_en_la_version_es_409_con_todas_y_no_lleva_nada(
    _entorno: Path,
) -> None:
    """Árbitro de la rama (2026-11-18): llevar sigue siendo todo o nada, y el 409 nombra TODAS
    las partidas que quedarían pendientes, no solo la primera. El borrador que ya estaba abierto
    sobre VIV-001 queda exactamente igual."""
    navegador, ficha = _ana()
    blanco = _abierto(navegador, ficha)
    assert _agregar(navegador, ficha, blanco, 0, "OBRA-04", "140").status_code == 200
    guardado = navegador.post(
        f"/v1/hoja/borradores/{blanco}/guardar",
        json={"rev": 1, "fuente": "Medición del 24/10/2026", "codigo": "VIV-001"},
        headers=protegida(ficha),
    )
    assert guardado.status_code == 200, guardado.text
    _componer_hoy(_entorno)
    id_ = _abierto(navegador, ficha, "VIV-001")
    assert _agregar(navegador, ficha, id_, 0, "OBRA-06", "280").status_code == 200
    antes = (_resumen(navegador, id_), _filas(navegador, id_))

    respuesta = _llevar(
        navegador,
        ficha,
        VIVIENDA,
        [_partida("OBRA-07", "3"), _partida("OBRA-04", "10"), _partida("OBRA-08", "12")],
    )

    assert respuesta.status_code == 409, respuesta.text
    assert respuesta.json() == {"detalle": LLEVAR_SIN_PRECIO}
    assert (_resumen(navegador, id_), _filas(navegador, id_)) == antes
    assert [b["id"] for b in _borradores(navegador)] == [id_]


def test_si_falla_el_borrador_nuevo_que_otra_pestana_toco_antes_del_cerrojo_no_se_descarta(
    _entorno: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Hallazgo 5 (la carrera de DS-58): llevar abre el borrador de la obra; antes de que tome su
    cerrojo, otra pestaña de la misma ficha lo cambia. Si llevar falla (409, partida sin valorar),
    el borrador queda con lo de la otra pestaña en vez de descartarse."""
    navegador, ficha = _ana()
    blanco = _abierto(navegador, ficha)
    assert _agregar(navegador, ficha, blanco, 0, "OBRA-04", "140").status_code == 200
    guardado = navegador.post(
        f"/v1/hoja/borradores/{blanco}/guardar",
        json={"rev": 1, "fuente": "Medicion ficticia", "codigo": "VIV-001"},
        headers=protegida(ficha),
    )
    assert guardado.status_code == 200, guardado.text
    _componer_hoy(_entorno)  # OBRA-07 sin precio en la lista de la versión: llevar da 409
    assert _borradores(navegador) == []
    otros = ParametrosCosto(utilidad=Decimal("0.20"))

    def otra_pestana(vivo: hoja_borradores.BorradorVivo) -> None:
        hoja_borradores.reemplazar(
            vivo.huella, vivo.id, replace(vivo.borrador, parametros=otros), vivo.rev
        )

    creados = con_cerrojo_que_cambia(monkeypatch, otra_pestana)
    respuesta = _llevar(navegador, ficha, VIVIENDA, [_partida("OBRA-07", "3")])

    assert respuesta.status_code == 409, respuesta.text
    assert len(creados) == 1
    assert [(b["id"], b["rev"]) for b in _borradores(navegador)] == [(creados[0].id, 1)]
    assert creados[0].borrador.parametros == otros


def test_en_una_obra_sin_versiones_llevar_una_partida_sin_valorar_es_409_y_no_lleva_nada(
    _entorno: Path,
) -> None:
    """Hallazgo 7 (DS-105, opción A): sin versiones, el borrador en blanco valora con la lista
    para armar de la obra a su fecha. OBRA-07 compuesta con fecha posterior (su rendimiento aún
    no rige) quedaría pendiente: llevar es todo o nada, como con una versión abierta."""
    _componer_hoy(_entorno, date(2026, 11, 1))
    navegador, ficha = _ana()

    respuesta = _llevar(navegador, ficha, VIVIENDA, [_partida("OBRA-07", "3")])

    assert respuesta.status_code == 409, respuesta.text
    detalle = respuesta.json()["detalle"]
    assert detalle.startswith("No se llevó nada: 1 partida quedaría pendiente en el Presupuesto")
    assert "de la obra, que todavía no tiene versiones, al 25/10/2026" in detalle
    assert _borradores(navegador) == []
