"""`ExtractorIA` y la medición extendida de la capacidad A (RF-232; T11).

Se graba UNA corrida de mentira (el conductor con el cliente de lotes de mentira) sobre tres
cotizaciones del banco de desarrollo con k = 2, y se mide dos veces reproduciendo las grabaciones
por clave con `ProveedorGrabado`: es el camino «se paga una vez y se mide sin costo» (§3.13). Los
oráculos son cuentas a mano sobre las respuestas que escribe esta misma prueba, que salen de la
VERDAD del banco (independiente del código bajo prueba), no de la salida del extractor.

Las respuestas de mentira:

- COT-001 (5 líneas). r = 1: 4 buenas y la del cemento Portland con una cita que no está en el
  texto (el validador la rechaza). r = 2: las 5 buenas.
- COT-002 (3 líneas): las 3 buenas en las dos corridas.
- COT-003 (6 líneas). r = 1: 5 buenas y la piedra picada con precio 3 («3/4» está en la cita: pasa
  el validador y es un ERROR PELIGROSO). r = 2: las 6 buenas.

Cada cotización cuesta 900 fichas de entrada y 700 de salida a 1 y 2 USD por millón: 900·1 + 700·2
= 2.300 / 10⁶ = 0,0023 USD; el reloj de mentira da 1,5 s por lectura.
"""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest

from asistente.cotizaciones.casos_construidos import CasoInvalido
from asistente.cotizaciones.servicio import HERRAMIENTA_DE_LECTURA, INSTRUCCIONES, TOPES
from asistente.proveedores.base import Mensaje, Tarifa, fichas_de_entrada_cota
from asistente.registro import volcado
from scripts.medicion_ia import Extraccion, Formato
from scripts.medicion_ia.banco_cotizaciones import CAMPOS_VERDAD
from scripts.medicion_ia.corrida import Corrida, ProveedorGrabado
from scripts.medicion_ia.extractor_ia import ExtractorIA, peticiones_del_banco
from scripts.medicion_ia.grabaciones import PAGADA, leer_grabaciones, respuestas_por_clave
from scripts.medicion_ia.linea_base_cotizaciones import aciertos_por_linea, exactitud_por_campo
from scripts.medir_cotizaciones import ejecutar_ia
from tests.fixtures.medicion_ia.clientes import ClienteDeLotesDeMentira
from tests.fixtures.medicion_ia.peticiones import (
    cuerpo_de_mentira,
    lector_de_mentira,
    respuesta_de_lineas,
)

BANCO = Path(__file__).resolve().parents[1] / "fixtures" / "cotizaciones"
TARIFA = Tarifa(Decimal(1), Decimal(2))
TARIFAS = {"gemini-4-hydrogen:lotes": TARIFA}
K = 2
IDS = ("COT-001", "COT-002", "COT-003")
CASOS = [(i, BANCO / f"{i}.txt", Formato.TEXTO) for i in IDS]
CRITICOS = ("precio", "moneda", "tasa_declarada")

#: El renglón literal de cada línea de la verdad, copiado a mano de los textos del banco.
FRAGMENTOS = {
    ("COT-001", 'Cabilla de 1/2"'): '• Cabilla de 1/2" $ 1,15 x kg',
    ("COT-001", "Cemento asfáltico AC-20"): "2) Cemento asfáltico AC-20 (kilo) ..... $1,00",
    ("COT-001", "Mezcla asfáltica en caliente"): "Mezcla asfáltica en caliente tonelada: 91,90 $",
    (
        "COT-001",
        'Tubo de concreto de 36"',
    ): '* Tubo de concreto de 36" a 114,35 USD por metro lineal',
    ("COT-001", "Cemento Portland tipo I"): "- Cemento Portland tipo I: USD 10,22 el saco",
    ("COT-002", "Gasoil"): "1) Gasoil (lt) ..... $0.60",
    ("COT-002", "Cemento Portland tipo I"): "Cemento Portland tipo I saco: 12.60 $",
    ("COT-002", "Emulsión asfáltica RC-250"): "* Emulsión asfáltica RC-250 a 1.15 USD por l",
    (
        "COT-003",
        "Mezcla asfáltica en caliente",
    ): "Mezcla asfáltica en caliente tonelada: Bs.S 3925,06",
    ("COT-003", 'Piedra picada 3/4"'): '* Piedra picada 3/4" a 25,48 USD por m3',
    ("COT-003", 'Tubo de concreto de 48"'): '- Tubo de concreto de 48": USD 332,72 el ml',
    ("COT-003", "Emulsión asfáltica RC-250"): "• Emulsión asfáltica RC-250 1,41$ x litro",
    (
        "COT-003",
        "Brocal prefabricado de concreto",
    ): "5) Brocal prefabricado de concreto (ml) ..... $ 15,62",
    ("COT-003", "Base granular"): "Base granular m³: $23,74",
}
RENGLON_DE_LA_TASA = "tasa 36,5. + IVA. flete incluido"


