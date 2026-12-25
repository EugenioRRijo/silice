"""La ruta de la medición con casos construidos (capacidad A, §3.13, nota del 2026-12-13; T11).

Con D2 = «No» (`envio.D2_VIGENTE`), `preparar_envio` niega todo envío a un proveedor que envía fuera
del equipo, también el de la medición con Gemini. La medición necesita una ruta propia que **solo**
acepte casos construidos, los ficticios del banco:

- `CasoConstruido` solo se construye con `cargar(ruta)`. Sin banco, el archivo tiene que estar en
  la carpeta de las fixtures de la medición. Con banco, tiene que estar en la carpeta del
  `BancoSellado` que fija la corrida, con su SHA-256 en el manifiesto sellado. Un archivo de otra
  carpeta, o con otra huella, no se carga.
- `BancoSellado` (T12, requisito 2 de la revisión de T11) solo se abre con `abrir(carpeta,
  manifiesto, sello)`. El sello viene de fuera del banco (lo da quien corre la medición, del acta
  del sello): el `sha256` del manifiesto tiene que ser el sello y la huella de su contenido, así
  quien cambie un caso y su huella dentro del banco no puede rehacerlo. El `indice.json` del banco
  tiene que ser el del manifiesto y traer la `semilla` de un banco generado o la marca del banco de
  evaluación (`"banco": "evaluacion"`, la que pone Nicolaz al armarlo).
- `preparar_envio_de_caso` salta **solo** la tabla de D2. Sigue negando un secreto, sigue
  reemplazando los nombres conocidos y sigue exigiendo que el proveedor lea adjuntos. El mensaje que
  devuelve es un `MensajeDeCaso`: lleva la marca de caso construido, que solo pone este módulo (su
  constructor pide la llave; `dataclasses.replace` la conserva).
- El adaptador real de Gemini (T12) rechaza en `turno` todo mensaje sin esa marca mientras D2 sea
  «No». Así una cotización de la empresa no sale aunque alguien llame al adaptador directamente.
- **La revisión de sentido (capacidad B, T10)** tiene su propia marca: `SentidoDeCaso`, que solo
  arma `preparar_sentido_de_caso` desde un `CasoConstruido` (con la vista saneada del producto y el
  texto exacto que recibe el modelo), y `PeticionDeSentido`, la petición de la corrida atada a él.
  Con D2 = «No», el adaptador y `ClienteUnoPorUno` rehacen con ella todo el cuerpo (el turno 1 es
  la vista del caso; el turno 2, la respuesta que Google ya dio con los resultados del revisor) y
  comparan.

**El producto no importa este módulo.** `api/`, `aplicacion/` y los `servicio*` del asistente no
pueden: lo vigila `tests/unit/test_arquitectura_casos_construidos.py`. El servicio de lectura
(`servicio.py`) recibe la preparación del envío como argumento y conserva el tipo del mensaje con
`dataclasses.replace`, así la marca llega al proveedor sin que el servicio conozca este módulo.
"""

from __future__ import annotations

import json
import re
import weakref
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final

from asistente.cotizaciones.entrada import formato_por_firma
from asistente.cotizaciones.envio import D2, EnvioNegado, NombresConocidos, _preparar_envio
from asistente.cotizaciones.huella import huella_de_caso, huella_de_texto, huella_del_manifiesto
from asistente.cotizaciones.servicio import Documento, Formato
from asistente.proveedores.base import Adjunto, Mensaje, ProveedorIA
from asistente.proveedores.trabajos import clave_de_peticion
from asistente.sentido.contrato import PartidaVista
from asistente.sentido.preparacion import RevisionNegada, preparar_vista
from asistente.sentido.revisor import TopesDeRevision, mensaje_de_la_vista

__all__ = [
    "CARPETAS_DE_FIXTURES",
    "MARCA_DE_EVALUACION",
    "BancoSellado",
    "CasoConstruido",
    "CasoInvalido",
    "MensajeDeCaso",
    "PeticionDeCaso",
    "PeticionDeSentido",
    "SentidoDeCaso",
    "es_mensaje_de_caso",
    "es_peticion_de_caso",
    "es_peticion_de_sentido",
    "es_sentido_de_caso",
    "huella_comprobada",
    "preparar_envio_de_caso",
    "preparar_sentido_de_caso",
]

