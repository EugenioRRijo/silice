"""De las tres tablas de texto de la pantalla Componer a la `ComposicionAPU` del contrato.

Las filas son diccionarios de texto (las claves que produce cada tabla de la pantalla), nunca
`Decimal` ni objetos del contrato: el usuario escribe texto y este módulo es el único que decide qué
significa «vacío» y qué mensaje señala la fila y el campo culpables (`ComposicionInvalida`). Las
celdas se leen con `texto_de_celda` (INV-046) y las cifras con la regla única de
`aplicacion.cifras` (`decimal_desde_texto`, `rendimiento_desde_texto`). `desglose` calcula con
`core.costing` (una función pura) y `item_desde_cantidad` arma la cantidad escrita a mano.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal

from aplicacion.cifras import CifraInvalida, cifra_escrita, decimal_de_maquina
from core.contracts.apu import (
    ComposicionAPU,
    LineaEquipo,
    LineaManoObra,
    LineaMaterial,
    ModalidadManoObra,
    ParametrosCosto,
    ResultadoAPU,
)
from core.contracts.dominio import Dominio
from core.contracts.item_computo import ItemComputo, OrigenTipo
from core.costing import calcular_apu


def desglose(composicion: ComposicionAPU) -> ResultadoAPU:
    """El desglose de costos de `composicion` con los parametros por defecto (NORMAS.md §4).

    Es lo que la pagina de componer muestra en vivo, contrasta y confirma al guardar: una funcion
    pura (`calcular_apu`), sin base de datos.
    """
    return calcular_apu(composicion, ParametrosCosto())


class ComposicionInvalida(ValueError):  # noqa: N818
    """Una tabla de la pantalla no se puede convertir en un APU del contrato.

    El nombre no lleva el sufijo `Error` que pide la convención inglesa de N818: el proyecto
    escribe sus identificadores en español (NORMAS.md §3), igual que `ExpresionInvalida`
    (`core/verification/expresiones.py`) y `PlanInvalido` (`core/budget/curva.py`).
    """


def decimal_desde_texto(texto: str, campo: str) -> Decimal:
    """`Decimal` desde el texto del formulario, con el campo culpable en el mensaje.

    Movido de `ui/paginas/escenarios.py` (antes `_decimal`, privado): un nombre privado importado
    desde otro módulo era una contradicción, y P2.2/P2.3 lo necesitan igual que UC-08.
    Lee con la regla única del contrato (`decimal_de_maquina`): ni exponentes ni «1_000».
    """
    try:
        return decimal_de_maquina(texto)
    except CifraInvalida as error:
        raise ComposicionInvalida(f"{campo}: {texto!r} no es un numero decimal valido") from error


#: El ejemplo de cifra que acompaña al aviso de un campo de Componer que falta.
_EJEMPLO = "por ejemplo, 2,5"


def _cifra_de_componer(texto: str, sujeto: str, falta: str) -> Decimal:
    """Una cifra de Componer leída con la regla única (`aplicacion.cifras.cifra_escrita`: coma
    decimal, punto de miles). `sujeto` es lo que se nombra delante del texto escrito («En Equipos,
    fila 1 («Mezcladora»), la depreciación»); `falta`, la frase completa para el campo vacío."""
    limpio = texto.strip()
    if not limpio:
        raise ComposicionInvalida(falta)
    try:
        return cifra_escrita(limpio)
    except CifraInvalida as error:
        raise ComposicionInvalida(
            f"{sujeto} «{limpio}» no se entiende como número. {error}"
        ) from error


def _cifra_de_fila(texto: str, tabla: str, indice: int, descripcion: str, rotulo: str) -> Decimal:
    """Una cifra de una fila de insumos; `rotulo` lleva su artículo («la depreciación»)."""
    lugar = f"En {tabla}, fila {indice} («{descripcion}»)"
    return _cifra_de_componer(
        texto, f"{lugar}, {rotulo}", f"{lugar}, falta {rotulo}: escriba un número; {_EJEMPLO}."
    )


def rendimiento_desde_texto(texto: str) -> Decimal:
    """El rendimiento de la cabecera de Componer (coma decimal, punto de miles), con su mensaje
    llano."""
    return _cifra_de_componer(
        texto,
        "El rendimiento",
        "Falta el rendimiento: escriba cuántas unidades de la partida se hacen por día; por "
        "ejemplo, 25.",
    )


def texto_de_celda(fila: Mapping[str, object], clave: str) -> str:
    """Extrae y normaliza una celda, incluida la frontera con el productor real de las filas.

    Es la unica lectura de celdas de tabla de `ui/` (INV-046): la usan estas funciones y
    `ui.elaboracion.items_desde_filas`.

    El tipo declarado de `fila` es `Mapping[str, object]`: las celdas suelen ser texto, pero
    `st.data_editor` con `num_rows="dynamic"` (docstring líneas 6-8) entrega `None` o NaN en las
    celdas de una fila recién añadida en blanco: `str(None)` es `"None"` y `str(float("nan"))`
    es `"nan"`, y ninguno de los dos es vacío para `str.strip()`. Esta es la frontera donde ambos
    se normalizan a cadena vacía, antes de que lleguen a `_fila_vacia` o a cualquier conversión.
    """
    valor = fila.get(clave)
    if valor is None:
        return ""
    texto = str(valor).strip()
    return "" if texto.lower() == "nan" else texto


def _fila_vacia(valores: Sequence[str]) -> bool:
    """Una fila dinámica sin ningún dato todavía no es un error: es una fila que el usuario no
    llenó. Se descarta antes de intentar convertir nada.
    """
    return all(not valor.strip() for valor in valores)


def _exigir_descripcion(tabla: str, indice: int, descripcion: str) -> None:
    """Una fila con algún dato pero sin descripción no es "vacía": es un error (spec §4, plan P2.2).

    Sin este control, `Catalogo._resolver_insumo` (core/catalog/repositorio.py) identifica los
    insumos por (tipo, descripcion, unidad): varias líneas sin nombre con la misma unidad y precio
    colapsarían calladamente en un solo insumo, y la regla R6 (`CriterioDepreciacion`) las
    confundiría con "el mismo insumo" entre APU distintos.
    """
    if not descripcion:
        raise ComposicionInvalida(f"{tabla}, fila {indice}: la descripcion no puede estar vacia")


def _modalidad_desde_texto(texto: str, descripcion: str) -> ModalidadManoObra:
    """Vacía es JORNAL (el caso por defecto del contrato); cualquier otra debe ser válida.

    `ModalidadManoObra(texto)` deja escapar un `ValueError` del `StrEnum` sin decir de qué fila
    viene; con tres tablas y filas dinámicas eso no basta para ubicar el error.
    """
    texto = texto.strip()
    if not texto:
        return ModalidadManoObra.JORNAL
    try:
        return ModalidadManoObra(texto)
    except ValueError as error:
        raise ComposicionInvalida(
            f"modalidad ({descripcion}): {texto!r} no es una modalidad de mano de obra valida"
        ) from error


def _material_desde_fila(fila: Mapping[str, str], indice: int) -> LineaMaterial | None:
    descripcion = texto_de_celda(fila, "descripcion")
    unidad = texto_de_celda(fila, "unidad")
    cantidad_texto = texto_de_celda(fila, "cantidad")
    precio_texto = texto_de_celda(fila, "precio")
    if _fila_vacia((descripcion, unidad, cantidad_texto, precio_texto)):
        return None
    _exigir_descripcion("materiales", indice, descripcion)

    cantidad = _cifra_de_fila(
        cantidad_texto, "Materiales", indice, descripcion, "el consumo por unidad"
    )
    precio = _cifra_de_fila(precio_texto, "Materiales", indice, descripcion, "el precio")
    try:
        return LineaMaterial(
            descripcion=descripcion, unidad=unidad, cantidad=cantidad, precio=precio
        )
    except ValueError as error:
        raise ComposicionInvalida(f"materiales, fila {indice} ({descripcion}): {error}") from error


def _equipo_desde_fila(fila: Mapping[str, str], indice: int) -> LineaEquipo | None:
    descripcion = texto_de_celda(fila, "descripcion")
    cantidad_texto = texto_de_celda(fila, "cantidad")
    precio_texto = texto_de_celda(fila, "precio")
    depreciacion_texto = texto_de_celda(fila, "depreciacion")
    if _fila_vacia((descripcion, cantidad_texto, precio_texto, depreciacion_texto)):
        return None
    _exigir_descripcion("equipos", indice, descripcion)

    cantidad = _cifra_de_fila(cantidad_texto, "Equipos", indice, descripcion, "la cantidad")
    precio = _cifra_de_fila(precio_texto, "Equipos", indice, descripcion, "el precio")
    depreciacion = _cifra_de_fila(
        depreciacion_texto, "Equipos", indice, descripcion, "la depreciación"
    )
    try:
        return LineaEquipo(
            descripcion=descripcion, cantidad=cantidad, precio=precio, depreciacion=depreciacion
        )
    except ValueError as error:
        raise ComposicionInvalida(f"equipos, fila {indice} ({descripcion}): {error}") from error


def _mano_obra_desde_fila(fila: Mapping[str, str], indice: int) -> LineaManoObra | None:
    descripcion = texto_de_celda(fila, "descripcion")
    cantidad_texto = texto_de_celda(fila, "cantidad")
    sueldo_texto = texto_de_celda(fila, "sueldo")
    modalidad_texto = texto_de_celda(fila, "modalidad")
    if _fila_vacia((descripcion, cantidad_texto, sueldo_texto, modalidad_texto)):
        return None
    _exigir_descripcion("mano de obra", indice, descripcion)

    cantidad = _cifra_de_fila(cantidad_texto, "Mano de obra", indice, descripcion, "la cantidad")
    sueldo = _cifra_de_fila(sueldo_texto, "Mano de obra", indice, descripcion, "el sueldo")
    modalidad = _modalidad_desde_texto(modalidad_texto, descripcion)
    try:
        return LineaManoObra(
            descripcion=descripcion, cantidad=cantidad, sueldo=sueldo, modalidad=modalidad
        )
    except ValueError as error:
        raise ComposicionInvalida(
            f"mano de obra, fila {indice} ({descripcion}): {error}"
        ) from error


def composicion_desde_tablas(
    codigo: str,
    descripcion: str,
    unidad: str,
    rendimiento: str,
    filas_materiales: Sequence[Mapping[str, str]],
    filas_equipos: Sequence[Mapping[str, str]],
    filas_mano_obra: Sequence[Mapping[str, str]],
) -> ComposicionAPU:
    """Arma la `ComposicionAPU` que compone la pantalla a partir de sus tres tablas de texto.

    Claves esperadas por fila (una ausente se trata como cadena vacía):
    materiales `descripcion`, `unidad`, `cantidad`, `precio`; equipos `descripcion`, `cantidad`,
    `precio`, `depreciacion`; mano de obra `descripcion`, `cantidad`, `sueldo`, `modalidad`.
    """
    # El indice empieza en 1 y cuenta las filas tal como llegaron (antes de descartar las
    # vacias), para que el mensaje de error coincida con lo que la persona ve en pantalla.
    materiales = tuple(
        linea
        for indice, fila in enumerate(filas_materiales, start=1)
        if (linea := _material_desde_fila(fila, indice)) is not None
    )
    equipos = tuple(
        linea
        for indice, fila in enumerate(filas_equipos, start=1)
        if (linea := _equipo_desde_fila(fila, indice)) is not None
    )
    mano_obra = tuple(
        linea
        for indice, fila in enumerate(filas_mano_obra, start=1)
        if (linea := _mano_obra_desde_fila(fila, indice)) is not None
    )
    valor_rendimiento = rendimiento_desde_texto(rendimiento)

    try:
        return ComposicionAPU(
            codigo_partida=codigo,
            descripcion=descripcion,
            unidad=unidad,
            rendimiento=valor_rendimiento,
            materiales=materiales,
            equipos=equipos,
            mano_obra=mano_obra,
        )
    except ValueError as error:
        # `rendimiento > 0` y `codigo_partida` no vacío ya los valida el contrato; aquí solo se
        # traduce la excepción, sin duplicar la invariante.
        raise ComposicionInvalida(str(error)) from error


def _tabla_vacia(filas: Sequence[Mapping[str, str]]) -> bool:
    """Ninguna fila de la tabla tiene todavía un solo carácter escrito (ayudante de
    `formulario_vacio`; reutiliza `texto_de_celda` y `_fila_vacia`, las mismas fronteras que ya
    limpian `None`/NaN antes de decidir qué es "vacío").
    """
    return all(_fila_vacia(tuple(texto_de_celda(fila, clave) for clave in fila)) for fila in filas)


def formulario_vacio(
    codigo: str,
    descripcion: str,
    filas_materiales: Sequence[Mapping[str, str]],
    filas_equipos: Sequence[Mapping[str, str]],
    filas_mano_obra: Sequence[Mapping[str, str]],
) -> bool:
    """El formulario está en su estado prístino: nadie ha tecleado nada todavía.

    Se usa para distinguir la bienvenida (`ui/paginas/componer.py`, `_desglose_en_vivo`) del
    aviso de "a medio llenar" que produce `composicion_desde_tablas` vía `ComposicionInvalida`:
    ese aviso sigue siendo la funcionalidad principal (retroalimentación en vivo mientras se
    teclea) y no debe ocultarse. Antes de este chequeo, una pantalla completamente en blanco
    mostraba "rendimiento: '' no es un numero decimal valido" como primer mensaje, que es
    correcto pero una mala bienvenida.
    """
    if codigo.strip() or descripcion.strip():
        return False
    return (
        _tabla_vacia(filas_materiales)
        and _tabla_vacia(filas_equipos)
        and _tabla_vacia(filas_mano_obra)
    )


def item_desde_cantidad(
    codigo: str,
    descripcion: str,
    unidad: str,
    cantidad: str,
    origen_id: str,
    dominio: Dominio,
) -> ItemComputo:
    """Un `ItemComputo` de origen MANUAL: la cantidad que el proyectista escribe a mano al
    componer el APU (no viene de IFC, regla ni CSV). `dominio` es el sexto parámetro porque
    `ItemComputo` lo exige sin valor por defecto (`core/contracts/item_computo.py`).
    """
    valor_cantidad = decimal_desde_texto(cantidad, "cantidad")
    try:
        return ItemComputo(
            codigo_partida=codigo,
            descripcion=descripcion,
            unidad=unidad,
            cantidad=valor_cantidad,
            origen_id=origen_id,
            origen_tipo=OrigenTipo.MANUAL,
            dominio=dominio,
        )
    except ValueError as error:
        # `origen_id` no vacío ya lo exige el contrato (toda cantidad debe ser trazable); aquí
        # solo se traduce la excepción.
        raise ComposicionInvalida(str(error)) from error
