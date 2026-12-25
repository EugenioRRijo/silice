"""Una entrega de mentira de los bancos de evaluación: los tres archivos que pide la carta del
2026-12-12 a quien los arma (`catalogos.xlsx`, `banco_A.zip` y `banco_B.zip`).

Todo es INVENTADO aquí: los proveedores, los insumos, los montos y las obras. Los encabezados y la
fila de ejemplo de las claves son los de la hoja de plantillas de esa carta. Una prueba toma la
entrega correcta (`entrega_correcta`), le cambia una cosa (una celda de una clave, un archivo) y la
escribe en una carpeta con `Entrega.escribir`. Los libros base (`Entrega.bases`) no los manda quien
siembra: ya están en el equipo de quien recibe.

`Mesa` da las órdenes de `recibir_bancos` sobre una entrega, y comprueba siempre lo que no puede
pasar nunca: que la salida diga algo del contenido de las claves (las reglas del ciego,
`Entrega.contenido`) o que traiga un carácter que la consola de Windows no escribe.
"""

from __future__ import annotations

import hashlib
import io
import re
import zipfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from functools import cache
from pathlib import Path
from typing import Any

import openpyxl
import pytest
from PIL import Image

from adapters.hoja_empresa.lector import leer_libro
from asistente.sentido import preparacion
from scripts.medicion_ia import banco_sentido, recibir_bancos
from tests.fixtures.libros_empresa import APUS_LIMPIOS, ApuSint, Siembra, con, construir_libro

ENCABEZADO_A = (
    "cotizacion_id", "formato", "linea", "insumo", "unidad", "precio", "moneda", "tasa_declarada",
    "fecha", "validez_dias", "proveedor", "iva_incluido", "flete_aparte", "ilegible", "notas",
)  # fmt: skip
ENCABEZADO_B = (
    "libro", "fila_presupuesto", "celdas", "tipo", "valor_original", "valor_sembrado",
    "par (solo duplicadas)", "notas",
)  # fmt: skip
ENCABEZADO_DEL_CATALOGO_B = (
    "Tipo (nombre corto)", "Definición (con tus palabras)", "Ejemplo inventado",
    "Cómo lo siembras en el libro", "Notas",
)  # fmt: skip

#: La fila de ejemplo que trae cada clave en la plantilla, tal como la exporta Google Sheets.
EJEMPLO_A = dict(zip(ENCABEZADO_A, (
    "A-001", "texto", 1.0, "Cemento gris tipo I (saco 42,5 kg)", "saco", "12,50", "USD", "BCV",
    "2026-12-20", 5.0, "Ferretería Inventada El Ejemplo", "no", None, None, "EJEMPLO: borrar",
), strict=True))  # fmt: skip
EJEMPLO_B = dict(zip(ENCABEZADO_B, (
    "B-L1", 12.0, "APU 12!C8", "Rendimiento fuera de rango", "0,25", "2,50", None,
    "EJEMPLO: borrar",
), strict=True))  # fmt: skip

FALTA_COMPONENTE = "Falta un componente obligatorio"
RENDIMIENTO = "Rendimiento fuera de rango"
UNIDAD = "Unidad que no corresponde a la descripción"
DUPLICADA = "Partida duplicada con otra redacción"
CUATRO_TIPOS = (FALTA_COMPONENTE, RENDIMIENTO, UNIDAD, DUPLICADA)


def excel(
    hojas: Mapping[str, Sequence[Sequence[Any]]], formatos: Mapping[str, str] | None = None
) -> bytes:
    """Un `.xlsx` con esas hojas, cada una una lista de filas; `formatos`, el de los números de
    cada columna, por su encabezado."""
    libro = openpyxl.Workbook()
    libro.remove(libro.active)
    for nombre, filas in hojas.items():
        hoja = libro.create_sheet(nombre)
        for fila in filas:
            hoja.append(list(fila))
        for columna in hoja.iter_cols():
            if formato := (formatos or {}).get(columna[0].value):
                for celda in columna:
                    celda.number_format = formato
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def tabla(encabezado: Sequence[str], filas: Sequence[Mapping[str, Any]]) -> list[list[Any]]:
    """El encabezado y las filas, en el orden de las columnas."""
    return [list(encabezado), *([fila.get(c) for c in encabezado] for fila in filas)]


