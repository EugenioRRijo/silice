"""El peldaño 1 de la medición de IA: la prueba de contrato de Gemini en la capa gratuita
(diseño de la corrida, §3 y §7; bitácora del carril de A, «Para el peldaño 1»).

Lo corre Eugenio en su equipo, con su clave del proyecto de Google SIN facturación (guía:
`docs/guias/peldano-1.md`). Prueba las dos capacidades: A (lectura de cotizaciones, 3 casos) y,
cuando A termina, B (revisión de sentido, un libro y como mucho 2 turnos; F11 del peldaño 3). Tres
órdenes:

    uv run python -m scripts.medicion_ia.peldano_1 guardar-clave
    uv run python -m scripts.medicion_ia.peldano_1 correr --carpeta C:\\SiliceCorridas\\peldano-1
    uv run python -m scripts.medicion_ia.peldano_1 borrar-clave

- `guardar-clave` pide la clave sin eco (`getpass`), la valida con `es_clave_de_google` y la guarda
  con `ClaveDeIA` (`asistente/clave.py`: `keyring`, servicio `silice-ia`) bajo el identificador
  `tesis-gemini-gratis` (`grabaciones.GRATIS`). Nunca la imprime, ni entera ni en parte.
- `correr` envía los casos de `RUTAS` (construidos, del banco de DESARROLLO; nunca el de
  evaluación) con `ClienteUnoPorUno` + `TransporteHTTP` y el conductor `Corrida`, en una carpeta
  FUERA del repositorio. Como mucho `MAXIMO_DE_ENVIOS` peticiones por vez, con
  `SEGUNDOS_ENTRE_ENVIOS` o más entre una y otra; ante un 429 o el límite diario queda EN_PAUSA y
  dice cuándo reintentar; reanudar no reenvía lo ya grabado (`Corrida.correr`). Al terminar
  escribe `informe.md` en la carpeta y lo resume en pantalla.
- B (F11): el `.xlsx` de `LIB-01` no se versiona (D4) ni sale idéntico byte a byte, así que se
  genera en `BANCO_B`, dentro de la carpeta de la corrida, con la semilla del banco de desarrollo;
  antes de enviar NADA, su vista leída del `.xlsx` con el lector del producto tiene que ser la
  versionada en `VISTAS_DE_B` (es lo que sale), y el banco se abre sellado con su manifiesto
  (`BancoSellado`) para que el libro sea un `CasoConstruido`. Las rondas son las del peldaño 3
  (`ronda_de_sentido` y `correr_ronda`, k = 1), y A se corre conociendo las de B (S3).
- `borrar-clave` quita la clave del almacén al acabar.

El cuerpo de un error de Google se guarda tapado (`errores_de_google.jsonl`): es lo que dice qué
parámetro rechazó. `TransporteHTTP` no lo copia a su error a propósito (podría repetir la clave);
aquí se lee del `abrir` y se tapa todo formato de clave antes de escribirlo. Nada se copia a
`tests/fixtures/`: eso lo hace Claude después, revisando las respuestas.
"""

from __future__ import annotations

import argparse
import getpass
import json
import sys
import time
import traceback
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any, Final, cast

from pydantic import ValidationError

