"""Tarea 27 de D-1 (R10, H16): qué adaptador lee la fuente de cada dominio vive en un solo registro.

Las primeras pruebas fijan lo que `api/rutas/computos.py:_adaptador` decide hoy (civil con `.ifc`,
civil tabular con y sin `codigos`, telecom, industrial, sistemas, un dominio desconocido y el 400
sin el extra de IFC). La última exige que cada `Dominio` tenga su entrada en el registro: un
dominio nuevo sin adaptador falla aquí y no en la primera subida de una persona.
"""

from __future__ import annotations

import sys

import pytest
from fastapi import HTTPException

from adapters.civil.ifc import AdaptadorCivilIFC
from adapters.civil.tabular import AdaptadorCivilTabular
from adapters.industrial.adaptador import AdaptadorIndustrial
from adapters.sistemas.adaptador import AdaptadorSistemas
from adapters.telecom.adaptador import AdaptadorTelecom
from api.rutas.computos import _adaptador
from core.contracts import Dominio

CODIGOS = {"tanquilla": "E-001"}


@pytest.mark.parametrize(
    ("dominio", "nombre", "codigos", "clase"),
    [
        ("civil", "modelo.ifc", None, AdaptadorCivilIFC),
        ("civil", "MODELO.IFC", CODIGOS, AdaptadorCivilIFC),  # el .ifc no pide `codigos`
        ("civil", "computo.csv", CODIGOS, AdaptadorCivilTabular),
        ("telecom", "topologia.csv", None, AdaptadorTelecom),
        ("industrial", "activos.csv", None, AdaptadorIndustrial),
        ("sistemas", "inventario.csv", None, AdaptadorSistemas),
    ],
)
def test_cada_dominio_da_su_adaptador(dominio, nombre, codigos, clase) -> None:
    assert type(_adaptador(dominio, codigos, nombre)) is clase


def test_el_civil_tabular_recibe_los_codigos() -> None:
    adaptador = _adaptador("civil", CODIGOS, "computo.csv")
    assert adaptador._codigos == CODIGOS


def test_el_civil_tabular_sin_codigos_es_un_valueerror_con_su_texto() -> None:
    with pytest.raises(ValueError) as error:
        _adaptador("civil", None, "computo.csv")
    assert str(error.value) == (
        "el dominio civil exige 'codigos' (mapeo de tipo de elemento a codigo_partida) "
        "cuando el archivo no es .ifc"
    )


def test_un_dominio_desconocido_es_un_valueerror_con_su_texto() -> None:
    with pytest.raises(ValueError) as error:
        _adaptador("naval", None, "casco.csv")
    assert str(error.value) == "dominio no reconocido: 'naval'"


def test_sin_el_extra_de_ifc_es_400_con_su_texto(monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "adapters.civil.ifc", None)  # import -> ImportError
    with pytest.raises(HTTPException) as error:
        _adaptador("civil", None, "modelo.ifc")
    assert (error.value.status_code, error.value.detail) == (
        400,
        "no se pudo leer el archivo .ifc: instala el extra civil (ifcopenshell)",
    )


def test_todo_dominio_tiene_su_entrada_en_el_registro() -> None:
    from aplicacion.registro_adaptadores import REGISTRO

    assert {dominio for dominio, _extension in REGISTRO} == set(Dominio)