_RAIZ: Final = Path(__file__).resolve().parents[2]
#: Las carpetas del repositorio donde viven los casos construidos de desarrollo: las grabaciones y
#: los contratos de la medición, y el banco ficticio de cotizaciones.
CARPETAS_DE_FIXTURES: Final = (
    _RAIZ / "tests" / "fixtures" / "medicion_ia",
    _RAIZ / "tests" / "fixtures" / "cotizaciones",
)
_LLAVE: Final = object()
#: La marca del `indice.json` del banco de evaluación, que Nicolaz arma a mano (sin semilla).
MARCA_DE_EVALUACION: Final = "evaluacion"
_SHA256: Final = re.compile(r"[0-9a-f]{64}")
_ADJUNTOS: Final = {
    ".pdf": (Formato.PDF, "application/pdf"),
    ".png": (Formato.PNG, "image/png"),
    ".jpg": (Formato.JPEG, "image/jpeg"),
    ".jpeg": (Formato.JPEG, "image/jpeg"),
}


class _Congelado:
    """Un objeto que no se deja cambiar después de armarse (revisión de seguridad de T10, G1): su
    `__init__` asigna con `object.__setattr__` y después toda asignación o borrado es
    `AttributeError`. La guarda de Gemini no se fía de esto sola: rehace lo que envía (G2)."""

    __slots__ = ()

    def __setattr__(self, nombre: str, valor: object) -> None:
        raise AttributeError(f"{type(self).__name__} no se cambia: «{nombre}» es de solo lectura")

    def __delattr__(self, nombre: str) -> None:
        raise AttributeError(f"{type(self).__name__} no se cambia: «{nombre}» es de solo lectura")


def _fijar(objeto: object, **campos: object) -> None:
    for nombre, valor in campos.items():
        object.__setattr__(objeto, nombre, valor)


class CasoInvalido(ValueError):  # noqa: N818 (nombre de dominio)
    """El archivo no es un caso construido que se pueda cargar (o no se puede leer como tal)."""


def _dentro_de(archivo: Path, carpeta: Path) -> str | None:
    """La ruta de `archivo` relativa a `carpeta`, con barras, o `None` si no está dentro."""
    try:
        return archivo.relative_to(carpeta.resolve()).as_posix()
    except ValueError:
        return None


class BancoSellado:
    """La carpeta de un banco de casos construidos, abierta con su manifiesto sellado."""

    __slots__ = ("carpeta", "huellas")

    carpeta: Path
    huellas: Mapping[str, str]

    def __init__(self, carpeta: Path, huellas: Mapping[str, str], *, _llave: object = None) -> None:
        if _llave is not _LLAVE:
            raise TypeError(
                "un BancoSellado se abre con BancoSellado.abrir(carpeta, manifiesto, sello)"
            )
        self.carpeta = carpeta
        self.huellas = huellas

    @classmethod
    def abrir(cls, carpeta: Path, manifiesto: Mapping[str, object], sello: str) -> BancoSellado:
        """El banco de `carpeta` con las huellas de `manifiesto`, o `CasoInvalido`.

        `sello` viene de fuera del banco: tiene que ser el `sha256` del manifiesto y la huella de
        su contenido. El `indice.json` tiene que ser el del manifiesto y traer la semilla de un
        banco generado o la marca del banco de evaluación."""
        if not isinstance(sello, str) or not _SHA256.fullmatch(sello):
            raise CasoInvalido("el sello del manifiesto no es un SHA-256 en minúsculas")
        contenido = {k: v for k, v in manifiesto.items() if k != "sha256"}
        if manifiesto.get("sha256") != sello or huella_del_manifiesto(contenido) != sello:
            raise CasoInvalido("el manifiesto no es el sellado")
        raiz = Path(carpeta).resolve()
        indice = raiz / "indice.json"
        if not indice.is_file():
            raise CasoInvalido(f"el banco «{raiz.name}» no tiene índice (indice.json)")
        crudo = indice.read_bytes()
        if huella_de_texto(crudo) != manifiesto.get("sha256_indice"):
            raise CasoInvalido("el índice del banco no es el del manifiesto sellado")
        _exigir_origen(crudo)
        huellas = manifiesto.get("casos")
        if not isinstance(huellas, Mapping) or not all(
            isinstance(r, str) and isinstance(h, str) for r, h in huellas.items()
        ):
            raise CasoInvalido("el manifiesto no trae las huellas de sus casos")
        return cls(raiz, dict(huellas), _llave=_LLAVE)


