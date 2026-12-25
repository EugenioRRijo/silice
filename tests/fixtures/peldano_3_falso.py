"""Lo falso de las pruebas del peldaño 3 (la corrida oficial): Google, el reloj, el almacén de
claves, git, y las órdenes de `peldano_3.main` como las escribe Eugenio.

Nada abre la red: `Google` es el `abrir` de `TransporteHTTP` y contesta como Gemini a la lectura de
cotizaciones (A) y a la revisión de sentido (B). `ACTAS` guarda los sellos que imprime `sellar`
(lo que Claude anota en el acta y Eugenio copia en cada orden).
"""

from __future__ import annotations

import io
import json
import urllib.error
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from asistente.proveedores.gemini import MODELO
from scripts.medicion_ia import peldano_3
from scripts.medicion_ia.banco_sentido import cargar_banco, generar_banco
from scripts.medicion_ia.grabaciones import GRATIS
from scripts.medicion_ia.tanda import TANDA, EstadoDeGit
from tests.fixtures.tanda_de_evaluacion import (
    banco_a_de_evaluacion,
    banco_b_de_evaluacion,
    escribir_huellas,
)

RAIZ = Path(__file__).resolve().parents[2]
GIT = EstadoDeGit("c" * 40, ())
DIA = 24 * 60 * 60.0
#: Ficticia, con la forma de una clave de Google. La cola «QZXW» no aparece en ningún otro texto.
CLAVE = "AIzaFICTICIA-de-prueba_0123456789abcdeQZXW"
#: El 9 de enero de 2027 a mediodía (hora del equipo): el primer día de la corrida.
INICIO = datetime(2027, 1, 9, 12, 0).timestamp()
LECTURA = {
    "transcripcion": None,
    "lineas": [],
    "ilegibles": [],
}


class Reloj:
    def __init__(self, inicio: float = INICIO) -> None:
        self.ahora = inicio

    def __call__(self) -> float:
        return self.ahora

    def esperar(self, segundos: float) -> None:
        self.ahora += max(segundos, 0.0)


def respuesta_a(lectura: Mapping[str, Any] = LECTURA) -> dict[str, Any]:
    return {
        "candidates": [
            {
                "content": {"role": "model", "parts": [{"text": json.dumps(lectura)}]},
                "finishReason": "STOP",
            }
        ],
        "usageMetadata": {"promptTokenCount": 1500, "candidatesTokenCount": 120},
        "modelVersion": MODELO,
    }


def respuesta_b(*llamadas: tuple[str, Mapping[str, Any]]) -> dict[str, Any]:
    partes: list[dict[str, Any]] = [
        {"functionCall": {"name": n, "args": dict(a), "id": f"c-{i}"}}
        for i, (n, a) in enumerate(llamadas, start=1)
    ]
    partes[0]["thoughtSignature"] = "ZmlybWE="
    return {
        "candidates": [{"content": {"role": "model", "parts": partes}, "finishReason": "STOP"}],
        "usageMetadata": {"promptTokenCount": 1000, "candidatesTokenCount": 200},
        "modelVersion": MODELO,
    }


def http(codigo: int, cuerpo: Mapping[str, Any] | None = None) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(
        "https://x.invalido/", codigo, "error", None,  # type: ignore[arg-type]
        io.BytesIO(json.dumps(cuerpo or {"error": {"code": codigo}}).encode()),
    )  # fmt: skip


class Google:
    """El `abrir` de `TransporteHTTP`, falso. A la lectura (A) contesta una lectura vacía; a la
    revisión (B), con `turno_2`, un aviso con una celda inventada en el turno 1 (el revisor pide
    el turno 2) y `terminar_revision` en el turno 2; sin él, `terminar_revision` de una vez.
    `plan` dice qué pasa en la llamada n (desde 1). Cada llamada tarda `tarda` segundos, salvo la
    llamada n de `tardanzas`, que tarda lo suyo (también la que falla: un corte a los 300 s).

    Una petición sin cuerpo es la comprobación de la conexión: queda en `comprobaciones` (no en
    `pedidos`) y contesta un 404, o falla sin conexión si `hay_red` es falso."""

    def __init__(  # noqa: PLR0913 (lo que cada prueba cambia de Google)
        self, reloj: Reloj, plan: Mapping[int, Any] | None = None, *, fila: int = 0,
        turno_2: bool = False, tarda: float = 2.5, tardanzas: Mapping[int, float] | None = None,
        hay_red: bool = True,
    ) -> None:  # fmt: skip
        self.reloj = reloj
        self.plan = dict(plan or {})
        self.fila = fila
        self.turno_2 = turno_2
        self.tarda = tarda
        self.tardanzas = dict(tardanzas or {})
        self.pedidos: list[tuple[str, int]] = []  # (capacidad, turno)
        self.cuerpos: list[str] = []  # el JSON de cada petición, tal como salió
        self.hay_red = hay_red
        self.comprobaciones: list[Any] = []

    def __call__(self, pedido: Any, *, timeout: float) -> io.BytesIO:
        if pedido.data is None:
            self.comprobaciones.append(pedido)
            raise http(404) if self.hay_red else urllib.error.URLError("sin red")
        self.cuerpos.append(pedido.data.decode("utf-8"))
        cuerpo = json.loads(pedido.data)
        capacidad = "B" if "tools" in cuerpo else "A"
        turno = 1 + sum(1 for c in cuerpo["contents"] if c.get("role") == "model")
        self.pedidos.append((capacidad, turno))
        self.reloj.ahora += self.tardanzas.get(len(self.pedidos), self.tarda)
        resultado = self.plan.get(len(self.pedidos))
        if isinstance(resultado, BaseException):
            raise resultado
        return io.BytesIO(json.dumps(resultado or self._contesta(capacidad, turno)).encode())

    def _contesta(self, capacidad: str, turno: int) -> dict[str, Any]:
        if capacidad == "A":
            return respuesta_a()
        terminar = ("terminar_revision", {})
        if self.turno_2 and turno == 1:
            inventado = {"fila": self.fila, "tipo": "unidad_incorrecta",
                         "evidencia": "otra unidad", "celdas": ["PRESUPUESTO!Z999"]}  # fmt: skip
            return respuesta_b(("avisar_sentido", inventado))
        return respuesta_b(terminar)

    def de(self, capacidad: str) -> list[tuple[str, int]]:
        return [p for p in self.pedidos if p[0] == capacidad]


