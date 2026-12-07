"""Entregar el paquete por la API (ola 4 de la sesión 2b; UC-22, RF-85; RM-3, RM-4).

Contrato de `api/rutas/entregas.py` (paridad con `ui/paginas/entregar.py`):

- `GET /v1/entregas/versiones?proyecto=` → `[{codigo, moneda, aprobacion, ultima_aprobada}]`, la
  más nueva primero (Tarea 20: el estado de aprobación de cada versión y cuál es la última
  aprobada).
- `GET /v1/entregas/resumen?proyecto=&version=` → lo que la pantalla muestra antes de pedir la
  contraseña: total (exacto y como lo escribe la pantalla clásica), hallazgos por severidad,
  cadena, empresa, si hay clave de firma y lo que viaja.
- `POST /v1/entregas` `{proyecto, version, destinatario?, contrasena_clave?}` → el `.silice`
  (`application/zip`) con `Content-Disposition`, `X-Silice-SHA256` y `X-Silice-Firmado`.
- `ENTREGAR_PAQUETE` (rol arma) en las tres; firmar exige además el propio equipo
  (`Sensible.FIRMAR`, RM-4). La contraseña de la clave no se guarda, no se registra y no vuelve en
  ningún cuerpo (ni en un 422).

Oráculos: el total de la memoria de MIN-001 (`836.79750000`), los mensajes literales de la
pantalla clásica y de `core.budget.cadena`, el contenido del `.silice` leído con `zipfile`, la
huella con `hashlib` y las filas de los eventos con `sqlite3` directo.
"""

from __future__ import annotations

import hashlib
import io
import json
import logging
import sqlite3
import zipfile
from collections.abc import Iterator
from contextlib import closing
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.exc import OperationalError

from api import caso_web, dependencias
from api.main import app
from api.rutas import entregas as ruta_entregas
from aplicacion import aprobaciones
from aplicacion.entrega import anexos_de_cadena, nombre_de_archivo
from aplicacion.mesa import Pendiente, Siguiente
from core import models
from core.budget import canonico
from core.catalog import abrir_sesion, crear_motor
from core.models.cadena import EslabonVersion
from operacion import config
from operacion.base_datos import preparar_base
from operacion.instalacion import sesion_de_instalacion
from seguridad import empresas, limites
from tests.fixtures.canonico_minimo import guardar_otra, sembrar_minimo
from tests.fixtures.claves_api import CABECERA, crear_clave_de_prueba
from tests.fixtures.instalacion import AHORA
from tests.fixtures.sesion_web import (
    MENSAJE_PERMISO,
    cliente,
    con_cuenta,
    copiar_instalacion,
    plantilla_con_cuentas,
    protegida,
)
from tests.fixtures.vb1_fraccionario import sembrar_fraccionaria

CLAVE_DE_FIRMA = "frase de firma larga y propia"
EMPRESA = "Contratista Demo, C.A."
TOTAL_MEMORIA = "836.79750000"  # 20 m3 x 41,83987500 USD/m3 (tests/fixtures/canonico)
REMOTO = (
    "Esta operación solo puede hacerse desde el propio equipo donde corre Sílice, no desde la red."
)
CLAVE_INCORRECTA = "La contraseña de la clave no es correcta."
CADENA_ROTA = (
    "Cadena rota en la versión 001: no tiene eslabón; alguien cambió la base fuera del sistema. "
    "Revíselo con el administrador antes de entregar un paquete."
)
PRIVADO = "frase-que-nunca-debe-volver-ni-registrarse"


@pytest.fixture(scope="module")
def _plantilla(tmp_path_factory) -> Path:
    return plantilla_con_cuentas(tmp_path_factory.mktemp("entregas"))