def _exigir_origen(indice: bytes) -> None:
    """El índice dice de dónde salió el banco: la `semilla` entera de un banco generado o la marca
    del banco de evaluación."""
    try:
        datos = json.loads(indice.decode("utf-8"))
    except ValueError:
        raise CasoInvalido("el índice del banco no es JSON") from None
    if not isinstance(datos, dict):
        raise CasoInvalido("el índice del banco no es un objeto")
    semilla = datos.get("semilla")
    generado = isinstance(semilla, int) and not isinstance(semilla, bool)
    if not generado and datos.get("banco") != MARCA_DE_EVALUACION:
        raise CasoInvalido(
            "el índice del banco no trae la semilla de un banco generado ni la marca del banco "
            f"de evaluación («banco»: «{MARCA_DE_EVALUACION}»)"
        )


class CasoConstruido(_Congelado):
    """Un archivo del banco ficticio, leído de una carpeta permitida y con su huella comprobada.
    No se deja cambiar (G1)."""

    __slots__ = ("__weakref__", "datos", "ruta", "sha256")

    ruta: Path
    datos: bytes
    sha256: str

    def __init__(self, ruta: Path, datos: bytes, sha256: str, *, _llave: object = None) -> None:
        if _llave is not _LLAVE:
            raise TypeError("un CasoConstruido se carga con CasoConstruido.cargar(ruta)")
        _fijar(self, ruta=ruta, datos=datos, sha256=sha256)

    @classmethod
    def cargar(cls, ruta: Path, *, banco: BancoSellado | None = None) -> CasoConstruido:
        """El caso de `ruta`, o `CasoInvalido` si no se puede cargar.

        Con `banco` (el que fija la corrida), el archivo tiene que estar en su carpeta y con su
        huella del manifiesto sellado. Sin banco, en las carpetas de las fixtures."""
        archivo = Path(ruta).resolve()
        if not archivo.is_file():
            raise CasoInvalido(f"«{ruta}» no es un archivo")
        carpetas = CARPETAS_DE_FIXTURES if banco is None else (banco.carpeta,)
        relativa = next((r for c in carpetas if (r := _dentro_de(archivo, c)) is not None), None)
        if relativa is None:
            raise CasoInvalido(f"«{archivo.name}» está fuera de las carpetas de casos construidos")
        datos = archivo.read_bytes()
        huella = huella_de_caso(datos, archivo.suffix)
        if banco is not None:
            if relativa not in banco.huellas:
                raise CasoInvalido(f"«{relativa}» no tiene su huella en el manifiesto sellado")
            if banco.huellas[relativa] != huella:
                raise CasoInvalido(f"«{relativa}» tiene otra huella que la del manifiesto")
        caso = cls(archivo, datos, huella, _llave=_LLAVE)
        _HUELLAS[caso] = (huella, archivo.suffix)
        return caso

    def documento(self) -> Documento:
        """El documento que lee la medición: texto en UTF-8 (`.txt`) o un adjunto (PDF o imagen)."""
        sufijo = self.ruta.suffix.lower()
        if sufijo == ".txt":
            try:
                return Documento.de_texto(self.datos.decode("utf-8"))
            except UnicodeDecodeError:
                raise CasoInvalido(f"«{self.ruta.name}» no está en UTF-8") from None
        if sufijo in _ADJUNTOS:
            return Documento(self._formato_del_adjunto(sufijo), self.datos)
        raise CasoInvalido(f"«{self.ruta.name}»: la extensión «{sufijo}» no es de una cotización")

    def adjuntos(self) -> tuple[Adjunto, ...]:
        """El archivo como adjunto si no es texto propio; si no, ninguno."""
        sufijo = self.ruta.suffix.lower()
        if sufijo not in _ADJUNTOS:
            return ()
        self._formato_del_adjunto(sufijo)
        return (Adjunto(_ADJUNTOS[sufijo][1], self.datos),)  # type: ignore[arg-type]

    def _formato_del_adjunto(self, sufijo: str) -> Formato:
        """El formato de la extensión, si la firma de los bytes lo confirma (B1 de la revisión de
        seguridad de F9): el tipo del adjunto sale de la extensión, y la cota lo cuenta por él."""
        formato = _ADJUNTOS[sufijo][0]
        if formato_por_firma(self.datos) is not formato:
            raise CasoInvalido(f"«{self.ruta.name}»: los bytes no son de un «{sufijo}»")
        return formato


