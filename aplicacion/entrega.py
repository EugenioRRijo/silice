"""Entregar el paquete auditado, sin Streamlit (spec S3 §8.2, UC-22; RF-85).

Vive en la capa de aplicación (RM-1, ola 4 de la sesión 2b): la usan la pantalla Streamlit
(`ui/entrega.py` la reexporta) y la API (`api/rutas/entregas.py`).

Orquesta lo que `core`, `paquete`, `seguridad` y `adapters.espacio` no pueden orquestar entre sí
(el núcleo no conoce a los demás): el anexo de espacio, los anexos de S1, S2 y S4, la cadena, el
informe del emisor, la firma y el registro en `evento_acceso`. La base del caso **no cambia**: lo
único que se escribe es el registro de la entrega en la base de la instalación.

`anexos_de_cadena` es el proveedor que `guardar_presupuesto(..., anexos_de=...)` y
`verificar_cadena` usan para que la cadena cubra el espacio de la versión: lo pasa todo
camino que escribe `esp_*` (la hoja, los sembradores).
"""

from __future__ import annotations

import hashlib
import unicodedata
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import TypedDict, cast

from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from adapters.espacio import cargar_espacio
from adapters.espacio.serie import espacio_a_objeto
from aplicacion.proyectos import proyecto_por_nombre
from aplicacion.texto_cadena import mensaje_legible
from asistente import registro as registro_ia
from core import models
from core.budget import cadena, canonico
from core.contracts.verificacion import Severidad
from core.models.cadena import EslabonVersion
from paquete import anexos as anexos_paquete
from paquete.exportar import Emisor, construir_paquete
from paquete.formato import CAMPO_MARCA_EN_INFORME, EXTENSION
from paquete.verificar import armar_cadena_json
from seguridad import empresas, eventos
from seguridad.modelo import ClaveEmpresa

__all__ = [
    "Entrega",
    "EstadoDeLaCadena",
    "EntregaRechazada",
    "Resumen",
    "anexos_de_cadena",
    "anexo_de_ia",
    "anexos_del_paquete",
    "con_anexos_de_cadena",
    "entregar",
    "estado_de_la_cadena",
    "marca_de_no_aprobada",
    "nombre_de_archivo",
    "resumen_de_entrega",
]

NOMBRE_ANEXO_ESPACIO = "anexos/espacio.json"
FORMATO_INFORME = "silice-informe"
TEXTO_NO_APROBADA = "Versión NO aprobada"


class _QuienExporta(TypedDict):
    """Quién queda en el registro de acceso de la firma y la exportación."""

    login: str
    ip: str


class EntregaRechazada(ValueError):  # noqa: N818
    """No se puede entregar; el mensaje dice por qué (22c, 22e, 22f)."""


def _aviso_de_sellado_legado(version: models.Presupuesto) -> str:
    return (
        f"La versión {version.codigo} se selló antes de la corrección de cifras y no puede "
        "entregarse tal cual; confirme una versión nueva (quedará sellada con la cifra "
        "corregida) y entregue esa."
    )


def marca_de_no_aprobada(
    session: Session, version: models.Presupuesto, ahora: datetime
) -> dict[str, str | None] | None:
    """La marca «Versión NO aprobada» de un paquete, o `None` si la versión es una aprobada (con o
    sin observaciones). Lleva la fecha de la entrega y, si la hay, la última aprobada de la obra
    (la que no se eligió). Si la carpeta no tiene la tabla de aprobaciones nada consta como
    aprobado y se marca: ante la duda, rotular. Cualquier otro fallo de la base (ocupada, ilegible)
    sube como `SQLAlchemyError`: la ruta lo dice como 503 y no se genera el paquete.
    Importa `aprobaciones` aquí porque ese módulo importa `anexos_de_cadena` de este."""
    from aplicacion import aprobaciones  # noqa: PLC0415  (import circular)

    referencia = str(version.proyecto_id)
    try:
        estado = aprobaciones.estados(session, referencia).get(version.codigo)
        ultima = aprobaciones.ultima_aprobada(session, referencia)
    except OperationalError as error:
        # Solo la tabla ausente significa «aquí nunca hubo aprobaciones». Un «database is locked»
        # u otro fallo no se firma como «sin aprobada previa» (sería afirmar algo falso): sube.
        if "no such table" not in str(error.orig):
            raise
        estado, ultima = None, None
    if estado is not None and estado.estado in aprobaciones.APROBADAS:
        return None
    return {
        "texto": TEXTO_NO_APROBADA,
        "fecha": ahora.date().isoformat(),
        "ultima_aprobada": ultima,
    }


