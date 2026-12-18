"""La tanda de la corrida oficial (peldaño 3): lo que se sella antes de enviar nada y lo que se
comprueba cada día (diseño del peldaño 3, archivo b; F2).

- `Tanda` (congelada): los manifiestos de A y de B **sin grabaciones** (`manifiesto_de_a` y
  `manifiesto_de_b`: los bancos, las instrucciones, el adaptador, las herramientas, el modelo, la
  temperatura…), el commit de Sílice, las rutas de los dos bancos y las huellas SHA-256 crudas de
  cada archivo que dio Nicolaz al entregarlos.
- `sellar_tanda` se niega si un banco cae dentro del repositorio, si un índice no trae la marca del
  banco de evaluación, si una huella cruda no es la de Nicolaz, si sobra o falta un archivo, si el
  índice nombra un archivo que no está (`archivos_que_faltan`) o si el árbol de git tiene cambios
  sin commit. Escribe `tanda.json` con creación exclusiva: nunca lo sobrescribe.
- `tanda_actual` arma la tanda de ahora con lo que hay en el disco, y `diferencias` compara las dos
  campo por campo y nombra lo que cambió: el peldaño 3 no envía si algo cambió desde el sello.
- `claves_ajenas`: las grabaciones de la carpeta que no son de ninguna petición del plan.

No abre la red ni lee la clave. No imprime el contenido de ningún caso: solo nombres y huellas.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from collections.abc import Callable, Collection, Iterable, Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Final

from asistente.cotizaciones.casos_construidos import MARCA_DE_EVALUACION
from asistente.experimento.congelado import cambios_sin_commit
from asistente.proveedores.gemini import MODELO, RAZONAMIENTO, TEMPERATURA
from scripts.destinos import DentroDelRepositorio, destino_fuera_del_repo
from scripts.medicion_ia import BancoInvalido, leer_json
from scripts.medicion_ia.grabaciones import Grabacion
from scripts.medicion_ia.manifiesto import manifiesto_de_a, manifiesto_de_b

__all__ = [
    "K",
    "TANDA",
    "EstadoDeGit",
    "Tanda",
    "TandaNegada",
    "claves_ajenas",
    "diferencias",
    "estado_de_git",
    "exigir_carpeta_aparte",
    "exigir_sellos",
    "huellas_crudas",
    "leer_huellas",
    "leer_tanda",
    "sellar_tanda",
    "tanda_actual",
]

RAIZ: Final = Path(__file__).resolve().parents[2]
#: Las corridas por caso (propuesta A6 del protocolo): k = 3.
K: Final = 3
TANDA: Final = "tanda.json"
_HUELLA: Final = re.compile(r"^([0-9A-Fa-f]{64})\s+\*?(\S.*?)\s*$")
#: Un sello copiado del acta: al menos los 16 primeros caracteres del SHA-256 (S1).
_SELLO: Final = re.compile(r"[0-9A-Fa-f]{16,64}")
#: Lo que deja una carpeta que ya envió: no se vuelve a sellar (S1).
_RASTROS: Final = ("grabaciones.jsonl", "uno_por_uno.jsonl", "diario.jsonl")
_CAMPOS: Final = frozenset(
    {"commit", "banco_a", "banco_b", "huellas_a", "huellas_b", "manifiesto_a", "manifiesto_b"}
)
_CAPACIDADES: Final = (("a", "Lectura de cotizaciones"), ("b", "Revisión de sentido"))
#: Los campos del manifiesto, como los lee una persona. `sha256` y `sha256_banco` no se nombran:
#: salen de los demás (el sello global y la lista de `casos`).
_NOMBRES: Final = {
    "modelo": "el modelo",
    "razonamiento": "el nivel de razonamiento",
    "temperatura": "la temperatura",
    "sha256_indice": "el índice del banco",
    "sha256_clave": "la verdad del banco",
    "casos": "un caso del banco",
    "archivos_que_faltan": "los archivos que el índice nombra y no están",
    "sha256_linea_base": "la línea base",
    "sha256_instrucciones": "las instrucciones al modelo",
    "sha256_validador": "el validador",
    "sha256_grabaciones": "las grabaciones",
    "sha256_precios": "los precios de la IA",
    "sha256_herramientas": "las herramientas que recibe el modelo",
    "sha256_adaptador": "el adaptador",
}
_DERIVADOS: Final = frozenset({"sha256", "sha256_banco"})


class TandaNegada(ValueError):  # noqa: N818 (nombre de dominio)
    """La tanda no se sella o no se lee: el mensaje dice qué y dónde."""


@dataclass(frozen=True)
class EstadoDeGit:
    """El commit de Sílice y lo que `git status --porcelain` lista (vacío: árbol limpio)."""

    commit: str
    cambios: tuple[str, ...]


@dataclass(frozen=True)
class Tanda:
    """Lo sellado antes de la corrida oficial: una sola por carpeta."""

    commit: str
    banco_a: str
    banco_b: str
    huellas_a: Mapping[str, str]
    huellas_b: Mapping[str, str]
    manifiesto_a: Mapping[str, object]
    manifiesto_b: Mapping[str, object]

    def a_json(self) -> str:
        return json.dumps(asdict(self), indent=2, sort_keys=True, ensure_ascii=False) + "\n"

    @classmethod
    def de_json(cls, texto: str) -> Tanda:
        try:
            datos = json.loads(texto)
        except ValueError:
            raise TandaNegada(f"«{TANDA}» no es un JSON legible") from None
        if not isinstance(datos, dict) or set(datos) != _CAMPOS:
            raise TandaNegada(f"«{TANDA}» no tiene los campos de una tanda")
        textos = all(isinstance(datos[c], str) for c in ("commit", "banco_a", "banco_b"))
        mapas = all(isinstance(datos[c], dict) for c in _CAMPOS - {"commit", "banco_a", "banco_b"})
        if not (textos and mapas):
            raise TandaNegada(f"«{TANDA}» tiene un campo con un tipo que no es el suyo")
        return cls(**datos)


def estado_de_git(raiz: Path = RAIZ) -> EstadoDeGit:
    """El commit de `raiz` y sus cambios sin commit; `RuntimeError` si no es un repositorio."""
    try:
        salida = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=raiz, capture_output=True, text=True, check=True
        )
    except (OSError, subprocess.CalledProcessError) as error:
        raise RuntimeError(f"no se pudo leer el commit de git en {raiz}: {error}") from error
    return EstadoDeGit(salida.stdout.strip(), tuple(cambios_sin_commit(raiz)))


# --- las huellas crudas -------------------------------------------------------------------------


def huellas_crudas(carpeta: Path) -> dict[str, str]:
    """El SHA-256 de los bytes de cada archivo de `carpeta` (también en subcarpetas), por su ruta
    relativa con barras: la misma huella que da `sha256sum` o `Get-FileHash`."""
    raiz = Path(carpeta)
    return {
        ruta.relative_to(raiz).as_posix(): hashlib.sha256(ruta.read_bytes()).hexdigest()
        for ruta in sorted(raiz.rglob("*"))
        if ruta.is_file()
    }


def leer_huellas(ruta: Path) -> dict[str, str]:
    """La lista de huellas que entrega Nicolaz, una línea `huella  archivo` por archivo (la forma
    de `sha256sum`; también en mayúsculas o con `*` antes del nombre). Se saltan las líneas vacías
    y las que empiezan por `#`."""
    try:
        texto = Path(ruta).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        raise TandaNegada(
            f"no se pudo leer la lista de huellas «{Path(ruta).name}»: {error}"
        ) from None
    huellas: dict[str, str] = {}
    for numero, linea in enumerate(texto.splitlines(), start=1):
        if not linea.strip() or linea.lstrip().startswith("#"):
            continue
        partes = _HUELLA.match(linea.strip())
        if partes is None:
            raise TandaNegada(f"«{Path(ruta).name}», línea {numero}: no es «huella  archivo»")
        nombre = partes[2].replace("\\", "/")
        if nombre in huellas:
            raise TandaNegada(f"«{Path(ruta).name}» repite el archivo «{nombre}»")
        huellas[nombre] = partes[1].lower()
    return huellas


def _comparar_huellas(
    capacidad: str, esperadas: Mapping[str, str], en_el_disco: Mapping[str, str], distinta: str
) -> list[str]:
    """Lo que no cuadra entre las huellas `esperadas` y las del disco, archivo por archivo."""
    problemas = [f"{capacidad}: sobra «{n}»" for n in sorted(set(en_el_disco) - set(esperadas))]
    problemas += [f"{capacidad}: falta «{n}»" for n in sorted(set(esperadas) - set(en_el_disco))]
    problemas += [
        f"{capacidad}: «{n}» {distinta}"
        for n in sorted(set(esperadas) & set(en_el_disco))
        if esperadas[n] != en_el_disco[n]
    ]
    return problemas


# --- la tanda -----------------------------------------------------------------------------------


def tanda_actual(  # noqa: PLR0913 (los parámetros del manifiesto, para las pruebas)
    banco_a: Path,
    banco_b: Path,
    commit: str,
    *,
    raiz: Path = RAIZ,
    modelo: str = MODELO,
    razonamiento: str = RAZONAMIENTO,
    temperatura: float = TEMPERATURA,
) -> Tanda:
    """La tanda de ahora: los manifiestos y las huellas crudas con lo que hay en el disco;
    `TandaNegada` si falta un archivo que el índice nombra (la verdad o la clave)."""
    a, b = Path(banco_a).resolve(), Path(banco_b).resolve()
    try:
        manifiesto_a, manifiesto_b = (
            hacer(banco, None, modelo=modelo, razonamiento=razonamiento, temperatura=temperatura,
                  raiz=raiz)
            for hacer, banco in ((manifiesto_de_a, a), (manifiesto_de_b, b))
        )  # fmt: skip
    except FileNotFoundError as error:
        raise TandaNegada(f"falta «{Path(str(error.filename)).name}»") from None
    except BancoInvalido as error:
        raise TandaNegada(str(error)) from None
    return Tanda(
        commit=commit,
        banco_a=str(a),
        banco_b=str(b),
        huellas_a=huellas_crudas(a),
        huellas_b=huellas_crudas(b),
        manifiesto_a=manifiesto_a,
        manifiesto_b=manifiesto_b,
    )


def _exigir_bancos(banco_a: Path, banco_b: Path, raiz: Path) -> None:
    """Cada banco, fuera del repositorio y con la marca del banco de evaluación."""
    for (_, capacidad), banco in zip(_CAPACIDADES, (banco_a, banco_b), strict=True):
        try:
            destino_fuera_del_repo(Path(banco), raiz)
        except DentroDelRepositorio:
            raise TandaNegada(
                f"{capacidad}: el banco «{banco}» está dentro del repositorio; el de evaluación "
                "vive fuera (NORMAS §1)."
            ) from None
        try:
            marca = leer_json(Path(banco) / "indice.json").get("banco")
        except BancoInvalido as error:
            raise TandaNegada(f"{capacidad}: {error}") from None
        if marca != MARCA_DE_EVALUACION:
            raise TandaNegada(
                f"{capacidad}: el índice de «{banco}» no trae la marca del banco de evaluación "
                f"(«banco»: «{MARCA_DE_EVALUACION}»)."
            )


def sellar_tanda(  # noqa: PLR0913 (las dos carpetas y las dos listas de Nicolaz)
    carpeta: Path,
    banco_a: Path,
    banco_b: Path,
    huellas_a: Mapping[str, str],
    huellas_b: Mapping[str, str],
    *,
    git: EstadoDeGit,
    raiz: Path = RAIZ,
    ensayo: Callable[[Tanda], object] | None = None,
) -> Tanda:
    """Sella la tanda en `carpeta/tanda.json` o la niega (`TandaNegada`) sin escribir nada.
    `ensayo` recibe la tanda antes de escribirla (S5: el peldaño 3 arma con ella todo el plan, y
    lo que `correr` rechazaría no se sella)."""
    _exigir_carpeta_nueva(Path(carpeta))
    exigir_carpeta_aparte(Path(carpeta), (banco_a, banco_b))
    _exigir_bancos(banco_a, banco_b, raiz)
    problemas: list[str] = []
    for (_, capacidad), banco, de_nicolaz in zip(
        _CAPACIDADES, (banco_a, banco_b), (huellas_a, huellas_b), strict=True
    ):
        problemas += _comparar_huellas(
            capacidad, de_nicolaz, huellas_crudas(banco), "no tiene la huella que dio Nicolaz"
        )
    if problemas:
        raise TandaNegada("lo que no cuadra: " + " | ".join(problemas))
    tanda = tanda_actual(banco_a, banco_b, git.commit, raiz=raiz)
    problemas = _los_que_faltan(tanda)
    if git.cambios:
        problemas.append(f"Sílice tiene cambios sin commit: {'; '.join(git.cambios[:5])}")
    if problemas:
        raise TandaNegada("lo que no cuadra: " + " | ".join(problemas))
    if ensayo is not None:
        ensayo(tanda)
    _escribir(Path(carpeta), tanda)
    return tanda  # sus huellas del disco son, ya comprobadas, las de Nicolaz


def _exigir_carpeta_nueva(carpeta: Path) -> None:
    """Una carpeta ya sellada, o que ya envió algo, no se vuelve a sellar (S1)."""
    if (carpeta / TANDA).exists():
        raise TandaNegada(f"La tanda de «{carpeta}» ya está sellada: no se sobrescribe.")
    if rastros := [n for n in _RASTROS if (carpeta / n).exists()]:
        raise TandaNegada(
            f"«{carpeta}» ya envió peticiones ({', '.join(rastros)}): no se vuelve a sellar. "
            "Use una carpeta nueva y avise a Claude."
        )


def exigir_carpeta_aparte(carpeta: Path, bancos: Iterable[Path]) -> None:
    """La carpeta de la corrida y cada banco, uno fuera del otro (S5): lo que escribe la corrida
    cambiaría el banco, o el banco cambiaría la carpeta."""
    lugar = Path(carpeta).resolve()
    for banco in bancos:
        otro = Path(banco).resolve()
        if lugar.is_relative_to(otro) or otro.is_relative_to(lugar):
            raise TandaNegada(
                f"la carpeta de la corrida «{lugar}» y el banco «{otro}» están uno dentro del "
                "otro: elija para la corrida una carpeta aparte."
            )


def _los_que_faltan(tanda: Tanda) -> list[str]:
    """Los archivos que el índice de cada banco nombra y no están en el disco."""
    problemas = []
    for (_, capacidad), manifiesto in zip(
        _CAPACIDADES, (tanda.manifiesto_a, tanda.manifiesto_b), strict=True
    ):
        faltan = manifiesto.get("archivos_que_faltan")
        problemas += [
            f"{capacidad}: el índice nombra «{n}» y no está"
            for n in (faltan if isinstance(faltan, list) else [])
        ]
    return problemas


def exigir_sellos(tanda: Tanda, sello_a: str, sello_b: str) -> None:
    """Los sellos que Eugenio copia del acta (S1): cada uno, el principio (16 caracteres o más)
    del `sha256` de su manifiesto. Así una tanda reescrita en la carpeta, aunque sea coherente,
    no se corre."""
    for nombre, manifiesto, sello in (
        ("lectura de cotizaciones", tanda.manifiesto_a, sello_a),
        ("revisión de sentido", tanda.manifiesto_b, sello_b),
    ):
        if not _SELLO.fullmatch(sello):
            raise TandaNegada(
                f"el sello de la {nombre} no tiene la forma de un sello: copie del acta al menos "
                "16 letras y números."
            )
        if not str(manifiesto.get("sha256")).startswith(sello.lower()):
            raise TandaNegada(
                f"el sello de la {nombre} no es el del acta: esta carpeta no tiene la tanda "
                "sellada. No siga y avise a Claude."
            )


def _escribir(carpeta: Path, tanda: Tanda) -> None:
    carpeta.mkdir(parents=True, exist_ok=True)
    try:
        with (carpeta / TANDA).open("x", encoding="utf-8", newline="\n") as archivo:
            archivo.write(tanda.a_json())
    except FileExistsError:
        raise TandaNegada(f"La tanda de «{carpeta}» ya está sellada: no se sobrescribe.") from None


def leer_tanda(carpeta: Path) -> Tanda:
    """La tanda sellada en `carpeta`; `TandaNegada` si no hay o no se entiende."""
    ruta = Path(carpeta) / TANDA
    if not ruta.is_file():
        raise TandaNegada(
            f"En «{carpeta}» no hay una tanda sellada ({TANDA}): corra primero «sellar»."
        )
    return Tanda.de_json(ruta.read_text(encoding="utf-8"))


# --- lo que cambió desde el sello ---------------------------------------------------------------


def diferencias(tanda: Tanda, ahora: Tanda) -> list[str]:
    """Lo que cambió entre la tanda sellada y la de ahora, campo por campo; vacía si nada."""
    cambios: list[str] = []
    if tanda.commit != ahora.commit:
        cambios.append(
            f"el commit de Sílice (sellado {tanda.commit[:12]}, ahora {ahora.commit[:12]})"
        )
    antes, despues = asdict(tanda), asdict(ahora)
    for letra, capacidad in _CAPACIDADES:
        cambios += _comparar_huellas(
            capacidad, antes[f"huellas_{letra}"], despues[f"huellas_{letra}"], "cambió"
        )
        cambios += _del_manifiesto(
            capacidad, antes[f"manifiesto_{letra}"], despues[f"manifiesto_{letra}"]
        )
    return cambios


def _del_manifiesto(
    capacidad: str, antes: Mapping[str, object], despues: Mapping[str, object]
) -> list[str]:
    cambios = []
    for campo in sorted((set(antes) | set(despues)) - _DERIVADOS):
        uno, otro = antes.get(campo), despues.get(campo)
        if uno == otro:
            continue
        nombre = _NOMBRES.get(campo, campo)
        if isinstance(uno, Mapping) and isinstance(otro, Mapping):
            cuales = sorted(k for k in set(uno) | set(otro) if uno.get(k) != otro.get(k))
            nombre = f"{nombre} ({', '.join(cuales)})"
        cambios.append(f"{capacidad}: {nombre}")
    return cambios


def claves_ajenas(plan: Collection[str], grabaciones: Iterable[Grabacion]) -> list[str]:
    """Las claves grabadas que no son de ninguna petición del plan, sin repetir y en orden."""
    return sorted({g.clave for g in grabaciones} - set(plan))
