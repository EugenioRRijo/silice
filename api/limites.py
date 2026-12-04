"""La regla de `seguridad.limites` traducida a HTTP: de qué equipo y de qué ruta es una solicitud, y
el 429 con `Retry-After` cuando hay que esperar (R6, H10).

`limitar_escrituras` es la dependencia de toda la aplicación (`api/main.py`): corre antes que la
clave o la sesión de cada ruta, así que también frena a quien llama sin cuenta. Las rutas de
contraseña (acceso, primer administrador, canje del código y clave de firma) miran
`limites.FALLOS` antes de verificar y suman con `registrar_fallo` cada intento errado.
"""

from __future__ import annotations

import math
from datetime import datetime

from fastapi import HTTPException, Request

from seguridad import limites

MENSAJE_ESCRITURAS = (
    "Demasiadas solicitudes desde este equipo. Espere unos segundos y vuelva a probar."
)
METODOS_QUE_ESCRIBEN = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def ip_de(request: Request) -> str:
    """La IP del par TCP; `X-Forwarded-For` no se mira (no hay proxy y la escribe quien llama)."""
    return request.client.host if request.client else ""


def ruta_de(request: Request) -> str:
    """La plantilla de la ruta (`/presupuestos/{codigo}/descartar`), o la dirección si no hay."""
    ruta = request.scope.get("route")
    return getattr(ruta, "path", None) or request.url.path


def demasiadas(espera: float, mensaje: str) -> HTTPException:
    """El 429 con `Retry-After` en segundos enteros, redondeado hacia arriba y nunca menos de 1."""
    return HTTPException(
        status_code=429, detail=mensaje, headers={"Retry-After": str(max(1, math.ceil(espera)))}
    )


def exigir_sin_espera(
    request: Request, limite: limites.Limite, ahora: datetime, mensaje: str
) -> None:
    """429 si el equipo debe esperar en esta ruta; no suma nada."""
    espera = limite.espera(ip_de(request), ruta_de(request), ahora)
    if espera:
        raise demasiadas(espera, mensaje)


def registrar_fallo(request: Request, ahora: datetime) -> None:
    """Un fallo de contraseña o de código del equipo en esta ruta (`limites.FALLOS`)."""
    limites.FALLOS.registrar(ip_de(request), ruta_de(request), ahora)


def limitar_escrituras(request: Request) -> None:
    """Dependencia de toda la aplicación: cada solicitud que escribe toma un lugar del tope de su
    equipo en su ruta; sin lugar, 429."""
    if request.method not in METODOS_QUE_ESCRIBEN:
        return
    espera = limites.ESCRITURAS.tomar(ip_de(request), ruta_de(request), datetime.now())
    if espera:
        raise demasiadas(espera, MENSAJE_ESCRITURAS)