def pdf(*lineas: str, cifrado: Any = None) -> bytes:
    """Un PDF con capa de texto, de una página; con `cifrado`, el de `reportlab.lib.pdfencrypt`."""
    from reportlab.pdfgen import canvas

    salida = io.BytesIO()
    lienzo = canvas.Canvas(salida, invariant=1, encrypt=cifrado)
    for numero, linea in enumerate(lineas):
        lienzo.drawString(60, 740 - 18 * numero, linea)
    lienzo.showPage()
    lienzo.save()
    return salida.getvalue()


def pdf_escaneado(imagen: bytes) -> bytes:
    """Un PDF sin texto con una imagen en su página; una JPG queda dentro con todos sus bytes."""
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas

    salida = io.BytesIO()
    lienzo = canvas.Canvas(salida, invariant=1)
    lienzo.drawImage(ImageReader(io.BytesIO(imagen)), 60, 400, 300, 225)
    lienzo.showPage()
    lienzo.save()
    return salida.getvalue()


def foto(formato: str = "JPEG", *, gps: Mapping[int, Any] | None = None, ancho: int = 64) -> bytes:
    """Una imagen en blanco; con `gps`, los datos del satélite en su EXIF (por su número)."""
    exif = Image.Exif()
    exif.get_ifd(0x8825).update(gps or {})
    salida = io.BytesIO()
    Image.new("RGB", (ancho, 48), "white").save(salida, formato, exif=exif.tobytes())
    return salida.getvalue()


@dataclass
class Entrega:
    """Lo que hay en los tres archivos, para cambiarlo antes de escribirlo."""

    cotizaciones: dict[str, bytes]
    clave_a: list[dict[str, Any]]
    libros: dict[str, bytes]
    clave_b: list[dict[str, Any]]
    #: Los tipos del Catálogo B, cada uno con su definición.
    catalogo: dict[str, str]
    #: Las hojas de cada `.xlsx`; vacío, la clave sola con el nombre de la plantilla.
    hojas_a: dict[str, list[list[Any]]] = field(default_factory=dict)
    hojas_b: dict[str, list[list[Any]]] = field(default_factory=dict)
    #: Otros archivos de cada `.zip`, con la ruta que llevan dentro.
    otros_a: dict[str, bytes] = field(default_factory=dict)
    otros_b: dict[str, bytes] = field(default_factory=dict)
    #: El formato de los números de la clave A, por columna.
    formatos_a: dict[str, str] = field(default_factory=dict)
    #: Los libros sin errores de los que salieron los de `libros`.
    bases: dict[str, bytes] = field(default_factory=dict)

    def plantilla(self) -> dict[str, list[list[Any]]]:
        """La hoja de plantillas entera, como se exporta: los catálogos y las dos claves."""
        return {
            "Léeme": [["Plantillas de los bancos de evaluación"]],
            "Catálogo A": [["N.º", "Variación", "Notas"], [1.0, "Moneda con «$»", None]],
            "Catálogo B": [list(ENCABEZADO_DEL_CATALOGO_B), *map(list, self.catalogo.items())],
            "Clave A": tabla(ENCABEZADO_A, self.clave_a),
            "Clave B": tabla(ENCABEZADO_B, self.clave_b),
            "Sello": [["Archivo", "Huella SHA-256"]],
        }

    def escribir(self, carpeta: Path) -> Path:
        carpeta.mkdir(parents=True, exist_ok=True)
        (carpeta / "catalogos.xlsx").write_bytes(excel(self.plantilla()))
        clave_a = excel(
            self.hojas_a or {"Clave A": tabla(ENCABEZADO_A, self.clave_a)}, self.formatos_a
        )
        clave_b = excel(self.hojas_b or {"Clave B": tabla(ENCABEZADO_B, self.clave_b)})
        _comprimir(
            carpeta / "banco_A.zip", {**self.cotizaciones, "clave A.xlsx": clave_a, **self.otros_a}
        )
        _comprimir(
            carpeta / "banco_B.zip", {**self.libros, "clave B.xlsx": clave_b, **self.otros_b}
        )
        return carpeta

    def contenido(self) -> set[str]:
        """Lo que ninguna salida puede decir: los textos de las dos claves y sus cifras."""
        columnas = {"insumo", "precio", "proveedor", "fecha", "tasa_declarada", "celdas",
                    "valor_original", "valor_sembrado"}  # fmt: skip
        textos = {
            str(fila[c])
            for fila in (*self.clave_a, *self.clave_b)
            for c in columnas & set(fila)
            if fila[c] is not None and len(str(fila[c])) > 3
        }
        return textos | (set(self.catalogo) - set(CUATRO_TIPOS))