from asistente.clave import almacen_del_sistema
from asistente.cotizaciones.casos_construidos import (
    MARCA_DE_EVALUACION,
    BancoSellado,
    CasoConstruido,
    CasoInvalido,
)
from asistente.cotizaciones.esquema import LecturaDeCotizacion, LineaDeCotizacion
from asistente.cotizaciones.huella import huella_de_caso
from asistente.cotizaciones.servicio import HERRAMIENTA_DE_LECTURA, TOPES
from asistente.proveedores.gemini import (
    LIMITE_DIARIO,
    MODELO,
    RAZONAMIENTO,
    TEMPERATURA,
    ClienteUnoPorUno,
    TransporteHTTP,
    abrir_sin_redirecciones,
    peticion_gemini,
    turno_de_llamadas,
    turno_de_respuesta,
)
from asistente.sentido.revisor import ResultadoRevision, TopesDeRevision
from asistente.tarifas import tarifa_de
from scripts.medicion_ia import BancoInvalido, Formato, leer_json
from scripts.medicion_ia.banco_sentido import (
    CARPETA_FIXTURE,
    cargar_banco,
    generar_banco,
    vista_de_bytes,
)
from scripts.medicion_ia.capa_gratuita import (
    ENVIOS,
    ERRORES,
    SEGUNDOS_ENTRE_ENVIOS,
    Abrir,
    AlmacenNoSeguro,
    CarpetaNoPermitida,
    CuerpoDelError,
    Envio,
    FaltaKeyring,
    almacen_de_la_orden,
    almacen_del_equipo,
    borrar_clave,
    clave_guardada,
    cuando_reintentar,
    enviadas_en_24_horas,
    errores_de_google,
    guardar_clave,
    otra_corrida_abierta,
    tapar,
)
from scripts.medicion_ia.capa_gratuita import carpeta_de_la_corrida as _carpeta_de_la_capa
from scripts.medicion_ia.corrida import (
    Corrida,
    CorridaDetenida,
    CorridaEnCurso,
    EstadoDeCorrida,
)
from scripts.medicion_ia.extractor_ia import PeticionesDelBanco, peticiones_del_banco
from scripts.medicion_ia.grabaciones import (
    GRATIS,
    Grabacion,
    Peticion,
    leer_grabaciones,
    respuestas_por_clave,
)
from scripts.medicion_ia.manifiesto import manifiesto_de_b
from scripts.medicion_ia.sentido_ia import RondaDeSentido, correr_ronda, ronda_de_sentido

__all__ = [
    "BANCO_DE_DESARROLLO",
    "MAXIMO_DE_ENVIOS",
    "RUTAS",
    "SEGUNDOS_ENTRE_ENVIOS",
    "AlmacenNoSeguro",
    "CarpetaNoPermitida",
    "CasoNoPermitido",
    "almacen_del_equipo",
    "borrar_clave",
    "carpeta_de_la_corrida",
    "correr",
    "guardar_clave",
    "main",
    "otra_corrida_abierta",
    "peticiones_del_peldano",
]


RAIZ: Final = Path(__file__).resolve().parents[2]
#: El banco ficticio de DESARROLLO (generado con semilla). El de evaluación no se toca aquí.
BANCO_DE_DESARROLLO: Final = RAIZ / "tests" / "fixtures" / "cotizaciones"
#: Los casos del peldaño: tres cotizaciones de texto del banco de desarrollo.
RUTAS: Final = tuple(BANCO_DE_DESARROLLO / f"COT-00{n}.txt" for n in (1, 2, 3))
#: La huella de cada caso (`huella_de_caso`: SHA-256 con finales LF), fijada el 2026-12-17 (P5 de
#: la revisión de seguridad): un caso cambiado no se envía aunque siga en el banco.
HUELLAS: Final = {
    "COT-001.txt": "97e47b6f3bf815e3d1790a6a4b9d036c4e6615375db32be6d4da8932507596f8",
    "COT-002.txt": "87a07982045e8d9f0b95ceab7962ab5eae15f4720f1d3826e76b534c428cd6e4",
    "COT-003.txt": "225a4b2e814df0bca2acd403d78beda8173e32df9c02339352c102637009f2fe",
}
#: Lo más que sale de A en una vez (el peldaño es una prueba de contrato, no la corrida).
MAXIMO_DE_ENVIOS: Final = 3
#: Cuánto espera el transporte cada respuesta. El peldaño prueba el contrato, no el tope de 90 s de
#: RNF-32: en el peldaño 1c (2026-12-23) Helium tardó 60 s en una lectura y el transporte cortó a
#: los 90 s otras dos, que Google cuenta igual en el cupo del día y que dejaron a B sin salir.
#: El plazo de la corrida oficial no cambia aquí.
PLAZO_DEL_CONTRATO: Final = 300
#: B (F11): un libro del banco de desarrollo de sentido, con su vista versionada en `VISTAS_DE_B`,
#: generado en la subcarpeta `BANCO_B` de la corrida; como mucho sus turnos (el 1 y el de
#: corrección), después de A.
LIBRO_B: Final = "LIB-01"
VISTAS_DE_B: Path = CARPETA_FIXTURE
BANCO_B: Final = "banco-b"
MAXIMO_DE_B: Final = TopesDeRevision().turnos
INFORME: Final = "informe.md"
#: La marca de una carpeta de corrida del peldaño 1: solo una carpeta con ella (o vacía) se usa.
MARCA: Final = "peldano-1.marca"
#: Los parámetros que el peldaño confirma, y cómo puede nombrarlos un error de Google.
_PARAMETROS: Final = (
    ("temperature", ("temperature",)),
    ("thinkingLevel", ("thinkinglevel", "thinking_level", "thinkingconfig", "thinking_config")),
    ("responseFormat", ("responseformat", "response_format")),
    ("$defs o anyOf del esquema", ("$defs", "anyof", "any_of", "$ref")),
    ("maxOutputTokens", ("maxoutputtokens", "max_output_tokens")),
)

