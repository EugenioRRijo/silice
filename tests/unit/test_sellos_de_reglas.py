"""Los archivos sellados por `reglas-congeladas-2026-12-24` no cambian (B2, ficha-b2 §6, R3).

La etiqueta `reglas-congeladas-2026-11-24` y el acta del 2026-11-25 (reestructuración del front)
dejaron intactos `core/`, las reglas, los umbrales, `aplicacion/causas_raiz.py`, el plan no
circular, la taxonomía de plantilla, `api/rutas/libros.py` y la Hoja. El re-congelado único con
acta del 2026-12-07 (`docs/bitacora/2026-12-07-recongelado-unico.md`) volvió a sellarlos tras la
deuda D-1, AUD-E5, las particiones y el carril del núcleo: la etiqueta nueva la pone el
orquestador después de la revisión. El re-sellado del núcleo del 2026-12-24 (carril NUC-E2, `core/`
en mypy estricto con expediente; acta `docs/bitacora/2026-12-24-resellado-nucleo-nuc-e2.md`) cambió
solo `HUELLA_DE_CORE` y pasó a la etiqueta `reglas-congeladas-2026-12-24`; las huellas de `SELLOS`
no cambian. Esta prueba compara la huella SHA-256 de cada uno (contenido con finales LF, como
`aplicacion/manifiesto_corrida.py`) con la que tiene en la etiqueta. Las huellas se fijan aquí para
no depender de que la etiqueta exista en el clon; si existe, otra
prueba comprueba que lo fijado es lo que la etiqueta dice.

Una regla solo cambia con un acta de re-congelado: ese día se actualizan estas huellas junto con
`tests/unit/test_manifiesto_corrida.py`.
"""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
ETIQUETA = "reglas-congeladas-2026-12-24"