@pytest.fixture(autouse=True)
def _entorno(_plantilla: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """La instalación con cuentas y el caso por defecto con MIN-001 v001 ya sellada."""
    monkeypatch.delenv(dependencias.VARIABLE_BASE, raising=False)
    copiar_instalacion(_plantilla)
    ruta = config.ruta_caso_por_defecto()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    preparar_base(ruta)
    motor = crear_motor(f"sqlite:///{ruta.as_posix()}")
    try:
        with abrir_sesion(motor) as caso:
            sembrar_minimo(caso, anexos_de=anexos_de_cadena)
            caso.commit()  # sella la v001
    finally:
        motor.dispose()
    caso_web.olvidar_todo()
    yield ruta
    caso_web.olvidar_todo()
    dependencias.cerrar_motores()


def _con_empresa_y_clave() -> None:
    with sesion_de_instalacion() as bd:
        empresas.guardar_empresa_propia(bd, EMPRESA, "J-00000000-0", "", "ana", AHORA)
        empresas.generar_clave(bd, CLAVE_DE_FIRMA, "ana", AHORA)


def _segunda_version(caso: Path) -> None:
    motor = crear_motor(f"sqlite:///{caso.as_posix()}")
    try:
        with abrir_sesion(motor) as sesion:
            proyecto = sesion.scalars(select(models.Proyecto)).one()
            lista = sesion.scalars(select(models.ListaPrecios)).one()
            guardar_otra(sesion, proyecto, lista, "002", "25", anexos_de=anexos_de_cadena)
            sesion.commit()
    finally:
        motor.dispose()


def _eventos() -> list[tuple[str, str]]:
    with closing(sqlite3.connect(config.ruta_instalacion())) as bd:
        return list(bd.execute("SELECT tipo, detalle FROM evento_acceso ORDER BY id"))


def _volcado(ruta: Path) -> dict[str, list[tuple]]:
    """Todas las filas de todas las tablas del caso, leídas con `sqlite3` directo."""
    with closing(sqlite3.connect(f"file:{ruta.as_posix()}?mode=ro", uri=True)) as bd:
        tablas = [f[0] for f in bd.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        return {t: sorted(bd.execute(f'SELECT * FROM "{t}"').fetchall(), key=repr) for t in tablas}


def _ana(ip: str = "127.0.0.1") -> tuple[TestClient, str]:
    return con_cuenta(app, "ana", ip=ip)


def _pedir(navegador: TestClient, ficha: str, **cuerpo):
    cuerpo.setdefault("proyecto", "MIN-001")
    cuerpo.setdefault("version", "001")
    return navegador.post("/v1/entregas", json=cuerpo, headers=protegida(ficha))


# --- acceso (RM-3) --------------------------------------------------------------------------


def test_sin_sesion_es_401_y_con_clave_de_api_pasa() -> None:
    sin = cliente(app)
    assert sin.get("/v1/entregas/versiones", params={"proyecto": "MIN-001"}).status_code == 401
    assert (
        sin.post("/v1/entregas", json={"proyecto": "MIN-001", "version": "001"}).status_code == 401
    )
    clave = {CABECERA: crear_clave_de_prueba()}
    r = sin.get("/v1/entregas/versiones", params={"proyecto": "MIN-001"}, headers=clave)
    assert r.status_code == 200


@pytest.mark.parametrize("login", ["rita", "admin"])
def test_solo_quien_arma_entrega(login: str) -> None:
    """ENTREGAR_PAQUETE es de arma: revisa y el administrador reciben el 403 del rol."""
    navegador, ficha = con_cuenta(app, login)
    pedidos = [
        navegador.get("/v1/entregas/versiones", params={"proyecto": "MIN-001"}),
        navegador.get("/v1/entregas/resumen", params={"proyecto": "MIN-001", "version": "001"}),
        _pedir(navegador, ficha),
    ]
    for r in pedidos:
        assert (r.status_code, r.json()) == (403, {"detalle": MENSAJE_PERMISO})
    assert _eventos() == [] or all(t != "paquete exportado" for t, _ in _eventos())


def test_el_post_exige_csrf() -> None:
    navegador, _ = _ana()
    r = navegador.post(
        "/v1/entregas",
        json={"proyecto": "MIN-001", "version": "001"},
        headers={"Origin": "http://127.0.0.1:8000"},
    )
    assert r.status_code == 403


# --- versiones y resumen --------------------------------------------------------------------


def test_las_versiones_van_de_la_mas_nueva_a_la_mas_vieja(_entorno: Path) -> None:
    _segunda_version(_entorno)
    navegador, _ = _ana()
    r = navegador.get("/v1/entregas/versiones", params={"proyecto": "MIN-001"})
    assert r.status_code == 200
    assert r.json() == [
        {"codigo": "002", "moneda": "USD", "aprobacion": "guardada", "ultima_aprobada": False},
        {"codigo": "001", "moneda": "USD", "aprobacion": "guardada", "ultima_aprobada": False},
    ]


def test_un_proyecto_o_una_version_que_no_existe_es_404() -> None:
    navegador, _ = _ana()
    assert navegador.get("/v1/entregas/versiones", params={"proyecto": "NO"}).status_code == 404
    r = navegador.get("/v1/entregas/resumen", params={"proyecto": "MIN-001", "version": "009"})
    assert r.status_code == 404
    assert "009" in r.json()["detalle"]


def test_el_total_del_resumen_se_presenta_al_alza(monkeypatch: pytest.MonkeyPatch) -> None:
    """`total_texto` lleva la mitad al alza (decisión de Eugenio, 2026-11-17; antes `quantize` sin
    modo la llevaba al par): 836,805 -> 836,81 (al par sería 836,8). Total ficticio."""
    original = ruta_entregas.logica.resumen_de_entrega
    monkeypatch.setattr(
        ruta_entregas.logica,
        "resumen_de_entrega",
        lambda *a, **k: replace(original(*a, **k), total=Decimal("836.805")),
    )
    navegador, _ = _ana()
    r = navegador.get("/v1/entregas/resumen", params={"proyecto": "MIN-001", "version": "001"})
    assert r.status_code == 200, r.text
    assert r.json()["total_texto"] == "836.81"


def test_el_resumen_sin_empresa_ni_clave() -> None:
    navegador, _ = _ana()
    r = navegador.get("/v1/entregas/resumen", params={"proyecto": "MIN-001", "version": "001"})
    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["proyecto"] == "MIN-001" and cuerpo["version"] == "001"
    assert cuerpo["moneda"] == "USD"
    assert cuerpo["total"] == TOTAL_MEMORIA  # exacto, como texto
    assert cuerpo["total_texto"] == "836.8"  # como la pantalla clásica: 2 decimales y sin ceros
    assert cuerpo["hallazgos_total"] == 0 and cuerpo["hallazgos_por_severidad"] == {}
    assert cuerpo["cadena_integra"] is True
    assert cuerpo["empresa"] is None and cuerpo["firma_disponible"] is False
    assert cuerpo["viaja_con"] == ["presupuesto", "informe", "cadena"]


def test_el_resumen_con_empresa_y_clave_de_firma() -> None:
    _con_empresa_y_clave()
    navegador, _ = _ana()
    cuerpo = navegador.get(
        "/v1/entregas/resumen", params={"proyecto": "MIN-001", "version": "001"}
    ).json()
    assert cuerpo["empresa"] == EMPRESA and cuerpo["firma_disponible"] is True


def test_una_cadena_rota_se_dice_y_no_deja_entregar() -> None:
    with closing(sqlite3.connect(config.ruta_caso_por_defecto())) as bd:
        bd.execute("DELETE FROM eslabon_version")
        bd.commit()
    navegador, ficha = _ana()
    cuerpo = navegador.get(
        "/v1/entregas/resumen", params={"proyecto": "MIN-001", "version": "001"}
    ).json()
    assert cuerpo["cadena_integra"] is False and cuerpo["mensaje_de_cadena"] == CADENA_ROTA
    r = _pedir(navegador, ficha)
    assert (r.status_code, r.json()) == (409, {"detalle": CADENA_ROTA})
    assert all(t != "paquete exportado" for t, _ in _eventos())


AVISO_LEGADO = (
    "La versión 001 se selló antes de la corrección de cifras y no puede entregarse tal cual; "
    "confirme una versión nueva (quedará sellada con la cifra corregida) y entregue esa."
)


def _sembrar_fraccionaria(caso: Path, *, legada: bool) -> None:
    """Un segundo proyecto, FRA-001, con 1/12 a 29 decimales: sellado con el formato de antes de
    VB-1 (`legada`) o con el actual."""
    motor = crear_motor(f"sqlite:///{caso.as_posix()}")
    try:
        with abrir_sesion(motor) as sesion:
            if legada:
                with canonico.formato_legado():
                    sembrar_fraccionaria(sesion, anexos_de=anexos_de_cadena)
            else:
                sembrar_fraccionaria(sesion, anexos_de=anexos_de_cadena)
    finally:
        motor.dispose()


def test_el_resumen_de_una_version_actual_es_entregable() -> None:
    navegador, _ = _ana()
    cuerpo = navegador.get(
        "/v1/entregas/resumen", params={"proyecto": "MIN-001", "version": "001"}
    ).json()
    assert cuerpo["entregable"] is True and AVISO_LEGADO[:20] not in cuerpo["mensaje_de_cadena"]


def test_el_resumen_de_una_version_fraccionaria_sellada_ahora_es_entregable(_entorno) -> None:
    _sembrar_fraccionaria(_entorno, legada=False)
    navegador, _ = _ana()
    cuerpo = navegador.get(
        "/v1/entregas/resumen", params={"proyecto": "FRA-001", "version": "001"}
    ).json()
    assert cuerpo["cadena_integra"] is True and cuerpo["entregable"] is True


def test_el_resumen_de_una_version_sellada_antes_de_vb1_avisa_y_no_es_entregable(_entorno) -> None:
    _sembrar_fraccionaria(_entorno, legada=True)
    navegador, ficha = _ana()
    cuerpo = navegador.get(
        "/v1/entregas/resumen", params={"proyecto": "FRA-001", "version": "001"}
    ).json()
    assert cuerpo["cadena_integra"] is True and cuerpo["entregable"] is False
    assert cuerpo["mensaje_de_cadena"].endswith(AVISO_LEGADO)  # el aviso viaja en el mensaje
    r = _pedir(navegador, ficha, proyecto="FRA-001")  # y entregar la rechaza con ese mismo texto
    assert (r.status_code, r.json()) == (409, {"detalle": AVISO_LEGADO})
    assert all(t != "paquete exportado" for t, _ in _eventos())


# --- entregar -------------------------------------------------------------------------------


def test_sin_clave_de_firma_el_paquete_sale_sin_firma_y_queda_registrado() -> None:
    navegador, ficha = _ana()
    antes = _volcado(config.ruta_caso_por_defecto())
    r = _pedir(navegador, ficha, destinatario="  Cliente S.A.  ")
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/zip"
    assert 'filename="MIN-001-001.silice"' in r.headers["content-disposition"]
    assert r.headers["x-silice-firmado"] == "0"
    assert r.headers["x-silice-sha256"] == hashlib.sha256(r.content).hexdigest()
    assert r.headers["cache-control"] == "no-store"
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        nombres = set(z.namelist())
        manifiesto = json.loads(z.read("manifiesto.json"))
    assert {"manifiesto.json", "presupuesto.json", "informe.json", "cadena.json"} <= nombres
    assert "firma.ed25519" not in nombres
    assert manifiesto["destinatario"] == "Cliente S.A."
    eventos = _eventos()
    assert [t for t, _ in eventos if t == "paquete exportado"] == ["paquete exportado"]
    detalle = next(d for t, d in eventos if t == "paquete exportado")
    assert manifiesto["paquete_id"] in detalle and r.headers["x-silice-sha256"] in detalle
    assert "<ana>" in detalle  # el responsable es la persona de la sesión
    assert _volcado(config.ruta_caso_por_defecto()) == antes  # la base del caso no cambia


def test_con_clave_de_firma_y_contrasena_correcta_el_paquete_sale_firmado() -> None:
    _con_empresa_y_clave()
    navegador, ficha = _ana()
    r = _pedir(navegador, ficha, contrasena_clave=CLAVE_DE_FIRMA)
    assert r.status_code == 200, r.text
    assert r.headers["x-silice-firmado"] == "1"
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        assert "firma.ed25519" in z.namelist()
    tipos = [t for t, _ in _eventos()]
    assert "firma" in tipos and "paquete exportado" in tipos


@pytest.mark.parametrize("contrasena", ["otra frase", "", None])
def test_contrasena_incorrecta_o_ausente_no_entrega_ni_registra(contrasena) -> None:
    _con_empresa_y_clave()
    navegador, ficha = _ana()
    antes = len(_eventos())  # ya con el evento de entrada de esta sesión
    cuerpo = {} if contrasena is None else {"contrasena_clave": contrasena}
    r = _pedir(navegador, ficha, **cuerpo)
    assert (r.status_code, r.json()) == (400, {"detalle": CLAVE_INCORRECTA})
    nuevos = _eventos()[antes:]
    assert [tipo for tipo, _ in nuevos] == ["fallo"], nuevos
    assert nuevos[0][1] == "clave de firma" and "otra frase" not in repr(nuevos)


def test_sin_clave_de_firma_se_ignora_la_contrasena_que_llegue() -> None:
    """La pantalla clásica deshabilita el campo sin clave: el paquete sale sin firma."""
    navegador, ficha = _ana()
    r = _pedir(navegador, ficha, contrasena_clave=PRIVADO)
    assert r.status_code == 200 and r.headers["x-silice-firmado"] == "0"


def test_firmar_desde_otra_maquina_es_403_pero_entregar_sin_firma_no_lo_exige() -> None:
    navegador, ficha = _ana(ip="192.168.1.30")
    assert _pedir(navegador, ficha).status_code == 200  # sin clave: no hay nada que firmar
    _con_empresa_y_clave()
    r = _pedir(navegador, ficha, contrasena_clave=CLAVE_DE_FIRMA)
    assert (r.status_code, r.json()) == (403, {"detalle": REMOTO})
    assert [t for t, _ in _eventos() if t == "firma"] == []


def test_un_cuerpo_invalido_es_422_y_no_devuelve_lo_enviado() -> None:
    navegador, ficha = _ana()
    r = navegador.post(
        "/v1/entregas",
        json={"version": "001", "contrasena_clave": PRIVADO},
        headers=protegida(ficha),
    )
    assert r.status_code == 422
    assert PRIVADO not in r.text
    r = navegador.post(
        "/v1/entregas",
        json={"proyecto": "MIN-001", "version": 1, "contrasena_clave": PRIVADO},
        headers=protegida(ficha),
    )
    assert r.status_code == 422 and PRIVADO not in r.text


def test_la_contrasena_no_queda_en_los_registros_ni_en_los_eventos(
    caplog: pytest.LogCaptureFixture,
) -> None:
    _con_empresa_y_clave()
    navegador, ficha = _ana()
    with caplog.at_level(logging.DEBUG):
        _pedir(navegador, ficha, contrasena_clave=CLAVE_DE_FIRMA)
        _pedir(navegador, ficha, contrasena_clave=PRIVADO)
    assert CLAVE_DE_FIRMA not in caplog.text and PRIVADO not in caplog.text
    assert all(CLAVE_DE_FIRMA not in d and PRIVADO not in d for _, d in _eventos())


def test_un_proyecto_o_version_inexistente_no_se_entrega() -> None:
    navegador, ficha = _ana()
    assert _pedir(navegador, ficha, proyecto="NO").status_code == 404
    assert _pedir(navegador, ficha, version="009").status_code == 404


def _eventos_de(tipo: str) -> list[tuple[str, str]]:
    with closing(sqlite3.connect(config.ruta_instalacion())) as bd:
        return list(
            bd.execute(
                "SELECT login_intentado, ip_cliente FROM evento_acceso WHERE tipo = ?", (tipo,)
            )
        )


def test_firma_y_exportacion_dejan_quien_y_desde_donde() -> None:
    _con_empresa_y_clave()
    navegador, ficha = _ana()
    assert _pedir(navegador, ficha, contrasena_clave=CLAVE_DE_FIRMA).status_code == 200
    for tipo in ("firma", "paquete exportado"):
        filas = _eventos_de(tipo)
        assert len(filas) == 1, (tipo, filas)
        assert "<ana>" in filas[0][0] and filas[0][1] == "127.0.0.1", (tipo, filas)


def test_el_fallo_de_la_contrasena_deja_evento_con_quien_y_desde_donde() -> None:
    _con_empresa_y_clave()
    navegador, ficha = _ana()
    assert _pedir(navegador, ficha, contrasena_clave="otra frase").status_code == 400
    filas = [f for f in _eventos_de("fallo") if "<ana>" in f[0]]
    assert len(filas) == 1 and filas[0][1] == "127.0.0.1"


def test_tras_demasiados_fallos_la_contrasena_espera_aunque_sea_correcta(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Límite de fallos del equipo (como el de las cuentas): con el tope en 2, el tercer intento se
    frena aun con la contraseña buena, y no registra otro fallo ni entrega."""
    monkeypatch.setattr(limites, "FALLOS", limites.Limite(2, limites.VENTANA_FALLOS))
    _con_empresa_y_clave()
    navegador, ficha = _ana()
    for _ in range(2):
        assert _pedir(navegador, ficha, contrasena_clave="mala").status_code == 400
    r = _pedir(navegador, ficha, contrasena_clave=CLAVE_DE_FIRMA)
    assert r.status_code == 429 and "Demasiados intentos" in r.json()["detalle"]
    assert [t for t, _ in _eventos() if t in ("firma", "paquete exportado")] == []
    assert len([f for f in _eventos_de("fallo") if "<ana>" in f[0]]) == 2


def test_el_nombre_de_descarga_es_ascii_y_cabe_en_una_cabecera() -> None:
    assert nombre_de_archivo("MIN-001", "001") == "MIN-001-001.silice"
    assert nombre_de_archivo("Clínica Ñandú", "002") == "Clinica-Nandu-002.silice"
    # Sin equivalente ASCII: no queda nada del proyecto y el nombre sigue siendo válido.
    assert nombre_de_archivo("Ж日本", "001") == "proyecto-001.silice"
    assert nombre_de_archivo("Obra Ж/..\\x", "001").isascii()
    assert nombre_de_archivo("a", "00Ж1") == "a-00-1.silice"


# --- la aprobada manda (Tarea 20) ------------------------------------------------------------

ANA = "Ana Pérez <ana>"
RITA = "Rita Gómez <rita>"


def _dictaminar(caso: Path, version: str, resultado: str, minuto: int) -> None:
    """Ana envía `version` de MIN-001 y Rita dictamina (`aplicacion.aprobaciones`, Tarea 17)."""
    motor = crear_motor(f"sqlite:///{caso.as_posix()}")
    try:
        with abrir_sesion(motor) as sesion:
            envio = aprobaciones.enviar(
                sesion,
                "MIN-001",
                version,
                nota="",
                usuario=ANA,
                ahora=datetime(2026, 10, 20, 9, minuto),
            )
            notas = "Corregir el rendimiento." if resultado == "devuelta" else ""
            aprobaciones.dictaminar(
                sesion,
                envio.id,
                resultado=resultado,
                notas=notas,
                usuario=RITA,
                ahora=datetime(2026, 10, 20, 10, minuto),
            )
    finally:
        motor.dispose()


def _en_el_caso[T](caso: Path, leer) -> T:
    motor = crear_motor(f"sqlite:///{caso.as_posix()}")
    try:
        with abrir_sesion(motor) as sesion:
            return leer(sesion)
    finally:
        motor.dispose()


def test_cada_version_dice_su_aprobacion_y_cual_es_la_ultima_aprobada(_entorno: Path) -> None:
    """001 devuelta y 002 aprobada: Entregar propone 002 (la última aprobada) y sabe que 001 no
    lo está."""
    _segunda_version(_entorno)
    _dictaminar(_entorno, "001", "devuelta", 1)
    _dictaminar(_entorno, "002", "aprobada", 2)
    navegador, _ = _ana()
    r = navegador.get("/v1/entregas/versiones", params={"proyecto": "MIN-001"})
    assert r.status_code == 200
    assert r.json() == [
        {"codigo": "002", "moneda": "USD", "aprobacion": "aprobada", "ultima_aprobada": True},
        {"codigo": "001", "moneda": "USD", "aprobacion": "devuelta", "ultima_aprobada": False},
    ]


def test_la_aprobada_con_observaciones_tambien_es_la_ultima_aprobada(_entorno: Path) -> None:
    motor = crear_motor(f"sqlite:///{_entorno.as_posix()}")
    try:
        with abrir_sesion(motor) as sesion:
            envio = aprobaciones.enviar(
                sesion, "MIN-001", "001", nota="", usuario=ANA, ahora=datetime(2026, 10, 20, 9)
            )
            aprobaciones.dictaminar(
                sesion,
                envio.id,
                resultado="aprobada_con_observaciones",
                notas="Revisar el flete.",
                usuario=RITA,
                ahora=datetime(2026, 10, 20, 10),
            )
    finally:
        motor.dispose()
    navegador, _ = _ana()
    r = navegador.get("/v1/entregas/versiones", params={"proyecto": "MIN-001"})
    assert r.json() == [
        {
            "codigo": "001",
            "moneda": "USD",
            "aprobacion": "aprobada_con_observaciones",
            "ultima_aprobada": True,
        }
    ]


def test_la_entrega_registra_el_sello_de_la_version_entregada(_entorno: Path) -> None:
    """El registro de la entrega dice qué versión salió por su sello (el eslabón de la cadena),
    no solo por su código, que se repite entre obras y carpetas."""
    sello = _en_el_caso(
        _entorno,
        lambda s: s.scalars(select(EslabonVersion.huella_eslabon)).one(),
    )
    navegador, ficha = _ana()
    assert _pedir(navegador, ficha).status_code == 200
    detalle = next(d for t, d in _eventos() if t == "paquete exportado")
    assert f"sello_version {sello}" in detalle


def _sin_entregar(caso: Path) -> list[Pendiente]:
    return _en_el_caso(caso, lambda s: aprobaciones.aprobadas_sin_entregar(s, date(2026, 10, 26)))


def test_la_ultima_aprobada_sin_paquete_es_un_pendiente_de_la_mesa(_entorno: Path) -> None:
    """Fuente «aprobar» de la mesa: «{versión} aprobada y sin entregar» con («Entregar»,
    "entregar") mientras la última aprobada no tiene paquete; al entregarla, deja de serlo."""
    assert _sin_entregar(_entorno) == []  # sin aprobadas no hay nada que entregar
    _dictaminar(_entorno, "001", "aprobada", 1)
    obra = _en_el_caso(_entorno, lambda s: s.scalars(select(models.Proyecto)).one())
    assert _sin_entregar(_entorno) == [
        Pendiente(
            str(obra.id),
            obra.nombre,
            "001 aprobada y sin entregar",
            Siguiente("Entregar", "entregar"),
        )
    ]
    navegador, ficha = _ana()
    assert _pedir(navegador, ficha).status_code == 200
    assert _sin_entregar(_entorno) == []


def test_un_paquete_de_otra_version_no_cuenta_como_entrega_de_la_aprobada(_entorno: Path) -> None:
    _segunda_version(_entorno)
    navegador, ficha = _ana()
    assert _pedir(navegador, ficha, version="001").status_code == 200  # se entregó la 001
    _dictaminar(_entorno, "002", "aprobada", 1)
    assert [p.texto for p in _sin_entregar(_entorno)] == ["002 aprobada y sin entregar"]


def test_una_aprobada_sin_su_eslabon_no_tumba_la_lista_de_pendientes(_entorno: Path) -> None:
    """Base alterada: si la aprobada perdió su eslabón, esa obra se omite de «aprobada y sin
    entregar» y la lista no se rompe."""
    _dictaminar(_entorno, "001", "aprobada", 1)

    def borrar(sesion) -> None:
        sesion.execute(delete(EslabonVersion))
        sesion.commit()

    _en_el_caso(_entorno, borrar)
    assert _sin_entregar(_entorno) == []


MENSAJE_BASE_ENTREGA = (
    "No se pudo leer la carpeta de trabajo para entregar; no se generó el paquete."
)


def test_un_database_is_locked_al_entregar_da_503_fijo_y_no_deja_paquete_ni_evento(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Antes la marca se calculaba como «sin aprobada previa» ante cualquier error de la base."""

    def ocupada(*_args, **_kwargs):
        original = sqlite3.OperationalError("database is locked")
        raise OperationalError("SELECT secreto FROM mp_aprobacion_envio", {}, original)

    navegador, ficha = _ana()
    antes = len(_eventos())
    monkeypatch.setattr(aprobaciones, "estados", ocupada)
    r = _pedir(navegador, ficha)
    assert r.status_code == 503
    assert r.json() == {"detalle": MENSAJE_BASE_ENTREGA}
    assert "secreto" not in r.text and "locked" not in r.text
    assert len(_eventos()) == antes


def test_el_503_de_entregar_declara_el_cuerpo_detalle_en_el_openapi() -> None:
    """Como los 503 de `sesion.py`: el esquema del error es `Detalle`, no una descripcion suelta."""
    respuesta = app.openapi()["paths"]["/v1/entregas"]["post"]["responses"]["503"]
    esquema = respuesta["content"]["application/json"]["schema"]
    assert esquema == {"$ref": "#/components/schemas/Detalle"}