Salida = Callable[[str], None]


class CasoNoPermitido(ValueError):  # noqa: N818 (nombre de dominio)
    """Un caso que no es del banco de desarrollo de cotizaciones."""


# --- la carpeta y los casos -----------------------------------------------------------------------


def carpeta_de_la_corrida(carpeta: Path, raiz_repo: Path = RAIZ) -> Path:
    """`carpeta` resuelta si cae fuera de todo repositorio y, si ya existe, está vacía o es una
    corrida del peldaño 1 (tiene `MARCA`); la regla vive en `capa_gratuita`."""
    return _carpeta_de_la_capa(carpeta, MARCA, raiz_repo)


def peticiones_del_peldano(rutas: Sequence[Path]) -> PeticionesDelBanco:
    """Las peticiones de los casos `rutas` (k = 1), como las arma la medición: `CasoConstruido` y
    el cuerpo de `peticion_gemini`. Solo casos del índice del banco de desarrollo."""
    banco = BANCO_DE_DESARROLLO.resolve()
    indice = leer_json(banco / "indice.json")
    semilla = indice.get("semilla")
    if (
        not isinstance(semilla, int)
        or isinstance(semilla, bool)
        or indice.get("banco") == MARCA_DE_EVALUACION
    ):
        raise CasoNoPermitido("el banco de desarrollo no tiene la semilla de un banco generado")
    formatos = {
        c.get("archivo"): c.get("formato")
        for c in indice.get("cotizaciones", [])
        if isinstance(c, dict)
    }
    if not 1 <= len(rutas) <= MAXIMO_DE_ENVIOS:
        raise CasoNoPermitido(f"el peldaño 1 envía de 1 a {MAXIMO_DE_ENVIOS} casos")
    casos = []
    for ruta in rutas:
        archivo = Path(ruta).resolve()
        if archivo.parent != banco or archivo.name not in formatos:
            raise CasoNoPermitido(
                f"«{archivo.name}» no es un caso del banco de desarrollo de cotizaciones"
            )
        if huella_de_caso(archivo.read_bytes(), archivo.suffix) != HUELLAS.get(archivo.name):
            raise CasoNoPermitido(
                f"«{archivo.name}» no tiene la huella fijada para el peldaño 1: no se envía"
            )
        casos.append((archivo.stem, archivo, Formato(str(formatos[archivo.name]))))
    return peticiones_del_banco(casos, constructor=peticion_gemini, tarifa=tarifa_de(MODELO), k=1)


def libro_de_b(destino: Path, raiz_repo: Path = RAIZ) -> CasoConstruido:
    """El libro de B (F11) como caso construido: lo genera en `destino / BANCO_B` si falta, lo
    carga del banco abierto sellado con su manifiesto y exige que la vista de los bytes CARGADOS,
    los que se envían, sea la versionada (`CasoNoPermitido` si no: no se envía nada). Comparar
    sobre otra lectura del disco dejaba una ventana para cambiar el archivo (M1 de la revisión de
    seguridad de F11). El sellado en el momento no ancla nada por sí solo: solo hace del libro un
    `CasoConstruido`; el ancla es la vista versionada."""
    banco = Path(destino) / BANCO_B
    if not (banco / "indice.json").is_file():
        generar_banco(banco, raiz_repo=raiz_repo)
    try:
        versionada = cargar_banco(VISTAS_DE_B).libros[LIBRO_B]
    except KeyError:
        raise CasoNoPermitido(f"el banco de desarrollo de sentido no trae {LIBRO_B}") from None
    manifiesto = manifiesto_de_b(
        banco, None, modelo=MODELO, razonamiento=RAZONAMIENTO.lower(), temperatura=TEMPERATURA,
        raiz=raiz_repo,
    )  # fmt: skip
    sellado = BancoSellado.abrir(banco, manifiesto, str(manifiesto["sha256"]))
    caso = CasoConstruido.cargar(banco / f"{LIBRO_B}.xlsx", banco=sellado)
    if vista_de_bytes(caso.datos, caso.ruta.name, LIBRO_B) != versionada:
        raise CasoNoPermitido(
            f"el libro {LIBRO_B} de B no es el del banco de desarrollo (su vista no es la "
            "versionada): no se envía"
        )
    return caso