def _comprimir(ruta: Path, archivos: Mapping[str, bytes]) -> None:
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as comprimido:
        for nombre, datos in archivos.items():
            comprimido.writestr(nombre, datos)


# --- la entrega correcta (chica: cuatro cotizaciones y dos libros) --------------------------------


def _linea(id_: str, formato: str, linea: int, insumo: str, precio: str | None, **resto: Any):
    base = dict.fromkeys(ENCABEZADO_A)
    return {**base, "cotizacion_id": id_, "formato": formato, "linea": linea, "insumo": insumo,
            "precio": precio, **resto}  # fmt: skip


_DE_LA_PRIMERA = {
    "moneda": "USD", "tasa_declarada": "BCV", "fecha": "2026-12-18", "validez_dias": 5,
    "proveedor": "Ferretería Zorzal", "iva_incluido": "no",
}  # fmt: skip
_DEL_PDF = {
    "unidad": "m3", "moneda": "USD", "tasa_declarada": "38,25", "proveedor": "Agregados Cunaviche",
}  # fmt: skip

_COTIZACIONES = {
    "A-001.txt": (
        "18/12/2026, 9:05 a. m. - Ferretería Zorzal: Buenos días, le paso los precios\n"
        "18/12/2026, 9:06 a. m. - Ferretería Zorzal: Cemento Quillón $ 12,50 el saco\n"
        "18/12/2026, 9:06 a. m. - Ferretería Zorzal: Arena Perlada $ 1.234,50 el m3\n"
        "18/12/2026, 9:07 a. m. - Ferretería Zorzal: a tasa BCV, más IVA, válido por 5 días\n"
    ),
    "A-002.txt": (
        "Cabillas Turpial\n"
        "Cabilla Corrugada Nube Bs.S 456,75 el kg\n"
        "Alambre Dulce Lindero: precio a convenir\n"
    ),
}
_CLAVE_A = (
    _linea("A-001", "texto", 1, "Cemento Quillón", "12,50", unidad="saco", **_DE_LA_PRIMERA),
    _linea("A-001", "texto", 2, "Arena Perlada", "1234,50", unidad="m3", **_DE_LA_PRIMERA),
    _linea("A-002", "texto", 1, "Cabilla Corrugada Nube", "456,75", unidad="kg", moneda="Bs",
           proveedor="Cabillas Turpial"),
    _linea("A-002", "texto", 2, "Alambre Dulce Lindero", None, proveedor="Cabillas Turpial",
           ilegible="sí"),
    _linea("A-041", "pdf", 1, "Piedra Ojo de Agua", "37,80", **_DEL_PDF),
    _linea("A-041", "pdf", 2, "Granzón Lindero", "28,15", **_DEL_PDF),
    _linea("A-051", "imagen", 1, "Brocal Guayacán", "19,75", unidad="ml", moneda="USD"),
    _linea("A-051", "imagen", 2, "Tubo Caño Claro", "145,60", unidad="ml", moneda="USD"),
)  # fmt: skip