def _verdad(id_: str) -> list[dict]:
    return json.loads((BANCO / f"{id_}.json").read_text(encoding="utf-8"))["lineas"]


def _linea_del_modelo(id_: str, verdad: dict, **cambios: object) -> dict:
    """La línea que lee un modelo perfecto, a partir de la VERDAD y del renglón de su texto."""
    tasa = verdad["tasa_declarada"]
    linea = {
        **{c: verdad[c] for c in CAMPOS_VERDAD},
        "tasa_declarada": tasa if tasa not in (None, "BCV") else None,
        "condiciones": "pago a tasa BCV del día" if tasa == "BCV" else None,
        "cita": {
            "fragmento": FRAGMENTOS[(id_, verdad["insumo"])],
            "fragmento_moneda": None,
            "fragmento_tasa": RENGLON_DE_LA_TASA if tasa not in (None, "BCV") else None,
        },
    }
    return {**linea, **cambios}


def _respuesta(id_: str, r: int) -> dict:
    lineas = [_linea_del_modelo(id_, v) for v in _verdad(id_)]
    if r == 1 and id_ == "COT-001":  # el cemento Portland cita un renglón que no está en el texto
        lineas[4]["cita"]["fragmento"] = "- Cemento Portland tipo I: USD 10,22 el saco, oferta"
    if r == 1 and id_ == "COT-003":  # la piedra picada: precio 3 («3/4» está en la cita)
        lineas[1]["precio"] = "3,00"
    return respuesta_de_lineas(lineas, entrada=900, salida=700)


@pytest.fixture(scope="module")
def corrida_grabada(tmp_path_factory: pytest.TempPathFactory):
    """La corrida de mentira ya grabada: (carpeta de la corrida, lote de peticiones)."""
    carpeta = tmp_path_factory.mktemp("corrida") / "corrida"
    lote = peticiones_del_banco(CASOS, constructor=cuerpo_de_mentira, tarifa=TARIFA, k=K)
    por_clave = {clave: (id_, r) for (id_, r), clave in lote.clave_de.items()}
    cliente = ClienteDeLotesDeMentira(lambda p: _respuesta(*por_clave[p.clave]))
    with Corrida(
        carpeta, cliente, clave_de_google=PAGADA, tarifas=TARIFAS, esperar=lambda s: None
    ) as corrida:
        corrida.correr(lote.peticiones)
    return carpeta, lote


def _relojes():
    """Un reloj de mentira por extractor: cada lectura dura 1,5 s."""
    marcas = iter(x for _ in range(1000) for x in (0.0, 1.5))
    return marcas.__next__


def _extractores(carpeta: Path, tmp_path: Path, *, k: int = K) -> list[ExtractorIA]:
    respuestas = respuestas_por_clave(leer_grabaciones(carpeta / "grabaciones.jsonl"))
    return [
        ExtractorIA(
            ProveedorGrabado(
                respuestas, constructor=cuerpo_de_mentira, lector=lector_de_mentira, r=r
            ),
            tarifa=TARIFA,
            carpeta_de_trabajo=tmp_path / f"registro-{r}",
            reloj=_relojes(),
        )
        for r in range(1, k + 1)
    ]


# --- las peticiones del banco --------------------------------------------------------------------


def test_hay_una_peticion_por_cotizacion_y_repeticion_con_clave_distinta(corrida_grabada):
    _, lote = corrida_grabada
    assert len(lote.peticiones) == 3 * K
    assert len({p.clave for p in lote.peticiones}) == 3 * K
    assert lote.negadas == ()
    assert {p.r for p in lote.peticiones} == {1, 2}
    assert {p.tope_salida for p in lote.peticiones} == {TOPES.fichas_de_salida}  # 4.096


def test_la_peticion_lleva_las_instrucciones_y_la_cita_entre_los_delimitadores(corrida_grabada):
    _, lote = corrida_grabada
    peticion = next(p for p in lote.peticiones if p.clave == lote.clave_de[("COT-002", 1)])
    assert peticion.cuerpo["sistema"] == INSTRUCCIONES
    texto = peticion.cuerpo["mensajes"][0]["texto"]  # type: ignore[index]
    assert "Cemento Portland tipo I saco: 12.60 $" in texto
    assert [h["nombre"] for h in peticion.cuerpo["herramientas"]] == ["leer_cotizacion"]  # type: ignore[union-attr]