def anexos_de_cadena(session: Session, version: models.Presupuesto) -> Mapping[str, bytes]:
    """Los anexos que la cadena cubre: solo el espacio, y solo si la versión lo tiene."""
    espacio = cargar_espacio(session, version.id)
    if espacio.vacio:
        return {}
    return {NOMBRE_ANEXO_ESPACIO: canonico.json_canonico(espacio_a_objeto(espacio))}


def anexo_de_ia(session: Session, version: models.Presupuesto) -> bytes | None:
    """`anexos/ia.json` del asistente (S4, `asistente.registro.anexo_ia`): las sesiones con
    propuestas aceptadas y guardadas hasta esta versión, sin fichas ni costos ni claves (RV-19).
    `None` si no hay ninguna o si la base aún no tiene el registro de IA. Como en
    `marca_de_no_aprobada`, solo la tabla ausente significa eso: un «database is locked» u otro
    fallo sube como `SQLAlchemyError` (503 en la ruta), porque firmar el paquete sin el anexo
    diría que la IA no participó."""
    try:
        return registro_ia.anexo_ia(session.connection(), version.proyecto.nombre, version.codigo)
    except OperationalError as error:
        if "no such table" not in str(error.orig):
            raise
        return None


def anexos_del_paquete(
    session: Session, version: models.Presupuesto, ia: bytes | None = None
) -> dict[str, bytes]:
    """Los anexos que viajan: espacio (cubierto por la cadena), reajuste de S1, control de S2 y el
    registro de IA (el que se pasa en `ia` o, si no, el del asistente). Los de S1, S2 y S4 llevan
    huella por entrada y no tienen cadena propia (límite declarado)."""
    if ia is None:
        ia = anexo_de_ia(session, version)
    salida = dict(anexos_de_cadena(session, version))
    reajuste = anexos_paquete.anexo_de_tablas(
        session, "reajuste", anexos_paquete.TABLAS_DE_REAJUSTE, version.proyecto_id
    )
    control = anexos_paquete.anexo_de_tablas(
        session, "control", anexos_paquete.TABLAS_DE_CONTROL, version.proyecto_id
    )
    if reajuste is not None:
        salida["anexos/reajuste.json"] = reajuste
    if control is not None:
        salida["anexos/control.json"] = control
    if ia is not None:
        salida["anexos/ia.json"] = ia
    return salida


def _cadena_json(session: Session, version: models.Presupuesto) -> bytes:
    proyecto = version.proyecto
    codigos = {v.id: v.codigo for v in proyecto.presupuestos}
    eslabones = [
        e for e in cadena.eslabones_de(session, proyecto) if e.presupuesto_id <= version.id
    ]
    objetos, cambios = [], {}
    for e in eslabones:
        objetos.append(
            {
                "codigo": codigos[e.presupuesto_id],
                "anterior": e.anterior,
                "huella_contenido": e.huella_contenido,
                "huella_cambios": e.huella_cambios,
                "huella_anexos": e.huella_anexos,
                "huella_eslabon": e.huella_eslabon,
                "usuario": e.usuario,
                "fecha_hora": cadena.texto_de_fecha(e.fecha_hora),
                "tipo": e.tipo,
                "version_formato": e.version_formato,
            }
        )
        registros = session.scalars(
            select(models.RegistroCambio)
            .where(models.RegistroCambio.version_resultante_id == e.presupuesto_id)
            .order_by(models.RegistroCambio.id)
        )
        filas = [cadena.fila_de_cambio(r) for r in registros]
        if filas:
            cambios[codigos[e.presupuesto_id]] = filas
    return canonico.json_canonico(armar_cadena_json(objetos, cambios))


def con_anexos_de_cadena(session: Session) -> Session:
    """La sesión de una pantalla que guarda versiones con su espacio: la cadena lo cubre."""
    return cadena.anexos_por_omision(session, anexos_de_cadena)


