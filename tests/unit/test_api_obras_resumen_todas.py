"""`GET /v1/obras/resumen/todas`: la cartera de todas las carpetas, por moneda (rediseño F6, T7).

Carpetas ficticias como en `test_api_obras_pendientes_todas.py`: la de la empresa (`silice.db`)
con «Edificio Central»; «Carpeta Norte» con «Galpón», «Clínica» y «Depósito»; «Carpeta Sur» con
«Vialidad». `mesa.obras_de_la_mesa` se reemplaza por una mesa falsa que lee la tabla `proyecto` y
le pone a cada obra la moneda, la etapa, el total y el EV, PV y BAC escritos a mano en `ESCENARIO`.

Oráculos a mano (nunca se suman Bs con USD; restricciones globales del plan F6):

- Bs: Galpón 1 000 000,10 + Clínica 2 000 000,20 = 3 000 000,30 (Depósito no tiene total: cuenta
  como obra, no suma); en ejecución, Galpón y Clínica (atrasada) = 2; obras = 3.
- USD: Edificio Central 500,00 + Vialidad 4 000,05 = 4 500,05; en ejecución, Vialidad = 1 (la
  aprobada no está en ejecución); obras = 2.
- La suma mezclada 3 000 000,30 + 4 500,05 = 3 004 500,35 no puede salir en ninguna parte.
- Avances (EV ÷ BAC × 100 y PV ÷ BAC × 100, a 0,1): Galpón 300 000,03 y 400 000,04 sobre
  1 000 000,10 = 30,0 y 40,0; Clínica 900 000,09 y 1 200 000,12 sobre 2 000 000,20 = 45,0 y 60,0;
  Vialidad 1 000 y 1 500 sobre 3 000 = 33,3 (33,333…) y 50,0.

Alcance por rol como en `/pendientes/todas`: «arma» y «revisa» (`ABRIR_CARPETA`; enmienda
2026-11-05, decisión de Eugenio) ven todas las carpetas; una cuenta sin él, solo la abierta (sin
abrir ninguna, la de la empresa); la clave de API, la carpeta del proceso. Una prueba sin mesa
falsa usa OB-S2 (`tests/fixtures/memorias/control_ob_s2.md`): total
5 060,00, avance real 30,0 y plan 37,5, atrasada. Hoy: miércoles 2026-11-04.

Más oráculos a mano (árbitro final de F6):

- La demostración (`demostracion.db`, con «Obra inventada» en Bs por 7 777 777,77) nunca se
  mezcla con la cartera de la empresa (MAYOR 2): fuera de ella ni sale ni suma; con ella abierta,
  la cartera es solo ella (Bs: 1 obra, 7 777 777,77, 1 en ejecución).
- El total de una obra con línea base es el de la línea base (MENOR 3): OB-S2 con la línea base
  en OB-001 (5 060,00) y la variación OB-002 vigente, con OB-B de 200 a 210 m: costo directo
  4 000,00 + 10 × 5,00 = 4 050,00, por 1,265 = 5 123,25. La cartera da 5 060,00.
- Cada total se redondea a 0,01 (ROUND_HALF_UP) antes de sumar (MENOR 6): 1,005 → 1,01, y
  1,01 + 1,01 = 2,02; sumar sin redondear daría 2,010 (o 2,01 al redondear la suma).
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import closing
from dataclasses import replace
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import select

from api import caso_web, dependencias
from api.main import app
from api.rutas import obras
from aplicacion import mesa
from aplicacion.mesa import ObraEnMesa
from core import models
from core.budget import elaborar, guardar_edicion
from core.budget.edicion import CambioEditado
from core.catalog import abrir_sesion, crear_motor
from operacion import config
from operacion.base_datos import preparar_base
from seguridad import permisos, sesiones
from tests.fixtures import control_ob_s2 as ob
from tests.fixtures.carpetas_trabajo import arbol
from tests.fixtures.claves_api import CABECERA, crear_clave_de_prueba
from tests.fixtures.sesion_web import (
    cliente,
    con_cuenta,
    copiar_instalacion,
    plantilla_con_cuentas,
)

RUTA = "/v1/obras/resumen/todas"
HOY = datetime(2026, 11, 4, 9, 0)
D = Decimal

NORTE, SUR, EMPRESA = "Carpeta Norte.db", "Carpeta Sur.db", "silice.db"
ESTE, OESTE = "Carpeta Este.db", "Carpeta Oeste.db"  # OB-S2 de verdad, solo en su prueba
VARIADA = "Carpeta Variada.db"  # OB-S2 con línea base en OB-001 y OB-002 vigente
DEMO = "demostracion.db"  # solo en las pruebas de la demostración
OBRAS_DE_LA_DEMO = {DEMO: ["Obra inventada"]}
OBRAS = {
    EMPRESA: ["Edificio Central"],
    NORTE: ["Galpón", "Clínica", "Depósito"],  # ids 1, 2 y 3
    SUR: ["Vialidad"],
}

_Datos = tuple[str, str, Decimal | None, Decimal | None, Decimal | None, Decimal | None]
#: nombre de la obra -> (moneda, etapa, total, EV, PV, BAC)
ESCENARIO: dict[str, _Datos] = {
    "Edificio Central": ("USD", "aprobada", D("500.00"), None, None, None),
    "Galpón": (
        "Bs", "en_ejecucion", D("1000000.10"), D("300000.03"), D("400000.04"), D("1000000.10"),
    ),
    "Clínica": (
        "Bs", "atrasada", D("2000000.20"), D("900000.09"), D("1200000.12"), D("2000000.20"),
    ),
    "Depósito": ("Bs", "en_elaboracion", None, None, None, None),
    "Vialidad": ("USD", "en_ejecucion", D("4000.05"), D("1000.00"), D("1500.00"), D("3000.00")),
    "Obra inventada": (
        "Bs", "en_ejecucion", D("7777777.77"), D("1.00"), D("2.00"), D("7777777.77"),
    ),
}  # fmt: skip


def _mesa_falsa(sesion, catalogo, hoy) -> list[ObraEnMesa]:
    """Como `obras_de_la_mesa`: las obras de la carpeta por nombre, con los datos de `ESCENARIO`."""
    proyectos = sesion.scalars(select(models.Proyecto)).all()
    resultado = []
    for proyecto in sorted(proyectos, key=lambda p: p.nombre.casefold()):
        if proyecto.nombre not in ESCENARIO:
            continue
        moneda, etapa, total, ev, pv, bac = ESCENARIO[proyecto.nombre]
        resultado.append(
            ObraEnMesa(
                codigo=str(proyecto.id),
                nombre=proyecto.nombre,
                cliente="",
                moneda=moneda,
                etapa=etapa,
                version=None if total is None else "V1",
                total=total,
                corte=None,
                ev=ev,
                pv=pv,
                bac=bac,
                spi=None,
                retraso_dias=None,
                que_pasa=None,
                siguiente=None,
            )
        )
    return resultado


@pytest.fixture
def _mesa_falsa_puesta(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mesa, "obras_de_la_mesa", _mesa_falsa)


def _ob_s2(ruta: Path, moneda: str, *, en_ejecucion: bool) -> Path:
    """OB-S2 con su versión OB-001 en `moneda`; con `en_ejecucion`, además su línea base y las
    valuaciones V-01 y V-02 (la fixture registra las valuaciones en USD: solo para la de USD)."""
    preparar_base(ruta)
    motor = crear_motor(f"sqlite:///{ruta.as_posix()}")
    try:
        with abrir_sesion(motor) as sesion:
            ob.sembrar(sesion, moneda)
            if en_ejecucion:
                ob.declarar_linea_base(sesion)
                ob.registrar_v01_y_v02(sesion)
            sesion.commit()
    finally:
        motor.dispose()
    return ruta


def _ob_s2_con_variacion(ruta: Path) -> Path:
    """OB-S2 en USD con su línea base en OB-001 y, después, la variación OB-002 (OB-B de 200 a
    210 m), que pasa a ser la versión vigente sin cambiar la línea base."""
    _ob_s2(ruta, "USD", en_ejecucion=True)
    mayor = [replace(i, cantidad=D(210)) if i.codigo_partida == "OB-B" else i for i in ob.items()]
    variacion = elaborar(
        mayor, ob.composiciones(), ob.PARAMETROS, codigo="OB-002", fecha=ob.FECHA,
        moneda="USD", plan=ob.PLAN,
    )  # fmt: skip
    motor = crear_motor(f"sqlite:///{ruta.as_posix()}")
    try:
        with abrir_sesion(motor) as sesion:
            guardar_edicion(
                sesion, ob.NOMBRE, ob.CODIGO, variacion, ob.PARAMETROS,
                [CambioEditado("cantidad", "OB-B", "cantidad", "200", "210")],
                fuente="acta de variación ficticia", responsable=ob.RESPONSABLE, plan=ob.PLAN,
            )  # fmt: skip
            sesion.commit()
    finally:
        motor.dispose()
    return ruta


@pytest.fixture(scope="module")
def _plantillas(tmp_path_factory) -> dict[str, Path]:
    carpeta = tmp_path_factory.mktemp("plantillas_resumen_todas")
    plantillas = {"instalacion": plantilla_con_cuentas(carpeta)}
    for nombre, nombres_de_obras in {**OBRAS, **OBRAS_DE_LA_DEMO}.items():
        ruta = carpeta / nombre
        preparar_base(ruta)
        with closing(sqlite3.connect(ruta)) as conexion:
            for n, obra in enumerate(nombres_de_obras, 1):
                conexion.execute(
                    "INSERT INTO proyecto (id, nombre, descripcion, dominio) VALUES (?, ?, '', '')",
                    (n, obra),
                )
            conexion.commit()
            conexion.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        plantillas[nombre] = ruta
    plantillas[ESTE] = _ob_s2(carpeta / ESTE, "USD", en_ejecucion=True)
    plantillas[OESTE] = _ob_s2(carpeta / OESTE, "Bs", en_ejecucion=False)
    plantillas[VARIADA] = _ob_s2_con_variacion(carpeta / VARIADA)
    return plantillas


@pytest.fixture(autouse=True)
def _entorno(_plantillas: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    monkeypatch.delenv(dependencias.VARIABLE_BASE, raising=False)
    monkeypatch.setattr(obras, "ahora", lambda: HOY)
    copiar_instalacion(_plantillas["instalacion"])
    carpeta = config.carpeta_casos()
    carpeta.mkdir(parents=True, exist_ok=True)
    for nombre in OBRAS:
        (carpeta / nombre).write_bytes(_plantillas[nombre].read_bytes())
    caso_web.olvidar_todo()
    yield carpeta
    caso_web.olvidar_todo()
    dependencias.cerrar_motores()


def _abrir(ficha: str, nombre: str) -> None:
    caso_web.fijar(sesiones.huella_de(ficha), config.carpeta_casos() / nombre)


def _sin_cache(respuesta) -> None:
    assert respuesta.headers.get("cache-control") == "no-store", respuesta.headers


#: El texto de cada etapa, escrito a mano (el mismo que da el Resumen de la obra): la cartera
#: lo manda para que la interfaz no repita la tabla (F6, T8, menor 1 del revisor de diseño).
TEXTO_DE_ETAPA = {
    "en_elaboracion": "En elaboración",
    "en_aprobacion": "En aprobación",
    "aprobada": "Aprobada",
    "en_ejecucion": "En ejecución",
    "atrasada": "Atrasada",
}


def _obra(carpeta, titulo, obra_id, nombre, moneda, etapa, total, real, plan) -> dict:
    return {
        "carpeta": carpeta,
        "carpeta_titulo": titulo,
        "obra_id": obra_id,
        "nombre": nombre,
        "moneda": moneda,
        "etapa": etapa,
        "etapa_texto": TEXTO_DE_ETAPA[etapa],
        "total": total,
        "avance_real": real,
        "avance_plan": plan,
    }


def _moneda(moneda: str, cuantas: int, total: str, en_ejecucion: int) -> dict:
    return {"moneda": moneda, "obras": cuantas, "total": total, "en_ejecucion": en_ejecucion}


# Las filas que deben salir con la mesa falsa: la empresa primero, luego las carpetas por nombre y,
# dentro de cada una, las obras por nombre (C, D, G).
EMPRESA_TITULO = "Carpeta de la empresa"
CENTRAL = _obra(
    None, EMPRESA_TITULO, 1, "Edificio Central", "USD", "aprobada", "500.00", None, None
)
CLINICA = _obra(
    NORTE, "Carpeta Norte", 2, "Clínica", "Bs", "atrasada", "2000000.20", "45.0", "60.0"
)
DEPOSITO = _obra(NORTE, "Carpeta Norte", 3, "Depósito", "Bs", "en_elaboracion", None, None, None)
GALPON = _obra(
    NORTE, "Carpeta Norte", 1, "Galpón", "Bs", "en_ejecucion", "1000000.10", "30.0", "40.0"
)
VIALIDAD = _obra(
    SUR, "Carpeta Sur", 1, "Vialidad", "USD", "en_ejecucion", "4000.05", "33.3", "50.0"
)
TODAS = [CENTRAL, CLINICA, DEPOSITO, GALPON, VIALIDAD]

BS_TODAS = _moneda("Bs", 3, "3000000.30", 2)
USD_TODAS = _moneda("USD", 2, "4500.05", 1)
USD_SOLO_EMPRESA = _moneda("USD", 1, "500.00", 0)
MEZCLA_DE_TODAS = "3004500.35"  # Bs + USD: nunca debe aparecer


@pytest.mark.usefixtures("_mesa_falsa_puesta")
def test_forma_de_la_respuesta() -> None:
    navegador, _ = con_cuenta(app, "ana")  # arma: LEER_PROYECTO y ABRIR_CARPETA
    respuesta = navegador.get(RUTA)
    assert respuesta.status_code == 200, respuesta.text
    _sin_cache(respuesta)
    cuerpo = respuesta.json()
    assert set(cuerpo) == {"hoy", "por_moneda", "obras", "carpetas_omitidas"}
    assert cuerpo["hoy"] == "2026-11-04"
    assert cuerpo["carpetas_omitidas"] == 0
    # montos como texto decimal exacto (nunca número JSON): "500.00" != 500.0
    assert cuerpo["por_moneda"] == [BS_TODAS, USD_TODAS]
    assert cuerpo["obras"] == TODAS
    assert MEZCLA_DE_TODAS not in respuesta.text


@pytest.mark.usefixtures("_mesa_falsa_puesta")
def test_dos_carpetas_una_en_bs_y_otra_en_usd_no_se_mezclan(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Sin la obra de la empresa quedan dos carpetas: Norte, toda en Bs, y Sur, toda en USD.
    monkeypatch.delitem(ESCENARIO, "Edificio Central")
    navegador, _ = con_cuenta(app, "ana")
    respuesta = navegador.get(RUTA)
    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    # Bs: 1 000 000,10 + 2 000 000,20 = 3 000 000,30; USD: solo Vialidad, 4 000,05
    assert cuerpo["por_moneda"] == [BS_TODAS, _moneda("USD", 1, "4000.05", 1)]
    assert cuerpo["obras"] == [CLINICA, DEPOSITO, GALPON, VIALIDAD]
    assert "3004000.35" not in respuesta.text  # 3 000 000,30 + 4 000,05: la suma prohibida


@pytest.mark.usefixtures("_mesa_falsa_puesta")
def test_una_sola_moneda_una_sola_fila_sin_fila_en_cero(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(
        ESCENARIO, "Edificio Central", ("Bs", "aprobada", D("500.00"), None, None, None)
    )
    monkeypatch.setitem(
        ESCENARIO,
        "Vialidad",
        ("Bs", "en_ejecucion", D("4000.05"), D("1000.00"), D("1500.00"), D("3000.00")),
    )
    navegador, _ = con_cuenta(app, "ana")
    cuerpo = navegador.get(RUTA).json()
    # 1 000 000,10 + 2 000 000,20 + 4 000,05 + 500,00 = 3 004 500,35; en ejecución: Galpón,
    # Clínica y Vialidad. Ninguna fila «USD» con 0 obras.
    assert cuerpo["por_moneda"] == [_moneda("Bs", 5, "3004500.35", 3)]
    assert {o["moneda"] for o in cuerpo["obras"]} == {"Bs"}


@pytest.mark.usefixtures("_mesa_falsa_puesta")
def test_carpeta_ilegible_da_200_y_se_cuenta(_entorno: Path) -> None:
    """Quien revisa (exenta de la membresía) la intenta leer y se cuenta. A quien solo arma ni se
    le lista: su identidad no se puede leer y la membresía falla cerrada (R7, H11; spec §7.1 y
    prueba (i)), así que tampoco se cuenta. Las obras de las demás son las mismas."""
    (_entorno / "Carpeta Rota.db").write_bytes(b"esto no es SQLite, es texto " * 40)
    for login, omitidas in (("rita", 1), ("ana", 0)):
        navegador, _ = con_cuenta(app, login)
        respuesta = navegador.get(RUTA)
        assert respuesta.status_code == 200, respuesta.text
        cuerpo = respuesta.json()
        assert cuerpo["carpetas_omitidas"] == omitidas, login
        assert cuerpo["por_moneda"] == [BS_TODAS, USD_TODAS]
        assert cuerpo["obras"] == TODAS


@pytest.mark.usefixtures("_mesa_falsa_puesta")
def test_quien_revisa_ve_la_cartera_de_todas_las_carpetas() -> None:
    """Enmienda 2026-11-05 (decisión de Eugenio): con Norte abierta ve también la empresa y Sur."""
    navegador, ficha = con_cuenta(app, "rita")  # revisa: LEER_PROYECTO y ABRIR_CARPETA
    _abrir(ficha, NORTE)
    respuesta = navegador.get(RUTA)
    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["obras"] == TODAS
    assert cuerpo["por_moneda"] == [BS_TODAS, USD_TODAS]
    assert cuerpo["carpetas_omitidas"] == 0


@pytest.mark.usefixtures("_mesa_falsa_puesta")
def test_quien_revisa_sin_carpeta_abierta_tambien_ve_todas() -> None:
    navegador, _ = con_cuenta(app, "rita")
    cuerpo = navegador.get(RUTA).json()
    assert cuerpo["obras"] == TODAS
    assert cuerpo["por_moneda"] == [BS_TODAS, USD_TODAS]


def _sin_abrir_carpeta_para_revisa(monkeypatch: pytest.MonkeyPatch) -> None:
    quitado = frozenset({permisos.Rol.ARMA, permisos.Rol.ADMINISTRADOR})
    monkeypatch.setitem(permisos.PERMISOS, "abrir_carpeta", quitado)


@pytest.mark.usefixtures("_mesa_falsa_puesta")
def test_sin_abrir_carpeta_solo_la_carpeta_abierta(monkeypatch: pytest.MonkeyPatch) -> None:
    _sin_abrir_carpeta_para_revisa(monkeypatch)
    navegador, ficha = con_cuenta(app, "rita")
    _abrir(ficha, NORTE)
    respuesta = navegador.get(RUTA)
    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["obras"] == [CLINICA, DEPOSITO, GALPON]
    assert cuerpo["por_moneda"] == [BS_TODAS]
    assert cuerpo["carpetas_omitidas"] == 0


@pytest.mark.usefixtures("_mesa_falsa_puesta")
def test_sin_abrir_carpeta_ni_carpeta_abierta_solo_la_de_la_empresa(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _sin_abrir_carpeta_para_revisa(monkeypatch)
    navegador, _ = con_cuenta(app, "rita")
    cuerpo = navegador.get(RUTA).json()
    assert cuerpo["obras"] == [CENTRAL]
    assert cuerpo["por_moneda"] == [USD_SOLO_EMPRESA]


@pytest.mark.usefixtures("_mesa_falsa_puesta")
def test_con_la_clave_solo_la_carpeta_del_proceso() -> None:
    respuesta = cliente(app).get(RUTA, headers={CABECERA: crear_clave_de_prueba()})
    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["obras"] == [CENTRAL]
    assert cuerpo["por_moneda"] == [USD_SOLO_EMPRESA]
    assert cuerpo["carpetas_omitidas"] == 0


def test_sin_leer_proyecto_es_403(monkeypatch: pytest.MonkeyPatch) -> None:
    navegador, _ = con_cuenta(app, "rita")
    quitado = permisos.PERMISOS[permisos.Accion.LEER_PROYECTO] - {permisos.Rol.REVISA}
    monkeypatch.setitem(permisos.PERMISOS, permisos.Accion.LEER_PROYECTO, quitado)
    respuesta = navegador.get(RUTA)
    assert respuesta.status_code == 403
    assert "detalle" in respuesta.json()
    _sin_cache(respuesta)


def test_el_administrador_no_tiene_leer() -> None:
    navegador, _ = con_cuenta(app, "admin")
    assert navegador.get(RUTA).status_code == 403


def test_sin_sesion_401() -> None:
    respuesta = cliente(app).get(RUTA)
    assert respuesta.status_code == 401
    assert "detalle" in respuesta.json()


def test_con_las_obras_reales_cada_moneda_va_en_su_fila(
    _plantillas: dict[str, Path], _entorno: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sin mesa falsa: OB-S2 en ejecución en USD (Carpeta Este) y OB-S2 recién presupuestada en
    Bs (Carpeta Oeste), los mismos 5 060,00; la empresa con «Edificio Central» en blanco (USD por
    omisión, sin total). Bs: 1 obra, 5 060,00, 0 en ejecución; USD: 2 obras, 5 060,00, 1 en
    ejecución (OB-S2 atrasada). Nunca 10 120,00."""
    # «hoy» después del «hasta» de V-02 (2026-11-13): el corte del control nunca pasa de hoy
    monkeypatch.setattr(obras, "ahora", lambda: datetime(2026, 11, 16, 9, 0))
    (_entorno / NORTE).unlink()
    (_entorno / SUR).unlink()
    for nombre in (ESTE, OESTE):
        (_entorno / nombre).write_bytes(_plantillas[nombre].read_bytes())
    navegador, _ = con_cuenta(app, "ana")
    respuesta = navegador.get(RUTA)
    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["carpetas_omitidas"] == 0
    assert cuerpo["por_moneda"] == [
        _moneda("Bs", 1, "5060.00", 0),
        _moneda("USD", 2, "5060.00", 1),
    ]
    central, este, oeste = cuerpo["obras"]
    assert central == _obra(
        None, EMPRESA_TITULO, 1, "Edificio Central", "USD", "en_elaboracion", None, None, None
    )
    assert isinstance(este["obra_id"], int)
    assert este == _obra(
        ESTE, "Carpeta Este", este["obra_id"], "OB-S2", "USD", "atrasada", "5060.00", "30.0", "37.5"
    )
    assert isinstance(oeste["obra_id"], int)
    assert oeste == _obra(
        OESTE, "Carpeta Oeste", oeste["obra_id"], "OB-S2", "Bs", "en_elaboracion", "5060.00",
        None, None,
    )  # fmt: skip
    assert "10120.00" not in respuesta.text