def test_la_cota_de_cada_peticion_es_la_unica_cuenta(corrida_grabada):
    _, lote = corrida_grabada
    peticion = lote.peticiones[0]
    mensaje = Mensaje("usuario", peticion.cuerpo["mensajes"][0]["texto"])  # type: ignore[index]
    assert peticion.fichas == fichas_de_entrada_cota(
        INSTRUCCIONES, (mensaje,), (HERRAMIENTA_DE_LECTURA,)
    )


# --- la medición: la misma tabla dos veces -------------------------------------------------------


def _medir(corrida_grabada, tmp_path: Path, nombre: str):
    carpeta, _ = corrida_grabada
    destino, resumen = ejecutar_ia(
        BANCO, tmp_path / nombre, extractores=_extractores(carpeta, tmp_path / nombre), ids=IDS,
        raiz_repo=Path(__file__).resolve().parents[2],
    )  # fmt: skip
    return json.loads(destino.read_text(encoding="utf-8")), resumen


def test_con_una_grabacion_de_prueba_la_medicion_da_la_misma_tabla_dos_veces(
    corrida_grabada, tmp_path: Path
):
    primera, resumen_1 = _medir(corrida_grabada, tmp_path, "uno")
    segunda, resumen_2 = _medir(corrida_grabada, tmp_path, "dos")
    assert primera == segunda
    assert resumen_1.replace(str(tmp_path / "uno"), "") == resumen_2.replace(
        str(tmp_path / "dos"), ""
    )


def test_la_tabla_por_campo_de_cada_corrida_es_la_calculada_a_mano(corrida_grabada, tmp_path: Path):
    informe, _ = _medir(corrida_grabada, tmp_path, "uno")
    primera, segunda = informe["corridas"]
    # 14 líneas de la verdad: 5 + 3 + 6. r = 1: la del cemento Portland (COT-001) es omitida (la
    # rechazó el validador): 13 emparejadas. El precio de la piedra picada es el único campo mal.
    for campo in CAMPOS_VERDAD:
        esperado = 12 if campo == "precio" else 13
        assert (primera["por_campo"][campo]["aciertos"], primera["por_campo"][campo]["total"]) == (
            esperado,
            14,
        ), campo
        assert (segunda["por_campo"][campo]["aciertos"], segunda["por_campo"][campo]["total"]) == (
            14,
            14,
        )
    assert primera["lineas_sobrantes"] == 0


def test_la_estabilidad_pass_k_cuenta_los_campos_correctos_en_las_k_corridas(
    corrida_grabada, tmp_path: Path
):
    informe, _ = _medir(corrida_grabada, tmp_path, "uno")
    # En las dos corridas acierta: todo salvo la línea omitida en r = 1 (13 de 14) y, en el
    # precio, además la piedra picada (12 de 14).
    for campo in CAMPOS_VERDAD:
        fila = informe["estabilidad_pass_k"][campo]
        assert (fila["aciertos"], fila["total"]) == (12 if campo == "precio" else 13, 14), campo


def test_la_exactitud_media_pass_1_es_el_promedio_de_las_corridas(corrida_grabada, tmp_path: Path):
    informe, _ = _medir(corrida_grabada, tmp_path, "uno")
    # Aciertos de las dos corridas juntas sobre sus totales: precio (12 + 14) de 28 y el resto
    # (13 + 14) de 28.
    fila = informe["exactitud_media_pass_1"]
    assert (fila["precio"]["aciertos"], fila["precio"]["total"]) == (26, 28)
    assert (fila["moneda"]["aciertos"], fila["moneda"]["total"]) == (27, 28)


def test_las_rechazadas_por_la_validacion_se_cuentan_aparte_y_su_linea_cuenta_como_omitida(
    corrida_grabada, tmp_path: Path
):
    informe, _ = _medir(corrida_grabada, tmp_path, "uno")
    assert [c["rechazadas_por_la_validacion"] for c in informe["corridas"]] == [1, 0]
    assert informe["rechazadas_por_la_validacion"] == {"por_corrida": [1, 0], "total": 1}
    # r = 1 propone 13 líneas (no 14): la rechazada no entra a `lineas`.
    assert [c["lineas_propuestas"] for c in informe["corridas"]] == [13, 14]


