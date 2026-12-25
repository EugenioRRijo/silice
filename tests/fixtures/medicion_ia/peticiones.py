"""Lo que la medición inyecta en las pruebas, en lugar de lo de T12 (diseño de la corrida, §6).

- `cuerpo_de_mentira`: el constructor del cuerpo de la petición. En T12 es `peticion_gemini`; aquí
  es un diccionario con todo lo que cambia la respuesta (el modelo, la temperatura, el sistema, los
  mensajes con sus adjuntos y las herramientas), para que la clave dependa de todo ello.
- `lector_de_mentira`: lo que vuelve una respuesta cruda en un `Turno`. En T12 es
  `turno_de_respuesta`; aquí la respuesta cruda tiene la misma forma que los guiones de
  `tests/fixtures/asistente/grabaciones/` (`turno_de_json`).
- `respuesta_de_lineas`: una respuesta cruda de mentira con las líneas que se le indiquen.
"""

from __future__ import annotations

import base64
from collections.abc import Mapping, Sequence

from asistente.proveedores.base import EsquemaHerramienta, Mensaje, Turno
from asistente.proveedores.guionado import turno_de_json

MODELO = "modelo-de-mentira"
TEMPERATURA = 0
RAZONAMIENTO = "low"


def cuerpo_de_mentira(
    sistema: str, mensajes: Sequence[Mensaje], herramientas: Sequence[EsquemaHerramienta]
) -> dict[str, object]:
    return {
        "modelo": MODELO,
        "temperatura": TEMPERATURA,
        "razonamiento": RAZONAMIENTO,
        "sistema": sistema,
        "mensajes": [
            {
                "rol": m.rol,
                "texto": m.texto,
                "adjuntos": [
                    {"tipo": a.tipo, "datos": base64.b64encode(a.datos).decode("ascii")}
                    for a in m.adjuntos
                ],
            }
            for m in mensajes
        ],
        "herramientas": [{"nombre": h.nombre, "esquema": dict(h.esquema)} for h in herramientas],
    }


def lector_de_mentira(cruda: Mapping[str, object]) -> Turno:
    return turno_de_json(cruda)


def respuesta_de_lineas(
    lineas: Sequence[Mapping[str, object]],
    *,
    entrada: int = 900,
    salida: int = 700,
    fin: str = "herramientas",
    ilegibles: Sequence[Mapping[str, object]] = (),
) -> dict[str, object]:
    """La respuesta cruda de una lectura que devuelve `lineas` (cada una, con sus 12 campos)."""
    argumentos = {
        "transcripcion": None,
        "lineas": [dict(x) for x in lineas],
        "ilegibles": [dict(x) for x in ilegibles],
    }
    return {
        "texto": "",
        "llamadas": [{"id": "c1", "nombre": "leer_cotizacion", "argumentos": argumentos}],
        "fin": fin,
        "uso": {"entrada": entrada, "salida": salida},
        "modelo": MODELO,
    }
