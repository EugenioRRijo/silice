"""Verificar un `.silice` ajeno (spec S3 §8.3, §6.5 y §13.3; maestro §4.5).

Pasos: abrir con límites -> formato -> integridad (huellas del manifiesto y `huella_anexos`) ->
autenticidad (la firma, con **la clave registrada** y nunca la que trae el paquete, y con el
prefijo de dominio) -> cadena -> anterioridad y destinatario. Cuatro estados:

* **verificado**: todo cuadra y la firma es de una empresa registrada y activa (o retirada, solo si
  el archivo se recibió antes de registrar el retiro);
* **no verificado**: sin firma, empresa no registrada, clave revocada o retirada y recibido
  después. Se audita igual; sin firma las huellas solo prueban que no se dañó por accidente;
* **alterado**: una huella, la firma o la cadena no cuadran. Se audita igual para mostrar qué
  contiene;
* **rechazado**: ZIP dañado o inseguro, fuera de límites o de un formato que no se conoce.

`verificar` no toca la base: recibe una función que busca la empresa por la huella completa de su
clave y la fecha en que se recibió el archivo.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from core.budget.cadena import (
    GENESIS,
    huella_de_anexos,
    huella_de_filas_de_cambios,
    huella_del_eslabon,
)
from core.budget.canonico import contar_filas
from paquete.formato import (
    ADMITIDOS,
    CAMPO_MARCA_EN_INFORME,
    CAMPO_NO_APROBADA,
    FORMATO_PAQUETE,
    LIMITE_FILAS,
    NOMBRE_FIRMA,
    NOMBRE_MANIFIESTO,
    OBLIGATORIOS,
    VERSION_FORMATO,
    JsonRechazado,
    PaqueteRechazado,
    abrir_zip,
    leer_json,
)
from seguridad import firma

__all__ = [
    "Anterioridad",
    "EmpresaConocida",
    "Verificacion",
    "armar_cadena_json",
    "banner",
    "evaluar_anterioridad",
    "filas_de_cambio_legibles",
    "verificar",
]

VERIFICADO, NO_VERIFICADO, ALTERADO, RECHAZADO = (
    "verificado",
    "no_verificado",
    "alterado",
    "rechazado",
)
FORMATO_CADENA = "silice-cadena"
ADMITE_ESPACIO = "anexos/espacio.json"


@dataclass(frozen=True, slots=True)
class EmpresaConocida:
    """Lo que la instalación sabe de una empresa registrada (`empresa_registrada`)."""

    empresa: str
    publica: bytes
    estado: str  # activa | retirada | revocada
    fecha_estado: datetime | None = None


BuscarEmpresa = Callable[[str], "EmpresaConocida | None"]


@dataclass(frozen=True, slots=True)
class Verificacion:
    estado: str
    motivo: str  # clave corta: ver MOTIVOS
    detalle: str  # qué archivo cambió, qué empresa dice ser...
    sha256: str
    archivos: Mapping[str, bytes] = field(default_factory=dict)
    manifiesto: Mapping[str, Any] | None = None
    cadena: Mapping[str, Any] | None = None
    empresa_declarada: str | None = None
    empresa_verificada: str | None = None
    retirada: bool = False
    avisos: tuple[str, ...] = ()

    @property
    def legible(self) -> bool:
        """Se puede reauditar: todo menos «rechazado» (en «alterado» se audita para mostrar)."""
        return self.estado != RECHAZADO and bool(self.archivos)


def _sha(octetos: bytes) -> str:
    return hashlib.sha256(octetos).hexdigest()


def _rechazo(sha: str, detalle: str) -> Verificacion:
    return Verificacion(RECHAZADO, "rechazado", detalle, sha)


# --- la cadena del paquete -------------------------------------------------------------------


def armar_cadena_json(
    eslabones: Sequence[Mapping[str, Any]], cambios: Mapping[str, Sequence[Sequence[str]]]
) -> dict[str, Any]:
    """El objeto de `cadena.json`: los eslabones hasta la versión entregada y, por código de
    versión, las filas de sus `RegistroCambio` (las mismas que entran a `huella_cambios`)."""
    return {
        "formato": FORMATO_CADENA,
        "version_formato": 1,
        "eslabones": list(eslabones),
        "cambios": {codigo: [list(f) for f in filas] for codigo, filas in cambios.items()},
    }


def filas_de_cambio_legibles(filas: Any) -> bool:
    """Si `filas` son las de los `RegistroCambio` de una versión: una lista de filas de ocho
    textos (`core.budget.cadena.fila_de_cambio`), lo que lee «quién cambió qué»."""
    return isinstance(filas, list) and all(
        isinstance(f, list) and len(f) == 8 and all(isinstance(x, str) for x in f) for f in filas
    )


def _recorrer_eslabones(eslabones: list[Any], todos_los_cambios: Mapping[str, Any]) -> str | None:
    """Motivo si algún eslabón no enlaza con el anterior o no es consistente; `None` si sí."""
    anterior = GENESIS
    for e in eslabones:
        try:
            esperado = huella_del_eslabon(
                anterior=e["anterior"],
                codigo=e["codigo"],
                contenido=e["huella_contenido"],
                cambios=e["huella_cambios"],
                anexos=e["huella_anexos"],
                usuario=e["usuario"],
                fecha_hora=datetime.fromisoformat(e["fecha_hora"]),
                tipo=e["tipo"],
                version_formato=e["version_formato"],
            )
            cambios = huella_de_filas_de_cambios(todos_los_cambios.get(e["codigo"], []))
        except (KeyError, TypeError, ValueError):
            return "un eslabón de cadena.json está incompleto"
        if e["anterior"] != anterior or esperado != e["huella_eslabon"]:
            return f"el eslabón de la versión {e['codigo']} no cuadra"
        if cambios != e["huella_cambios"]:
            return f"los cambios de la versión {e['codigo']} no coinciden con su huella"
        anterior = e["huella_eslabon"]
    return None


def _comprobar_cadena(
    cadena: Any, manifiesto: Mapping[str, Any], archivos: Mapping[str, bytes]
) -> str | None:
    """Motivo si la cadena no cuadra; `None` si sí. Verifica los enlaces y que cada eslabón
    sea consistente consigo mismo y con sus cambios; del contenido de las versiones anteriores
    solo hay huellas (DA-S3-4), así que solo el último eslabón se ata al `presupuesto.json`.
    Un JSON válido con otra forma (una lista, unos cambios que no son un objeto) no cuadra."""
    forma = "cadena.json no tiene la forma esperada"
    if not isinstance(cadena, dict):
        return forma
    eslabones, todos_los_cambios = cadena.get("eslabones"), cadena.get("cambios", {})
    if (
        cadena.get("formato") != FORMATO_CADENA
        or not isinstance(eslabones, list)
        or not eslabones
        or not isinstance(todos_los_cambios, dict)
        or not all(filas_de_cambio_legibles(f) for f in todos_los_cambios.values())
    ):
        return forma
    fallo = _recorrer_eslabones(eslabones, todos_los_cambios)
    if fallo is not None:
        return fallo
    ultimo = eslabones[-1]
    if ultimo["huella_eslabon"] != manifiesto.get("ultima_huella_eslabon"):
        return "el último eslabón no es el que firma el manifiesto"
    if ultimo["codigo"] != manifiesto.get("codigo"):
        return "el último eslabón no es de la versión que declara el manifiesto"
    if ultimo["huella_contenido"] != _sha(archivos["presupuesto.json"]):
        return "el contenido de presupuesto.json no es el que selló el último eslabón"
    espacio = {n: archivos[n] for n in (ADMITE_ESPACIO,) if n in archivos}
    if ultimo["huella_anexos"] != huella_de_anexos(espacio):
        return "el anexo de espacio no es el que selló el último eslabón"
    return None


# --- verificar -------------------------------------------------------------------------------


class _Curso:
    """Lo que las comprobaciones de `verificar` se pasan: la entrada, lo ya leído y el estado
    que va quedando (`estado`/`motivo`/`verificada`/`retirada`, que fija la firma)."""

    def __init__(
        self,
        datos: bytes,
        buscar_empresa: BuscarEmpresa,
        recibido_en: datetime,
        mi_empresa: tuple[str | None, str | None],
    ) -> None:
        self.datos = datos
        self.sha = _sha(datos)
        self.buscar_empresa = buscar_empresa
        self.recibido_en = recibido_en
        self.mi_empresa = mi_empresa
        self.archivos: dict[str, bytes] = {}
        self.manifiesto: dict[str, Any] = {}
        self.cadena: Any = None
        self.estado, self.motivo, self.detalle = NO_VERIFICADO, "sin_firma", ""
        self.verificada: str | None = None
        self.retirada = False

    def rechazo(self, detalle: str) -> Verificacion:
        return _rechazo(self.sha, detalle)

    def resultado(
        self,
        estado: str,
        motivo: str,
        detalle: str = "",
        *,
        cadena: Any = None,
        verificada: str | None = None,
        retirada: bool = False,
        avisos: tuple[str, ...] = (),
    ) -> Verificacion:
        return Verificacion(
            estado,
            motivo,
            detalle,
            self.sha,
            self.archivos,
            self.manifiesto,
            cadena,
            self.manifiesto.get("empresa"),
            verificada,
            retirada=retirada,
            avisos=avisos,
        )


def _paso_abrir(c: _Curso) -> Verificacion | None:
    try:
        c.archivos = abrir_zip(c.datos)
    except PaqueteRechazado as error:
        return c.rechazo(str(error))
    return None


def _paso_manifiesto(c: _Curso) -> Verificacion | None:
    if NOMBRE_MANIFIESTO not in c.archivos:
        return c.rechazo("El paquete no trae manifiesto.json: no se puede leer.")
    try:
        manifiesto = leer_json(c.archivos[NOMBRE_MANIFIESTO])
    except JsonRechazado as error:
        return c.rechazo(f"El manifiesto no es un JSON válido: {error}.")
    if not isinstance(manifiesto, dict) or manifiesto.get("formato") != FORMATO_PAQUETE:
        return c.rechazo("El archivo no es un paquete de Silice (formato desconocido).")
    c.manifiesto = manifiesto
    return None


def _paso_version_de_formato(c: _Curso) -> Verificacion | None:
    if c.manifiesto.get("version_formato") != VERSION_FORMATO:
        return c.rechazo(
            f"El paquete es de la versión de formato {c.manifiesto.get('version_formato')!r} "
            "y esta instalación solo lee la 1. Pida al emisor un paquete compatible."
        )
    return None


def _paso_integridad(c: _Curso) -> Verificacion | None:
    alterado = _integridad(c.manifiesto, c.archivos)
    return None if alterado is None else c.resultado(ALTERADO, "integridad", alterado)


def _paso_presupuesto(c: _Curso) -> Verificacion | None:
    """Límites de lectura del documento (S3 §8.4): JSON estricto, 64 niveles y 200 000 filas."""
    try:
        presupuesto = leer_json(c.archivos["presupuesto.json"])
    except JsonRechazado as error:
        return c.rechazo(f"presupuesto.json no es un JSON válido: {error}.")
    if isinstance(presupuesto, dict) and contar_filas(presupuesto) > LIMITE_FILAS:
        return c.rechazo(
            f"presupuesto.json trae más de {LIMITE_FILAS} renglones y líneas de composición."
        )
    return None


def _estado_de_la_clave(c: _Curso, conocida: EmpresaConocida) -> None:
    """Fija el estado según la clave registrada cuya firma ya valió."""
    if conocida.estado == "revocada":
        c.estado, c.motivo = NO_VERIFICADO, "revocada"
    elif conocida.estado == "retirada":
        antes = conocida.fecha_estado is not None and c.recibido_en < conocida.fecha_estado
        c.estado, c.motivo = (
            (VERIFICADO, "retirada") if antes else (NO_VERIFICADO, "retirada_tarde")
        )
        c.verificada, c.retirada = (conocida.empresa if antes else None), antes
    else:
        c.estado, c.motivo, c.verificada = VERIFICADO, "firma_valida", conocida.empresa


def _paso_firma(c: _Curso) -> Verificacion | None:
    firmado = c.archivos.get(NOMBRE_FIRMA)
    if firmado is None:
        return None
    huella_clave = c.manifiesto.get("huella_clave")
    if len(firmado) != 64 or not huella_clave:
        return c.resultado(ALTERADO, "firma", "firma.ed25519 no es una firma válida")
    conocida = c.buscar_empresa(huella_clave)
    if conocida is None:
        c.estado, c.motivo = NO_VERIFICADO, "empresa_no_registrada"
    elif not firma.verificar(
        conocida.publica, firma.DOMINIO_PAQUETE, c.archivos[NOMBRE_MANIFIESTO], firmado
    ):
        return c.resultado(ALTERADO, "firma", "la firma no es válida con la clave registrada")
    else:
        _estado_de_la_clave(c, conocida)
    return None


def _paso_cadena(c: _Curso) -> Verificacion | None:
    try:
        cadena = leer_json(c.archivos["cadena.json"])
    except JsonRechazado as error:
        return c.resultado(ALTERADO, "cadena", f"cadena.json no es un JSON válido: {error}")
    c.cadena = cadena
    fallo = _comprobar_cadena(cadena, c.manifiesto, c.archivos)
    return None if fallo is None else c.resultado(ALTERADO, "cadena", fallo, cadena=cadena)


def _paso_marca(c: _Curso) -> Verificacion | None:
    incoherente = _marca_incoherente(c.manifiesto, c.archivos)
    if incoherente is None:
        return None
    return c.resultado(ALTERADO, "marca", incoherente, cadena=c.cadena)


# El orden es el de la verificación: la primera que falla es la que se informa.
_PASOS = (
    _paso_abrir,
    _paso_manifiesto,
    _paso_version_de_formato,
    _paso_integridad,
    _paso_presupuesto,
    _paso_firma,
    _paso_cadena,
    _paso_marca,
)


def _avisos(c: _Curso) -> tuple[str, ...]:
    avisos = []
    nombre_mio, huella_mia = c.mi_empresa
    destinatario = c.manifiesto.get("destinatario")
    if destinatario and destinatario not in {nombre_mio, huella_mia}:
        avisos.append(f"Este paquete se emitió para {destinatario}.")
    if c.retirada:
        avisos.append("La clave del emisor se retiró después de que usted recibió este paquete.")
    return tuple(avisos)


def verificar(
    datos: bytes,
    *,
    buscar_empresa: BuscarEmpresa,
    recibido_en: datetime,
    mi_empresa: tuple[str | None, str | None] = (None, None),
) -> Verificacion:
    """El estado de `datos`. `mi_empresa` = (nombre, huella de clave) de la instalación que
    recibe, para avisar si el paquete se emitió para otra empresa (23g)."""
    curso = _Curso(datos, buscar_empresa, recibido_en, mi_empresa)
    for paso in _PASOS:
        resultado = paso(curso)
        if resultado is not None:
            return resultado
    return curso.resultado(
        curso.estado,
        curso.motivo,
        curso.detalle,
        cadena=curso.cadena,
        verificada=curso.verificada,
        retirada=curso.retirada,
        avisos=_avisos(curso),
    )


def _marca_incoherente(manifiesto: Mapping[str, Any], archivos: Mapping[str, bytes]) -> str | None:
    """La marca «Versión NO aprobada» (Tarea D4) va en el manifiesto y en el informe, y deben decir
    lo mismo: quitarla de uno solo se detecta aunque el paquete no esté firmado. Un informe que no
    es un objeto JSON no dice nada de la marca (su integridad ya la cubrió el manifiesto)."""
    try:
        informe = leer_json(archivos["informe.json"])
    except (JsonRechazado, KeyError):
        return None
    if not isinstance(informe, dict):
        return None
    if manifiesto.get(CAMPO_NO_APROBADA) != informe.get(CAMPO_MARCA_EN_INFORME):
        return (
            "la marca «Versión NO aprobada» del manifiesto no es la del informe: "
            "alguien la quitó o la cambió"
        )
    return None


def _archivo_listado_alterado(
    listados: Mapping[str, Any], archivos: Mapping[str, bytes]
) -> str | None:
    """Lo que no cuadra entre lo que el manifiesto lista y lo que el paquete trae."""
    for nombre, entrada in listados.items():
        if nombre not in ADMITIDOS or nombre in (NOMBRE_MANIFIESTO, NOMBRE_FIRMA):
            return f"el manifiesto lista un archivo que no es del formato: {nombre!r}"
        if nombre not in archivos:
            return f"falta {nombre}, que el manifiesto lista"
        if len(archivos[nombre]) != entrada.get("tamano") or _sha(archivos[nombre]) != entrada.get(
            "sha256"
        ):
            return f"{nombre} cambió después de firmarse"
    return None


def _integridad(manifiesto: Mapping[str, Any], archivos: Mapping[str, bytes]) -> str | None:
    """Texto de lo que no cuadra, o `None`. Falta, sobra o cambió algún archivo."""
    try:
        listados = {a["nombre"]: a for a in manifiesto["archivos"]}
    except (KeyError, TypeError):
        return "el manifiesto no lista sus archivos"
    for nombre in OBLIGATORIOS:
        if nombre != NOMBRE_MANIFIESTO and nombre not in listados:
            return f"el manifiesto no lista {nombre}"
    alterado = _archivo_listado_alterado(listados, archivos)
    if alterado is not None:
        return alterado
    for nombre in archivos:
        if nombre not in listados and nombre not in (NOMBRE_MANIFIESTO, NOMBRE_FIRMA):
            return f"{nombre} está en el paquete y el manifiesto no lo lista"
    anexos = {n: b for n, b in archivos.items() if n.startswith("anexos/")}
    if huella_de_anexos(anexos) != manifiesto.get("huella_anexos"):
        return "los anexos no coinciden con la huella de anexos del manifiesto"
    return None


# --- anterioridad y banner -------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Anterioridad:
    avisos: tuple[str, ...]
    ya_recibido: bool
    ultima_recibida: str  # «versión 004 del 2026-11-03» o «» si es la primera


def evaluar_anterioridad(
    manifiesto: Mapping[str, Any],
    cadena: Mapping[str, Any],
    huellas_de_anexos: Mapping[str, Sequence[str]],
    sha256: str,
    previos: Sequence[Mapping],
) -> Anterioridad:
    """§6.5. `previos`: lo ya recibido del mismo proyecto y emisor, del más viejo al más nuevo,
    con `huella_archivo`, `paquete_id`, `codigo`, `emitido`, `cadena` (JSON de `[[codigo,
    huella]...]`) y `huellas_anexos` (JSON `{anexo: [huella...]}`). Defensa PARCIAL: un revisor que
    nunca recibió un paquete más nuevo, otro revisor o una base restaurada no la tienen."""
    avisos: list[str] = []
    for p in previos:
        if p["huella_archivo"] == sha256 or p["paquete_id"] == manifiesto.get("paquete_id"):
            return Anterioridad(
                (f"Ya recibió este mismo paquete el {_dia(p['fecha'])}.",), True, _ultima(previos)
            )
    if not previos:
        return Anterioridad((), False, "")
    ultimo = previos[-1]
    hay = [[e["codigo"], e["huella_eslabon"]] for e in cadena["eslabones"]]
    vista = json.loads(ultimo["cadena"])
    comun = min(len(hay), len(vista))
    if hay[:comun] != vista[:comun]:
        donde = next(i for i in range(comun) if hay[i] != vista[i])
        avisos.append(
            f"Este paquete reescribe la historia: la versión {vista[donde][0]} que recibió el "
            f"{_dia(ultimo['fecha'])} tenía otra huella."
        )
    elif len(hay) <= len(vista):
        avisos.append(
            f"Este paquete es anterior a uno que ya recibió (versión {ultimo['codigo']} del "
            f"{_dia(ultimo['emitido'])})."
        )
    antes = json.loads(ultimo["huellas_anexos"])
    for anexo, huellas in sorted(antes.items()):
        faltan = set(huellas) - set(huellas_de_anexos.get(anexo, ()))
        if faltan:
            avisos.append(
                f"{len(faltan)} entrada(s) de {anexo} que recibió el {_dia(ultimo['fecha'])} "
                "ya no vienen."
            )
    return Anterioridad(tuple(avisos), False, _ultima(previos))


def _dia(valor: Any) -> str:
    return valor.date().isoformat() if isinstance(valor, datetime) else str(valor)[:10]


def _ultima(previos: Sequence[Mapping]) -> str:
    if not previos:
        return ""
    ultimo = previos[-1]
    return f"versión {ultimo['codigo']} del {_dia(ultimo['emitido'])}"


def banner(
    v: Verificacion, nombre_seguro: Callable[[str], str] = lambda texto: texto
) -> tuple[str, str]:
    """`(color, texto)` del banner de estado (S3 §8.3). `nombre_seguro` escapa lo que viene del
    paquete: la interfaz le pasa `texto_seguro`."""
    emitido = str((v.manifiesto or {}).get("emitido", ""))[:10]
    quien = nombre_seguro(v.empresa_declarada or "una empresa que no se indica")
    if v.estado == VERIFICADO:
        extra = " (clave retirada después)" if v.retirada else ""
        return "verde", (
            f"Verificado: emitido por {nombre_seguro(v.empresa_verificada or '')} el {emitido}. "
            f"No se alteró desde que se firmó.{extra}"
        )
    if v.estado == NO_VERIFICADO:
        razones = {
            "sin_firma": "El paquete no está firmado: las huellas solo prueban que no se dañó "
            "por accidente, no que nadie lo cambió.",
            "empresa_no_registrada": "Su clave no está registrada en esta instalación.",
            "revocada": "Su clave fue revocada.",
            "retirada_tarde": "Su clave se retiró antes de que usted recibiera el paquete.",
        }
        return "ambar", (
            f"No verificado: dice venir de {quien}, pero no se pudo comprobar. "
            f"{razones.get(v.motivo, '')} Se audita igual."
        )
    if v.estado == ALTERADO:
        return "rojo", (
            f"Alterado: {nombre_seguro(v.detalle)}. No confíe en este paquete; pida uno nuevo."
        )
    return "rojo", f"Rechazado: {nombre_seguro(v.detalle)}"