@dataclass(frozen=True, slots=True)
class EstadoDeLaCadena:
    """Lo que la pestaña Trazabilidad dice de la cadena de un proyecto (S3 §6.4 y §6.5)."""

    integra: bool
    mensaje: str
    declaracion: str | None  # «Versiones 001 a 004 selladas el …», si hay retroactivas
    # El código de la versión donde se rompió, o None si está íntegra (F4, Tarea 6: Versiones lo
    # dice sin leer el texto de `mensaje`).
    rota_en: str | None = None


def estado_de_la_cadena(session: Session, proyecto_nombre: str) -> EstadoDeLaCadena | None:
    """Verifica la cadena del proyecto recalculando cada huella; `None` si el proyecto no existe."""
    proyecto = proyecto_por_nombre(session, proyecto_nombre)
    if proyecto is None:
        return None
    resultado = cadena.verificar_cadena(session, proyecto, anexos_de=anexos_de_cadena)
    return EstadoDeLaCadena(
        resultado.integra,
        mensaje_legible(resultado),
        cadena.texto_retroactivo(session, proyecto),
        None if resultado.fallo is None else resultado.fallo.codigo_version,
    )


@dataclass(frozen=True, slots=True)
class Resumen:
    """Lo que la pantalla muestra antes de pedir la contraseña (UC-22 paso 2)."""

    codigo: str
    total: Decimal
    hallazgos_por_severidad: Mapping[str, int]
    cadena_integra: bool
    mensaje_de_cadena: str
    empresa: str | None
    firma_disponible: bool
    anexos: tuple[str, ...]
    entregable: bool = True  # False: sellada antes de VB-1; el mensaje de cadena lo explica

    @property
    def total_canonico(self) -> str:
        """El total en el texto canónico de la cadena (`core.budget.canonico.texto_decimal`, sin
        exponente), «0» si no hay; el mismo texto que firma la huella. La ruta de entregas lo
        toma de aquí, sin entrar a `core.budget` (lote 8 de validación, 2026-12-09)."""
        return canonico.texto_decimal(self.total) or "0"


def resumen_de_entrega(
    session: Session, instalacion: Session, version: models.Presupuesto
) -> Resumen:
    resultado = cadena.verificar_cadena(session, version.proyecto, anexos_de=anexos_de_cadena)
    mensaje = mensaje_legible(resultado)
    entregable = True
    if resultado.integra and cadena.formato_de_sellado(session, version) == "legado":
        entregable, mensaje = False, f"{mensaje}. {_aviso_de_sellado_legado(version)}"
    empresa = empresas.empresa_propia(instalacion)
    severidades: dict[str, int] = {}
    for h in session.scalars(
        select(models.Hallazgo).where(models.Hallazgo.presupuesto_id == version.id)
    ):
        nombre = Severidad(h.severidad).name
        severidades[nombre] = severidades.get(nombre, 0) + 1
    return Resumen(
        codigo=version.codigo,
        total=sum((r.total for r in version.partidas), Decimal(0)),
        hallazgos_por_severidad=severidades,
        cadena_integra=resultado.integra,
        mensaje_de_cadena=mensaje,
        empresa=empresa.nombre if empresa else None,
        firma_disponible=empresas.clave_activa(instalacion) is not None,
        anexos=tuple(sorted(anexos_del_paquete(session, version))),
        entregable=entregable,
    )


@dataclass(frozen=True, slots=True)
class Entrega:
    datos: bytes
    nombre: str
    sha256: str
    paquete_id: str
    firmado: bool


def nombre_de_archivo(proyecto: str, codigo: str) -> str:
    """`PROYECTO-codigo.silice` con solo caracteres seguros: ASCII, para que viaje en una cabecera
    `Content-Disposition` (latin-1) sin romperla; lo que no tiene equivalente ASCII se descarta."""
    ascii_ = unicodedata.normalize("NFKD", proyecto).encode("ascii", "ignore").decode("ascii")
    limpio = "".join(c if c.isalnum() else "-" for c in ascii_).strip("-")[:60] or "proyecto"
    codigo_seguro = "".join(
        c if c.isascii() and (c.isalnum() or c in "._") else "-" for c in codigo
    )
    return f"{limpio}-{codigo_seguro}{EXTENSION}"


