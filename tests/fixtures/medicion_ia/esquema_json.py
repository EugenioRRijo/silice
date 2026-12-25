"""Un validador de JSON Schema mínimo, solo para el contrato de la grabación.

`jsonschema` no es una dependencia del proyecto, y el contrato (`grabacion.schema.json`) usa un
subconjunto chico del estándar: `type`, `required`, `properties`, `additionalProperties: false`,
`enum`, `pattern`, `minimum`, `minLength`, `maxLength`, `oneOf` y `not`. Cualquier otra palabra del
esquema que este validador no entienda lo hace fallar a voces (`NotImplementedError`) en lugar de
aceptar en silencio.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

RUTA_GRABACION = Path(__file__).with_name("grabacion.schema.json")
_DE_ANOTACION = {"$schema", "$id", "title", "description"}
_TIPOS: dict[str, type | tuple[type, ...]] = {
    "object": dict,
    "string": str,
    "integer": int,
    "array": list,
    "boolean": bool,
}


def esquema_de_grabacion() -> dict[str, Any]:
    return json.loads(RUTA_GRABACION.read_text(encoding="utf-8"))


def errores(instancia: object, esquema: Mapping[str, Any], donde: str = "$") -> list[str]:
    """Los incumplimientos de `instancia` frente a `esquema`, con su ruta; vacío si cumple."""
    encontrados: list[str] = []
    for palabra, valor in esquema.items():
        if palabra in _DE_ANOTACION:
            continue
        revisar = _REVISORES.get(palabra)
        if revisar is None:
            raise NotImplementedError(f"palabra del esquema sin soporte: {palabra}")
        encontrados += revisar(instancia, valor, donde, esquema)
    return encontrados


def cumple(instancia: object, esquema: Mapping[str, Any]) -> bool:
    return not errores(instancia, esquema)


def _tipo(instancia: object, tipo: str, donde: str, _: Mapping[str, Any]) -> list[str]:
    esperado = _TIPOS[tipo]
    # `bool` es un `int` en Python, pero no un entero de JSON.
    if isinstance(instancia, bool) and tipo != "boolean":
        return [f"{donde}: debe ser {tipo}"]
    return [] if isinstance(instancia, esperado) else [f"{donde}: debe ser {tipo}"]


def _requeridos(instancia: object, nombres: list[str], donde: str, _: Mapping[str, Any]):
    if not isinstance(instancia, dict):
        return []
    return [f"{donde}: falta «{n}»" for n in nombres if n not in instancia]


def _propiedades(instancia: object, props: Mapping[str, Any], donde: str, _: Mapping[str, Any]):
    if not isinstance(instancia, dict):
        return []
    return [
        e
        for nombre, sub in props.items()
        if nombre in instancia
        for e in errores(instancia[nombre], sub, f"{donde}.{nombre}")
    ]


def _adicionales(instancia: object, permitidas: bool, donde: str, esquema: Mapping[str, Any]):
    if permitidas or not isinstance(instancia, dict):
        return []
    conocidas = set(esquema.get("properties", {}))
    return [f"{donde}: «{n}» no está en el contrato" for n in instancia if n not in conocidas]


def _enum(instancia: object, validos: list[Any], donde: str, _: Mapping[str, Any]):
    return [] if instancia in validos else [f"{donde}: debe ser uno de {validos}"]


def _patron(instancia: object, patron: str, donde: str, _: Mapping[str, Any]):
    if not isinstance(instancia, str):
        return []
    return [] if re.search(patron, instancia) else [f"{donde}: no cumple {patron}"]


def _minimo(instancia: object, minimo: int, donde: str, _: Mapping[str, Any]):
    if isinstance(instancia, bool) or not isinstance(instancia, int):
        return []
    return [] if instancia >= minimo else [f"{donde}: debe ser al menos {minimo}"]


def _largo_minimo(instancia: object, minimo: int, donde: str, _: Mapping[str, Any]):
    if not isinstance(instancia, str):
        return []
    return [] if len(instancia) >= minimo else [f"{donde}: muy corto"]


def _largo_maximo(instancia: object, maximo: int, donde: str, _: Mapping[str, Any]):
    if not isinstance(instancia, str):
        return []
    return [] if len(instancia) <= maximo else [f"{donde}: muy largo"]


def _uno_de(instancia: object, opciones: list[Any], donde: str, _: Mapping[str, Any]):
    cumplen = sum(cumple(instancia, opcion) for opcion in opciones)
    return [] if cumplen == 1 else [f"{donde}: debe cumplir exactamente una opción ({cumplen})"]


def _no(instancia: object, sub: Mapping[str, Any], donde: str, _: Mapping[str, Any]):
    return [f"{donde}: no debe cumplir {dict(sub)}"] if cumple(instancia, sub) else []


_REVISORES: dict[str, Any] = {
    "type": _tipo,
    "required": _requeridos,
    "properties": _propiedades,
    "additionalProperties": _adicionales,
    "enum": _enum,
    "pattern": _patron,
    "minimum": _minimo,
    "minLength": _largo_minimo,
    "maxLength": _largo_maximo,
    "oneOf": _uno_de,
    "not": _no,
}