#: La huella que `cargar` comprobó de cada caso contra el banco sellado o las fixtures, con el
#: sufijo con que se calculó (revisión de seguridad de T10, G7). Vive aquí y no en el objeto: si
#: alguien cambia por debajo los `datos` y la `sha256` de un caso, la guarda compara contra esta.
_HUELLAS: Final[weakref.WeakKeyDictionary[CasoConstruido, tuple[str, str]]] = (
    weakref.WeakKeyDictionary()
)


def huella_comprobada(caso: object) -> tuple[str, str] | None:
    """(huella, sufijo) que `cargar` comprobó para `caso`; `None` si no lo cargó `cargar`."""
    if type(caso) is not CasoConstruido:
        return None
    return _HUELLAS.get(caso)


@dataclass(frozen=True, slots=True)
class MensajeDeCaso(Mensaje):
    """Un `Mensaje` que salió de un caso construido: la marca que el adaptador de Gemini exige.

    Solo `preparar_envio_de_caso` lo construye: sin la llave del módulo, `TypeError`. Quien la
    exige pregunta con `es_mensaje_de_caso`, que tampoco acepta uno armado con `object.__new__`
    ni una subclase (revisión de seguridad de T12, H3), y no se serializa con `pickle` (ni se
    copia con `copy`): un mensaje marcado no sale de su proceso.

    **`dataclasses.replace` conserva la marca, por diseño:** el servicio delimita el texto con él
    (`armar_pedido`). Quien tiene un mensaje marcado puede cambiarle el texto; la barrera contra
    eso es que el producto no importa este módulo (lo vigila
    `tests/unit/test_arquitectura_casos_construidos.py`) y que, con D2 = «No», el adaptador de
    Gemini solo envía las instrucciones y la herramienta de la lectura."""

    _llave: object = field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        if self._llave is not _LLAVE:
            raise TypeError("un MensajeDeCaso lo construye solo preparar_envio_de_caso")

    def __reduce__(self) -> tuple[object, ...]:
        raise TypeError("un MensajeDeCaso no se serializa ni se copia")


def es_mensaje_de_caso(mensaje: object) -> bool:
    """Si `mensaje` lo armó `preparar_envio_de_caso` (o `replace` de uno que sí): su tipo es
    exactamente `MensajeDeCaso` y lleva la llave del módulo."""
    return type(mensaje) is MensajeDeCaso and getattr(mensaje, "_llave", None) is _LLAVE