#: Los de la etiqueta: las reglas (con los diez módulos de `adapters/hoja_empresa/reglas/`),
#: los umbrales, `causas_raiz.py`, el plan no circular, la taxonomía, `libros.py`, los catorce
#: módulos de `aplicacion/hoja/` y lo que calcula la cifra de detección. Qué commit explica cada
#: huella: el acta del 2026-12-07.
SELLOS: dict[str, str] = {
    "core/verification/reglas.py": (
        "e4fb1579d25e38dcdb3348a4f4b01fd253ca404dc5b24f0a5f0586341ba8f8c2"
    ),
    "adapters/hoja_empresa/reglas/__init__.py": (
        "c1ed2c2712042dc3b8762a112d9b83f7b6873b2488b2214bdefb53b7357c769e"
    ),
    "adapters/hoja_empresa/reglas/entrada.py": (
        "12937b42d60d5599d7c3f7d4eb181bcd14242cdfefe7809ca53d89d4d3a2e9ad"
    ),
    "adapters/hoja_empresa/reglas/l1.py": (
        "7806678cd770c242df86eee7a2c5d934e6fc9349aa5306dcbe317ae67b51b184"
    ),
    "adapters/hoja_empresa/reglas/l2.py": (
        "078a43e3bba9437794b2dce30318337d77e68faf77ee5aef07822c6d921383ec"
    ),
    "adapters/hoja_empresa/reglas/l3.py": (
        "367e35939c61facf16c15fccd501ce8ce09d385b2ab21bf2f13922489bc3e11a"
    ),
    "adapters/hoja_empresa/reglas/l5.py": (
        "63838ee1f498fdbf560b81e63cfcb92a96b75ac48bd591efb9b2b2099636fab7"
    ),
    "adapters/hoja_empresa/reglas/l6.py": (
        "1e1e72f6cd9005ec029cffa343ad3cad80c9a92e0a0d5f9a3562d9f6577d9f1b"
    ),
    "adapters/hoja_empresa/reglas/l7.py": (
        "447228cf3a4ef5d9765ab2e8574662c198c7b0561eced4505fd2d05eabec0332"
    ),
    "adapters/hoja_empresa/reglas/l8.py": (
        "9e9eb20b56d86a648a55e3b2da09afa4431ec515a2249eb66fbab4350784ec9e"
    ),
    "adapters/hoja_empresa/reglas/l9.py": (
        "263cfe8a1a4700fb805b015838ab520f3e614f35f3238a7f68b430a0f1c41039"
    ),
    "adapters/hoja_empresa/reglas_calculo.py": (
        "09cde1a44e828da48902462cf2361afd4de4a042851d8dcc31bea67f3dec40e4"
    ),
    "adapters/hoja_empresa/reglas_contexto.py": (
        "56c07382b62d6f74ed2f08b7583cd5a8fb12a953373f50b50085f3805708d24c"
    ),
    "adapters/hoja_empresa/umbrales.py": (
        "a8da53e3cf0138b9b97a6e411d888d9ca8db7576cd6f28d16f44f15addc4df9d"
    ),
    "adapters/vial/reglas.py": ("531eb72cbcef5718e1d72b4d1b5656e651263869c9ddb30c7dc47ff1264c6961"),
    "adapters/vial/constantes.py": (
        "ebb5c6e586cf63a617e417e158c04165f2d1d52154f4aaeb4005aa4c0fff512b"
    ),
    "aplicacion/causas_raiz.py": (
        "bb2a53a4d13c8cc6aff3a84cd9669974ac49e7f8e547411ef55b3722a5f0c9d6"
    ),
    "docs/planes/2026-11-23-plan-auditoria-no-circular.md": (
        "370fc28d4623d5981b4b91ae2eead8d734b5727944cb68e6bf6dd75a848af6b2"
    ),
    "docs/tesis/taxonomia_fallas_plantilla.toml": (
        "f622ad95952899445bb3230e81ad4659c728b7b4336188cc1c33d73c31217494"
    ),
    "api/rutas/libros.py": ("cc4b8513bc30d7e182eebdcfbe9f5257a4b755bd8a21bc85a126b32ecca80384"),
    "aplicacion/hoja/__init__.py": (
        "02a34b022c26e3e21aea1ab8585c942bb9f28bee8ee39c0f9301dfd9ada5d7ef"
    ),
    "aplicacion/hoja/cambios.py": (
        "49e94b00640a47a580109053b787ae9fadf92dbe949f3967195364f1363c4960"
    ),
    "aplicacion/hoja/elaborar.py": (
        "ceee63c930328bcfcc9eb94269bbfe9a0e77e0d30143e29f51b02d7725a1cb1e"
    ),
    "aplicacion/hoja/espacio.py": (
        "7eeebd173683bc774a9f66d219c17c4e7bd6e7680e416b69ee0bd3ac82d2282c"
    ),
    "aplicacion/hoja/estado.py": (
        "79b55fddb9d8f1b150d032dbc9650f696b2b08f0dc9a191c09b31c07956feec5"
    ),
    "aplicacion/hoja/exportar.py": (
        "648ea17ec9568a17a872ab8c9c24fdf914c939f8e9ca02ca0c01f1f0d1631b75"
    ),
    "aplicacion/hoja/guardado.py": (
        "78d39048fb737123e6b3c602e82f44a5dfc1ba3ce352e2981598b6bcf1651495"
    ),
    "aplicacion/hoja/items.py": (
        "71e57ece4dae7870d6d78607db153f73a98a7a070e8ba5876cd8e9d9472bd31c"
    ),
    "aplicacion/hoja/modelo.py": (
        "6b1dd9bc59c46f629f2b14febed3f40f2d51f97e6a24d5074e39b13eb87e81fa"
    ),
    "aplicacion/hoja/plan.py": ("ece6a21f49a05d66dfbd7c1ed093a7163ebbdad64f1b89503573e20761b29eb6"),
    "aplicacion/hoja/planos.py": (
        "36d1d82f2c77dd6ce3659b5a4d4a2c9d6b2f34456d5102ce68a3fd373a4f3a88"
    ),
    "aplicacion/hoja/precios.py": (
        "10c1fbec64c6b2526e0bbf4063e6f0fd3a5d7d9c7333dc5458bf72b6cfd6a5d3"
    ),
    "aplicacion/hoja/trabajo.py": (
        "78673519aef74d7e14f29b29c5a350ab27139219e7414a2ace53ba9e73fb8dff"
    ),
    "aplicacion/hoja/versiones.py": (
        "e3ccbb527441f4400ba1e4244b26ac30fc5ceff199ce8c923ad485596240a6c8"
    ),
    # Lo que calcula la cifra de detección (acta del 2026-12-07, «El cálculo de la cifra»): el
    # conteo, el modo oficial, el criterio de fracaso, el descuento de hallazgos previos, el
    # kappa por partida, la siembra de la taxonomía y el intervalo de Wilson.
    "asistente/experimento/metricas.py": (
        "b5e4956bd53713b6af7efe05c9b503c2925bafa10e63d8a916e603d72881f11e"
    ),
    "scripts/hallazgos_previos.py": (
        "63ba6308937243130a621b935ebf22a967b221f91aac4636a07ac06464e94a13"
    ),
    "scripts/inyector_fallas.py": (
        "953cf9fa892c0ef83f05cf9366948248ee61cac0eeaa37cc9685d546fe7d2f43"
    ),
    "scripts/medir_auditoria_libro.py": (
        "a121425a8404f3ac6beb7620d2cd3de8c57a52ae6c5e5ccff769e5df2dc45e25"
    ),
    "scripts/medir_inyeccion.py": (
        "881cddcccb4928d4e86b0ad86f541dc847d05634f0d9cc88d73b634339e73496"
    ),
    "scripts/medir_partidas.py": (
        "462600e0ee6ca3c02bfd1234a611d349ba759769733970404b9ec53699fe18d2"
    ),
}