@pytest.mark.usefixtures("_mesa_falsa_puesta")
def test_no_escribe(_entorno: Path) -> None:
    antes = arbol(_entorno)
    fechas = {p.name: p.stat().st_mtime_ns for p in _entorno.glob("*.db")}
    navegador, _ = con_cuenta(app, "ana")
    assert navegador.get(RUTA).status_code == 200
    assert arbol(_entorno) == antes
    assert {p.name: p.stat().st_mtime_ns for p in _entorno.glob("*.db")} == fechas


def _con_la_demostracion(carpeta: Path, plantillas: dict[str, Path]) -> None:
    (carpeta / DEMO).write_bytes(plantillas[DEMO].read_bytes())


INVENTADA = _obra(
    DEMO, "demostracion", 1, "Obra inventada", "Bs", "en_ejecucion", "7777777.77", "0.0", "0.0"
)
SUMA_CON_LA_DEMO = "10777778.07"  # 3 000 000,30 + 7 777 777,77: nunca debe aparecer


@pytest.mark.usefixtures("_mesa_falsa_puesta")
@pytest.mark.parametrize("login", ["ana", "rita"])
def test_fuera_de_la_demostracion_la_cartera_no_trae_ni_suma_sus_obras(
    _entorno: Path, _plantillas: dict[str, Path], login: str
) -> None:
    """Datos de demostración nunca mezclados con los reales (MAYOR 2 del árbitro final de F6)."""
    _con_la_demostracion(_entorno, _plantillas)
    navegador, ficha = con_cuenta(app, login)  # arma y revisa: ambos con ABRIR_CARPETA
    for abierta in (None, NORTE):
        if abierta is not None:
            _abrir(ficha, abierta)
        respuesta = navegador.get(RUTA)
        assert respuesta.status_code == 200, respuesta.text
        cuerpo = respuesta.json()
        assert cuerpo["obras"] == TODAS
        assert cuerpo["por_moneda"] == [BS_TODAS, USD_TODAS]
        assert cuerpo["carpetas_omitidas"] == 0
        assert "7777777.77" not in respuesta.text
        assert SUMA_CON_LA_DEMO not in respuesta.text


