"""APU regenerados con forma uniforme (spec 1.5, F-D4 y F-D5).

Causa raíz C1/C3: cada APU de la empresa tenía su propia forma (de 41 a 81 filas) y las hojas que
los leían suponían una sola. En la devolución todos los APU del libro tienen **la misma maqueta**:
cada sección lleva el mismo número de filas de línea (el máximo de esa sección en el libro, mínimo
4), así cada rótulo cae en la misma celda en todos los APU. Además cada APU publica nombres
definidos (`APU_01_PU`, `APU_X_REND`…) y el resto del libro lee por nombre, nunca por posición
dentro de un texto.

El aspecto se toma del propio libro: los estilos de cada clase de fila (título, sección, encabezado,
línea, subtotal, resumen, nota), los anchos de columna y la impresión salen del primer APU unido a
una partida. Si falta alguna clase (por ejemplo, un libro sin bloque de transporte) se usa la más
cercana o la paleta del perfil.

Valores guardados: los componentes son los de Silice (`ApuCalculado`, sembrados en sus celdas); las
líneas valen cantidad × precio de INSUMOS (las calcula `calculos`).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from openpyxl.utils.cell import column_index_from_string

from adapters.hoja_empresa.escritor.estilos import Estilo, LectorEstilos
from adapters.hoja_empresa.escritor.formulas import cita, dir_celda, letra
from adapters.hoja_empresa.escritor.hoja import NADA, HojaSalida
from adapters.hoja_empresa.modelo import (
    ApuCalculado,
    ApuLeido,
    LibroLeido,
    ParametrosLibro,
    Rotulo,
    TipoInsumo,
)
from adapters.hoja_empresa.perfil import Perfil, coincide, normalizar
from adapters.hoja_empresa.plantilla import (
    divisor_equipos,
    es_destajo,
    factor_linea,
    filas_base_mo,
)

__all__ = [
    "PUBLICADOS",
    "Kit",
    "Maqueta",
    "extraer_kit",
    "generar_apu",
    "mapa_filas",
    "maqueta_del_libro",
]

#: Rótulos que cada APU publica como nombre definido `<ident>_<RÓTULO>`.
PUBLICADOS = (
    Rotulo.MAT,
    Rotulo.MO,
    Rotulo.EQ,
    Rotulo.TR,
    Rotulo.CD,
    Rotulo.ADM,
    Rotulo.SUB,
    Rotulo.UTI,
    Rotulo.PU,
    Rotulo.REND,
    Rotulo.ESC,
)
_MINIMO = 4
_SECCION = {
    TipoInsumo.MATERIAL: "mat",
    TipoInsumo.MANO_OBRA: "mo",
    TipoInsumo.EQUIPO: "eq",
}
_LISTA = {TipoInsumo.MATERIAL: "LMAT", TipoInsumo.MANO_OBRA: "LMO", TipoInsumo.EQUIPO: "LEQ"}

TEXTOS = {
    "titulo": "ANÁLISIS DE PRECIO UNITARIO (APU)",
    "cab_cod": "Código de partida:",
    "cab_und": "Unidad:",
    "cab_mon": "Moneda:",
    "cab_norma": "Norma de referencia:",
    "cab_cli": "Cliente:",
    "cab_fecha": "Fecha:",
    "sec_mat": "1.  MATERIALES",
    "sec_mo": "2.  MANO DE OBRA  (cuadrilla por día)",
    "sec_eq": "3.  EQUIPOS Y HERRAMIENTAS  (costo por día)",
    "sec_tr": "4.  TRANSPORTE Y DISPOSICIÓN DE ESCOMBROS",
    "sec_res": "RESUMEN DE COSTOS",
    "sub_mat": "SUBTOTAL MATERIALES (USD/u)",
    "base": "Subtotal salarios base ($/día)",
    "rend": "FCAS × Rendimiento (u/día)",
    "costo": "Costo mano de obra ($/u) = Base × FCAS ÷ Rendimiento",
    "sub_mo": "SUBTOTAL MANO DE OBRA (USD/u)",
    "eq_dia": "Subtotal equipos ($/día)",
    "herr": "Herramientas menores (% de la mano de obra) ($/u)",
    "sub_eq": "SUBTOTAL EQUIPOS Y HERRAMIENTAS (USD/u) = Equipos/día ÷ Rend + Herr. menores",
    "esc": "Escombro a botar, esponjado (m³/u)",
    "flete": "Flete a vertedero ($/u) = FLETE × Escombro ÷ CAMION",
    "disp": "Derecho de disposición ($/u) = Escombro × VERT",
    "sub_tr": "SUBTOTAL TRANSPORTE Y DISPOSICIÓN (USD/u)",
    "mat_r": "Materiales (USD/u)",
    "mo_r": "Mano de obra (USD/u)",
    "eq_r": "Equipos y herramientas (USD/u)",
    "tr_r": "Transporte y disposición (USD/u)",
    "cd": "COSTO DIRECTO TOTAL (USD/u)",
    "adm": "Administración y gastos generales",
    "sub": "SUB-TOTAL (Costo Directo + Administración) (USD/u)",
    "uti": "Utilidad e imprevistos (sobre sub-total)",
    "pu": "PRECIO UNITARIO TOTAL (USD/u)",
}
_ENCABEZADOS = {
    "mat": (
        "Ítem",
        "Código",
        "Descripción",
        "Unidad",
        "Cantidad",
        "P.U. (USD)",
        "Subtotal (USD)",
        "CONSUMO/u",
    ),
    "mo": (
        "Ítem",
        "Código",
        "Descripción",
        "Unidad",
        "Cuadrilla",
        "Jornal/día (USD)",
        "Total/día (USD)",
        "CONSUMO/u",
    ),
    "eq": (
        "Ítem",
        "Código",
        "Descripción",
        "Unidad",
        "Cantidad",
        "Costo/día (USD)",
        "Total/día (USD)",
        "CONSUMO/u",
    ),
}
#: Clase de fila de la maqueta ↔ rótulo del perfil.
_CLASE_ROTULO = {
    "base": Rotulo.BASE_MO,
    "rend": Rotulo.REND,
    "eq_dia": Rotulo.EQ_DIA,
    "herr": Rotulo.HERR,
    "esc": Rotulo.ESC,
    "mat_r": Rotulo.MAT,
    "mo_r": Rotulo.MO,
    "eq_r": Rotulo.EQ,
    "tr_r": Rotulo.TR,
    "cd": Rotulo.CD,
    "adm": Rotulo.ADM,
    "sub": Rotulo.SUB,
    "uti": Rotulo.UTI,
    "pu": Rotulo.PU,
}
_ROTULO_CLASE = {v: k for k, v in _CLASE_ROTULO.items()}
#: Prefijos (normalizados) de las filas que no son rótulos del perfil.
_PREFIJOS = (
    ("sub_mat", "subtotal materiales"),
    ("sub_mo", "subtotal mano de obra"),
    ("sub_eq", "subtotal equipos y herramientas"),
    ("sub_tr", "subtotal transporte"),
    ("costo", "costo mano de obra"),
    ("flete", "flete a vertedero"),
    ("disp", "derecho de disposición"),
    ("sec_mat", "1."),
    ("sec_mo", "2."),
    ("sec_eq", "3."),
    ("sec_tr", "4."),
    ("sec_res", "resumen de costos"),
)
_RESPALDOS = {
    "sec_mo": "sec_mat",
    "sec_eq": "sec_mat",
    "sec_tr": "sec_mat",
    "sec_res": "sec_mat",
    "enc_mo": "enc_mat",
    "enc_eq": "enc_mat",
    "lin_mo": "lin_mat",
    "lin_eq": "lin_mo",
    "sub_mo": "sub_mat",
    "sub_eq": "sub_mat",
    "sub_tr": "sub_mat",
    "eq_dia": "base",
    "costo": "base",
    "herr": "costo",
    "flete": "herr",
    "disp": "flete",
    "esc": "flete",
    "mo_r": "mat_r",
    "eq_r": "mat_r",
    "tr_r": "mat_r",
    "cd": "mat_r",
    "adm": "mat_r",
    "sub": "cd",
    "uti": "adm",
    "pu": "sub_mat",
    "nota": "base",
}


@dataclass(frozen=True, slots=True)
class Maqueta:
    """Filas de la maqueta uniforme del libro (las mismas en todos sus APU)."""

    n_mat: int
    n_mo: int
    n_eq: int
    filas: Mapping[str, int] = field(default_factory=dict)

    @staticmethod
    def crear(n_mat: int, n_mo: int, n_eq: int) -> Maqueta:
        f: dict[str, int] = {"titulo": 1, "partida": 2, "cab1": 4, "cab2": 5, "cab3": 6}
        f["sec_mat"] = 8
        f["enc_mat"] = 9
        f["lin_mat"] = 10
        f["sub_mat"] = 10 + n_mat
        f["sec_mo"] = f["sub_mat"] + 2
        f["enc_mo"] = f["sec_mo"] + 1
        f["lin_mo"] = f["enc_mo"] + 1
        f["base"] = f["lin_mo"] + n_mo
        f["rend"] = f["base"] + 1
        f["costo"] = f["rend"] + 1
        f["sub_mo"] = f["costo"] + 1
        f["sec_eq"] = f["sub_mo"] + 2
        f["enc_eq"] = f["sec_eq"] + 1
        f["lin_eq"] = f["enc_eq"] + 1
        f["eq_dia"] = f["lin_eq"] + n_eq
        f["herr"] = f["eq_dia"] + 1
        f["sub_eq"] = f["herr"] + 1
        f["sec_tr"] = f["sub_eq"] + 2
        f["esc"] = f["sec_tr"] + 1
        f["flete"] = f["esc"] + 1
        f["disp"] = f["flete"] + 1
        f["sub_tr"] = f["disp"] + 1
        f["sec_res"] = f["sub_tr"] + 2
        for i, k in enumerate(("mat_r", "mo_r", "eq_r", "tr_r", "cd", "adm", "sub", "uti", "pu")):
            f[k] = f["sec_res"] + 1 + i
        f["nota"] = f["pu"] + 2
        return Maqueta(n_mat, n_mo, n_eq, f)

    def n(self, tipo: TipoInsumo) -> int:
        return {"mat": self.n_mat, "mo": self.n_mo, "eq": self.n_eq}[_SECCION[tipo]]

    def lineas(self, tipo: TipoInsumo) -> range:
        ini = self.filas["lin_" + _SECCION[tipo]]
        return range(ini, ini + self.n(tipo))

    def celda(self, r: Rotulo) -> tuple[int, int]:
        """(fila, columna) del rótulo en la maqueta (REND en F, el resto en G)."""
        return self.filas[_ROTULO_CLASE[r]], 6 if r is Rotulo.REND else 7

    @property
    def primera_linea(self) -> int:
        return self.filas["lin_mat"]

    @property
    def ultima_linea(self) -> int:
        return self.filas["lin_eq"] + self.n_eq - 1


def maqueta_del_libro(apus: list[ApuLeido]) -> Maqueta:
    def mayor(tipo: TipoInsumo) -> int:
        return max(
            [_MINIMO, *(sum(1 for x in a.lineas if x.tipo is tipo) for a in apus)],
        )

    return Maqueta.crear(
        mayor(TipoInsumo.MATERIAL), mayor(TipoInsumo.MANO_OBRA), mayor(TipoInsumo.EQUIPO)
    )


# --- Kit de estilos ------------------------------------------------------------------------------


@dataclass(slots=True)
class Kit:
    """Aspecto de los APU del libro: estilos por clase de fila y columna, textos y dimensiones."""

    estilos: dict[str, dict[int, Estilo]] = field(default_factory=dict)
    textos: dict[str, str] = field(default_factory=dict)
    encabezados: dict[str, tuple[str, ...]] = field(default_factory=dict)
    altos: dict[str, float] = field(default_factory=dict)
    anchos: dict[int, tuple[float | None, bool]] = field(default_factory=dict)
    impresion: dict[str, Any] = field(default_factory=dict)
    moneda: str = "USD ($)"
    sin_cuadricula: bool = False
    zoom: int | None = None
    base: Estilo = field(default_factory=Estilo)

    def estilo(self, clase: str, col: int) -> Estilo | None:
        vistos = set()
        k: str | None = clase
        while k is not None and k not in vistos:
            vistos.add(k)
            fila = self.estilos.get(k)
            if fila:
                return fila.get(col)
            k = _RESPALDOS.get(k)
        return None


def _clase_de_linea(ws: Any, fila: int, perfil: Perfil) -> str | None:
    """`lin_<sección>` si la columna de códigos de la fila lleva un código de insumo."""
    codigo = ws.cell(fila, 2).value
    if not perfil.es_codigo_insumo(codigo):
        return None
    return "lin_" + _SECCION[TipoInsumo(str(codigo).strip()[:2].upper())]


def _clase_por_texto(texto: str, seccion: str) -> str | None:
    """Clase de una fila por el texto de su primera columna (encabezado o rótulo conocido)."""
    n = normalizar(texto)
    if n in ("ítem", "item"):
        return "enc_" + seccion
    for clase, prefijo in _PREFIJOS:
        if n.startswith(prefijo):
            return clase
    return None


def _clases_por_rotulo(apu: ApuLeido) -> dict[int, str]:
    """Filas que los rótulos del APU ya identifican."""
    clases: dict[int, str] = {}
    for r, celda in apu.rotulos.items():
        clase = _ROTULO_CLASE.get(r)
        if clase is not None:
            fila = int("".join(ch for ch in celda.ref if ch.isdigit()))
            clases.setdefault(fila, clase)
    return clases


def _clases_de_filas(ws: Any, apu: ApuLeido, perfil: Perfil) -> dict[int, str]:
    """Fila del APU original → clase de fila de la maqueta."""
    clases = _clases_por_rotulo(apu)
    seccion = "mat"
    for fila in range(1, ws.max_row + 1):
        if fila in clases:
            continue
        texto = ws.cell(fila, 1).value
        clase = _clase_por_texto(texto, seccion) if isinstance(texto, str) else None
        if clase is None:
            clase = _clase_de_linea(ws, fila, perfil)
        if clase is None:
            continue
        clases[fila] = clase
        if clase.startswith("sec_") and clase[4:] in ("mat", "mo", "eq"):
            seccion = clase[4:]
    return clases


#: Filas de la cabecera del APU que se buscan por rótulo: hasta aquí, nunca dentro de las secciones.
_FILAS_CABECERA = 12


def _filas_cabecera(ws: Any, perfil: Perfil) -> dict[str, int]:
    """Fila de cada línea de la cabecera del APU original, por su rótulo en la columna de rótulos:
    `cab1` código de partida, `cab2` unidad, `cab3` moneda. Solo las que se encuentran."""
    col = column_index_from_string(perfil.columna_rotulos_apu)
    filas: dict[str, int] = {}
    for fila in range(1, min(ws.max_row, _FILAS_CABECERA) + 1):
        texto = ws.cell(fila, col).value
        if "cab1" not in filas and coincide(texto, perfil.rotulos_codigo_partida):
            filas["cab1"] = fila
        elif "cab2" not in filas and coincide(texto, perfil.rotulos_unidad):
            filas["cab2"] = fila
        elif "cab3" not in filas and normalizar(texto).startswith("moneda"):
            filas["cab3"] = fila
    return filas


def _texto_util(ws: Any, fila: int, col: int) -> str | None:
    """El texto de una celda si es una cadena con algo más que espacios."""
    texto = ws.cell(fila, col).value
    return texto if isinstance(texto, str) and texto.strip() else None


def _registrar_estilos(kit: Kit, ws: Any, estilos: LectorEstilos, clase: str, fila: int) -> None:
    """Los estilos de las ocho primeras columnas de `fila` y su alto, como los de `clase`."""
    kit.estilos[clase] = {c: estilos.de_celda(ws.cell(fila, c)) for c in range(1, 9)}
    rd = ws.row_dimensions.get(fila) if hasattr(ws.row_dimensions, "get") else None
    alto = rd.height if rd is not None and rd.height else None
    if alto is not None:
        kit.altos[clase] = alto


def _leer_cabecera(kit: Kit, ws: Any, estilos: LectorEstilos, cabecera: dict[str, int]) -> None:
    """Estilos del título, la partida y las tres líneas de la cabecera (ubicadas por rótulo)."""
    filas_estilo = {
        clase: cabecera.get(clase) or cabecera.get("cab1") or fila
        for clase, fila in (("cab1", 4), ("cab2", 5), ("cab3", 6))
    }
    for clase, fila in (("titulo", 1), ("partida", 2), *filas_estilo.items()):
        _registrar_estilos(kit, ws, estilos, clase, fila)


def _leer_clase(kit: Kit, ws: Any, estilos: LectorEstilos, clase: str, fila: int) -> None:
    """Estilo, alto, texto fijo y encabezados de la primera fila de una clase."""
    _registrar_estilos(kit, ws, estilos, clase, fila)
    texto = _texto_util(ws, fila, 1)
    if texto is not None and not clase.startswith(("lin_", "enc_")):
        kit.textos[clase] = texto
    if clase.startswith("enc_"):
        kit.encabezados[clase[4:]] = tuple(str(ws.cell(fila, c).value or "") for c in range(1, 9))


def _leer_clases(kit: Kit, ws: Any, estilos: LectorEstilos, clases: Mapping[int, str]) -> int:
    """Lee la primera fila de cada clase; devuelve la fila del precio unitario (0 si no hay)."""
    ultima_pu = 0
    for fila, clase in sorted(clases.items()):
        if clase not in kit.estilos:
            _leer_clase(kit, ws, estilos, clase, fila)
        if clase == "pu":
            ultima_pu = fila
    return ultima_pu


def _leer_nota(kit: Kit, ws: Any, estilos: LectorEstilos, ultima_pu: int) -> None:
    """La primera fila con texto después del precio unitario es la nota."""
    for fila in range(ultima_pu + 1, ws.max_row + 1):
        if _texto_util(ws, fila, 1) is not None:
            _registrar_estilos(kit, ws, estilos, "nota", fila)
            return


def _leer_textos_y_moneda(kit: Kit, ws: Any, cabecera: dict[str, int]) -> None:
    """Título, textos de la cabecera (columnas 1 y 5) y moneda."""
    titulo = _texto_util(ws, 1, 1)
    if titulo is not None:
        kit.textos["titulo_1"] = titulo
    for clase, fila in cabecera.items():
        for col in (1, 5):
            texto = _texto_util(ws, fila, col)
            if texto is not None:
                kit.textos[f"{clase}_{col}"] = texto
    if "cab3" in cabecera:
        moneda = _texto_util(ws, cabecera["cab3"], 2)
        if moneda is not None:
            kit.moneda = moneda


def _leer_vista(kit: Kit, ws: Any) -> None:
    vista = ws.sheet_view
    if vista is not None:
        kit.sin_cuadricula = vista.showGridLines is False
        kit.zoom = int(vista.zoomScale) if vista.zoomScale else None


def _descartar_rotulos_ajenos(kit: Kit, perfil: Perfil) -> None:
    """Los rótulos deben seguir coincidiendo con el perfil (el libro devuelto se puede releer)."""
    for clase, r in _CLASE_ROTULO.items():
        texto = kit.textos.get(clase)
        if texto is not None and not coincide(texto, perfil.rotulos_apu[r].variantes):
            del kit.textos[clase]


def extraer_kit(
    ws: Any,
    apu: ApuLeido,
    perfil: Perfil,
    estilos: LectorEstilos,
    impresion: dict[str, Any],
    anchos: dict[int, tuple[float | None, bool]],
) -> Kit:
    """Lee el aspecto de un APU original (`ws`) para la maqueta uniforme."""
    kit = Kit(impresion=dict(impresion), anchos=dict(anchos))
    kit.base = Estilo(fuente=perfil.fuente, tamano=9, color=perfil.paleta.get("texto"))
    # La cabecera se ubica por rótulo (código de partida, unidad, moneda), no por fila fija: un APU
    # con la cabecera en otras filas daría «Unidad:» junto al código (auditoría final 1.5).
    cabecera = _filas_cabecera(ws, perfil)
    _leer_cabecera(kit, ws, estilos, cabecera)
    ultima_pu = _leer_clases(kit, ws, estilos, _clases_de_filas(ws, apu, perfil))
    _leer_nota(kit, ws, estilos, ultima_pu)
    _leer_textos_y_moneda(kit, ws, cabecera)
    _leer_vista(kit, ws)
    _descartar_rotulos_ajenos(kit, perfil)
    return kit


# --- Mapa de filas original → maqueta ------------------------------------------------------------


def mapa_filas(ws: Any, apu: ApuLeido, perfil: Perfil, maq: Maqueta) -> dict[int, int]:
    """Fila del APU original → fila de la maqueta (para reescribir referencias directas)."""
    mapa = {f: f for f in range(1, 7)}
    clases = _clases_de_filas(ws, apu, perfil)
    for fila, clase in clases.items():
        if clase in maq.filas and not clase.startswith("lin_"):
            mapa.setdefault(fila, maq.filas[clase])
    cuenta = {t: 0 for t in TipoInsumo}
    for linea in apu.lineas:
        fila = int("".join(ch for ch in linea.celda_codigo.ref if ch.isdigit()))
        i = cuenta[linea.tipo]
        cuenta[linea.tipo] += 1
        if i < maq.n(linea.tipo):
            mapa[fila] = maq.lineas(linea.tipo)[i]
    return mapa


# --- Generación ----------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class DatosApu:
    """Lo que necesita `generar_apu` para una hoja."""

    apu: ApuLeido
    calculado: ApuCalculado
    fila_presupuesto: int | None
    hoja_presupuesto: str
    parametros: ParametrosLibro
    nombres: frozenset[str]
    libro: LibroLeido
    perfil: Perfil
    nota_extra: str = ""
    nota_original: str | None = None


_NO_INS = "⚠ no está en INSUMOS"


def _numero(d: Decimal) -> str:
    """Un Decimal como literal de fórmula, sin exponente."""
    t = format(d.normalize(), "f")
    return t.rstrip("0").rstrip(".") if "." in t else t


def _txt(kit: Kit, clase: str) -> str:
    return kit.textos.get(clase, TEXTOS.get(clase, ""))


_REGEX_REFERENCIA_NOTA = re.compile(
    r"(rendimiento|escombro)(\s*)\(\s*[A-Z]{1,3}\d+\s*\)", re.IGNORECASE
)


class _GeneradorApu:
    """Arma la hoja APU bloque por bloque: cabecera, secciones de líneas, resumen y nota."""

    def __init__(self, datos: DatosApu, maq: Maqueta, kit: Kit) -> None:
        self.datos, self.maq, self.kit = datos, maq, kit
        self.a, self.k = datos.apu, datos.calculado
        self.h = HojaSalida(self.a.hoja)
        self.h.anchos = dict(kit.anchos)
        self.h.sin_cuadricula = kit.sin_cuadricula
        self.h.zoom = kit.zoom
        self.f = maq.filas
        self.g = {clase: f"G{fila}" for clase, fila in self.f.items()}
        self.nombres = datos.nombres
        self.pres = cita(datos.hoja_presupuesto)
        self.rend = dir_celda(*maq.celda(Rotulo.REND))
        self.divisor = divisor_equipos(self.a, datos.libro)
        self.destajos: list[int] = []

    # -- piezas comunes -------------------------------------------------------------------------

    def estilo(self, clase: str, col: int) -> Estilo:
        return self.kit.estilo(clase, col) or self.kit.base

    def fila_vacia(self, clase: str, fila: int, hasta: int = 8) -> None:
        for c in range(1, hasta + 1):
            self.h.poner(fila, c, None, estilo=self.estilo(clase, c))
        if clase in self.kit.altos:
            self.h.altos[fila] = (self.kit.altos[clase], False)

    def titulo_de_seccion(self, clase: str) -> None:
        fila = self.f[clase]
        self.fila_vacia(clase, fila)
        self.h.poner(fila, 1, _txt(self.kit, clase))
        self.h.combinadas.append((fila, 1, fila, 7))

    def rotulo(self, clase: str, formula: str | None, fijo: object, valor: object = None,
               col: int = 7, unir_hasta: int = 6) -> None:  # fmt: skip
        fila = self.f[clase]
        self.fila_vacia(clase, fila)
        self.h.poner(fila, 1, _txt(self.kit, clase))
        if formula is not None:
            self.h.poner(fila, col, formula=formula, fijo=NADA if fijo is None else fijo)
        else:
            self.h.poner(fila, col, valor)
        if unir_hasta >= 2:
            self.h.combinadas.append((fila, 1, fila, unir_hasta))

    def nombre_o(self, nombre: str, literal: Decimal) -> tuple[str | None, Decimal]:
        return (nombre if nombre in self.nombres else None), literal

    def generar(self) -> HojaSalida:
        self.cabecera()
        self.secciones_de_lineas()
        self.materiales_y_mano_de_obra()
        self.equipos()
        self.transporte()
        self.resumen()
        self.nota_e_impresion()
        return self.h

    # -- cabecera -------------------------------------------------------------------------------

    def cabecera(self) -> None:
        h, a, datos = self.h, self.a, self.datos
        self.fila_vacia("titulo", 1)
        h.poner(1, 1, self.kit.textos.get("titulo_1", TEXTOS["titulo"]))
        h.combinadas.append((1, 1, 1, 7))
        self.fila_vacia("partida", 2)
        if datos.fila_presupuesto is not None:
            h.poner(2, 1, formula=f"=+{self.pres}!D{datos.fila_presupuesto}")
        else:
            h.poner(2, 1, a.titulo)
        h.combinadas.append((2, 1, 2, 7))
        t = self.kit.textos
        cab = (
            (4, "cab1", ("cab_cod", "cab_norma"), "C", "NORMA", a.codigo_partida),
            (5, "cab2", ("cab_und", "cab_cli"), "E", "CLIENTE", a.unidad),
            (6, "cab3", ("cab_mon", "cab_fecha"), None, "FECHAP", self.kit.moneda),
        )
        for fila, clase, (rotulo_1, rotulo_5), col_pres, nombre, respaldo in cab:
            etiqueta = t.get(f"{clase}_1", TEXTOS[rotulo_1])
            etiqueta2 = t.get(f"{clase}_5", TEXTOS[rotulo_5])
            self.linea_de_cabecera(fila, clase, etiqueta, col_pres, etiqueta2, nombre, respaldo)

    def linea_de_cabecera(self, fila: int, clase: str, etiqueta: str, col_pres: str | None,
                          etiqueta2: str, nombre: str, respaldo: object) -> None:  # fmt: skip
        h, fila_pres = self.h, self.datos.fila_presupuesto
        self.fila_vacia(clase, fila)
        h.poner(fila, 1, etiqueta)
        if col_pres is not None and fila_pres is not None:
            h.poner(fila, 2, formula=f"=+{self.pres}!{col_pres}{fila_pres}")
        else:
            h.poner(fila, 2, respaldo)
        h.poner(fila, 5, etiqueta2)
        if nombre in self.nombres:
            h.poner(fila, 6, formula=f"={nombre}")
        h.combinadas.append((fila, 6, fila, 7))

    # -- secciones de líneas (cantidad × precio de INSUMOS × factor de la plantilla) -------------

    def secciones_de_lineas(self) -> None:
        base_filas = filas_base_mo(self.a, self.datos.libro)
        for tipo in (TipoInsumo.MATERIAL, TipoInsumo.MANO_OBRA, TipoInsumo.EQUIPO):
            self.seccion_de_lineas(tipo, base_filas)

    def seccion_de_lineas(self, tipo: TipoInsumo, base_filas: Any) -> None:
        h, f, kit = self.h, self.f, self.kit
        s = _SECCION[tipo]
        self.titulo_de_seccion("sec_" + s)
        fila_enc = f["enc_" + s]
        self.fila_vacia("enc_" + s, fila_enc)
        for c, texto in enumerate(kit.encabezados.get(s, _ENCABEZADOS[s]), start=1):
            h.poner(fila_enc, c, texto or _ENCABEZADOS[s][c - 1])
        lineas = [x for x in self.a.lineas if x.tipo is tipo]
        for i, fila in enumerate(self.maq.lineas(tipo)):
            self.linea(tipo, i, fila, lineas[i] if i < len(lineas) else None, base_filas)
        if _LISTA[tipo] in self.nombres:
            r = self.maq.lineas(tipo)
            h.validaciones.append(
                (f"B{r.start}:B{r.stop - 1}", {"validate": "list", "source": "=" + _LISTA[tipo]})
            )

    def linea(self, tipo: TipoInsumo, i: int, fila: int, linea: Any, base_filas: Any) -> None:
        h, libro = self.h, self.datos.libro
        self.fila_vacia("lin_" + _SECCION[tipo], fila)
        factor = factor_linea(linea, libro, self.datos.perfil) if linea else Decimal(1)
        por = "" if factor == 1 else f"*{_numero(factor)}"
        destajo = linea is not None and es_destajo(linea, libro, base_filas)
        h.poner(fila, 1, Decimal(i + 1))
        h.poner(fila, 2, linea.codigo if linea else None)
        insumo = libro.insumo(linea.codigo) if linea else None
        self.descripcion_unidad_precio(fila, linea, insumo)
        h.poner(fila, 5, linea.cantidad if linea else None)
        b = f"$B{fila}"
        h.poner(fila, 7, formula=f'=IF({b}="",0,N($E{fila})*N($F{fila}){por})')
        h.poner(fila, 8, formula=self.formula_de_consumo(tipo, fila, por, destajo))
        if destajo:
            self.destajos.append(fila)

    def descripcion_unidad_precio(self, fila: int, linea: Any, insumo: Any) -> None:
        h, b = self.h, f"$B{fila}"
        if linea is not None and insumo is None:
            # Código que no está en INSUMOS: Silice usa lo que muestra el APU.
            h.poner(fila, 3, linea.descripcion or "⚠ no está en INSUMOS")
            h.poner(fila, 4, linea.unidad)
            h.poner(fila, 6, linea.precio)
            return
        h.poner(fila, 3, formula=f'=IF({b}="","—",IFERROR(VLOOKUP({b},PRECIOS,2,0),"{_NO_INS}"))')
        h.poner(fila, 4, formula=f'=IF({b}="","",IFERROR(VLOOKUP({b},PRECIOS,3,0),""))')
        h.poner(fila, 6, formula=f'=IF({b}="","",IFERROR(VLOOKUP({b},PRECIOS,4,0),0))')

    def formula_de_consumo(self, tipo: TipoInsumo, fila: int, por: str, destajo: bool) -> str:
        if tipo is TipoInsumo.MATERIAL or destajo:
            return f"=N($E{fila}){por}"
        if tipo is TipoInsumo.EQUIPO and self.divisor is not None:
            return f"=N($E{fila}){por}/{_numero(self.divisor)}"
        return f"=IF(N({self.rend})=0,0,N($E{fila}){por}/{self.rend})"

    # -- resumen por secciones ------------------------------------------------------------------

    def rango_g(self, tipo: TipoInsumo) -> str:
        r = self.maq.lineas(tipo)
        return f"G{r.start}:G{r.stop - 1}"

    def materiales_y_mano_de_obra(self) -> None:
        g, rend = self.g, self.rend
        menos_destajo = "".join(f"-G{x}" for x in self.destajos)
        mas_destajo = "".join(f"+G{x}" for x in self.destajos)
        self.rotulo("sub_mat", f"=SUM({self.rango_g(TipoInsumo.MATERIAL)})", self.k.materiales)
        rango_mo = self.rango_g(TipoInsumo.MANO_OBRA)
        self.rotulo("base", f"=SUM({rango_mo}){menos_destajo}", self.k.base_mo_dia)
        # FCAS × Rendimiento: E = FCAS (nombre), F = rendimiento (editable)
        fila = self.f["rend"]
        self.fila_vacia("rend", fila)
        self.h.poner(fila, 1, _txt(self.kit, "rend"))
        fcas, fcas_lit = self.nombre_o("FCAS", self.datos.parametros.fcas)
        if fcas:
            self.h.poner(fila, 5, formula="=FCAS")
        else:
            self.h.poner(fila, 5, fcas_lit)
        self.h.poner(fila, 6, self.a.rendimiento)
        fcas_txt = "FCAS" if fcas else f"$E${fila}"
        self.rotulo(
            "costo",
            f"=IF(N({rend})=0,0,{g['base']}*{fcas_txt}/{rend}){mas_destajo}",
            self.k.mano_obra,
        )
        self.rotulo("sub_mo", f"={g['costo']}", self.k.mano_obra)

    def equipos(self) -> None:
        g, rend, divisor, k = self.g, self.rend, self.divisor, self.k
        self.rotulo("eq_dia", f"=SUM({self.rango_g(TipoInsumo.EQUIPO)})", k.equipos_dia)
        if self.a.herramientas == 0:
            self.rotulo("herr", None, None, valor=Decimal(0))
        else:
            coef = "HERR" if "HERR" in self.nombres else self.datos.parametros.herramientas
            self.rotulo("herr", f"={coef}*{g['sub_mo']}", k.herramientas)
        if divisor is not None:
            self.rotulo("sub_eq", f"={g['eq_dia']}/{_numero(divisor)}+{g['herr']}", k.equipos)
        else:
            self.rotulo("sub_eq", f"=IF(N({rend})=0,0,{g['eq_dia']}/{rend})+{g['herr']}", k.equipos)

    def transporte(self) -> None:
        g, nombres, p = self.g, self.nombres, self.datos.parametros
        self.titulo_de_seccion("sec_tr")
        self.rotulo("esc", None, None, valor=self.a.escombro)
        esc = dir_celda(self.f["esc"], 7)
        flete = "FLETE" if "FLETE" in nombres else str(p.flete)
        camion = "CAMION" if "CAMION" in nombres else str(p.capacidad_camion)
        vert = "VERT" if "VERT" in nombres else str(p.tarifa_vertedero)
        self.rotulo("flete", f"=IF(OR(N({esc})=0,N({camion})=0),0,{flete}*{esc}/{camion})", None)
        self.rotulo("disp", f"=IF(N({esc})=0,0,{esc}*{vert})", None)
        self.rotulo("sub_tr", f"={g['flete']}+{g['disp']}", self.k.transporte)

    def resumen(self) -> None:
        g, k, a, p = self.g, self.k, self.a, self.datos.parametros
        self.titulo_de_seccion("sec_res")
        self.rotulo("mat_r", f"={g['sub_mat']}", k.materiales)
        self.rotulo("mo_r", f"={g['sub_mo']}", k.mano_obra)
        self.rotulo("eq_r", f"={g['sub_eq']}", k.equipos)
        self.rotulo("tr_r", f"={g['sub_tr']}", k.transporte)
        self.rotulo("cd", f"={g['mat_r']}+{g['mo_r']}+{g['eq_r']}+{g['tr_r']}", k.costo_directo)
        self.porcentaje("adm", "cd", "ADMON", a.administracion, p.administracion, k.administracion)
        self.rotulo("sub", f"={g['cd']}+{g['adm']}", k.subtotal)
        self.porcentaje("uti", "sub", "UTIL", a.utilidad, p.utilidad, k.utilidad)
        self.rotulo("pu", f"={g['sub']}+{g['uti']}", k.precio_unitario)

    def porcentaje(self, clase: str, base: str, nombre: str, pct: Decimal, global_: Decimal,
                   monto: Decimal) -> None:  # fmt: skip
        fila = self.f[clase]
        self.rotulo(clase, f"={self.g[base]}*F{fila}", monto, unir_hasta=5)
        if nombre in self.nombres and pct == global_:
            self.h.poner(fila, 6, formula=f"={nombre}")
        else:
            self.h.poner(fila, 6, pct)

    # -- nota e impresión -----------------------------------------------------------------------

    def texto_de_nota(self) -> str:
        datos, f = self.datos, self.f
        silice = (
            "Hoja regenerada por Silice con forma uniforme: cada rótulo está en la misma celda en "
            "todos los APU y se publica como nombre definido (por ejemplo "
            f"{datos.nota_extra or 'APU_01_PU'}); el resto del libro lee por esos nombres."
        )
        celdas = {"rendimiento": f"{letra(6)}{f['rend']}", "escombro": f"{letra(7)}{f['esc']}"}
        if not datos.nota_original:
            return (
                "Celdas ámbar = editables: código (lista desplegable), cantidad/consumo, "
                f"rendimiento ({celdas['rendimiento']}) y escombro ({celdas['escombro']}). "
                "Descripción, unidad y precio se llenan solos desde INSUMOS. Para quitar una "
                "línea borre código y cantidad. " + silice
            )
        # La nota de la empresa se conserva; sus direcciones de celda pasan a las de la maqueta
        # (la plantilla decía "rendimiento (F28)" cuando el APU lo tenía en F27: causa C1).
        original = _REGEX_REFERENCIA_NOTA.sub(
            lambda m: f"{m.group(1)}{m.group(2)}({celdas[m.group(1).lower()]})",
            datos.nota_original,
        )
        return f"{original.rstrip()} {silice}"

    def nota_e_impresion(self) -> None:
        fila = self.f["nota"]
        self.fila_vacia("nota", fila)
        self.h.poner(fila, 1, self.texto_de_nota())
        self.h.combinadas.append((fila, 1, fila, 7))
        if "nota" not in self.kit.altos:
            self.h.altos[fila] = (48.0, False)
        imp = dict(self.kit.impresion)
        imp["area"] = f"{cita(self.a.hoja)}!$A$1:$G${fila}"
        self.h.impresion = imp


def generar_apu(datos: DatosApu, maq: Maqueta, kit: Kit) -> HojaSalida:
    """La hoja APU con la maqueta uniforme, sus fórmulas y sus valores sembrados."""
    return _GeneradorApu(datos, maq, kit).generar()
