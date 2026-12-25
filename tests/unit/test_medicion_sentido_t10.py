"""T10 de la capacidad B: la medición con el adaptador de Gemini, sin red y sin clave
(especificación de B, §7, T10: «primero, con el guionado: el manifiesto, la cota y la negativa a
correr si pasa el tope»; protocolo §3.6 y §4.5; diseño de la corrida, §4 a §6).

- **De punta a punta con lo que se usará en el peldaño:** `ronda_de_sentido` con `peticion_gemini`
  y `turno_de_llamadas`, `Corrida` con `ClienteUnoPorUno` y la clave de la capa gratuita, y un
  transporte FALSO que contesta como Gemini (respuestas escritas a mano). Con D2 = «No» el cliente
  solo envía peticiones atadas a un caso construido (`PeticionDeSentido`).
- **El manifiesto de B** (`manifiesto_de_b`): la lista única con sus SHA-256 y el sello que abre el
  banco (`BancoSellado.abrir`). Los oráculos se calculan con `hashlib`, sin las funciones bajo
  prueba.
- **k corridas y pass^k** (`ejecutar_ia` de `scripts/medir_sentido.py`): la detección de cada
  corrida y los sembrados señalados en LAS k corridas, sobre los sembrados.
- **`REVISORES`** tiene el revisor «ia», que se mide con las grabaciones (como «ia» de A).

Banco de desarrollo ficticio (`generar_banco`, 2 libros y 1 error de cada tipo) escrito en
`tmp_path`.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from asistente.cotizaciones.casos_construidos import (
    BancoSellado,
    CasoConstruido,
    SentidoDeCaso,
    es_peticion_de_sentido,
    preparar_sentido_de_caso,
)
from asistente.proveedores.base import Tarifa
from asistente.proveedores.gemini import (
    MODELO,
    RAZONAMIENTO,
    TEMPERATURA,
    ClienteUnoPorUno,
    peticion_gemini,
    turno_de_llamadas,
)
from asistente.sentido.contrato import Aviso, TipoSentido
from asistente.sentido.revisor import HERRAMIENTAS, INSTRUCCIONES
from scripts import medir_sentido
from scripts.medicion_ia.banco_sentido import Banco, cargar_banco, generar_banco
from scripts.medicion_ia.corrida import Corrida, EstadoDeCorrida
from scripts.medicion_ia.grabaciones import GRATIS, leer_grabaciones, respuestas_por_clave
from scripts.medicion_ia.manifiesto import manifiesto_de_b
from scripts.medicion_ia.sentido_ia import RondaDeSentido, correr_ronda, ronda_de_sentido

RAIZ = Path(__file__).resolve().parents[2]
TARIFA = Tarifa(Decimal("1.5"), Decimal("7.5"), Decimal("0.075"))
TARIFAS = {MODELO: TARIFA}
K = 2


def _sha(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def _lf(ruta: Path) -> str:
    return _sha(ruta.read_bytes().replace(b"\r\n", b"\n"))


# --- el banco sellado con el manifiesto de B ------------------------------------------------------


@pytest.fixture(scope="module")
def banco(tmp_path_factory: pytest.TempPathFactory) -> tuple[Banco, Path, dict[str, object]]:
    carpeta = tmp_path_factory.mktemp("banco_b_t10") / "banco"
    construido = generar_banco(carpeta, libros=2, por_tipo=1)
    manifiesto = manifiesto_de_b(
        carpeta, None, modelo=MODELO, razonamiento=RAZONAMIENTO, temperatura=TEMPERATURA
    )
    return construido, carpeta, manifiesto


def test_el_manifiesto_de_b_lleva_cada_huella_y_su_sello(banco):
    construido, carpeta, manifiesto = banco
    casos = {f"{lib.id}.xlsx": _sha(lib.datos) for lib in construido.libros}
    lista = "\n".join(f"{n}:{h}" for n, h in sorted(casos.items()))
    contenido = {k: v for k, v in manifiesto.items() if k != "sha256"}
    assert contenido == {
        "capacidad": "B",
        "modelo": MODELO,
        "razonamiento": RAZONAMIENTO,
        "temperatura": TEMPERATURA,
        "sha256_indice": _lf(carpeta / "indice.json"),
        "sha256_banco": _sha(lista.encode("utf-8")),
        "sha256_clave": _lf(carpeta / "clave.json"),
        "casos": casos,
        "archivos_que_faltan": [],
        "sha256_linea_base": _lf(RAIZ / "scripts/medicion_ia/linea_base_sentido.py"),
        "sha256_instrucciones": _sha(INSTRUCCIONES.encode("utf-8")),
        "sha256_validador": {
            "asistente/sentido/validacion.py": _lf(RAIZ / "asistente/sentido/validacion.py"),
            "aplicacion/cifras.py": _lf(RAIZ / "aplicacion/cifras.py"),
        },
        "sha256_grabaciones": None,
        "sha256_precios": _lf(RAIZ / "asistente/precios_ia.json"),
        # G6 (revisión de seguridad de T10): los esquemas de las herramientas y el adaptador
        "sha256_herramientas": _sha(
            json.dumps(
                [
                    {"descripcion": h.descripcion, "esquema": dict(h.esquema), "nombre": h.nombre}
                    for h in HERRAMIENTAS
                ],
                sort_keys=True,
                ensure_ascii=False,
                separators=(",", ":"),
            ).encode("utf-8")
        ),
        # G9: el adaptador, la guarda de D2 y el revisor, cada uno con su huella
        "sha256_adaptador": {
            ruta: _lf(RAIZ / ruta)
            for ruta in (
                "asistente/proveedores/gemini.py",
                "asistente/cotizaciones/guarda_de_casos.py",
                "asistente/sentido/revisor.py",
                # R1 (revisión de #252 y #253): arma el esquema que sale desde 963cdbae
                "asistente/esquema_gemini.py",
            )
        },
    }
    canonico = json.dumps(contenido, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    assert manifiesto["sha256"] == _sha(canonico.encode("utf-8"))
    BancoSellado.abrir(carpeta, manifiesto, str(manifiesto["sha256"]))  # abre el banco


#: Lo que `manifiesto_de_b` lee del repositorio, con contenidos de mentira (R1).
_REPO_DE_B = (
    "scripts/medicion_ia/linea_base_sentido.py",
    "asistente/sentido/validacion.py",
    "aplicacion/cifras.py",
    "asistente/precios_ia.json",
    "asistente/proveedores/gemini.py",
    "asistente/cotizaciones/guarda_de_casos.py",
    "asistente/sentido/revisor.py",
    "asistente/esquema_gemini.py",
)


def test_r1_cambiar_el_esquema_de_gemini_cambia_el_sello_de_b(banco, tmp_path):
    """R1: `asistente/esquema_gemini.py` quita los topes del esquema y los escribe en la
    `description` del cuerpo que sale; un cambio suyo tiene que cambiar el sello de B."""
    _, carpeta, _ = banco
    repo = tmp_path / "repo"
    for relativa in _REPO_DE_B:
        (repo / relativa).parent.mkdir(parents=True, exist_ok=True)
        (repo / relativa).write_bytes(b"x\n")

    def sello() -> dict[str, object]:
        return manifiesto_de_b(
            carpeta, None, modelo=MODELO, razonamiento=RAZONAMIENTO, temperatura=TEMPERATURA,
            raiz=repo,
        )  # fmt: skip

    antes = sello()
    (repo / "asistente/esquema_gemini.py").write_bytes(b"largo maximo cambiado\n")
    despues = sello()
    assert {k for k in antes if antes[k] != despues[k]} == {"sha256_adaptador", "sha256"}
    adaptador = despues["sha256_adaptador"]
    assert isinstance(adaptador, dict)
    assert adaptador["asistente/esquema_gemini.py"] == _sha(b"largo maximo cambiado\n")


def test_cambiar_un_libro_cambia_el_sello(banco, tmp_path):
    construido, carpeta, manifiesto = banco
    otra = tmp_path / "otra"
    generar_banco(otra, libros=2, por_tipo=1)
    igual = manifiesto_de_b(
        otra, None, modelo=MODELO, razonamiento=RAZONAMIENTO, temperatura=TEMPERATURA
    )
    (otra / "LIB-01.xlsx").write_bytes(b"otro libro")
    cambiado = manifiesto_de_b(
        otra, None, modelo=MODELO, razonamiento=RAZONAMIENTO, temperatura=TEMPERATURA
    )
    assert cambiado["sha256"] != igual["sha256"]
    assert cambiado["casos"]["LIB-02.xlsx"] == igual["casos"]["LIB-02.xlsx"]


# --- de punta a punta: la ronda, el cliente uno por uno y un transporte falso ------------------


class Reloj:
    def __init__(self) -> None:
        self.ahora = 1_000_000.0

    def __call__(self) -> float:
        return self.ahora

    def esperar(self, segundos: float) -> None:
        self.ahora += segundos


def _respuesta(*llamadas: tuple[str, Mapping[str, Any]], entrada: int, salida: int):
    partes = [
        {"functionCall": {"name": n, "args": dict(a), "id": f"c-{i}"}}
        for i, (n, a) in enumerate(llamadas, start=1)
    ]
    partes[0]["thoughtSignature"] = "ZmlybWE="
    return {
        "candidates": [{"content": {"role": "model", "parts": partes}, "finishReason": "STOP"}],
        "usageMetadata": {"promptTokenCount": entrada, "candidatesTokenCount": salida},
        "modelVersion": MODELO,
    }


class GeminiDeMentira:
    """Contesta como Gemini según el libro (por el texto de su vista) y el turno (por los turnos
    que lleva). LIB-01: sus avisos y uno con una celda inventada, sin terminar (pide el turno 2),
    y en el turno 2 termina. LIB-02: sus avisos y termina. Nunca abre la red."""

    def __init__(self, construido: Banco, de_texto: Mapping[str, str]) -> None:
        self.construido = construido
        self.de_texto = de_texto
        self.cuerpos: list[Mapping[str, Any]] = []

    def __call__(self, modelo: str, cuerpo: Mapping[str, Any]) -> Mapping[str, Any]:
        assert modelo == MODELO
        self.cuerpos.append(cuerpo)
        libro = self.de_texto[cuerpo["contents"][0]["parts"][0]["text"]]
        terminar = ("terminar_revision", {})
        if len(cuerpo["contents"]) == 3:
            return _respuesta(terminar, entrada=1500, salida=300)
        avisos = [
            (
                "avisar_sentido",
                {
                    "fila": e.fila,
                    "tipo": e.tipo.value,
                    "evidencia": "error de sentido sembrado en esta partida",
                    "celdas": list(e.celdas),
                },
            )
            for e in self.construido.clave
            if e.libro == libro
        ]
        if libro == "LIB-01":
            primera = self.construido.clave[0]
            inventado = {
                "fila": primera.fila,
                "tipo": "unidad_incorrecta",
                "evidencia": "la unidad no es la del oficio",
                "celdas": ["PRESUPUESTO!Z999"],
            }
            return _respuesta(*avisos, ("avisar_sentido", inventado), entrada=1000, salida=200)
        return _respuesta(*avisos, terminar, entrada=1000, salida=200)


@pytest.fixture(scope="module")
def medicion(banco, tmp_path_factory: pytest.TempPathFactory):
    construido, carpeta, manifiesto = banco
    abierto = BancoSellado.abrir(carpeta, manifiesto, str(manifiesto["sha256"]))
    libros = {
        lib.id: CasoConstruido.cargar(carpeta / f"{lib.id}.xlsx", banco=abierto)
        for lib in construido.libros
    }
    sentidos = {libro: preparar_sentido_de_caso(caso) for libro, caso in libros.items()}
    assert all(isinstance(s, SentidoDeCaso) for s in sentidos.values())
    de_texto = {s.texto: libro for libro, s in sentidos.items()}  # type: ignore[union-attr]
    transporte = GeminiDeMentira(construido, de_texto)
    corrida_dir = tmp_path_factory.mktemp("corrida_b_t10")
    reloj = Reloj()
    cliente = ClienteUnoPorUno(
        transporte, archivo=corrida_dir / "uno_por_uno.jsonl", reloj=reloj, esperar=reloj.esperar
    )
    rondas: list[RondaDeSentido] = []
    estados = []
    with Corrida(
        corrida_dir, cliente, clave_de_google=GRATIS, tarifas=TARIFAS, esperar=lambda _: None
    ) as corrida:
        for _ in range(3):
            grabadas = respuestas_por_clave(leer_grabaciones(corrida_dir / "grabaciones.jsonl"))
            rondas.append(
                ronda_de_sentido(
                    libros,
                    grabadas,
                    constructor=peticion_gemini,
                    lector=turno_de_llamadas,
                    tarifa=TARIFA,
                    k=K,
                )
            )
            estados.append(correr_ronda(corrida, rondas[-1])[1].estado)
    return construido, carpeta, transporte, rondas, estados


def test_las_peticiones_de_la_ronda_van_atadas_a_su_caso(medicion):
    _, _, _, rondas, _ = medicion
    assert rondas[0].peticiones
    assert all(es_peticion_de_sentido(p) for p in rondas[0].peticiones)


def test_con_d2_no_el_cliente_envia_las_dos_rondas_y_la_tercera_no_envia_nada(medicion):
    _, _, transporte, rondas, estados = medicion
    turnos = [len(c["contents"]) for c in transporte.cuerpos]
    assert turnos == [1, 1, 1, 1, 3, 3]  # 2 libros × k = 2 turnos 1; los 2 turnos 2 de LIB-01
    assert [len(r.peticiones) for r in rondas] == [4, 2, 0]
    assert rondas[2].completa
    assert estados[-1] is EstadoDeCorrida.COMPLETA


def test_el_turno_2_enviado_lleva_la_respuesta_del_turno_1_y_una_respuesta_por_llamada(medicion):
    _, _, transporte, _, _ = medicion
    turno_2 = transporte.cuerpos[4]["contents"]
    llamadas = [p["functionCall"]["id"] for p in turno_2[1]["parts"]]
    respuestas = [p["functionResponse"]["id"] for p in turno_2[2]["parts"]]
    assert turno_2[1]["role"] == "model" and llamadas == respuestas
    assert "error" in turno_2[2]["parts"][-1]["functionResponse"]["response"]  # la inventada


def test_la_ronda_completa_detecta_lo_sembrado_en_las_k_corridas(medicion):
    construido, _, _, rondas, _ = medicion
    vistas = {lib.id: lib.partidas for lib in construido.libros}
    for r in range(1, K + 1):
        medido = medir_sentido.medir(vistas, construido.clave, rondas[2].avisos(r))
        assert medido.total == (len(construido.clave), len(construido.clave))
        assert medido.falsos == 0


# --- k corridas, pass^k y el informe --------------------------------------------------------------


def test_pass_k_cuenta_solo_lo_senalado_en_todas_las_corridas():
    cargado = cargar_banco(RAIZ / "tests" / "fixtures" / "sentido")
    todos: dict[str, list[Aviso]] = {}
    for e in cargado.clave:
        todos.setdefault(e.libro, []).append(Aviso(e.fila, e.tipo, "sembrado", e.celdas))
    menos_uno = {libro: list(avisos) for libro, avisos in todos.items()}
    perdido = cargado.clave[0]
    menos_uno[perdido.libro] = [a for a in todos[perdido.libro] if a.fila != perdido.fila]
    sembrados = len(cargado.clave)
    assert medir_sentido.estabilidad(cargado.libros, cargado.clave, [todos, todos]) == (
        sembrados,
        sembrados,
    )
    assert medir_sentido.estabilidad(cargado.libros, cargado.clave, [todos, menos_uno]) == (
        sembrados - 1,
        sembrados,
    )
    # Una duplicada avisada en su par cuenta, como en `medir`.
    dup = next(e for e in cargado.clave if e.tipo is TipoSentido.PARTIDA_DUPLICADA)
    en_el_par = {
        libro: [
            Aviso(dup.par, a.tipo, a.evidencia, a.celdas) if a.fila == dup.fila else a
            for a in avisos
        ]
        if libro == dup.libro
        else avisos
        for libro, avisos in todos.items()
    }
    assert dup.par is not None
    assert medir_sentido.estabilidad(cargado.libros, cargado.clave, [en_el_par]) == (
        sembrados,
        sembrados,
    )


def test_ejecutar_ia_mide_las_k_corridas_con_el_manifiesto(medicion, banco, tmp_path):
    construido, carpeta, _, rondas, _ = medicion
    _, _, manifiesto = banco
    destino, resumen = medir_sentido.ejecutar_ia(
        carpeta, tmp_path / "salida", ronda=rondas[2], manifiesto=manifiesto
    )
    carga = json.loads(destino.read_text(encoding="utf-8"))
    sembrados = len(construido.clave)
    assert destino.name == "medicion_sentido_ia.json"
    assert (carga["revisor"], carga["k"]) == ("ia", K)
    assert carga["manifiesto"]["sha256"] == manifiesto["sha256"]
    assert carga["manifiesto"]["sha256_metrica"] == _lf(RAIZ / "scripts" / "medir_sentido.py")
    assert [c["r"] for c in carga["corridas"]] == [1, 2]
    for corrida in carga["corridas"]:
        assert corrida["deteccion"]["total"]["aciertos"] == sembrados
    assert carga["estabilidad_pass_k"]["aciertos"] == carga["estabilidad_pass_k"]["total"]
    assert carga["estabilidad_pass_k"]["total"] == sembrados
    assert carga["deteccion_media_pass_1"]["total"] == K * sembrados
    costo = carga["costo_por_libro"]
    assert set(costo) == {"LIB-01", "LIB-02"}
    # LIB-01: k × (turno 1 de 1.000 y 200 fichas + turno 2 de 1.500 y 300), con la tarifa normal.
    assert Decimal(costo["LIB-01"]["costo_usd"]) == K * (
        (1000 * TARIFA.entrada + 200 * TARIFA.salida) / 1_000_000
        + (1500 * TARIFA.entrada + 300 * TARIFA.salida) / 1_000_000
    )
    assert "pass^k" in resumen and "," in resumen.split("pass^k")[1]  # coma decimal


def test_g6_un_manifiesto_que_pisa_una_huella_del_banco_no_se_mide(medicion, banco, tmp_path):
    _, carpeta, _, rondas, _ = medicion
    _, _, manifiesto = banco
    otro = {**manifiesto, "sha256_indice": "0" * 64}
    with pytest.raises(medir_sentido.ManifiestoQueNoCuadra, match="sha256_indice"):
        medir_sentido.ejecutar_ia(carpeta, tmp_path / "salida", ronda=rondas[2], manifiesto=otro)


def test_una_ronda_incompleta_no_se_mide(medicion, banco, tmp_path):
    _, carpeta, _, rondas, _ = medicion
    _, _, manifiesto = banco
    with pytest.raises(medir_sentido.MedicionIncompleta, match="4"):
        medir_sentido.ejecutar_ia(
            carpeta, tmp_path / "salida", ronda=rondas[0], manifiesto=manifiesto
        )


def test_revisores_tiene_la_ia_que_se_mide_con_las_grabaciones(tmp_path, capsys):
    assert set(medir_sentido.REVISORES) == {"palabras_clave", "ia"}
    with pytest.raises(medir_sentido.RevisorConGrabaciones, match="ejecutar_ia"):
        medir_sentido.REVISORES["ia"]()
    codigo = medir_sentido.main(
        [
            "--banco",
            str(RAIZ / "tests" / "fixtures" / "sentido"),
            "--salida",
            str(tmp_path),
            "--revisor",
            "ia",
        ]
    )
    assert codigo == 2
    assert "grabaciones" in capsys.readouterr().out