@pytest.mark.usefixtures("_mesa_falsa_puesta")
@pytest.mark.parametrize("login", ["ana", "rita"])
def test_dentro_de_la_demostracion_la_cartera_es_solo_ella(
    _entorno: Path, _plantillas: dict[str, Path], login: str
) -> None:
    _con_la_demostracion(_entorno, _plantillas)
    navegador, ficha = con_cuenta(app, login)
    _abrir(ficha, DEMO)
    cuerpo = navegador.get(RUTA).json()
    # avance: 1,00 y 2,00 sobre 7 777 777,77 = 0,0000129 % y 0,0000257 %, a 0,1: 0,0 y 0,0
    assert cuerpo["obras"] == [INVENTADA]
    assert cuerpo["por_moneda"] == [_moneda("Bs", 1, "7777777.77", 1)]
    assert cuerpo["carpetas_omitidas"] == 0


@pytest.mark.usefixtures("_mesa_falsa_puesta")
def test_cada_total_se_redondea_a_centesimas_antes_de_sumar(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """1,005 → 1,01 (ROUND_HALF_UP) en cada obra; la fila suma 1,01 + 1,01 = 2,02. Sin redondear
    cada una saldría 2,010; redondeando solo la suma, 2,01."""
    for obra in ("Galpón", "Clínica"):
        monkeypatch.setitem(ESCENARIO, obra, ("Bs", "aprobada", D("1.005"), None, None, None))
    navegador, _ = con_cuenta(app, "ana")
    cuerpo = navegador.get(RUTA).json()
    assert cuerpo["por_moneda"][0] == _moneda("Bs", 3, "2.02", 0)
    de_norte = {o["nombre"]: o["total"] for o in cuerpo["obras"] if o["carpeta"] == NORTE}
    assert de_norte == {"Galpón": "1.01", "Clínica": "1.01", "Depósito": None}


def test_el_total_de_una_obra_con_linea_base_es_el_de_la_linea_base(
    _plantillas: dict[str, Path], _entorno: Path
) -> None:
    """OB-S2 con la línea base en OB-001 (5 060,00) y OB-002 vigente (5 123,25): la cartera da
    5 060,00 en la obra y en su moneda; 5 123,25 no sale."""
    for nombre in (NORTE, SUR):
        (_entorno / nombre).unlink()
    (_entorno / VARIADA).write_bytes(_plantillas[VARIADA].read_bytes())
    navegador, _ = con_cuenta(app, "ana")
    # el escenario es el que se quiere: la versión vigente es la variación, no la línea base
    vigentes = {
        o["obra"]: o["version_codigo"] for o in navegador.get("/v1/obras/todas").json()["obras"]
    }
    assert vigentes["OB-S2"] == "OB-002"
    respuesta = navegador.get(RUTA)
    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    variada = next(o for o in cuerpo["obras"] if o["carpeta"] == VARIADA)
    assert variada["total"] == "5060.00"
    # la empresa con «Edificio Central» en blanco (USD por omisión, sin total) y OB-S2
    assert cuerpo["por_moneda"] == [_moneda("USD", 2, "5060.00", 1)]
    assert "5123.25" not in respuesta.text
