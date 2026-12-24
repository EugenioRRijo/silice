"""El esquema JSON que Gemini sí sirve (peldaño 1, 2026-12-21 y 2026-12-23).

Gemini rechaza con 400 «The specified schema produces a constraint that has too many states for
serving» un esquema con topes de largo y de cantidad, rangos y formas (peldaño 1b). Sin ellos, el
modelo pierde lo que decían: en el peldaño 1c escribió la fecha como en el documento («18/11/26») y
no con la forma de su `pattern` (AAAA-MM-DD). Aquí cada tope deja de ser una restricción y pasa,
escrito, al final de la `description` del mismo subesquema: el modelo lo lee y la gramática que
Google arma no crece. Sílice los sigue exigiendo al validar la respuesta con Pydantic
(`asistente/cotizaciones/validacion.py`, `asistente/sentido/validacion.py`).

Puro y sin dependencias: lo usa `asistente/proveedores/gemini.py` para la salida estructurada de A y
para las funciones de B.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

#: Cada tope que Gemini no sirve y cómo se escribe en la descripción, en el orden en que se escribe.
_COMO_SE_ESCRIBE: Final[tuple[tuple[str, str], ...]] = (
    ("minLength", "largo mínimo {}"),
    ("maxLength", "largo máximo {}"),
    ("minItems", "cantidad mínima {}"),
    ("maxItems", "cantidad máxima {}"),
    ("minimum", "valor mínimo {}"),
    ("exclusiveMinimum", "mayor que {}"),
    ("maximum", "valor máximo {}"),
    ("exclusiveMaximum", "menor que {}"),
    ("multipleOf", "múltiplo de {}"),
    ("pattern", "la expresión regular {}"),
    ("format", "el formato {}"),
)
TOPES_QUE_GEMINI_NO_SIRVE: Final = frozenset(clave for clave, _ in _COMO_SE_ESCRIBE)
#: Las palabras cuyo valor es un mapa de nombres a subesquemas: sus claves son nombres, no palabras.
_MAPAS_DE_ESQUEMAS: Final = frozenset({"properties", "$defs"})


def esquema_para_gemini(esquema: Any) -> Any:
    """Una copia del esquema sin `TOPES_QUE_GEMINI_NO_SIRVE` en ninguno de sus subesquemas, con los
    topes de cada uno escritos al final de su `description` («Debe cumplir: largo máximo 30; la
    expresión regular ^a$.»).

    Los nombres de propiedad no se tocan (una propiedad puede llamarse `maximum`). Pura: el esquema
    recibido queda como estaba."""
    if isinstance(esquema, list):
        return [esquema_para_gemini(n) for n in esquema]
    if not isinstance(esquema, Mapping):
        return esquema
    copia: dict[str, Any] = {}
    for clave, valor in esquema.items():
        if clave in TOPES_QUE_GEMINI_NO_SIRVE:
            continue
        if clave in _MAPAS_DE_ESQUEMAS and isinstance(valor, Mapping):
            copia[clave] = {nombre: esquema_para_gemini(sub) for nombre, sub in valor.items()}
        else:
            copia[clave] = esquema_para_gemini(valor)
    topes = [texto.format(esquema[clave]) for clave, texto in _COMO_SE_ESCRIBE if clave in esquema]
    if topes:
        aviso = "Debe cumplir: " + "; ".join(topes) + "."
        previa = copia.get("description")
        copia["description"] = f"{previa} {aviso}" if isinstance(previa, str) and previa else aviso
    return copia