def _respuestas(carpeta: Path) -> dict[str, Grabacion]:
    return respuestas_por_clave(leer_grabaciones(carpeta / "grabaciones.jsonl"))


def ronda_de_b(caso: CasoConstruido, carpeta: Path) -> RondaDeSentido:
    """La ronda de B con lo grabado en `carpeta` (sin red): lo que falta enviar, k = 1."""
    return ronda_de_sentido(
        {LIBRO_B: caso}, _respuestas(carpeta), constructor=peticion_gemini,
        lector=turno_de_llamadas, tarifa=tarifa_de(MODELO), k=1,
    )  # fmt: skip


# --- el envío -------------------------------------------------------------------------------------


# --- el informe -----------------------------------------------------------------------------------


def _miles(numero: object) -> str:
    if isinstance(numero, int) and not isinstance(numero, bool):
        return f"{numero:,}".replace(",", ".")
    return str(numero)


def _coma(numero: float) -> str:
    return f"{numero:.1f}".replace(".", ",")


def _esquema(respuesta: Mapping[str, Any]) -> str:
    """Si la respuesta pasa el esquema estricto de A: la envoltura y cada línea."""
    turno = turno_de_respuesta(respuesta, herramienta=HERRAMIENTA_DE_LECTURA.nombre)
    if not turno.llamadas:
        return f"no pasa (no trae la lectura: {turno.motivo or turno.fin.value})"
    try:
        lectura = LecturaDeCotizacion.model_validate(turno.llamadas[0].argumentos)
    except ValidationError as error:
        return f"no pasa ({_primer_error(error, '')})"
    for numero, linea in enumerate(lectura.lineas, start=1):
        try:
            LineaDeCotizacion.model_validate(linea)
        except ValidationError as error:
            return f"no pasa ({_primer_error(error, f'línea {numero}, ')})"
    cuantas = len(lectura.lineas)
    return f"pasa ({cuantas} {'línea' if cuantas == 1 else 'líneas'})"


def _primer_error(error: ValidationError, prefijo: str) -> str:
    primero = error.errors()[0]
    donde = ".".join(str(parte) for parte in primero["loc"]) or "la lectura"
    return f"{prefijo}{donde}: {primero['type']}"


def _fin(respuesta: Mapping[str, Any]) -> str:
    candidatos = respuesta.get("candidates")
    if isinstance(candidatos, list) and candidatos and isinstance(candidatos[0], dict):
        return str(candidatos[0].get("finishReason") or "sin finishReason")
    bloqueo = respuesta.get("promptFeedback")
    if isinstance(bloqueo, dict) and bloqueo.get("blockReason"):
        return f"bloqueada ({bloqueo['blockReason']})"
    return "sin candidatos"


def _uso(respuesta: Mapping[str, Any]) -> str:
    meta = respuesta.get("usageMetadata")
    if not isinstance(meta, dict) or not meta:
        return "no vino"
    return "; ".join(f"{campo} = {_miles(valor)}" for campo, valor in meta.items())


def _parametros_nombrados(texto: str) -> list[str]:
    minusculas = texto.lower()
    return [nombre for nombre, marcas in _PARAMETROS if any(m in minusculas for m in marcas)]


def _texto_del_error(error: Mapping[str, Any]) -> str:
    estado = f" ({error['estado']})" if "estado" in error else ""
    mensaje = f": «{error['mensaje']}»" if "mensaje" in error else ""
    codigo = error.get("codigo")
    return f"Google respondió {codigo if codigo is not None else 'sin código'}{estado}{mensaje}"