def entregar(
    session: Session,
    instalacion: Session,
    version: models.Presupuesto,
    *,
    usuario: str,
    ahora: datetime,
    version_silice: str,
    destinatario: str | None = None,
    contrasena_clave: str | None = None,
    ia: bytes | None = None,
    ip: str = "",
) -> Entrega:
    """Genera el `.silice` de `version` en memoria. Con `contrasena_clave` lo firma (la UI ya
    exigió el propio equipo). `EntregaRechazada` si la cadena está rota (22c) o la versión no
    está sellada; `ContrasenaDeClaveIncorrecta` (22b) y `PaqueteRechazado` (22f) propagan."""
    resultado = cadena.verificar_cadena(session, version.proyecto, anexos_de=anexos_de_cadena)
    if not resultado.integra:
        raise EntregaRechazada(mensaje_legible(resultado))
    eslabon = session.get(EslabonVersion, version.id)
    if eslabon is None:
        raise EntregaRechazada(f"La versión {version.codigo} no está sellada.")
    if cadena.formato_de_sellado(session, version) == "legado":
        # Entregarla reintroduciria VB-1: un paquete verificable pero que Revisar no puede leer.
        raise EntregaRechazada(_aviso_de_sellado_legado(version))
    estructura = canonico.estructura(session, version)
    marca = marca_de_no_aprobada(session, version, ahora)
    privada, huella_clave = None, None
    if contrasena_clave is not None:
        privada = empresas.abrir_privada(instalacion, contrasena_clave)
        # `abrir_privada` acaba de abrir la clave activa (si no la hay, lanza): existe.
        huella_clave = cast(ClaveEmpresa, empresas.clave_activa(instalacion)).huella
    empresa = empresas.empresa_propia(instalacion)
    total = sum((r.total for r in version.partidas), Decimal(0))
    paquete_id = str(uuid.uuid4())
    informe = {
        "formato": FORMATO_INFORME,
        "version_formato": 1,
        "codigo": version.codigo,
        "hallazgos": estructura["hallazgos"],
    }
    if marca is not None:  # la portada del paquete: lo primero que lee quien lo abre
        informe[CAMPO_MARCA_EN_INFORME] = marca
    datos = construir_paquete(
        presupuesto=canonico.json_canonico(estructura),
        informe=canonico.json_canonico(informe),
        cadena=_cadena_json(session, version),
        anexos=anexos_del_paquete(session, version, ia),
        emisor=Emisor(empresa.nombre if empresa else None, huella_clave, usuario),
        destinatario=destinatario,
        proyecto=version.proyecto.nombre,
        codigo=version.codigo,
        moneda=version.moneda,
        total=canonico.texto_decimal(total) or "0",
        ultima_huella=eslabon.huella_eslabon,
        ahora=ahora,
        version_silice=version_silice,
        privada=privada,
        paquete_id=paquete_id,
        no_aprobada=marca,
    )
    sha = hashlib.sha256(datos).hexdigest()
    # UC-22 paso 5: SHA-256, `paquete_id`, versión y el usuario que entregó.
    # T20: el sello de la versión (su eslabón) dice cuál salió aunque su código se repita.
    # D4: una entrega de una versión no aprobada lo dice en su propio rastro.
    sin_aprobar = (
        ""
        if marca is None
        else "version NO aprobada ("
        + (
            f"ultima aprobada {marca['ultima_aprobada']}"
            if marca["ultima_aprobada"]
            else "sin aprobada previa"
        )
        + "); "
    )
    detalle = (
        f"{paquete_id}; version {version.codigo}; sha256 {sha}; usuario {usuario}; "
        f"{sin_aprobar}sello_version {eslabon.huella_eslabon}"
    )
    quien: _QuienExporta = {"login": usuario[:60], "ip": ip}  # consultable en el registro de acceso
    if privada is not None:
        eventos.registrar(instalacion, "firma", ahora, detalle=detalle, **quien)
    eventos.registrar(instalacion, "paquete exportado", ahora, detalle=detalle, **quien)
    instalacion.commit()
    return Entrega(
        datos,
        nombre_de_archivo(version.proyecto.nombre, version.codigo),
        sha,
        paquete_id,
        privada is not None,
    )
