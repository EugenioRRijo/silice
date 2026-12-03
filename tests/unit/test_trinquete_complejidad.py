"""Pruebas de `scripts/trinquete_complejidad.py` (tarea 16 del plan D-1, C1).

El trinquete no deja empeorar la complejidad ciclomática (C901 de ruff, umbral 10): una función nueva
por encima del umbral, una función que sube o un archivo con más funciones complejas que en la línea
base fallan; bajar o quitar una función compleja pasa. Ninguna prueba corre ruff: `leer_salida` recibe
su JSON y `main` recibe la medición sustituida.
"""

import json

from scripts import trinquete_complejidad as trinquete


def _ruff(*avisos: tuple[str, str]) -> str:
    """JSON con la forma que escribe `ruff --output-format json` (solo los campos que se leen)."""
    return json.dumps(
        [
            {"code": "C901", "filename": archivo, "message": mensaje}
            for archivo, mensaje in avisos
        ]
    )


def test_subir_la_complejidad_de_una_funcion_es_una_violacion():
    violaciones = trinquete.comparar({"a.py::f": [12]}, {"a.py::f": [13]})

    assert len(violaciones) == 1
    assert "a.py::f" in violaciones[0]


def test_bajar_la_complejidad_de_una_funcion_no_es_violacion():
    assert trinquete.comparar({"a.py::f": [12]}, {"a.py::f": [11]}) == []


def test_una_funcion_compleja_nueva_es_una_violacion():
    violaciones = trinquete.comparar({"a.py::f": [12]}, {"a.py::f": [12], "b.py::g": [11]})

    assert len(violaciones) == 1
    assert "b.py::g" in violaciones[0]


def test_mas_funciones_con_el_mismo_nombre_que_en_la_base_es_una_violacion():
    violaciones = trinquete.comparar({"a.py::f": [12]}, {"a.py::f": [12, 11]})

    assert len(violaciones) == 1
    assert "a.py::f" in violaciones[0]


def test_quitar_una_funcion_compleja_no_es_violacion():
    assert trinquete.comparar({"a.py::f": [12], "b.py::g": [15]}, {"a.py::f": [12]}) == []


def test_leer_salida_da_la_ruta_posix_relativa_y_la_complejidad():
    archivo = trinquete.RAIZ / "adapters" / "hoja_empresa" / "escritor" / "programacion.py"
    salida = _ruff((str(archivo), "`extender_semanas` is too complex (32 > 10)"))

    assert trinquete.leer_salida(salida) == {
        "adapters/hoja_empresa/escritor/programacion.py::extender_semanas": [32]
    }


def test_leer_salida_ordena_de_mayor_a_menor_los_homonimos_de_un_archivo():
    archivo = str(trinquete.RAIZ / "a.py")
    salida = _ruff(
        (archivo, "`leer` is too complex (11 > 10)"),
        (archivo, "`leer` is too complex (14 > 10)"),
    )

    assert trinquete.leer_salida(salida) == {"a.py::leer": [14, 11]}


def test_main_falla_si_la_medicion_empeora_y_no_reescribe_la_base(tmp_path, monkeypatch):
    base = tmp_path / "base.json"
    base.write_text('{"a.py::f": [12]}', encoding="utf-8")
    monkeypatch.setattr(trinquete, "BASE", base)
    monkeypatch.setattr(trinquete, "medir", lambda: {"a.py::f": [13]})

    assert trinquete.main(["--actualizar"]) == 1
    assert json.loads(base.read_text(encoding="utf-8")) == {"a.py::f": [12]}


def test_main_actualizar_solo_baja_la_base(tmp_path, monkeypatch):
    base = tmp_path / "base.json"
    base.write_text('{"a.py::f": [12], "b.py::g": [15]}', encoding="utf-8")
    monkeypatch.setattr(trinquete, "BASE", base)
    monkeypatch.setattr(trinquete, "medir", lambda: {"a.py::f": [11]})

    assert trinquete.main(["--actualizar"]) == 0
    assert json.loads(base.read_text(encoding="utf-8")) == {"a.py::f": [11]}


def test_main_sin_violaciones_da_0_y_no_toca_la_base(tmp_path, monkeypatch):
    base = tmp_path / "base.json"
    base.write_text('{"a.py::f": [12]}', encoding="utf-8")
    monkeypatch.setattr(trinquete, "BASE", base)
    monkeypatch.setattr(trinquete, "medir", lambda: {"a.py::f": [11]})

    assert trinquete.main([]) == 0
    assert base.read_text(encoding="utf-8") == '{"a.py::f": [12]}'