class PeticionDeCaso(_Congelado):
    """Una petición de la corrida armada con mensajes de casos construidos (revisión de seguridad
    de T12, H2). Tiene lo que el conductor lee de una `Peticion` (`clave`, `r`, `cuerpo`,
    `fichas` y `tope_salida`) más sus `mensajes`, para que `ClienteUnoPorUno` compruebe, con D2 =
    «No», que el cuerpo es el que arma `peticion_gemini` con ellos. Se arma con `de`."""

    __slots__ = ("_llave", "clave", "cuerpo", "fichas", "mensajes", "r", "tope_salida")

    clave: str
    r: int
    cuerpo: Mapping[str, object]
    fichas: int
    tope_salida: int
    mensajes: tuple[MensajeDeCaso, ...]

    def __init__(  # noqa: PLR0913 (los campos de la petición)
        self,
        clave: str,
        r: int,
        cuerpo: Mapping[str, object],
        fichas: int,
        tope_salida: int,
        mensajes: tuple[MensajeDeCaso, ...],
        *,
        _llave: object = None,
    ) -> None:
        if _llave is not _LLAVE:
            raise TypeError("una PeticionDeCaso se arma con PeticionDeCaso.de(...)")
        _fijar(
            self,
            _llave=_llave,
            clave=clave,
            r=r,
            cuerpo=cuerpo,
            fichas=fichas,
            tope_salida=tope_salida,
            mensajes=mensajes,
        )

    @classmethod
    def de(
        cls,
        cuerpo: Mapping[str, object],
        r: int,
        *,
        mensajes: Sequence[Mensaje],
        fichas: int,
        tope_salida: int,
    ) -> PeticionDeCaso:
        """La petición de `cuerpo` en la repetición `r`; `TypeError` si algún mensaje no es de un
        caso construido. El cuerpo no se comprueba aquí: lo rehace el cliente que envía."""
        if not mensajes or not all(es_mensaje_de_caso(m) for m in mensajes):
            raise TypeError("una PeticionDeCaso lleva solo mensajes de casos construidos")
        marcados = tuple(m for m in mensajes if isinstance(m, MensajeDeCaso))
        return cls(
            clave_de_peticion(cuerpo, r), r, cuerpo, fichas, tope_salida, marcados, _llave=_LLAVE
        )

    def __reduce__(self) -> tuple[object, ...]:
        raise TypeError("una PeticionDeCaso no se serializa ni se copia")


def es_peticion_de_caso(peticion: object) -> bool:
    """Si `peticion` la armó `PeticionDeCaso.de` (no `object.__new__` ni una subclase)."""
    return type(peticion) is PeticionDeCaso and getattr(peticion, "_llave", None) is _LLAVE


def preparar_envio_de_caso(
    caso: CasoConstruido, proveedor: ProveedorIA, nombres: NombresConocidos
) -> MensajeDeCaso | EnvioNegado:
    """El mensaje de `caso` para `proveedor`, saltando SOLO la tabla de D2.

    Sigue negando un secreto, reemplazando los nombres conocidos y exigiendo que el proveedor lea
    adjuntos. El texto que devuelve es el que ve el modelo y el que valida `validar_lectura`."""
    documento = caso.documento()
    preparado = _preparar_envio(
        documento.texto or "", caso.adjuntos() if documento.texto is None else (), proveedor,
        nombres, d2=D2.SI,
    )  # fmt: skip
    if isinstance(preparado, EnvioNegado):
        return preparado
    return MensajeDeCaso(
        preparado.rol,
        preparado.texto,
        preparado.llamadas,
        preparado.resultados,
        preparado.crudo,
        preparado.adjuntos,
        _llave=_LLAVE,
    )


# --- la revisión de sentido de un caso construido (capacidad B, T10) -----------------------------


class SentidoDeCaso(_Congelado):
    """La revisión de sentido de un caso construido: el caso, su vista saneada (la del producto),
    el texto exacto que recibe el modelo (`mensaje_de_la_vista`) y los nombres y topes con que se
    armó. Solo `preparar_sentido_de_caso` la construye; no se cambia, no se serializa ni se copia.
    La guarda de Gemini no usa su vista ni su texto: los rehace del caso (G1)."""

    __slots__ = ("_llave", "caso", "nombres", "texto", "topes", "vista")

    caso: CasoConstruido
    vista: tuple[PartidaVista, ...]
    texto: str
    topes: TopesDeRevision
    nombres: NombresConocidos

    def __init__(
        self,
        caso: CasoConstruido,
        vista: tuple[PartidaVista, ...],
        texto: str,
        topes: TopesDeRevision,
        nombres: NombresConocidos,
        *,
        _llave: object = None,
    ) -> None:
        if _llave is not _LLAVE:
            raise TypeError("un SentidoDeCaso lo arma solo preparar_sentido_de_caso")
        _fijar(
            self, _llave=_llave, caso=caso, vista=vista, texto=texto, topes=topes, nombres=nombres
        )

    def __reduce__(self) -> tuple[object, ...]:
        raise TypeError("un SentidoDeCaso no se serializa ni se copia")