#: Cada libro tiene tres partidas, en las filas 5, 6 y 7 del PRESUPUESTO, con su hoja APU-01 a 03.
_SIN_CEMENTO = con(APUS_LIMPIOS[0], materiales=(("MT-02", Decimal("0.05")),))
_COMO_LA_SEGUNDA = con(
    APUS_LIMPIOS[1], numero=3, codigo="E.321.000.009",
    descripcion="Cerramiento con bloques de barro cocido",
)  # fmt: skip
_CLAVE_B = (
    {"libro": "B-L1", "fila_presupuesto": 5, "celdas": "APU-01!F19", "tipo": RENDIMIENTO,
     "valor_original": "10", "valor_sembrado": "9876,5"},
    {"libro": "B-L1", "fila_presupuesto": 6, "celdas": "PRESUPUESTO!E6", "tipo": UNIDAD,
     "valor_original": "m2 de pared", "valor_sembrado": "m3 de pared"},
    {"libro": "B-L2", "fila_presupuesto": 5, "celdas": "APU-01!A10, APU-01!E10",
     "tipo": FALTA_COMPONENTE, "valor_original": "Cemento gris tipo I", "valor_sembrado": None},
    {"libro": "B-L2", "fila_presupuesto": 7, "celdas": "PRESUPUESTO!D7", "tipo": DUPLICADA,
     "valor_original": "Demolición de friso", "valor_sembrado": "Cerramiento con bloques",
     "par (solo duplicadas)": 6},
)  # fmt: skip


@cache
def libro_base() -> bytes:
    """Las tres partidas sin ningún error."""
    return construir_libro().datos


@cache
def libro_1() -> bytes:
    """`B-L1`: el rendimiento de la fila 5 y la unidad de la fila 6, sembrados."""
    return construir_libro(
        (con(APUS_LIMPIOS[0], rendimiento=Decimal("9876.5")), con(APUS_LIMPIOS[1], unidad="m3"),
         APUS_LIMPIOS[2]),
    ).datos  # fmt: skip


@cache
def libro_2() -> bytes:
    """`B-L2`: la fila 5 sin su cemento y la fila 7, que es el trabajo de la fila 6."""
    return construir_libro((_SIN_CEMENTO, APUS_LIMPIOS[1], _COMO_LA_SEGUNDA)).datos


def entrega_correcta() -> Entrega:
    """Cuatro cotizaciones (dos en texto, una en PDF y una en imagen; siete líneas y una ilegible) y
    dos libros de tres partidas con cuatro errores, uno de cada tipo."""
    return Entrega(
        cotizaciones={
            **{nombre: texto.encode("utf-8") for nombre, texto in _COTIZACIONES.items()},
            "A-041.pdf": pdf("Agregados Cunaviche", "Piedra Ojo de Agua | m3 | 37,80",
                             "Granzón Lindero | m3 | 28,15", "Moneda: USD, tasa 38,25"),
            "A-051.jpg": foto(),
        },
        clave_a=[dict(fila) for fila in _CLAVE_A],
        libros={"B-L1.xlsx": libro_1(), "B-L2.xlsx": libro_2()},
        clave_b=[dict(fila) for fila in _CLAVE_B],
        catalogo={tipo: "Una definición inventada" for tipo in CUATRO_TIPOS},
        bases={"BASE-L1.xlsx": libro_base(), "BASE-L2.xlsx": libro_base()},
    )  # fmt: skip


# --- la entrega del tamaño que pide la carta ------------------------------------------------------


