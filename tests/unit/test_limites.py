"""Límite de solicitudes por equipo y por ruta, sin freno global (R6, H10; tarea 21 del plan D-1).

Hasta aquí el freno de los fallos de acceso era uno solo para todo el proceso: veinte fallos desde
cualquier equipo hacían esperar a todos, y las rutas que escriben no tenían límite. La regla nueva
cuenta por el par (equipo, ruta): el equipo es la IP del par TCP (IPv6 agrupado por su `/64`) y la
ruta, la plantilla de la ruta (con sus `{parametros}`, para que cambiar el identificador no abra un
cupo nuevo).

Oráculos a mano: la espera progresiva 1, 2, 4... s hasta 60 s con el tope alcanzado (la misma del
freno de siempre), los mensajes literales y los 401 de las rutas sin sesión.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import pytest

from api.main import app
from seguridad import limites
from tests.fixtures.claves_api import CABECERA, crear_clave_de_prueba
from tests.fixtures.sesion_web import (
    cliente,
    con_cuenta,
    copiar_instalacion,
    entrar,
    plantilla_con_cuentas,
    protegida,
)

EQUIPO_A = "192.168.1.10"
EQUIPO_B = "192.168.1.11"
AHORA = datetime(2026, 12, 17, 9, 0, 0)
MENSAJE_FRENO = (
    "Demasiados intentos fallidos en este equipo. Espere unos segundos y vuelva a probar."
)
MENSAJE_ESCRITURAS = (
    "Demasiadas solicitudes desde este equipo. Espere unos segundos y vuelva a probar."
)
LEIDAS = "/v1/notificaciones/leidas"
PREFERENCIAS = "/v1/notificaciones/preferencias"


@pytest.fixture(scope="module")
def _plantilla(tmp_path_factory) -> Path:
    return plantilla_con_cuentas(tmp_path_factory.mktemp("limites"))


@pytest.fixture(autouse=True)
def _instalacion(_plantilla: Path) -> None:
    copiar_instalacion(_plantilla)


def _tope_de_escrituras(monkeypatch: pytest.MonkeyPatch, tope: int) -> None:
    monkeypatch.setattr(limites, "ESCRITURAS", limites.Limite(tope, timedelta(minutes=1)))


# --- (a) los fallos de un equipo no frenan a otro -------------------------------------------


def test_veinte_fallos_de_acceso_del_equipo_a_no_hacen_esperar_al_equipo_b() -> None:
    equipo_a = cliente(app, EQUIPO_A)
    for numero in range(20):
        assert entrar(equipo_a, f"nadie{numero}", "no es la clave").status_code == 401
    frenado = entrar(equipo_a, "ana")
    assert frenado.status_code == 429  # el equipo que falló sí espera
    assert frenado.headers["retry-after"] == "1"
    assert frenado.json() == {"detalle": MENSAJE_FRENO}
    assert entrar(cliente(app, EQUIPO_B), "ana").status_code == 200


# --- (b) las rutas que escriben tienen tope -------------------------------------------------


def test_pasado_el_tope_una_ruta_que_escribe_responde_429_con_retry_after(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _tope_de_escrituras(monkeypatch, 3)
    navegador = cliente(app)
    for _ in range(3):
        assert navegador.post(LEIDAS, json={}).status_code == 401  # sin sesión, pero cuenta
    frenada = navegador.post(LEIDAS, json={})
    assert frenada.status_code == 429
    assert frenada.headers["retry-after"] == "1"
    assert frenada.json() == {"detalle": MENSAJE_ESCRITURAS}


def test_leer_no_consume_el_tope_de_escrituras(monkeypatch: pytest.MonkeyPatch) -> None:
    _tope_de_escrituras(monkeypatch, 1)
    navegador = cliente(app)
    for _ in range(3):
        assert navegador.get("/v1/notificaciones").status_code == 401
    assert navegador.post(LEIDAS, json={}).status_code == 401


# --- (c) cada ruta y cada equipo con su propio tope -----------------------------------------


def test_el_tope_de_una_ruta_no_consume_el_de_otra(monkeypatch: pytest.MonkeyPatch) -> None:
    _tope_de_escrituras(monkeypatch, 2)
    navegador = cliente(app)
    for _ in range(2):
        navegador.post(LEIDAS, json={})
    assert navegador.post(LEIDAS, json={}).status_code == 429
    assert navegador.put(PREFERENCIAS, json={}).status_code == 401
    assert cliente(app, EQUIPO_B).post(LEIDAS, json={}).status_code == 401  # otro equipo


def test_cambiar_el_identificador_de_la_ruta_no_abre_otro_tope(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _tope_de_escrituras(monkeypatch, 2)
    navegador = cliente(app)
    navegador.post("/presupuestos/P-1/descartar", json={})
    navegador.post("/presupuestos/P-2/descartar", json={})
    assert navegador.post("/presupuestos/P-3/descartar", json={}).status_code == 429


# --- quien llama sin credencial no gasta el cupo de quien la trae ------------------------------


def test_las_solicitudes_sin_credencial_no_gastan_el_cupo_de_quien_entra(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """En el escritorio todo llega desde 127.0.0.1: un proceso local o una página ajena que haga
    POST a ciegas (sin la cookie `SameSite=Strict` ni la clave) no deja en 429 a la persona."""
    navegador, ficha = con_cuenta(app, "ana")
    _tope_de_escrituras(monkeypatch, 3)
    ajeno = cliente(app)  # el mismo equipo, sin cookie ni clave
    for _ in range(3):
        assert ajeno.post(LEIDAS, json={}).status_code == 401
    assert ajeno.post(LEIDAS, json={}).status_code == 429
    con_sesion = navegador.post(LEIDAS, json={"todas": True}, headers=protegida(ficha))
    assert con_sesion.status_code == 200, con_sesion.text
    integracion = cliente(app).post(
        LEIDAS, json={"todas": True}, headers={CABECERA: crear_clave_de_prueba()}
    )
    assert integracion.status_code == 403  # pasó el límite; las notificaciones son de una cuenta


# --- la regla, sin HTTP -----------------------------------------------------------------------


@pytest.mark.parametrize(
    "sucesos,espera",
    [(19, 0.0), (20, 1.0), (21, 2.0), (22, 4.0), (25, 32.0), (26, 60.0), (40, 60.0)],
)
def test_con_el_tope_alcanzado_la_espera_dobla_hasta_sesenta_segundos(
    sucesos: int, espera: float
) -> None:
    limite = limites.Limite(20, timedelta(minutes=10))
    for _ in range(sucesos):
        limite.registrar(EQUIPO_A, "/v1/sesion", AHORA)
    assert limite.espera(EQUIPO_A, "/v1/sesion", AHORA) == espera
    assert limite.espera(EQUIPO_A, "/v1/sesion", AHORA + timedelta(minutes=10)) == 0.0
    assert limite.espera(EQUIPO_B, "/v1/sesion", AHORA) == 0.0
    assert limite.espera(EQUIPO_A, "/v1/otra", AHORA) == 0.0


def test_tomar_suma_solo_mientras_cabe() -> None:
    limite = limites.Limite(2, timedelta(hours=1))
    assert [limite.tomar(EQUIPO_A, "r", AHORA) for _ in range(4)] == [0.0, 0.0, 1.0, 1.0]
    # lo rechazado no suma: a la hora exacta de los dos primeros vuelve a caber
    assert limite.tomar(EQUIPO_A, "r", AHORA + timedelta(hours=1)) == 0.0


def test_las_claves_vencidas_se_purgan_al_llegar_una_nueva() -> None:
    limite = limites.Limite(1, timedelta(minutes=1))
    for numero in range(limites.MAXIMO_CLAVES_EN_MEMORIA):
        limite.registrar(EQUIPO_A, f"/r{numero}", AHORA)
    limite.registrar(EQUIPO_A, "/nueva", AHORA + timedelta(minutes=1))
    assert len(limite) == 1  # todas las vencidas salen, no solo la más vieja


def test_con_todas_las_claves_activas_la_memoria_no_pasa_del_tope() -> None:
    limite = limites.Limite(1, timedelta(hours=1))
    for numero in range(limites.MAXIMO_CLAVES_EN_MEMORIA):
        limite.registrar(EQUIPO_A, f"/r{numero}", AHORA)
    assert limite.espera(EQUIPO_A, "/r0", AHORA) == 1.0  # /r0 vuelve a ser la más reciente
    for numero in range(3):
        limite.registrar(EQUIPO_B, f"/r{numero}", AHORA)
    assert len(limite) == limites.MAXIMO_CLAVES_EN_MEMORIA
    # salen las de actividad más antigua (/r1, /r2 y /r3 del equipo A); /r0 sigue con su cuenta
    assert limite.espera(EQUIPO_A, "/r0", AHORA) == 1.0
    assert limite.espera(EQUIPO_A, "/r4", AHORA) == 1.0
    assert limite.espera(EQUIPO_A, "/r1", AHORA) == 0.0  # olvidada: vuelve a empezar


@pytest.mark.parametrize(
    "ip,equipo",
    [
        ("192.168.1.10", "192.168.1.10"),
        ("::ffff:192.168.1.10", "192.168.1.10"),
        ("2001:db8:abcd:1:ffff:1234::9", "2001:db8:abcd:1::/64"),
        ("fe80::1%eth0", "fe80::/64"),
        ("  testclient ", "testclient"),
        ("", ""),
    ],
)
def test_el_equipo_es_la_ip_y_en_ipv6_su_prefijo_64(ip: str, equipo: str) -> None:
    assert limites.clave_de_equipo(ip) == equipo