def es_sentido_de_caso(sentido: object) -> bool:
    """Si `sentido` lo armó `preparar_sentido_de_caso` (no `object.__new__` ni una subclase)."""
    return type(sentido) is SentidoDeCaso and getattr(sentido, "_llave", None) is _LLAVE


def preparar_sentido_de_caso(
    caso: CasoConstruido,
    *,
    nombres: NombresConocidos | None = None,
    topes: TopesDeRevision | None = None,
) -> SentidoDeCaso | RevisionNegada:
    """La revisión de sentido de `caso` con la misma vista que el producto (`preparar_vista`: la
    lectura, el tope de partidas y la vista saneada, H13), o por qué no se revisa. Salta SOLO la
    disponibilidad (D2 y el permiso de la empresa), como `preparar_envio_de_caso` salta solo D2.
    Otra cosa que un `CasoConstruido` es `TypeError` antes de leer nada."""
    if type(caso) is not CasoConstruido or getattr(caso, "ruta", None) is None:
        raise TypeError(
            "la medición de B solo revisa casos construidos (D2 = «No»): cargue cada libro con "
            "CasoConstruido.cargar"
        )
    topes = topes or TopesDeRevision()
    nombres = nombres or NombresConocidos()
    vista = preparar_vista(caso.datos, caso.ruta.name, topes, nombres)
    if isinstance(vista, RevisionNegada):
        return vista
    return SentidoDeCaso(caso, vista, mensaje_de_la_vista(vista), topes, nombres, _llave=_LLAVE)


class PeticionDeSentido(_Congelado):
    """Una petición de la corrida de B atada al `SentidoDeCaso` de su libro: lo que el conductor lee
    de una `Peticion` (`clave`, `r`, `cuerpo`, `fichas` y `tope_salida`), sus `mensajes` y el
    `sentido`, para que `ClienteUnoPorUno` rehaga con D2 = «No» el cuerpo entero. Se arma con
    `de`."""

    __slots__ = ("_llave", "clave", "cuerpo", "fichas", "mensajes", "r", "sentido", "tope_salida")

    clave: str
    r: int
    cuerpo: Mapping[str, object]
    fichas: int
    tope_salida: int
    mensajes: tuple[Mensaje, ...]
    sentido: SentidoDeCaso

    def __init__(  # noqa: PLR0913 (los campos de la petición)
        self,
        clave: str,
        r: int,
        cuerpo: Mapping[str, object],
        fichas: int,
        tope_salida: int,
        mensajes: tuple[Mensaje, ...],
        sentido: SentidoDeCaso,
        *,
        _llave: object = None,
    ) -> None:
        if _llave is not _LLAVE:
            raise TypeError("una PeticionDeSentido se arma con PeticionDeSentido.de(...)")
        _fijar(
            self,
            _llave=_llave,
            clave=clave,
            r=r,
            cuerpo=cuerpo,
            fichas=fichas,
            tope_salida=tope_salida,
            mensajes=mensajes,
            sentido=sentido,
        )

    @classmethod
    def de(
        cls,
        cuerpo: Mapping[str, object],
        r: int,
        *,
        sentido: SentidoDeCaso,
        mensajes: Sequence[Mensaje],
        fichas: int,
        tope_salida: int,
    ) -> PeticionDeSentido:
        """La petición de `cuerpo` en la repetición `r`; `TypeError` si `sentido` no es el de un
        caso construido. El cuerpo no se comprueba aquí: lo rehace el cliente que envía."""
        if not es_sentido_de_caso(sentido):
            raise TypeError("una PeticionDeSentido va atada al sentido de un caso construido")
        return cls(
            clave_de_peticion(cuerpo, r),
            r,
            cuerpo,
            fichas,
            tope_salida,
            tuple(mensajes),
            sentido,
            _llave=_LLAVE,
        )

    def __reduce__(self) -> tuple[object, ...]:
        raise TypeError("una PeticionDeSentido no se serializa ni se copia")


def es_peticion_de_sentido(peticion: object) -> bool:
    """Si `peticion` la armó `PeticionDeSentido.de` (no `object.__new__` ni una subclase)."""
    return type(peticion) is PeticionDeSentido and getattr(peticion, "_llave", None) is _LLAVE