def entrega_completa() -> Entrega:
    """Lo que pide la carta, justo: 60 cotizaciones de 2 a 6 líneas (40 en texto, 10 en PDF y 10 en
    imagen) y 7 libros de 9 partidas con 30 errores, 6 del tipo que menos tiene."""
    entrega = Entrega({}, [], {}, [], {tipo: "Una definición inventada" for tipo in CUATRO_TIPOS})
    for i in range(60):
        _agregar_cotizacion(entrega, i)
    sanas = [
        con(APUS_LIMPIOS[k % 3], numero=k + 1, codigo=f"E.000.000.{k + 1:03d}",
            descripcion=f"{APUS_LIMPIOS[k % 3].descripcion} en el tramo {k + 1}")
        for k in range(9)
    ]  # fmt: skip
    libros = [list(sanas) for _ in range(7)]
    reparto = [FALTA_COMPONENTE] * 6 + [RENDIMIENTO] * 8 + [UNIDAD] * 8 + [DUPLICADA] * 8
    for n, tipo in enumerate(reparto):
        k, partidas = n // 7, libros[n % 7]
        partidas[k] = _con_error(tipo, sanas, k)
        entrega.clave_b.append({
            "libro": f"B-L{n % 7 + 1}", "fila_presupuesto": 5 + k, "tipo": tipo,
            "celdas": f"APU-{k + 1:02d}!A2", "valor_original": f"lo que decía {n}",
            "valor_sembrado": f"lo que dice {n}",
            "par (solo duplicadas)": 5 + k + 4 if tipo == DUPLICADA else None,
        })  # fmt: skip
    for n, partidas in enumerate(libros, start=1):
        obra = Siembra(obra=f"Obra inventada {n}")
        entrega.libros[f"B-L{n}.xlsx"] = construir_libro(tuple(partidas), obra).datos
        entrega.bases[f"BASE-L{n}.xlsx"] = construir_libro(tuple(sanas), obra).datos
    return entrega


def _agregar_cotizacion(entrega: Entrega, i: int) -> None:
    id_, proveedor = f"A-{i + 1:03d}", f"Suministros Araguaney {i + 1}"
    formato = "texto" if i < 40 else "pdf" if i < 50 else "imagen"
    dice = [proveedor, "18/12/2026"]
    for n in range(1, 3 + i % 5):
        insumo, precio = f"Material {n} del lote {i + 1}", f"{i + 1},{n:02d}"
        dice.append(f"{insumo}: $ {precio} el saco")
        entrega.clave_a.append(
            _linea(id_, formato, n, insumo, precio, unidad="saco", moneda="USD",
                   fecha="2026-12-18", proveedor=proveedor)
        )  # fmt: skip
    if formato == "texto":
        entrega.cotizaciones[f"{id_}.txt"] = "\n".join(dice).encode("utf-8")
    elif formato == "pdf":
        entrega.cotizaciones[f"{id_}.pdf"] = pdf(*dice)
    else:
        entrega.cotizaciones[f"{id_}.jpg"] = foto(ancho=64 + i)


def _con_error(tipo: str, sanas: Sequence[ApuSint], k: int) -> ApuSint:
    """La partida `k` con un error; la duplicada es el trabajo de la que está cuatro más abajo."""
    suya = sanas[k]
    if tipo == FALTA_COMPONENTE:
        return con(suya, materiales=suya.materiales[1:])
    if tipo == RENDIMIENTO:
        return con(suya, rendimiento=suya.rendimiento * 100)
    if tipo == UNIDAD:
        return con(suya, unidad="kg")
    return con(sanas[k + 4], numero=k + 1, codigo=suya.codigo, descripcion=f"Otra redacción {k}")


# --- las órdenes sobre una entrega ----------------------------------------------------------------

LOS_TRES = ("catalogos.xlsx", "banco_A.zip", "banco_B.zip")