#: Los 64 módulos de `core/` en la etiqueta: la huella de las líneas «ruta huella» ordenadas.
HUELLA_DE_CORE = "8e8b23747a27766c476417795e4a8122357b4bdaa3f503f82d059f10823330b2"
MODULOS_DE_CORE = 64


def _huella_lf(contenido: bytes) -> str:
    return hashlib.sha256(contenido.replace(b"\r\n", b"\n")).hexdigest()


def _huella_de_core(leer) -> tuple[int, str]:
    """`leer(ruta)` da el contenido de un archivo de `core/`; las rutas salen ordenadas."""
    rutas = sorted(p.relative_to(RAIZ).as_posix() for p in (RAIZ / "core").rglob("*.py"))
    lineas = [f"{ruta} {_huella_lf(leer(ruta))}" for ruta in rutas]
    return len(rutas), hashlib.sha256("\n".join(lineas).encode()).hexdigest()


def _git(*argumentos: str) -> bytes | None:
    try:
        return subprocess.run(
            ["git", *argumentos], cwd=RAIZ, capture_output=True, check=True, timeout=60
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return None


@pytest.mark.parametrize("ruta", sorted(SELLOS))
def test_cada_sellado_conserva_su_huella(ruta: str) -> None:
    assert _huella_lf((RAIZ / ruta).read_bytes()) == SELLOS[ruta]


def test_core_conserva_su_huella() -> None:
    cuenta, huella = _huella_de_core(lambda ruta: (RAIZ / ruta).read_bytes())
    assert (cuenta, huella) == (MODULOS_DE_CORE, HUELLA_DE_CORE)


def test_lo_fijado_aqui_es_lo_que_dice_la_etiqueta() -> None:
    """Con la etiqueta en el clon, cada huella fijada es la de su archivo en la etiqueta."""
    if _git("rev-parse", "--verify", "--quiet", f"{ETIQUETA}^{{commit}}") is None:
        return  # un clon sin etiquetas: las huellas fijadas arriba son la garantía
    for ruta, huella in SELLOS.items():
        contenido = _git("show", f"{ETIQUETA}:{ruta}")
        assert contenido is not None, ruta
        assert _huella_lf(contenido) == huella, ruta
    _, huella_core = _huella_de_core(lambda ruta: _git("show", f"{ETIQUETA}:{ruta}") or b"")
    # Un módulo nuevo en `core/` cambia la huella: también se detecta aquí.
    assert huella_core == HUELLA_DE_CORE


def test_la_huella_ignora_el_fin_de_linea() -> None:
    assert _huella_lf(b"a = 1\r\nb = 2\r\n") == _huella_lf(b"a = 1\nb = 2\n")


def test_una_linea_cambiada_cambia_la_huella() -> None:
    assert _huella_lf(b"UMBRAL = 0.05\n") != _huella_lf(b"UMBRAL = 0.06\n")
