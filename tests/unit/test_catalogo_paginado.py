"""R12 (H18): `pagina` corta una lista ya ordenada; sin `limite` ni `desde`, la deja entera.

Oráculo: los cortes de Python escritos a mano sobre una lista de cinco códigos.
"""

from __future__ import annotations

from aplicacion.catalogo_paginado import pagina

FILAS = ["A-1", "A-2", "A-3", "A-4", "A-5"]


def test_sin_parametros_devuelve_la_lista_entera():
    assert pagina(FILAS, None, None) == ["A-1", "A-2", "A-3", "A-4", "A-5"]


def test_solo_desde_salta_las_primeras():
    assert pagina(FILAS, None, 2) == ["A-3", "A-4", "A-5"]


def test_solo_limite_toma_las_primeras():
    assert pagina(FILAS, 2, None) == ["A-1", "A-2"]


def test_limite_y_desde_toman_el_tramo_del_medio():
    assert pagina(FILAS, 2, 1) == ["A-2", "A-3"]


def test_desde_mas_alla_del_final_es_lista_vacia():
    assert pagina(FILAS, 3, 5) == []
    assert pagina(FILAS, None, 9) == []


def test_limite_mayor_que_lo_que_queda_devuelve_lo_que_queda():
    assert pagina(FILAS, 10, 3) == ["A-4", "A-5"]


def test_devuelve_una_lista_nueva_aunque_reciba_una_tupla():
    resultado = pagina(tuple(FILAS), None, None)
    assert resultado == FILAS
    assert isinstance(resultado, list)