def _caso(
    clave: str, respuestas: Mapping[str, Any], fallas: Sequence[str],
    errores: Sequence[Mapping[str, Any]],
) -> tuple[list[str], str]:  # fmt: skip
    """Las líneas del informe de un caso y su resumen de una línea para la pantalla."""
    respuesta = respuestas.get(clave)
    if respuesta is not None:
        fin, esquema = _fin(respuesta), _esquema(respuesta)
        lineas = [
            "- Respondió: sí",
            f"- finishReason: {fin}",
            f"- Esquema estricto de A: {esquema}",
            f"- usageMetadata: {_uso(respuesta)}",
            f"- modelVersion: {respuesta.get('modelVersion') or 'no vino'}",
        ]
        return lineas, f"respondió ({fin}); esquema: {esquema}"
    lineas = ["- Respondió: no"]
    resumen = "todavía no se envió"
    for falla in fallas:
        lineas.append(f"- Falla pasajera: {falla}")
        resumen = f"falla pasajera ({falla})"
    for error in errores:
        texto = _texto_del_error(error)
        lineas.append(f"- {texto}")
        resumen = texto
        if nombrados := _parametros_nombrados(str(error.get("mensaje", ""))):
            lineas.append(f"- Parámetros que nombra el error: {', '.join(nombrados)}")
            resumen += f" [rechazó: {', '.join(nombrados)}]"
    return lineas, resumen


def _llamadas(respuesta: Mapping[str, Any]) -> str:
    """Los nombres de las funciones que pidió el modelo en un turno de B, en su orden."""
    candidatos = respuesta.get("candidates")
    primero = candidatos[0] if isinstance(candidatos, list) and candidatos else None
    contenido = primero.get("content") if isinstance(primero, dict) else None
    partes = contenido.get("parts") if isinstance(contenido, dict) else None
    if not isinstance(partes, list):
        return "ninguna"
    llamadas = [p.get("functionCall") for p in partes if isinstance(p, dict)]
    nombres = [
        ll["name"] for ll in llamadas if isinstance(ll, dict) and isinstance(ll.get("name"), str)
    ]
    return ", ".join(nombres) or "ninguna"


def _seccion_de_b(
    ronda: RondaDeSentido | None, a_completa: bool, respuestas: Mapping[str, Any],
    fallas: Mapping[str, Sequence[str]], errores: Sequence[Mapping[str, Any]],
) -> tuple[list[str], list[str]]:  # fmt: skip
    """Las líneas de B en el informe y en la pantalla."""
    texto = ["", "## Revisión de sentido (B)", "", f"- Libro: {LIBRO_B} (banco de desarrollo)"]
    if ronda is None:
        return texto, []
    if not a_completa:
        texto.append("- B espera a que A termine: todavía no se envió.")
        return texto, [f"  {LIBRO_B}: espera a que A termine"]
    pantalla = []
    for clave, (libro, _r, turno) in sorted(ronda.de_quien.items(), key=lambda c: c[1][2]):
        respuesta = respuestas.get(clave)
        if respuesta is not None:
            fin, llamadas = _fin(respuesta), _llamadas(respuesta)
            lineas = [
                "- Respondió: sí",
                f"- finishReason: {fin}",
                f"- Funciones que pidió: {llamadas}",
                f"- usageMetadata: {_uso(respuesta)}",
                f"- modelVersion: {respuesta.get('modelVersion') or 'no vino'}",
            ]
            resumen = f"respondió ({fin}); pidió: {llamadas}"
        else:
            propios = [e for e in errores if e["clave"] == clave]
            lineas, resumen = _caso(clave, respuestas, fallas.get(clave, []), propios)
        texto += ["", f"### {libro}, turno {turno}", "", *lineas]
        pantalla.append(f"  {libro}, turno {turno}: {resumen}")
    resultado = ronda.revisiones.get((LIBRO_B, 1))
    if ronda.completa and isinstance(resultado, ResultadoRevision):
        texto += [
            "", "### Resultado de la revisión", "",
            f"- Cómo terminó: {resultado.motivo_fin.value}",
            f"- Avisos aceptados: {len(resultado.avisos)}; rechazados: {resultado.rechazados}; "
            f"repetidos: {resultado.repetidos}; descartados: {resultado.descartados}",
            f"- Turnos: {resultado.turnos}",
        ]  # fmt: skip
    elif resultado is not None and not isinstance(resultado, ResultadoRevision):
        texto.append(f"- No se revisó: {resultado}")
    return texto, pantalla