def test_los_errores_peligrosos_son_los_campos_criticos_mal_que_pasaron_el_validador(
    corrida_grabada, tmp_path: Path
):
    informe, _ = _medir(corrida_grabada, tmp_path, "uno")
    # r = 1: el precio de la piedra picada (acepta «3», que está en «3/4»); ninguno en moneda ni en
    # la tasa. r = 2: ninguno. La línea rechazada no es un error peligroso: es omitida.
    peligrosos = [c["errores_peligrosos"] for c in informe["corridas"]]
    assert [p["total"] for p in peligrosos] == [1, 0]
    assert [p["moneda"] for p in peligrosos] == [0, 0]
    assert peligrosos[0]["por_campo"] == {"precio": 1, "moneda": 0, "tasa_declarada": 0}
    assert informe["errores_peligrosos"]["maximo"] == 1


def test_el_costo_y_el_tiempo_salen_del_registro_ia(corrida_grabada, tmp_path: Path):
    informe, _ = _medir(corrida_grabada, tmp_path, "uno")
    # 3 cotizaciones por corrida · 2.300 / 10⁶ = 0,0069 USD; 3 · 1,5 s = 4,5 s; 2 corridas.
    for corrida in informe["corridas"]:
        assert Decimal(corrida["costo_usd"]) == Decimal("0.0069")
        assert corrida["segundos"] == 4.5
        assert (corrida["fichas_de_entrada"], corrida["fichas_de_salida"]) == (2700, 2100)
    assert Decimal(informe["costo_y_tiempo"]["costo_usd"]) == Decimal("0.0138")
    assert informe["costo_y_tiempo"]["segundos"] == 9.0


def test_el_informe_dice_que_es_la_ia_y_trae_el_manifiesto_del_banco(
    corrida_grabada, tmp_path: Path
):
    informe, resumen = _medir(corrida_grabada, tmp_path, "uno")
    assert informe["extractor"] == "ia"
    assert informe["k"] == K
    assert informe["manifiesto"]["sha256_indice"]
    assert "Banco de desarrollo: es una referencia" in resumen


# --- el extractor, una cotización ---------------------------------------------------------------


def test_cada_linea_trae_los_diez_campos_y_su_fragmento_con_coma_decimal(
    corrida_grabada, tmp_path: Path
):
    carpeta, _ = corrida_grabada
    (primero, _) = _extractores(carpeta, tmp_path)
    extraccion = primero.extraer(BANCO / "COT-002.txt", Formato.TEXTO)
    assert isinstance(extraccion, Extraccion) and extraccion.leida
    assert [set(x) for x in extraccion.lineas] == [set(CAMPOS_VERDAD) | {"fragmento"}] * 3
    # El precio es el de la verdad, en la forma de la casa (coma decimal): «0,6», no «0.60».
    assert [x["precio"] for x in extraccion.lineas] == ["0,6", "12,6", "1,15"]
    assert [x["fragmento"] for x in extraccion.lineas][0] == "1) Gasoil (lt) ..... $0.60"


def test_la_tasa_bcv_de_las_condiciones_se_lee_como_bcv_y_la_cifra_como_cifra(
    corrida_grabada, tmp_path: Path
):
    carpeta, _ = corrida_grabada
    (primero, _) = _extractores(carpeta, tmp_path)
    bcv = primero.extraer(BANCO / "COT-001.txt", Formato.TEXTO).lineas
    cifra = primero.extraer(BANCO / "COT-002.txt", Formato.TEXTO).lineas
    assert {x["tasa_declarada"] for x in bcv} == {"BCV"}
    assert {x["tasa_declarada"] for x in cifra} == {"36,5"}


def test_una_linea_rechazada_no_va_en_lineas_y_guarda_su_causa(corrida_grabada, tmp_path: Path):
    carpeta, _ = corrida_grabada
    (primero, segundo) = _extractores(carpeta, tmp_path)
    extraccion = primero.extraer(BANCO / "COT-001.txt", Formato.TEXTO)
    assert len(extraccion.lineas) == 4
    assert "Cemento Portland tipo I" not in {x["insumo"] for x in extraccion.lineas}
    detalle = primero.detalles["COT-001.txt"]
    assert [r.causa for r in detalle.rechazos] == ["cita_no_literal"]
    assert segundo.extraer(BANCO / "COT-001.txt", Formato.TEXTO).lineas[4]["insumo"] == (
        "Cemento Portland tipo I"
    )


