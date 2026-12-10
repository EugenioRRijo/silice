"""Las esperas de `tests/fixtures/esperas.py` hacen lo que dicen (H21, lote 14).

Si la ayuda que sustituye a las pausas fijas fallara en silencio, las pruebas de carreras que la
usan pasarían sin probar nada. Cada comportamiento se fija con un contador, no con el reloj.
"""

from __future__ import annotations

import threading
import time

import pytest

from tests.fixtures.esperas import CerrojoVigilado, Solapamiento, esperar, esperar_hasta


def test_esperar_hasta_vuelve_en_cuanto_la_condicion_se_cumple() -> None:
    llamadas: list[int] = []

    def tercera_vez() -> bool:
        llamadas.append(1)
        return len(llamadas) == 3

    inicio = time.monotonic()
    esperar_hasta(tercera_vez, plazo_s=30, intervalo_s=0.001)
    assert len(llamadas) == 3  # no siguió sondeando después de cumplirse
    assert time.monotonic() - inicio < 15  # el plazo es un techo, no el tiempo de la prueba


def test_esperar_hasta_con_la_condicion_ya_cumplida_no_espera_ni_una_vez() -> None:
    llamadas: list[int] = []
    esperar_hasta(lambda: llamadas.append(1) or True, plazo_s=30)
    assert llamadas == [1]


def test_esperar_hasta_falla_al_pasar_el_plazo_y_dice_que_faltaba() -> None:
    with pytest.raises(AssertionError, match="el puerto responda") as error:
        esperar_hasta(lambda: False, plazo_s=0.05, que="el puerto responda", intervalo_s=0.005)
    assert "0.05 s" in str(error.value)


def test_esperar_devuelve_el_booleano_en_vez_de_fallar() -> None:
    assert esperar(lambda: True, plazo_s=30) is True
    assert esperar(lambda: False, plazo_s=0.02, intervalo_s=0.005) is False


def test_un_solapamiento_se_suelta_al_instante_si_otro_hilo_coincide() -> None:
    ventana = Solapamiento(plazo_s=30)  # si no coincidieran, la prueba tardaría 30 s y fallaría
    salieron: list[int] = []

    def entrar() -> None:
        with ventana:
            salieron.append(1)

    hilos = [threading.Thread(target=entrar) for _ in range(2)]
    inicio = time.monotonic()
    [h.start() for h in hilos]
    [h.join(timeout=20) for h in hilos]
    assert not any(h.is_alive() for h in hilos)
    assert ventana.coincidieron and salieron == [1, 1]
    assert time.monotonic() - inicio < 15


def test_un_solapamiento_sin_otro_hilo_agota_su_plazo_y_no_coincide() -> None:
    ventana = Solapamiento(plazo_s=0.02)
    with ventana:
        pass
    assert not ventana.coincidieron


def test_un_solapamiento_cuenta_solo_a_los_que_estan_dentro_a_la_vez() -> None:
    """Uno tras otro no es coincidir: el segundo entra cuando el primero ya salió."""
    ventana = Solapamiento(plazo_s=0.01)
    for _ in range(3):
        with ventana:
            pass
    assert not ventana.coincidieron


def test_el_cerrojo_vigilado_cuenta_quien_espera_afuera_y_quien_entro() -> None:
    real = threading.Lock()
    puerta = CerrojoVigilado(real)
    entro = threading.Event()

    def pasar() -> None:
        with puerta:
            entro.set()

    with puerta:  # la prueba ocupa la puerta
        assert (puerta.dentro, puerta.bloqueados) == (1, 0)
        hilo = threading.Thread(target=pasar)
        hilo.start()
        esperar_hasta(lambda: puerta.bloqueados == 1, 30, que="que el hilo espere afuera")
        assert (puerta.dentro, puerta.bloqueados, puerta.llegados) == (1, 1, 2)
        assert not entro.is_set()
    hilo.join(timeout=20)
    assert entro.is_set() and not hilo.is_alive()
    assert (puerta.dentro, puerta.bloqueados) == (0, 0)
    assert puerta.maximo_dentro == 1


def test_el_cerrojo_vigilado_con_un_semaforo_ve_la_ocupacion_maxima() -> None:
    puerta = CerrojoVigilado(threading.BoundedSemaphore(2))
    with puerta, puerta:
        assert puerta.dentro == 2
    assert puerta.dentro == 0 and puerta.maximo_dentro == 2
