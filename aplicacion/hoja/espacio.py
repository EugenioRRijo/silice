"""Las tablas del espacio en el editor de la Hoja: sus columnas, sus rótulos y la ida y vuelta.

El espacio se edita como tablas de texto (`COLUMNAS`): `filas_desde_espacio` y
`espacio_desde_filas` (una fila mala es un `HojaInvalida` con la fila y el campo; la pantalla
conserva el último borrador válido). Las celdas se leen con `aplicacion.composicion.texto_de_celda`.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from decimal import Decimal
from enum import StrEnum
from functools import partial

from adapters.espacio import (
    Ambiente,
    Coord,
    Espacio,
    Especialidad,
    Fuente,
    ModoRecorrido,
    OrigenMedida,
    Punto,
    Recorrido,
    SuperficiePunto,
    SuperficieTramo,
    TipoFuente,
    TipoOrigen,
    TipoPunto,
    Tramo,
)
from aplicacion.composicion import ComposicionInvalida, decimal_desde_texto, texto_de_celda
from aplicacion.errores import HojaInvalida
from aplicacion.hoja.modelo import COLUMNAS_CIFRA, _numero, cifra_de_celda, texto_editable

#: Columnas de cada tabla editable del borrador: la clave interna de cada celda, no su rotulo.
COLUMNAS: dict[str, tuple[str, ...]] = {
    "origenes": ("id", "tipo", "referencia"),
    "ambientes": ("id", "nombre", "x0", "y0", "largo", "ancho", "alto", "origen_id"),
    "fuentes": ("id", "especialidad", "tipo", "ambiente_id", "x", "y", "z", "origen_id"),
    "puntos": (
        "id",
        "nombre",
        "especialidad",
        "tipo",
        "ambiente_id",
        "superficie",
        "x",
        "y",
        "z",
        "fuente_id",
        "circuito_id",
        "especificaciones",
        "origen_id",
    ),
    "tramos": (
        "recorrido_id",
        "punto_id",
        "circuito_id",
        "orden",
        "superficie",
        "empotrado",
        "pendiente",
        "vertices",
    ),
}


#: Rotulo de cada tabla en los mensajes de error.
ROTULOS: dict[str, str] = {
    "origenes": "origenes de medida",
    "ambientes": "ambientes",
    "fuentes": "fuentes",
    "puntos": "puntos",
    "tramos": "vertices de recorridos",
}


#: Tablas editables que muestran la columna Estado, con el prefijo de sus claves `esp_*`.
TABLAS_CON_ESTADO = {"ambientes": "esp_ambientes", "fuentes": "esp_fuentes", "puntos": "esp_puntos"}


#: Rotulo en espanol de cada columna de las tablas editables, para quien no conoce los nombres
#: internos (`ambiente_id`). Solo es de pantalla: los datos y los nombres de columna del editor no
#: cambian (`COLUMNAS`).
ROTULOS_DE_COLUMNA: dict[str, dict[str, str]] = {
    "origenes": {"id": "Código", "tipo": "Tipo de origen", "referencia": "Referencia"},
    "ambientes": {
        "id": "Código",
        "nombre": "Nombre",
        "x0": "Esquina X (m)",
        "y0": "Esquina Y (m)",
        "largo": "Largo (m)",
        "ancho": "Ancho (m)",
        "alto": "Alto (m)",
        "origen_id": "Origen de la medida",
    },
    "fuentes": {
        "id": "Código",
        "especialidad": "Especialidad",
        "tipo": "Tipo de fuente",
        "ambiente_id": "Ambiente",
        "x": "Posición X (m)",
        "y": "Posición Y (m)",
        "z": "Altura (m)",
        "origen_id": "Origen de la medida",
    },
    "puntos": {
        "id": "Código",
        "nombre": "Nombre",
        "especialidad": "Especialidad",
        "tipo": "Tipo de punto",
        "ambiente_id": "Ambiente",
        "superficie": "Superficie",
        "x": "Posición X (m)",
        "y": "Posición Y (m)",
        "z": "Altura (m)",
        "fuente_id": "Fuente que lo alimenta",
        "circuito_id": "Circuito",
        "especificaciones": "Especificaciones",
        "origen_id": "Origen de la medida",
    },
    "tramos": {
        "recorrido_id": "Recorrido",
        "punto_id": "Punto",
        "circuito_id": "Circuito",
        "orden": "Orden del vértice",
        "superficie": "Superficie",
        "empotrado": "Empotrado",
        "pendiente": "Pendiente",
        "vertices": "Vértices",
    },
}


#: Rotulo en espanol de cada valor de las listas cerradas (tipos, especialidades, superficies).
ROTULOS_DE_VALOR: dict[str, str] = {
    # tipo de origen
    "plano": "Plano",
    "dxf": "Archivo DXF",
    "ifc": "Archivo IFC",
    "levantamiento": "Levantamiento en obra",
    "supuesto": "Supuesto",
    "ia": "Propuesta de IA",
    # especialidad
    "agua": "Agua",
    "datos": "Datos",
    "electricidad": "Electricidad",
    # tipo de fuente
    "acometida_agua": "Acometida de agua",
    "montante_agua": "Montante de agua fría",
    "colector_drenaje": "Colector de drenaje",
    "rack": "Rack de datos",
    "tablero": "Tablero eléctrico",
    # tipo de punto ("datos" ya es la especialidad; el punto se llama igual)
    "agua_fria": "Agua fría",
    "drenaje": "Drenaje",
    "tomacorriente": "Tomacorriente",
    "iluminacion": "Iluminación",
    # superficie
    "pared": "Pared",
    "techo": "Techo",
    "piso": "Piso",
    "plafon": "Plafón",
    "bandeja": "Bandeja",
    # empotrado
    "si": "Sí",
    "no": "No",
}


def rotulo_de_valor(valor: str) -> str:
    """El valor interno de una lista cerrada con el nombre que el usuario reconoce; el que no tiene
    rotulo (o el vacio) se devuelve tal cual."""
    return ROTULOS_DE_VALOR.get(valor, valor)


# --- filas -> modelo ----------------------------------------------------------------------------

_SI, _NO = "si", "no"


def _coords_a_texto(vertices: Iterable[Coord]) -> str:
    return "; ".join(f"{_numero(v.x)},{_numero(v.y)},{_numero(v.z)}" for v in vertices)


def _pares_a_texto(pares: Iterable[tuple[str, str]]) -> str:
    return "; ".join(f"{k}={v}" for k, v in pares)


def _bool_a_texto(valor: bool | None) -> str:
    return "" if valor is None else (_SI if valor else _NO)


def filas_editables_del_espacio(espacio: Espacio) -> dict[str, list[dict[str, str]]]:
    """`filas_desde_espacio` para el editor: las columnas de cifra (`COLUMNAS_CIFRA`) con coma
    decimal y punto de miles (`texto_editable`), como las teclea la persona."""
    filas = filas_desde_espacio(espacio)
    for tabla, columnas in COLUMNAS_CIFRA.items():
        for fila in filas[tabla]:
            for columna in columnas:
                if fila[columna]:
                    fila[columna] = texto_editable(Decimal(fila[columna]))
    return filas


def filas_desde_espacio(espacio: Espacio) -> dict[str, list[dict[str, str]]]:
    """Las cinco tablas editables del borrador, con las celdas como texto exacto."""
    tramos = [
        {
            "recorrido_id": r.id,
            "punto_id": r.punto_id or "",
            "circuito_id": r.circuito_id or "",
            "orden": str(t.orden),
            "superficie": t.superficie.value,
            "empotrado": _bool_a_texto(t.empotrado),
            "pendiente": "" if t.pendiente is None else _numero(t.pendiente),
            "vertices": _coords_a_texto(t.vertices),
        }
        for r in espacio.recorridos
        if r.modo is ModoRecorrido.DECLARADO
        for t in r.tramos
    ]
    return {
        "origenes": [
            {"id": o.id, "tipo": o.tipo.value, "referencia": _pares_a_texto(o.referencia)}
            for o in espacio.origenes
        ],
        "ambientes": [
            {
                "id": a.id,
                "nombre": a.nombre,
                "x0": _numero(a.x0),
                "y0": _numero(a.y0),
                "largo": _numero(a.largo),
                "ancho": _numero(a.ancho),
                "alto": _numero(a.alto),
                "origen_id": a.origen_id,
            }
            for a in espacio.ambientes
        ],
        "fuentes": [
            {
                "id": f.id,
                "especialidad": f.especialidad.value,
                "tipo": f.tipo.value,
                "ambiente_id": f.ambiente_id,
                "x": _numero(f.posicion.x),
                "y": _numero(f.posicion.y),
                "z": _numero(f.posicion.z),
                "origen_id": f.origen_id,
            }
            for f in espacio.fuentes
        ],
        "puntos": [
            {
                "id": p.id,
                "nombre": p.nombre,
                "especialidad": p.especialidad.value,
                "tipo": p.tipo.value,
                "ambiente_id": p.ambiente_id,
                "superficie": p.superficie.value,
                "x": _numero(p.posicion.x),
                "y": _numero(p.posicion.y),
                "z": _numero(p.posicion.z),
                "fuente_id": p.fuente_id or "",
                "circuito_id": p.circuito_id or "",
                "especificaciones": _pares_a_texto(p.especificaciones),
                "origen_id": p.origen_id,
            }
            for p in espacio.puntos
        ],
        "tramos": tramos,
    }


def _enum[E: StrEnum](clase: type[E], valor: str, campo: str) -> E:
    try:
        return clase(valor)
    except ValueError:
        validos = ", ".join(m.value for m in clase)
        raise ValueError(f"{campo}: {valor!r} no es un valor válido ({validos})") from None


def _pares_desde_texto(texto: str, campo: str) -> dict[str, str]:
    pares: dict[str, str] = {}
    for trozo in texto.split(";"):
        if not trozo.strip():
            continue
        clave, igual, valor = trozo.partition("=")
        if not igual or not clave.strip():
            raise ValueError(f"{campo}: {trozo.strip()!r} no tiene la forma clave=valor")
        pares[clave.strip()] = valor.strip()
    return pares


#: Cómo se lee una cifra de una celda del espacio: `cifra_de_celda` (lo que teclea la persona en
#: el editor) o `decimal_desde_texto` (texto de máquina con punto decimal: el asistente de IA, el
#: banco del experimento). Lo elige `espacio_desde_filas(..., tecleado=...)`.
LectorDeCifra = Callable[[str, str], Decimal]


def _coord(x: str, y: str, z: str, campo: str, leer: LectorDeCifra) -> Coord:
    return Coord(leer(x, f"{campo} x"), leer(y, f"{campo} y"), leer(z, f"{campo} z"))


def _vertices(texto: str) -> tuple[Coord, ...]:
    puntos = [p for p in texto.split(";") if p.strip()]
    vertices = []
    for p in puntos:
        partes = p.split(",")
        if len(partes) != 3:
            raise ValueError(f"vertices: {p.strip()!r} no tiene la forma x,y,z")
        # la coma separa coordenadas: los decimales de los vertices van siempre con punto
        vertices.append(_coord(*partes, campo="vertices", leer=decimal_desde_texto))
    if len(vertices) < 2:
        raise ValueError("vertices: un tramo necesita dos vértices x,y,z o más, separados por «;»")
    return tuple(vertices)


def _tri(texto: str, campo: str) -> bool | None:
    if not texto:
        return None
    if texto.lower() not in {_SI, _NO}:
        raise ValueError(f"{campo}: {texto!r} debe ser «si», «no» o quedar vacio")
    return texto.lower() == _SI


def _opcional(texto: str) -> str | None:
    return texto or None


def _celdas(fila: Mapping[str, object], tabla: str) -> dict[str, str]:
    return {c: texto_de_celda(fila, c) for c in COLUMNAS[tabla]}


def _construir[T](
    tabla: str,
    filas: Sequence[Mapping[str, object]],
    fabrica: Callable[[dict[str, str]], T],
) -> list[T]:
    """Una entidad por fila con datos; una fila dinamica en blanco no es un error."""
    construidas: list[T] = []
    for numero, fila in enumerate(filas, start=1):
        celdas = _celdas(fila, tabla)
        if not any(celdas.values()):
            continue
        try:
            construidas.append(fabrica(celdas))
        except (ValueError, TypeError, ComposicionInvalida) as error:
            raise HojaInvalida(f"{ROTULOS[tabla]}, fila {numero}: {error}") from error
    return construidas


def _origen(c: dict[str, str]) -> OrigenMedida:
    return OrigenMedida(
        id=c["id"],
        tipo=_enum(TipoOrigen, c["tipo"], "tipo"),
        referencia=_pares_desde_texto(c["referencia"], "referencia"),
    )


def _ambiente(c: dict[str, str], leer: LectorDeCifra) -> Ambiente:
    d = {k: leer(c[k], k) for k in COLUMNAS_CIFRA["ambientes"]}
    return Ambiente(id=c["id"], nombre=c["nombre"], origen_id=c["origen_id"], **d)


def _fuente(c: dict[str, str], leer: LectorDeCifra) -> Fuente:
    return Fuente(
        id=c["id"],
        especialidad=_enum(Especialidad, c["especialidad"] or "agua", "especialidad"),
        tipo=_enum(TipoFuente, c["tipo"], "tipo"),
        ambiente_id=c["ambiente_id"],
        posicion=_coord(c["x"], c["y"], c["z"], "posicion", leer),
        origen_id=c["origen_id"],
    )


def _punto(c: dict[str, str], leer: LectorDeCifra) -> Punto:
    return Punto(
        id=c["id"],
        nombre=c["nombre"],
        especialidad=_enum(Especialidad, c["especialidad"] or "agua", "especialidad"),
        tipo=_enum(TipoPunto, c["tipo"], "tipo"),
        ambiente_id=c["ambiente_id"],
        superficie=_enum(SuperficiePunto, c["superficie"], "superficie"),
        posicion=_coord(c["x"], c["y"], c["z"], "posicion", leer),
        fuente_id=_opcional(c["fuente_id"]),
        circuito_id=_opcional(c["circuito_id"]),
        especificaciones=_pares_desde_texto(c["especificaciones"], "especificaciones"),
        origen_id=c["origen_id"],
    )


def _tramo(c: dict[str, str], leer: LectorDeCifra) -> tuple[str, str | None, str | None, Tramo]:
    if not c["recorrido_id"]:
        raise ValueError("recorrido_id: el tramo debe nombrar su recorrido")
    try:
        orden = int(c["orden"])
    except ValueError:
        raise ValueError(f"orden: {c['orden']!r} no es un entero") from None
    tramo = Tramo(
        orden=orden,
        superficie=_enum(SuperficieTramo, c["superficie"], "superficie"),
        vertices=_vertices(c["vertices"]),
        empotrado=_tri(c["empotrado"], "empotrado"),
        pendiente=leer(c["pendiente"], "pendiente") if c["pendiente"] else None,
    )
    return c["recorrido_id"], _opcional(c["punto_id"]), _opcional(c["circuito_id"]), tramo


def _destino(punto: str | None, circuito: str | None) -> str:
    if punto and circuito:
        return f"al punto {punto!r} y al circuito {circuito!r}"
    if punto:
        return f"al punto {punto!r}"
    return f"al circuito {circuito!r}" if circuito else "a ningún punto ni circuito"


def _recorridos_declarados(
    filas: Sequence[Mapping[str, object]], leer: LectorDeCifra
) -> list[Recorrido]:
    """Los recorridos de la tabla de vértices: el destino de un recorrido es el de su primer tramo;
    un tramo que no nombra destino lo sigue y uno que nombra otro es `HojaInvalida` (L7)."""
    por_recorrido: dict[str, tuple[str | None, str | None, list[Tramo]]] = {}
    for rid, punto, circuito, tramo in _construir("tramos", filas, partial(_tramo, leer=leer)):
        primero, primer_circuito, tramos = por_recorrido.setdefault(rid, (punto, circuito, []))
        if (punto or circuito) and (punto, circuito) != (primero, primer_circuito):
            raise HojaInvalida(
                f"{ROTULOS['tramos']}: el tramo {tramo.orden} del recorrido {rid!r} va "
                f"{_destino(punto, circuito)} y su primer tramo "
                f"{_destino(primero, primer_circuito)}; escriba en todos sus tramos el mismo punto "
                "o circuito"
            )
        tramos.append(tramo)
    try:
        return [
            Recorrido(
                id=rid,
                modo=ModoRecorrido.DECLARADO,
                punto_id=punto,
                circuito_id=circuito,
                tramos=tuple(tramos),
            )
            for rid, (punto, circuito, tramos) in por_recorrido.items()
        ]
    except ValueError as error:
        raise HojaInvalida(f"{ROTULOS['tramos']}: {error}") from error


def espacio_desde_filas(
    filas: Mapping[str, Sequence[Mapping[str, object]]],
    base: Espacio | None = None,
    *,
    tecleado: bool = False,
) -> Espacio:
    """El borrador que describen las tablas del editor, o `HojaInvalida` con la fila culpable.

    `base` aporta lo que el editor no muestra: circuitos, sobrescrituras de segmento y recorridos
    propuestos (los declarados salen de la tabla de vertices). Una tabla ausente de `filas` cuenta
    como vacia.

    `tecleado=True` es el editor de la hoja: las columnas de cifra (`COLUMNAS_CIFRA`) se leen con
    la regla de lo que teclea la persona (coma decimal, punto de miles; `cifra_de_celda`). Sin él,
    las celdas son texto de máquina con punto decimal (`filas_desde_espacio`, el asistente de IA):
    leerlas con la regla convertiría «1.125» metros en mil ciento veinticinco.
    """
    base = base if base is not None else Espacio()
    leer: LectorDeCifra = cifra_de_celda if tecleado else decimal_desde_texto
    declarados = _recorridos_declarados(filas.get("tramos", ()), leer)
    nombres = {r.id for r in declarados}
    puntos = tuple(_construir("puntos", filas.get("puntos", ()), partial(_punto, leer=leer)))
    existentes = {p.id for p in puntos}
    # un recorrido propuesto no guarda datos: solo marca que el punto usa el camino que propone la
    # hoja; si el punto se quita de la tabla, su recorrido propuesto se va con el
    propuestos = [
        r
        for r in base.recorridos
        if r.modo is ModoRecorrido.PROPUESTO
        and r.id not in nombres
        and (r.punto_id is None or r.punto_id in existentes)
    ]
    try:
        return Espacio(
            origenes=tuple(_construir("origenes", filas.get("origenes", ()), _origen)),
            ambientes=tuple(
                _construir("ambientes", filas.get("ambientes", ()), partial(_ambiente, leer=leer))
            ),
            fuentes=tuple(
                _construir("fuentes", filas.get("fuentes", ()), partial(_fuente, leer=leer))
            ),
            circuitos=base.circuitos,
            puntos=puntos,
            recorridos=(*propuestos, *declarados),
            sobrescrituras=base.sobrescrituras,
        )
    except ValueError as error:
        if isinstance(error, HojaInvalida):
            raise
        raise HojaInvalida(str(error)) from error