def _informe(  # noqa: PLR0913 (lo que dice cómo quedó la corrida)
    carpeta: Path, lote: PeticionesDelBanco, estado: str, ahora: float,
    ronda_b: RondaDeSentido | None = None, a_completa: bool = False,
) -> tuple[str, list[str]]:  # fmt: skip
    respuestas: dict[str, Any] = {}
    fallas: dict[str, list[str]] = {}
    for grabacion in leer_grabaciones(carpeta / "grabaciones.jsonl"):
        if grabacion.respuesta_cruda is not None:
            respuestas[grabacion.clave] = grabacion.respuesta_cruda
        elif grabacion.falla_tecnica is not None:
            fallas.setdefault(grabacion.clave, []).append(grabacion.falla_tecnica)
    errores = errores_de_google(carpeta)
    esquema = json.dumps(HERRAMIENTA_DE_LECTURA.esquema)
    texto = [
        "# Peldaño 1: lectura de cotizaciones con Gemini (capa gratuita)",
        "",
        f"- Fecha: {datetime.fromtimestamp(ahora).strftime('%d/%m/%Y %H:%M')}",
        f"- Estado: {estado}",
        f"- Modelo: {MODELO}",
        "",
        "## Lo que se envió en cada petición (A, salvo la última línea)",
        "",
        f"- temperature: {_coma(TEMPERATURA)}",
        f"- thinkingLevel: {RAZONAMIENTO}",
        f"- maxOutputTokens: {_miles(TOPES.fichas_de_salida)}",
        "- responseFormat con el esquema de la lectura "
        f"(lleva $defs: {'sí' if '$defs' in esquema else 'no'}; "
        f"lleva anyOf: {'sí' if 'anyOf' in esquema else 'no'})",
        "- En B (revisión de sentido): sin responseFormat; las herramientas como "
        f"functionDeclarations (modo ANY) y maxOutputTokens: {_miles(TopesDeRevision().salida)}",
        "",
        "## Caso por caso",
    ]
    pantalla = []
    for (id_, _r), clave in sorted(lote.clave_de.items()):
        lineas, resumen = _caso(
            clave, respuestas, fallas.get(clave, []), [e for e in errores if e["clave"] == clave]
        )
        texto += ["", f"### {id_}", "", *lineas]
        pantalla.append(f"  {id_}: {resumen}")
    texto += ["", "## Los parámetros", ""]
    if respuestas:
        texto.append(
            "Google aceptó la petición con temperature, thinkingLevel, responseFormat y "
            "maxOutputTokens: al menos una respuesta llegó con todos ellos."
        )
    nombrados = sorted({n for e in errores for n in _parametros_nombrados(str(e.get("mensaje")))})
    if nombrados:
        texto.append(f"Algún error de Google nombra: {', '.join(nombrados)}.")
    if not respuestas and not nombrados:
        texto.append("Todavía no hay respuesta que lo confirme.")
    de_b, en_pantalla = _seccion_de_b(ronda_b, a_completa, respuestas, fallas, errores)
    return "\n".join(texto + de_b) + "\n", pantalla + en_pantalla


# --- la corrida -----------------------------------------------------------------------------------