class Almacen:
    def __init__(self) -> None:
        self.datos: dict[tuple[str, str], str] = {("silice-ia", GRATIS): CLAVE}

    def get_password(self, servicio: str, usuario: str) -> str | None:
        return self.datos.get((servicio, usuario))

    def set_password(self, servicio: str, usuario: str, clave: str) -> None:
        self.datos[(servicio, usuario)] = clave

    def delete_password(self, servicio: str, usuario: str) -> None:
        self.datos.pop((servicio, usuario), None)


def banco_b_generado(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Un banco de B generado (1 libro, un error de cada tipo), para la fixture `generado`."""
    carpeta = tmp_path_factory.mktemp("banco_b_peldano_3") / "banco"
    generar_banco(carpeta, libros=1, por_tipo=1)
    return carpeta


#: Los sellos que imprimió `sellar` para cada carpeta: los del acta (S1).
ACTAS: dict[Path, tuple[str, str]] = {}


def bancos(tmp_path: Path, generado: Path, cotizaciones: int) -> tuple[Path, Path]:
    a = banco_a_de_evaluacion(tmp_path / "nicolaz" / "cotizaciones", cotizaciones=cotizaciones)
    b = banco_b_de_evaluacion(generado, tmp_path / "nicolaz" / "sentido")
    return a, b


def sellar(tmp_path: Path, generado: Path, *, cotizaciones: int = 1, **extra: Any) -> Path:
    """Sella una tanda de prueba en `tmp_path/corrida` y anota sus sellos en `ACTAS`."""
    a, b = bancos(tmp_path, generado, cotizaciones)
    carpeta = tmp_path / "corrida"
    codigo = peldano_3.main(
        [
            "sellar", "--carpeta", str(carpeta), "--banco-a", str(a), "--banco-b", str(b),
            "--huellas-a", str(escribir_huellas(a, tmp_path / "huellas-a.txt")),
            "--huellas-b", str(escribir_huellas(b, tmp_path / "huellas-b.txt")),
        ],
        git=lambda: GIT, entorno={}, **extra,
    )  # fmt: skip
    assert codigo == 0
    tanda = json.loads((carpeta / TANDA).read_text(encoding="utf-8"))
    ACTAS[carpeta] = (tanda["manifiesto_a"]["sha256"][:16], tanda["manifiesto_b"]["sha256"][:16])
    return carpeta


def orden(
    orden: str, carpeta: Path, reloj: Reloj, google: Google | None = None, **extra: Any
) -> int:
    """`orden` (estado, correr o medir) como la escribe Eugenio: con los sellos del acta."""
    sello_a, sello_b = extra.pop("sellos", ACTAS.get(carpeta, ("0" * 16, "0" * 16)))
    return peldano_3.main(
        [orden, "--carpeta", str(carpeta), "--sello-a", sello_a, "--sello-b", sello_b],
        almacen=extra.pop("almacen", Almacen()),
        abrir=google or Google(reloj),
        reloj=reloj,
        esperar=reloj.esperar,
        git=extra.pop("git", lambda: GIT),
        entorno=extra.pop("entorno", {}),
        registro=extra.pop("registro", carpeta.parent / "registro-de-envios.txt"),
        raiz_repo=extra.pop("raiz_repo", peldano_3.RAIZ),
    )


def fila_de(generado: Path) -> int:
    return cargar_banco(generado).libros["LIB-01"][0].fila


def archivos(carpeta: Path) -> str:
    return "".join(
        a.read_bytes().decode("utf-8", errors="replace") for a in carpeta.rglob("*") if a.is_file()
    )


def sin_la_clave(texto: str) -> None:
    assert CLAVE not in texto
    assert "QZXW" not in texto