def huella(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


@dataclass(frozen=True)
class Resultado:
    """Con qué salió la orden y lo que dijo."""

    codigo: int
    salida: str

    @property
    def problemas(self) -> list[str]:
        return self._lista("que corregir")

    @property
    def avisos(self) -> list[str]:
        return self._lista("aviso")

    def _lista(self, titulo: str) -> list[str]:
        """Los renglones con guion que siguen al título, hasta el renglón en blanco."""
        renglones = self.salida.splitlines()
        desde = next((n for n, r in enumerate(renglones) if titulo in r), len(renglones))
        lista = []
        for renglon in renglones[desde + 1 :]:
            if not renglon.startswith("- "):
                break
            lista.append(renglon.removeprefix("- "))
        return lista


Cambio = Callable[[Path], object]

_HUELLA = re.compile(r"\b[0-9a-f]{64}\b")
#: Leer los libros es más de la mitad de lo que tarda una orden, y casi todas las pruebas usan los
#: mismos: cada libro se lee una vez.
_leer_libro = cache(leer_libro)


class Mesa:
    """La carpeta de la entrega, la de los libros base y la de los bancos, y las órdenes que se dan
    sobre ellas."""

    def __init__(self, raiz: Path, capsys: pytest.CaptureFixture[str]) -> None:
        self.raiz = raiz
        self.entrega = raiz / "entrega"
        self.bases = raiz / "bases"
        self.bancos = raiz / "bancos"
        self._capsys = capsys

    def comprobar(self, entrega: Entrega, *mas: str, cambio: Cambio | None = None) -> Resultado:
        """`cambio` toca la carpeta de la entrega ya escrita."""
        self._escribir(entrega)
        if cambio is not None:
            cambio(self.entrega)
        return self.correr(entrega, "comprobar", *self._de_donde(), *mas)

    def preparar(
        self,
        entrega: Entrega,
        *mas: str,
        huellas: Mapping[str, str] | None = None,
        entorno: Mapping[str, str] | None = None,
        otra_vez: bool = False,
    ) -> Resultado:
        """`huellas`: las que no son las de los archivos (las del correo, por omisión, sí).
        `otra_vez`: con los mismos tres archivos de la orden anterior."""
        if not otra_vez:
            self._escribir(entrega)
        del_correo = {n: huella(self.entrega / n).upper() for n in LOS_TRES} | dict(huellas or {})
        opciones = ("--huella-catalogos", "--huella-a", "--huella-b")
        return self.correr(
            entrega, "preparar", *self._de_donde(), "--carpeta", str(self.bancos),
            *(p for o, n in zip(opciones, LOS_TRES, strict=True) for p in (o, del_correo[n])),
            *mas, entorno=entorno,
        )  # fmt: skip

    def _escribir(self, entrega: Entrega) -> None:
        entrega.escribir(self.entrega)
        self.bases.mkdir(exist_ok=True)
        for nombre, datos in entrega.bases.items():
            (self.bases / nombre).write_bytes(datos)

    def _de_donde(self) -> tuple[str, ...]:
        return "--entrega", str(self.entrega), "--bases", str(self.bases)

    def correr(
        self, entrega: Entrega, *argumentos: str, entorno: Mapping[str, str] | None = None
    ) -> Resultado:
        self._capsys.readouterr()
        with pytest.MonkeyPatch.context() as parche:
            for modulo in (banco_sentido, preparacion):
                parche.setattr(modulo, "leer_libro", _leer_libro)
            codigo = recibir_bancos.main(argumentos, entorno=entorno or {})
        capturado = self._capsys.readouterr()
        salida = capturado.out + capturado.err
        sin_huellas = _HUELLA.sub("", salida)  # sus cifras son al azar
        dicho = sorted(texto for texto in entrega.contenido() if texto in sin_huellas)
        assert not dicho, f"la salida dice el contenido de la clave: {dicho}"
        salida.encode("cp1252")
        return Resultado(codigo, salida)