def _correr_a_y_b(
    abrir_corrida: Callable[[int], Corrida], lote: PeticionesDelBanco,
    caso_b: CasoConstruido | None, carpeta: Path,
) -> tuple[EstadoDeCorrida, bool]:  # fmt: skip
    """A primero, con su cupo (`MAXIMO_DE_ENVIOS`); con A completa, B con el suyo (`MAXIMO_DE_B`:
    sus turnos) hasta que su ronda esté completa o la corrida no termine. A se corre conociendo
    las peticiones de B que faltan: un corte a mitad de B se reconcilia con ellas al reanudar (S3
    del peldaño 3). Devuelve el estado y si A quedó completa."""
    # `PeticionDeCaso` y `PeticionDeSentido` tienen los campos que la corrida lee de una `Peticion`.
    pendientes = list(ronda_de_b(caso_b, carpeta).peticiones) if caso_b is not None else []
    with abrir_corrida(MAXIMO_DE_ENVIOS) as corrida:
        estado = corrida.correr(
            cast("list[Peticion]", list(lote.peticiones)),
            conocidas=cast("list[Peticion]", pendientes),
        ).estado
    if estado is not EstadoDeCorrida.COMPLETA or caso_b is None:
        return estado, estado is EstadoDeCorrida.COMPLETA
    with abrir_corrida(MAXIMO_DE_B) as corrida:
        for _ in range(MAXIMO_DE_B):
            ronda = ronda_de_b(caso_b, carpeta)
            if ronda.completa:
                return estado, True
            estado = correr_ronda(corrida, ronda)[1].estado
            if estado is not EstadoDeCorrida.COMPLETA:
                return estado, True
    if not ronda_de_b(caso_b, carpeta).completa:
        estado = EstadoDeCorrida.EN_PAUSA
    return estado, True


def correr(  # noqa: PLR0913 (las piezas inyectadas: ninguna prueba abre la red)
    carpeta: Path,
    *,
    clave: str,
    rutas: Sequence[Path] = RUTAS,
    abrir: Abrir = abrir_sin_redirecciones,
    reloj: Callable[[], float] = time.time,
    esperar: Callable[[float], None] = time.sleep,
    salida: Salida = print,
    raiz_repo: Path = RAIZ,
    con_b: bool = True,
) -> int:
    """Envía los casos uno por uno (A y, con `con_b`, después B), escribe el informe y devuelve el
    código de salida: 0 si todos respondieron, 1 si quedó en pausa o se detuvo, 2 si no se envió
    nada."""
    try:
        destino = carpeta_de_la_corrida(carpeta, raiz_repo)
        lote = peticiones_del_peldano(rutas)
        cuerpos = CuerpoDelError(abrir)
        http = TransporteHTTP(clave, abrir=cuerpos, segundos=PLAZO_DEL_CONTRATO)
    except (CarpetaNoPermitida, CasoNoPermitido, CasoInvalido, BancoInvalido, ValueError) as error:
        salida(f"No se envió nada: {tapar(str(error))}")
        return 2
    if lote.negadas:
        salida(f"No se envió nada: el servicio negó {lote.negadas[0][0]} ({lote.negadas[0][1]}).")
        return 2
    destino.mkdir(parents=True, exist_ok=True)
    marca = destino / MARCA
    if not marca.is_file():
        marca.write_text(
            "Carpeta de una corrida del peldaño 1 de la medición de IA de Sílice.\n",
            encoding="utf-8",
        )
    try:
        caso_b = libro_de_b(destino, raiz_repo) if con_b else None
    except (CasoNoPermitido, CasoInvalido, BancoInvalido, ValueError, KeyError, OSError) as error:
        salida(f"No se envió nada: {tapar(str(error))}")
        return 2
    transporte = Envio(http, cuerpos, destino / ERRORES, reloj)
    archivo = destino / ENVIOS
    por_vez = MAXIMO_DE_ENVIOS + (MAXIMO_DE_B if caso_b is not None else 0)

    def abrir_corrida(maximo: int) -> Corrida:
        """La corrida con un cliente que deja salir como mucho `maximo` peticiones más: cada fase
        tiene su cupo, y los reintentos de A no se gastan los turnos de B."""
        cliente = ClienteUnoPorUno(
            transporte, archivo=archivo,
            limite_diario=min(LIMITE_DIARIO, enviadas_en_24_horas(archivo, reloj) + maximo),
            separacion=SEGUNDOS_ENTRE_ENVIOS, reloj=reloj, esperar=esperar, avisar=salida,
        )  # fmt: skip
        return Corrida(
            destino, cliente, clave_de_google=GRATIS, tarifas={MODELO: tarifa_de(MODELO)},
            esperar=esperar,
        )  # fmt: skip

    inicio = reloj()
    detenida: str | None = None
    estado = EstadoDeCorrida.COMPLETA
    try:
        estado, _ = _correr_a_y_b(abrir_corrida, lote, caso_b, destino)
    except CorridaEnCurso:
        salida(otra_corrida_abierta(destino))
        return 1
    except CorridaDetenida as error:
        detenida = tapar(str(error))
    ronda_b = ronda_de_b(caso_b, destino) if caso_b is not None else None
    # De lo grabado y no de lo que devolvió la corrida: si se detuvo a mitad de B, A sí terminó y
    # el informe tiene que mostrar el error de B (M2 de la revisión de seguridad de F11).
    grabadas = _respuestas(destino)
    a_completa = all(c in grabadas for c in lote.clave_de.values())
    nombre = {
        EstadoDeCorrida.COMPLETA: "completa",
        EstadoDeCorrida.EN_PAUSA: "en pausa",
        EstadoDeCorrida.EN_ESPERA: "en espera",
    }[estado] if detenida is None else "detenida"  # fmt: skip
    texto, pantalla = _informe(destino, lote, nombre, reloj(), ronda_b, a_completa)
    (destino / INFORME).write_text(texto, encoding="utf-8")
    salida(f"Peldaño 1: {nombre}.")
    salida("\n".join(pantalla))
    if detenida is not None:
        salida(f"La corrida se detuvo: {detenida}")
        salida("Esto no se arregla esperando. Avise a Claude con el informe.")
    elif estado is not EstadoDeCorrida.COMPLETA:
        recientes = [e for e in errores_de_google(destino) if float(e.get("cuando", 0)) >= inicio]
        cuando = cuando_reintentar(
            recientes, enviadas_en_24_horas(archivo, reloj), maximo_por_vez=por_vez
        )
        salida(f"La corrida quedó EN PAUSA. {cuando}")
        salida("Al reanudar no se reenvía nada de lo ya grabado.")
    else:
        salida("Listo: avise a Claude.")
    salida(f"El informe completo está en {destino / INFORME}")
    return 0 if detenida is None and estado is EstadoDeCorrida.COMPLETA else 1


