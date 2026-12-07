import json
from pathlib import Path

RUTA = Path(__file__).resolve().parents[2] / "docs" / "api.json"


def test_el_esquema_exportado_cubre_las_rutas_clave():
    esquema = json.loads(RUTA.read_text(encoding="utf-8"))
    rutas = esquema["paths"]
    for esperada in (
        "/salud",
        "/partidas",
        "/listas-precios",
        "/computos/{dominio}",
        "/presupuestos",
        "/presupuestos/{codigo}/actualizacion",
        "/v1/casos/{caso}/miembros",
        "/v1/casos/{caso}/miembros/{usuario_id}",
    ):
        assert esperada in rutas, esperada


def test_el_esquema_esta_al_dia_con_la_aplicacion():
    from api.main import app

    assert (
        json.loads(RUTA.read_text(encoding="utf-8"))["paths"].keys()
        == app.openapi()["paths"].keys()
    )


def test_los_modelos_de_aprobaciones_no_chocan_con_los_de_otros_routers():
    """Dos modelos con el mismo nombre en routers distintos hacen que FastAPI renombre los dos
    componentes con su módulo (`api__rutas__obras__ObraRespuesta`...), y el contrato de rutas
    ajenas cambia en `docs/api.json`. Cada modelo de `/v1/aprobaciones` sale con su propio nombre
    (ninguno renombrado) y ningún componente lleva el módulo de aprobaciones (T18)."""
    from pydantic import BaseModel

    from api.main import app
    from api.rutas import aprobaciones

    componentes = app.openapi()["components"]["schemas"]
    modelos = {
        nombre
        for nombre, valor in vars(aprobaciones).items()
        if isinstance(valor, type)
        and issubclass(valor, BaseModel)
        and valor.__module__ == aprobaciones.__name__
    }
    assert len(modelos) == 18  # 17 de T18 y la cadena de versiones del detalle
    assert sorted(modelos - componentes.keys()) == []
    assert [n for n in componentes if n.startswith("api__rutas__aprobaciones__")] == []


MIEMBROS = "/v1/casos/{caso}/miembros"
MIEMBRO = "/v1/casos/{caso}/miembros/{usuario_id}"
#: Por operación, los estados que documenta (spec de membresía §8.2): 401 y 403 en las cuatro; 409
#: por gemelas al agregar y al abrir, y por el último miembro al quitar.
ESTADOS_DE_LOS_MIEMBROS = {
    (MIEMBROS, "get"): {"200", "401", "403", "404", "422", "503"},
    (MIEMBROS, "delete"): {"200", "401", "403", "404", "409", "422", "503"},
    (MIEMBRO, "put"): {"200", "401", "403", "404", "409", "422", "503"},
    (MIEMBRO, "delete"): {"200", "401", "403", "404", "409", "422", "503"},
}


def test_el_contrato_de_los_miembros_de_una_carpeta():
    """R7 (H11): las cuatro rutas del administrador, sin cuerpo de entrada, responden el estado de
    la carpeta (`MiembrosRespuesta`); `usuario_id` es un entero positivo. Oráculo a mano (§8.2)."""
    esquema = json.loads(RUTA.read_text(encoding="utf-8"))
    rutas, componentes = esquema["paths"], esquema["components"]["schemas"]
    assert set(rutas[MIEMBROS]) == {"get", "delete"}
    assert set(rutas[MIEMBRO]) == {"put", "delete"}
    for (ruta, metodo), estados in ESTADOS_DE_LOS_MIEMBROS.items():
        operacion = rutas[ruta][metodo]
        assert set(operacion["responses"]) == estados, (ruta, metodo)
        assert "requestBody" not in operacion, (ruta, metodo)
        respuesta = operacion["responses"]["200"]["content"]["application/json"]["schema"]
        assert respuesta == {"$ref": "#/components/schemas/MiembrosRespuesta"}
    usuario = next(p for p in rutas[MIEMBRO]["put"]["parameters"] if p["name"] == "usuario_id")
    assert usuario["schema"]["type"] == "integer"
    assert usuario["schema"]["exclusiveMinimum"] == 0
    estado = componentes["MiembrosRespuesta"]
    assert set(estado["properties"]) == {"caso", "restringida", "miembros", "gemelas"}
    assert set(estado["required"]) == {"caso", "restringida", "miembros", "gemelas"}
    assert estado["properties"]["gemelas"] == {
        "items": {"type": "string"},
        "type": "array",
        "title": "Gemelas",
        "description": estado["properties"]["gemelas"]["description"],
    }
    miembro = componentes["MiembroRespuesta"]
    assert set(miembro["properties"]) == {"id", "login", "nombre", "activa"}
    assert set(miembro["required"]) == {"id", "login", "nombre", "activa"}