def test_el_detalle_sale_del_registro_ia_en_una_base_temporal(corrida_grabada, tmp_path: Path):
    carpeta, _ = corrida_grabada
    (primero, _) = _extractores(carpeta, tmp_path)
    primero.extraer(BANCO / "COT-002.txt", Formato.TEXTO)
    detalle = primero.detalles["COT-002.txt"]
    assert (detalle.fichas_entrada, detalle.fichas_salida, detalle.segundos) == (900, 700, 1.5)
    assert detalle.costo == Decimal("0.0023")
    assert (detalle.leida, detalle.estado, detalle.pendiente) == (True, "completa", False)
    primero.cerrar()
    base = primero.ruta_del_registro
    assert base.is_file() and tmp_path in base.parents  # fuera del repositorio
    from sqlalchemy import create_engine

    motor = create_engine(f"sqlite:///{base.as_posix()}")
    with motor.connect() as conexion:
        sesiones = volcado(conexion)["ia_sesiones"]
    motor.dispose()
    assert [s["capacidad"] for s in sesiones] == ["cotizaciones"]


def test_una_clave_sin_grabacion_deja_la_cotizacion_no_leida_y_su_clave_pendiente(tmp_path: Path):
    proveedor = ProveedorGrabado({}, constructor=cuerpo_de_mentira, lector=lector_de_mentira, r=1)
    extractor = ExtractorIA(proveedor, tarifa=TARIFA, carpeta_de_trabajo=tmp_path / "reg")
    extraccion = extractor.extraer(BANCO / "COT-002.txt", Formato.TEXTO)
    assert (extraccion.leida, extraccion.lineas) == (False, [])
    assert "grabaci" in (extraccion.motivo or "")
    assert extractor.detalles["COT-002.txt"].pendiente is True
    assert len(proveedor.pendientes) == 1


def test_un_texto_que_no_es_utf8_no_se_lee_y_no_llega_al_proveedor(tmp_path: Path):
    contenido = "Cañería: $ 1,00".encode("latin-1")
    banco = tmp_path / "banco"
    banco.mkdir()
    (banco / "x.txt").write_bytes(contenido)
    import hashlib

    huellas = {"x.txt": hashlib.sha256(contenido).hexdigest()}
    proveedor = ProveedorGrabado({}, constructor=cuerpo_de_mentira, lector=lector_de_mentira, r=1)
    extractor = ExtractorIA(
        proveedor, tarifa=TARIFA, carpeta_de_trabajo=tmp_path / "reg", banco=banco, huellas=huellas
    )
    extraccion = extractor.extraer(banco / "x.txt", Formato.TEXTO)
    assert extraccion.leida is False and "UTF-8" in (extraccion.motivo or "")
    assert proveedor.pendientes == []  # ni siquiera se armó la petición


def test_un_archivo_fuera_de_las_carpetas_de_casos_no_se_mide(tmp_path: Path):
    archivo = tmp_path / "cotizacion_de_la_empresa.txt"
    archivo.write_text("Cemento: $ 10,00", encoding="utf-8")
    proveedor = ProveedorGrabado({}, constructor=cuerpo_de_mentira, lector=lector_de_mentira, r=1)
    extractor = ExtractorIA(proveedor, tarifa=TARIFA, carpeta_de_trabajo=tmp_path / "reg")
    with pytest.raises(CasoInvalido, match="fuera"):
        extractor.extraer(archivo, Formato.TEXTO)
    assert proveedor.pendientes == []


def test_el_extractor_declara_su_nombre_y_los_formatos_que_lee(tmp_path: Path):
    extractor = ExtractorIA(
        ProveedorGrabado({}, constructor=cuerpo_de_mentira, lector=lector_de_mentira, r=1),
        tarifa=TARIFA,
        carpeta_de_trabajo=tmp_path / "reg",
    )
    assert extractor.nombre == "ia"
    assert extractor.formatos == {Formato.TEXTO, Formato.PDF, Formato.PNG}


# --- la métrica por línea que usa pass^k ---------------------------------------------------------


def test_aciertos_por_linea_concuerda_con_exactitud_por_campo():
    verdad = _verdad("COT-002")
    propuestas = [{**{c: v[c] for c in CAMPOS_VERDAD}, "fragmento": "x"} for v in verdad]
    propuestas[1]["moneda"] = "Bs"  # un error de moneda en la segunda
    por_linea = aciertos_por_linea(propuestas, verdad)
    assert [linea["moneda"] for linea in por_linea] == [True, False, True]  # type: ignore[index]
    esperado = exactitud_por_campo(propuestas, verdad)
    for campo in CAMPOS_VERDAD:
        suma = sum(1 for linea in por_linea if linea is not None and linea[campo])
        assert (suma, len(verdad)) == esperado[campo], campo


def test_una_linea_de_la_verdad_sin_pareja_no_tiene_aciertos():
    verdad = _verdad("COT-002")
    assert aciertos_por_linea([], verdad) == [None, None, None]