# --- la línea de órdenes --------------------------------------------------------------------------


def _analizador() -> argparse.ArgumentParser:
    analizador = argparse.ArgumentParser(
        prog="python -m scripts.medicion_ia.peldano_1",
        description="Peldaño 1 de la medición de IA: Gemini en la capa gratuita.",
    )
    ordenes = analizador.add_subparsers(dest="orden", required=True)
    ordenes.add_parser("guardar-clave", help="guarda la clave de Google (no se muestra)")
    correr_ = ordenes.add_parser("correr", help="envía los casos y escribe el informe")
    correr_.add_argument("--carpeta", type=Path, required=True, help="carpeta fuera del repo")
    ordenes.add_parser("borrar-clave", help="borra la clave de Google del equipo")
    return analizador


def main(  # noqa: PLR0913 (las piezas inyectadas: ninguna prueba abre la red)
    argv: Sequence[str] | None = None,
    *,
    leer_clave: Callable[[str], str] = getpass.getpass,
    almacen: Any = None,
    abrir: Abrir = abrir_sin_redirecciones,
    reloj: Callable[[], float] = time.time,
    esperar: Callable[[float], None] = time.sleep,
    con_b: bool = True,
) -> int:
    argumentos = _analizador().parse_args(argv)
    try:
        if almacen is None:
            try:
                almacen = almacen_de_la_orden(
                    argumentos.orden == "guardar-clave", almacen_del_sistema
                )
            except (FaltaKeyring, AlmacenNoSeguro) as error:
                print(error)
                return 2
        if argumentos.orden == "guardar-clave":
            return guardar_clave(leer_clave, almacen, print)
        if argumentos.orden == "borrar-clave":
            return borrar_clave(almacen, print)
        clave = clave_guardada(almacen)
        if clave is None:
            print(
                "No hay una clave guardada. Corra primero: "
                "uv run python -m scripts.medicion_ia.peldano_1 guardar-clave"
            )
            return 2
        return correr(
            argumentos.carpeta, clave=clave, abrir=abrir, reloj=reloj, esperar=esperar, con_b=con_b
        )
    except Exception as error:  # noqa: BLE001 (la traza se muestra tapada: nunca con la clave)
        print(tapar("".join(traceback.format_exception(error))), file=sys.stderr)
        print(
            f"Falla inesperada ({type(error).__name__}). Copie todo lo de arriba y páseselo a "
            "Claude."
        )
        return 3


if __name__ == "__main__":
    sys.exit(main())
