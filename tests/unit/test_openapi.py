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


COTIZACIONES = "/v1/cotizaciones"
#: Capacidad A, §3.12 (ADR 18): cada operación documenta sus estados, con el 503 `{detalle,
#: categoria}` donde la lectura puede no estar disponible. Oráculo a mano.
ESTADOS_DE_LAS_COTIZACIONES = {
    (f"{COTIZACIONES}/lectura/disponible", "get"): {"200"},
    (f"{COTIZACIONES}/lecturas", "post"): {"201", "422", "503"},
    (f"{COTIZACIONES}/lecturas/{{sesion_id}}", "get"): {"200", "404", "422"},
    (f"{COTIZACIONES}/lecturas/{{sesion_id}}/propuestas/{{propuesta_id}}/aceptar", "post"): {
        "201",
        "404",
        "409",
        "422",
    },
    (f"{COTIZACIONES}/lecturas/{{sesion_id}}/propuestas/{{propuesta_id}}/rechazar", "post"): {
        "200",
        "404",
        "409",
        "422",
    },
}


def test_el_contrato_de_las_cotizaciones():
    """T9 de la capacidad A: las cinco rutas, sus estados y los campos de la lectura; ninguna
    respuesta lleva costo (§3.12)."""
    esquema = json.loads(RUTA.read_text(encoding="utf-8"))
    rutas, componentes = esquema["paths"], esquema["components"]["schemas"]
    assert sorted(r for r in rutas if r.startswith(COTIZACIONES)) == sorted(
        r for r, _ in ESTADOS_DE_LAS_COTIZACIONES
    )
    for (ruta, metodo), estados in ESTADOS_DE_LAS_COTIZACIONES.items():
        assert set(rutas[ruta][metodo]["responses"]) == estados, (ruta, metodo)
    no_disponible = rutas[f"{COTIZACIONES}/lecturas"]["post"]["responses"]["503"]
    assert no_disponible["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/LecturaNoDisponible"
    }
    assert set(componentes["LecturaNoDisponible"]["properties"]) == {"detalle", "categoria"}
    assert set(componentes["LecturaRespuesta"]["properties"]) == {
        "sesion_id",
        "estado",
        "motivo",
        "mensaje",
        "propuestas",
        "rechazos",
        "ilegibles",
        "rechazo_de_la_lectura",
        "segundos",
    }
    assert set(componentes["PropuestaLeida"]["properties"]) == {
        "id",
        "estado",
        "insumo",
        "unidad",
        "precio",
        "moneda",
        "tasa_declarada",
        "fecha",
        "validez_dias",
        "proveedor",
        "iva_incluido",
        "flete_aparte",
        "condiciones",
        "cita",
        "aviso_de_tasa",
    }
    assert set(componentes["PropuestaAceptada"]["properties"]) == {
        "observacion_id",
        "estado",
        "aviso_de_tasa",
    }
    planos = json.dumps(
        {
            n: v
            for n, v in componentes.items()
            if n.startswith(("Lectura", "Propuesta", "Cotizacion"))
        }
    )
    assert "costo" not in planos


SENTIDO = "/v1/libros/sentido"
#: Capacidad B, §3.8 (ADR 18): las cuatro rutas de «Revisar el sentido» y los estados que cada una
#: tiene que documentar como mínimo (oráculo a mano: el 201/200 de lo que devuelve, el 422 de la
#: entrada y el 503 del tope mensual de RNF-32; la decisión, el 404 y el 409 de RF-239).
ESTADOS_MINIMOS_DEL_SENTIDO = {
    (f"{SENTIDO}/disponible", "get"): {"200"},
    # 409 sin disponibilidad; 413 y 415, la entrada del libro (ADR 18; trazabilidad, 2026-12-17)
    (f"{SENTIDO}/vista-previa", "post"): {"200", "409", "413", "415", "422", "503"},
    (SENTIDO, "post"): {"201", "409", "413", "415", "422", "503"},
    (f"{SENTIDO}/{{sesion}}/avisos/{{aviso}}/decision", "post"): {"200", "404", "409", "422"},
}


def test_el_contrato_del_sentido():
    """T7 de la capacidad B (RF-236; ADR 18): las cuatro rutas y nada más (en particular, ninguna
    para el libro con un APU por hoja, que queda fuera del primer corte), sus estados, los campos
    de cada respuesta y los dos estados que una persona puede dar a un aviso."""
    esquema = json.loads(RUTA.read_text(encoding="utf-8"))
    rutas, componentes = esquema["paths"], esquema["components"]["schemas"]
    assert sorted(r for r in rutas if r.startswith(SENTIDO)) == sorted(
        r for r, _ in ESTADOS_MINIMOS_DEL_SENTIDO
    )
    for (ruta, metodo), minimos in ESTADOS_MINIMOS_DEL_SENTIDO.items():
        assert list(rutas[ruta]) == [metodo], ruta
        assert minimos <= set(rutas[ruta][metodo]["responses"]), (ruta, metodo)
    for ruta in (f"{SENTIDO}/vista-previa", SENTIDO):
        no_disponible = rutas[ruta]["post"]["responses"]["503"]
        assert no_disponible["content"]["application/json"]["schema"] == {
            "$ref": "#/components/schemas/SentidoNoDisponible"
        }
    campos = {
        "SentidoDisponible": {"disponible", "motivo", "envia_fuera_del_equipo", "permiso_empresa"},
        "SentidoNoDisponible": {"detalle", "categoria"},
        "VistaPreviaDeSentido": {
            "destino",
            "texto",
            "partidas",
            "costo_estimado",
            "tope_revision",  # E1 de la revisión de diseño de T10
        },
        "RevisionDeSentido": {
            "sesion",
            "revisor",
            "motivo_fin",
            "avisos",
            "rechazados",
            "repetidos",
            "descartados",
        },
        "AvisoDeSentido": {
            "id",
            "codigo",
            "tipo",
            "tipo_texto",
            "fila",
            "hoja",  # T10, D8 de la ficha: la hoja de la fila (la del presupuesto)
            "evidencia",
            "celdas",
            "estado",
        },
        "CeldaCitadaDeSentido": {"ref", "contenido"},
        "DecisionDeSentido": {"estado"},
        "DecisionDeSentidoRespuesta": {"id", "estado"},
    }
    for nombre, esperados in campos.items():
        assert set(componentes[nombre]["properties"]) == esperados, nombre
        assert set(componentes[nombre]["required"]) == esperados, nombre
    # B no ofrece «editada» (RF-239): la persona decide «aceptada» o «rechazada» y nada más
    assert componentes["DecisionDeSentido"]["properties"]["estado"]["enum"] == [
        "aceptada",
        "rechazada",
    ]
    assert componentes["AvisoDeSentido"]["properties"]["estado"]["enum"] == [
        "pendiente",
        "aceptada",
        "rechazada",
    ]
    # ninguna respuesta de B lleva lo gastado ni la tarifa (la vista previa sí da la cota previa)
    planos = json.dumps({n: componentes[n] for n in campos if n != "VistaPreviaDeSentido"})
    assert "costo" not in planos and "tarifa" not in planos
