"""Las piezas de la capa gratuita de Gemini que comparten los peldaños 1 y 3
(`scripts/medicion_ia/capa_gratuita.py`; diseño del peldaño 3, archivo a).

Se extrajeron de `peldano_1` sin cambiar su conducta: `tests/unit/test_peldano_1.py` sigue igual.
Aquí se prueba que el peldaño 1 usa estas mismas funciones (no una copia), lo nuevo de la carpeta
de la corrida (se niega dentro de OneDrive, que sube sus archivos a internet) y la hora en que el
cupo diario vuelve a dejar enviar. Nada abre la red.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest

from asistente.proveedores.gemini import ClienteUnoPorUno
from scripts.medicion_ia import capa_gratuita, peldano_1

RAIZ = Path(__file__).resolve().parents[2]
DIA = 24 * 60 * 60.0

COMPARTIDAS = (
    "AlmacenNoSeguro",
    "CarpetaNoPermitida",
    "almacen_del_equipo",
    "borrar_clave",
    "guardar_clave",
    "otra_corrida_abierta",
)


@pytest.mark.parametrize("nombre", COMPARTIDAS)
def test_el_peldano_1_usa_la_misma_pieza_de_la_capa_gratuita(nombre: str):
    assert getattr(peldano_1, nombre) is getattr(capa_gratuita, nombre)


def test_el_peldano_1_ya_no_define_el_envio_ni_el_cuerpo_del_error():
    for privado in ("_CuerpoDelError", "_Envio", "_detalle_de_google", "_cuando_reintentar"):
        assert not hasattr(peldano_1, privado), privado


# --- la carpeta de la corrida -------------------------------------------------------------------


def test_la_carpeta_dentro_de_onedrive_se_niega(tmp_path: Path):
    nube = tmp_path / "OneDrive"
    with pytest.raises(capa_gratuita.CarpetaNoPermitida, match="OneDrive"):
        capa_gratuita.carpeta_de_la_corrida(
            nube / "Escritorio" / "corrida", "x.marca", RAIZ, nubes=[nube]
        )
    assert not (nube / "Escritorio").exists()


def test_la_carpeta_fuera_de_onedrive_se_acepta(tmp_path: Path):
    destino = capa_gratuita.carpeta_de_la_corrida(
        tmp_path / "corrida", "x.marca", RAIZ, nubes=[tmp_path / "OneDrive"]
    )
    assert destino == (tmp_path / "corrida").resolve()


def test_una_carpeta_con_otra_marca_es_ajena(tmp_path: Path):
    carpeta = tmp_path / "corrida"
    carpeta.mkdir()
    (carpeta / "peldano-1.marca").write_text("del peldaño 1\n", encoding="utf-8")
    with pytest.raises(capa_gratuita.CarpetaNoPermitida, match="no son de esta prueba"):
        capa_gratuita.carpeta_de_la_corrida(carpeta, "peldano-3.marca", RAIZ)


def test_las_carpetas_de_onedrive_salen_de_las_variables_del_equipo(tmp_path: Path):
    entorno = {
        "OneDrive": str(tmp_path / "a"),
        "OneDriveCommercial": str(tmp_path / "b"),
        "OneDriveConsumer": "",
        "OTRA": str(tmp_path / "c"),
    }
    assert capa_gratuita.carpetas_de_onedrive(entorno) == [tmp_path / "a", tmp_path / "b"]


# --- el cupo diario: cuándo vuelve a caber una petición ----------------------------------------


def _enviadas(archivo: Path, instantes: list[float]) -> None:
    lineas = [
        json.dumps({"evento": "enviando", "trabajo": "t", "clave": f"{n:064x}", "enviada": t,
                    "fichas": 10})
        for n, t in enumerate(instantes)
    ]  # fmt: skip
    archivo.write_text("".join(f"{x}\n" for x in lineas), encoding="utf-8")


def test_con_el_cupo_lleno_cabe_otra_cuando_sale_la_mas_vieja_de_las_24_horas(tmp_path: Path):
    archivo = tmp_path / "uno_por_uno.jsonl"
    inicio = 1_000_000.0
    _enviadas(archivo, [inicio + 60 * n for n in range(20)])
    ahora = inicio + 3600
    cliente = ClienteUnoPorUno(_no_envia, archivo=archivo, limite_diario=20, reloj=lambda: ahora)
    assert cliente.cabe_otra_desde() == inicio + DIA


def test_con_cupo_libre_cabe_otra_ya(tmp_path: Path):
    archivo = tmp_path / "uno_por_uno.jsonl"
    _enviadas(archivo, [1_000_000.0 + n for n in range(19)])
    cliente = ClienteUnoPorUno(
        _no_envia, archivo=archivo, limite_diario=20, reloj=lambda: 1_000_100.0
    )
    assert cliente.cabe_otra_desde() is None


def test_el_aviso_del_limite_diario_da_la_hora_en_que_vuelve_a_caber(tmp_path: Path):
    cuando = 1_000_000.0 + DIA
    texto = capa_gratuita.cuando_reintentar([], 20, proxima=cuando)
    hora = datetime.fromtimestamp(cuando)
    assert hora.strftime("%d/%m/%Y") in texto
    assert hora.strftime("%H:%M") in texto


def test_sin_hora_el_aviso_del_peldano_1_no_cambia():
    texto = capa_gratuita.cuando_reintentar([], 3, maximo_por_vez=3)
    assert texto == (
        "Esta vez ya salieron 3 peticiones, el máximo por vez. Vuelva a correr la misma orden "
        "dentro de 2 minutos."
    )


def _no_envia(_modelo: str, _cuerpo: object) -> dict[str, object]:
    raise AssertionError("estas pruebas no envían")


# --- T1: la frontera de las 24 horas del cupo ---------------------------------------------------


@pytest.mark.parametrize(("pasado", "esperado"), [(DIA - 1, 1_000_000.0 + DIA), (DIA, None)])
def test_cabe_otra_justo_cuando_la_primera_cumple_24_horas(
    tmp_path: Path, pasado: float, esperado: float | None
):
    archivo = tmp_path / "uno_por_uno.jsonl"
    _enviadas(archivo, [1_000_000.0 + n for n in range(20)])
    ahora = 1_000_000.0 + pasado
    cliente = ClienteUnoPorUno(_no_envia, archivo=archivo, limite_diario=20, reloj=lambda: ahora)
    assert cliente.cabe_otra_desde() == esperado


# --- S4: el cupo es de la clave, no de la carpeta -------------------------------------------------


def test_lo_enviado_desde_otra_carpeta_cuenta_para_el_cupo(tmp_path: Path):
    propio, otro = tmp_path / "a" / "uno_por_uno.jsonl", tmp_path / "b" / "uno_por_uno.jsonl"
    propio.parent.mkdir()
    otro.parent.mkdir()
    _enviadas(propio, [1_000_000.0 + n for n in range(5)])
    _enviadas(otro, [1_000_100.0 + n for n in range(15)])
    cliente = ClienteUnoPorUno(
        _no_envia, archivo=propio, limite_diario=20, reloj=lambda: 1_000_200.0, otros=[otro]
    )
    assert cliente.enviadas_en_24_horas() == 20
    assert cliente.cabe_otra_desde() == 1_000_000.0 + DIA


def test_el_registro_de_la_clave_anota_la_carpeta_y_da_las_demas(tmp_path: Path):
    registro = tmp_path / "silice-medicion" / "envios.txt"
    una, otra = tmp_path / "a" / "uno_por_uno.jsonl", tmp_path / "b" / "uno_por_uno.jsonl"
    assert capa_gratuita.envios_de_la_clave(registro, una) == []
    assert capa_gratuita.envios_de_la_clave(registro, otra) == [una.resolve()]
    assert capa_gratuita.envios_de_la_clave(registro, una) == [otra.resolve()]  # sin repetir
    assert registro.read_text(encoding="utf-8").splitlines() == [
        str(una.resolve()),
        str(otra.resolve()),
    ]


def test_el_registro_de_la_clave_vive_en_la_carpeta_local_de_windows(tmp_path: Path):
    registro = capa_gratuita.registro_de_envios({"LOCALAPPDATA": str(tmp_path)})
    assert registro == tmp_path / "silice-medicion" / "envios-tesis-gemini-gratis.txt"


# --- S6: la nube también por el nombre de la carpeta ----------------------------------------------


@pytest.mark.parametrize("nube", ["OneDrive", "OneDrive - Empresa", "My Drive", "Mi unidad",
                                  "GoogleDrive", "Unidades compartidas", "Shared drives",
                                  "Dropbox", "Dropbox (Personal)", "iCloudDrive", "iCloud Drive",
                                  "MEGA"])  # fmt: skip
def test_una_carpeta_con_nombre_de_nube_se_niega_aunque_no_haya_variable(tmp_path: Path, nube):
    with pytest.raises(capa_gratuita.CarpetaNoPermitida, match="nube"):
        capa_gratuita.carpeta_de_la_corrida(tmp_path / nube / "corrida", "x.marca", RAIZ, nubes=[])


def test_el_peldano_1_no_mira_la_nube(tmp_path: Path):
    destino = capa_gratuita.carpeta_de_la_corrida(tmp_path / "OneDrive" / "c", "x.marca", RAIZ)
    assert destino == (tmp_path / "OneDrive" / "c").resolve()
