"""De dónde viene una solicitud según su cabecera `Origin`: la regla de la API, en un solo lugar.

El navegador pone `Origin` en todo POST. La interfaz la sirve el mismo proceso, así que el `Origin`
propio es `http://<Host>` (el `Host` ya lo filtra `TrustedHostMiddleware`, `api.proteccion`). Una
página de otro sitio manda el suyo, o `null` si es opaca; un cliente que no es un navegador (una
integración, un script) no suele mandarlo.

La usan la puerta de las escrituras con sesión (`api.sesion_web`), las rutas de entrada y el cupo
de escrituras (`api.limites`). Vive aparte porque `api.limites` no puede importar `api.sesion_web`:
esta importa `api.proteccion`, que importa `api.limites`.
"""

from __future__ import annotations

from fastapi import Request


def origen_propio(request: Request) -> bool:
    """True si `Origin` es `http://<Host>` (sin distinguir mayúsculas). Falso si falta."""
    origen = request.headers.get("origin")
    anfitrion = request.headers.get("host")
    if not origen or not anfitrion:
        return False
    return origen.lower() == f"http://{anfitrion}".lower()


def origen_ajeno(request: Request) -> bool:
    """True si trae `Origin` y no es el propio (también `null`). Falso si falta."""
    return "origin" in request.headers and not origen_propio(request)
