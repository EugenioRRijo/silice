"""Las copias que la regla de arquitectura obliga a repetir en `adapters/` se comportan igual
(decisión de Eugenio del 2026-12-03: «Prueba de paridad»).

Un adaptador solo importa la biblioteca estándar, `core.contracts` y su propio paquete
(`tests/unit/test_arquitectura.py`), así que no puede usar la regla de `aplicacion/cifras.py` ni
compartir `_parsear_especificaciones` con otro dominio. En vez de un lugar común (que pediría tocar
`core/` con expediente), esta prueba corre la misma tabla sobre cada copia: si una se desvía, la CI
falla.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from adapters.bcv import libro as bcv_libro
from adapters.civil import tabular as civil
from adapters.hoja_empresa import guardia as hoja_empresa
from adapters.industrial import adaptador as industrial
from adapters.sistemas import adaptador as sistemas
from adapters.telecom import adaptador as telecom
from aplicacion.cifras import entero_con_miles

ENTEROS = [0, 7, 999, 1000, 12345, 1_000_000, 1_234_567_890, -1234]

ESCRITURAS_DE_MILES = {
    "aplicacion.cifras.entero_con_miles": entero_con_miles,
    "adapters.hoja_empresa.guardia.miles": hoja_empresa.miles,
    "adapters.bcv.libro.miles": bcv_libro.miles,
}


@pytest.mark.parametrize("nombre", sorted(ESCRITURAS_DE_MILES))
def test_cada_copia_escribe_los_miles_como_la_regla(nombre: str) -> None:
    escribir = ESCRITURAS_DE_MILES[nombre]
    assert [escribir(n) for n in ENTEROS] == [
        "0",
        "7",
        "999",
        "1.000",
        "12.345",
        "1.000.000",
        "1.234.567.890",
        "-1.234",
    ]


COPIAS_DE_ESPECIFICACIONES = {
    "civil": civil._parsear_especificaciones,
    "industrial": industrial._parsear_especificaciones,
    "sistemas": sistemas._parsear_especificaciones,
    "telecom": telecom._parsear_especificaciones,
}

CASOS_DE_ESPECIFICACIONES = [
    (None, {}),
    ("", {}),
    ("   ", {}),
    ("diametro=4", {"diametro": "4"}),
    (" diametro = 4 ; material = PVC ", {"diametro": "4", "material": "PVC"}),
    ("a=1;;b=2;", {"a": "1", "b": "2"}),
    ("sin_valor", {"sin_valor": ""}),
    ("url=a=b", {"url": "a=b"}),
    ("a=1;a=2", {"a": "2"}),
]


@pytest.mark.parametrize("dominio", sorted(COPIAS_DE_ESPECIFICACIONES))
def test_las_cuatro_copias_leen_las_especificaciones_igual(dominio: str) -> None:
    parsear = COPIAS_DE_ESPECIFICACIONES[dominio]
    assert [parsear(texto) for texto, _ in CASOS_DE_ESPECIFICACIONES] == [
        esperado for _, esperado in CASOS_DE_ESPECIFICACIONES
    ]


# --- `_decimal`: ninguna copia deja pasar NaN ni infinitos (lote 17, N3) ---

_FUENTE = Path("datos.csv")

LECTORES = {
    "civil": lambda v: civil._decimal({"id": "F1", "c": v}, "c", _FUENTE),
    "industrial": lambda v: industrial._decimal({"id_activo": "F1", "c": v}, "c", _FUENTE),
    "sistemas": lambda v: sistemas._decimal({"id": "F1", "c": v}, "c", _FUENTE),
    "telecom": lambda v: telecom._decimal({"id": "F1", "c": v}, "c", "el archivo 'datos.csv', F1"),
}


@pytest.mark.parametrize("dominio", sorted(LECTORES))
@pytest.mark.parametrize("celda", ["NaN", "Infinity", "-Infinity", "sNaN", "abc", ""])
def test_cada_copia_rechaza_lo_que_no_es_un_numero_finito(dominio, celda):
    with pytest.raises(ValueError, match="'c'"):
        LECTORES[dominio](celda)


@pytest.mark.parametrize("dominio", sorted(LECTORES))
def test_cada_copia_sigue_leyendo_un_decimal_bien_escrito(dominio):
    assert LECTORES[dominio]("12.50") == Decimal("12.50")
