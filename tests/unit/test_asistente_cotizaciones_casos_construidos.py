"""La ruta de la medición con casos construidos (capacidad A, §3.13, nota del 2026-12-13; T11).

Con D2 = «No», `preparar_envio` niega todo envío a la nube, también el de la medición con Gemini.
La medición pasa por `preparar_envio_de_caso`, que salta SOLO la tabla de D2 y solo acepta un
`CasoConstruido`: un archivo que se carga con `cargar(ruta)` desde las fixtures o desde
la carpeta del banco que fije la corrida, con su SHA-256 del manifiesto. Ninguna prueba abre la red.

Los oráculos son literales escritos a mano: el SHA-256 de «abc» es el vector de prueba de FIPS 180-2
(`ba7816bf…15ad`), no el que calcula el código bajo prueba.
"""

from __future__ import annotations

import hashlib
from decimal import Decimal
from pathlib import Path

import pytest

from asistente.cotizaciones.casos_construidos import (
    CasoConstruido,
    CasoInvalido,
    MensajeDeCaso,
    preparar_envio_de_caso,
)
from asistente.cotizaciones.envio import (
    EnvioNegado,
    MotivoDeNoEnvio,
    NombresConocidos,
    preparar_envio,
)
from asistente.cotizaciones.servicio import Documento, Formato, LecturaNegada, ResultadoLectura
from asistente.proveedores.base import FinTurno, Mensaje, Tarifa, Turno, Uso
from asistente.proveedores.guionado import ProveedorGuionado

FIPS_ABC = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
BANCO_DE_DESARROLLO = Path(__file__).resolve().parents[1] / "fixtures" / "cotizaciones"
SIN_NOMBRES = NombresConocidos()


def _gemini(*, adjuntos: bool = True) -> ProveedorGuionado:
    """Un proveedor que envía fuera del equipo, como Gemini (el que D2 = «No» niega)."""
    return ProveedorGuionado(
        [Turno("", (), FinTurno.FIN, Uso())],
        nombre="gemini",
        envia_fuera_del_equipo=True,
        admite_adjuntos=adjuntos,
    )


def _banco(tmp_path: Path, nombre: str, contenido: bytes) -> tuple[Path, Path]:
    """Una carpeta de banco fuera de las fixtures, con un archivo."""
    banco = tmp_path / "banco"
    banco.mkdir(exist_ok=True)
    archivo = banco / nombre
    archivo.write_bytes(contenido)
    return banco, archivo


def _huella(contenido: bytes) -> str:
    return hashlib.sha256(contenido).hexdigest()


# --- cargar: de dónde y con qué huella -----------------------------------------------------------


def test_el_sha256_de_un_caso_es_el_de_sus_bytes(tmp_path: Path):
    banco, archivo = _banco(tmp_path, "abc.txt", b"abc")
    caso = CasoConstruido.cargar(archivo, banco=banco, huellas={"abc.txt": FIPS_ABC})
    assert caso.sha256 == FIPS_ABC
    assert caso.ruta == archivo.resolve()


def test_un_caso_de_las_fixtures_se_carga_sin_manifiesto():
    caso = CasoConstruido.cargar(BANCO_DE_DESARROLLO / "COT-001.txt")
    # Un .txt se huella con LF (igual en Windows y Linux).
    bytes_lf = (BANCO_DE_DESARROLLO / "COT-001.txt").read_bytes().replace(b"\r\n", b"\n")
    assert caso.sha256 == _huella(bytes_lf)


def test_un_caso_no_se_construye_a_mano():
    with pytest.raises(TypeError):
        CasoConstruido(Path("x.txt"), b"abc", FIPS_ABC)  # type: ignore[call-arg]


def test_un_archivo_fuera_de_las_carpetas_permitidas_no_se_carga(tmp_path: Path):
    _, archivo = _banco(tmp_path, "abc.txt", b"abc")
    # La carpeta del archivo no es una fixture ni la del banco que fija la corrida.
    with pytest.raises(CasoInvalido, match="fuera"):
        CasoConstruido.cargar(archivo)
    otro = tmp_path / "otro"
    otro.mkdir()
    with pytest.raises(CasoInvalido, match="fuera"):
        CasoConstruido.cargar(archivo, banco=otro, huellas={"abc.txt": FIPS_ABC})


def test_salir_del_banco_con_puntos_tampoco_se_carga(tmp_path: Path):
    banco, _ = _banco(tmp_path, "abc.txt", b"abc")
    secreto = tmp_path / "secreto.txt"
    secreto.write_bytes(b"abc")
    escapado = banco / ".." / "secreto.txt"
    with pytest.raises(CasoInvalido, match="fuera"):
        CasoConstruido.cargar(escapado, banco=banco, huellas={"secreto.txt": FIPS_ABC})


@pytest.mark.parametrize(
    ("huellas", "causa"),
    [
        (None, "huella"),  # una carpeta de banco exige el manifiesto
        ({"abc.txt": "0" * 64}, "huella"),  # otra huella
        ({"otro.txt": FIPS_ABC}, "huella"),  # el archivo no está en el manifiesto
    ],
)
def test_un_caso_del_banco_sin_su_huella_en_el_manifiesto_no_se_carga(
    tmp_path: Path, huellas: dict[str, str] | None, causa: str
):
    banco, archivo = _banco(tmp_path, "abc.txt", b"abc")
    with pytest.raises(CasoInvalido, match=causa):
        CasoConstruido.cargar(archivo, banco=banco, huellas=huellas)


def test_un_archivo_cambiado_despues_de_sellar_no_se_carga(tmp_path: Path):
    banco, archivo = _banco(tmp_path, "abc.txt", b"abc")
    huellas = {"abc.txt": FIPS_ABC}
    archivo.write_bytes(b"abd")
    with pytest.raises(CasoInvalido, match="huella"):
        CasoConstruido.cargar(archivo, banco=banco, huellas=huellas)


def test_una_fixture_con_otra_huella_del_manifiesto_no_se_carga():
    with pytest.raises(CasoInvalido, match="huella"):
        CasoConstruido.cargar(
            BANCO_DE_DESARROLLO / "COT-001.txt", huellas={"COT-001.txt": "0" * 64}
        )


# --- el documento que sale del caso --------------------------------------------------------------


def test_el_documento_de_un_caso_sigue_a_su_extension(tmp_path: Path):
    pdf = b"%PDF-1.4 ficticio"
    png = b"\x89PNG\r\n\x1a\n"
    banco, archivo = _banco(tmp_path, "c.txt", b"Cemento: Bs 10,00")
    (banco / "c.pdf").write_bytes(pdf)
    (banco / "c.png").write_bytes(png)
    huellas = {"c.txt": _huella(archivo.read_bytes()), "c.pdf": _huella(pdf), "c.png": _huella(png)}

    texto, de_pdf, de_png = (
        CasoConstruido.cargar(banco / n, banco=banco, huellas=huellas).documento()
        for n in ("c.txt", "c.pdf", "c.png")
    )

    assert (texto.formato, texto.texto) == (Formato.TEXTO, "Cemento: Bs 10,00")
    assert (de_pdf.formato, de_pdf.texto, de_pdf.datos) == (Formato.PDF, None, pdf)
    assert (de_png.formato, de_png.texto, de_png.datos) == (Formato.PNG, None, png)


def test_un_texto_que_no_es_utf8_es_un_caso_invalido(tmp_path: Path):
    contenido = "Cañería".encode("latin-1")
    banco, archivo = _banco(tmp_path, "c.txt", contenido)
    caso = CasoConstruido.cargar(archivo, banco=banco, huellas={"c.txt": _huella(contenido)})
    with pytest.raises(CasoInvalido, match="UTF-8"):
        caso.documento()


def test_una_extension_desconocida_es_un_caso_invalido(tmp_path: Path):
    banco, archivo = _banco(tmp_path, "c.docx", b"x")
    caso = CasoConstruido.cargar(archivo, banco=banco, huellas={"c.docx": _huella(b"x")})
    with pytest.raises(CasoInvalido, match="extensi"):
        caso.documento()


# --- preparar_envio_de_caso: salta solo la tabla de D2 -------------------------------------------


def _caso_de_texto(tmp_path: Path, texto: str) -> CasoConstruido:
    contenido = texto.encode("utf-8")
    banco, archivo = _banco(tmp_path, "c.txt", contenido)
    return CasoConstruido.cargar(archivo, banco=banco, huellas={"c.txt": _huella(contenido)})


def test_con_d2_no_el_envio_normal_se_niega_y_el_del_caso_pasa_con_su_marca(tmp_path: Path):
    texto = "Cemento gris tipo I, saco: Bs 1.250,00"
    gemini = _gemini()
    negado = preparar_envio(texto, (), gemini, SIN_NOMBRES)
    assert isinstance(negado, EnvioNegado)
    assert negado.motivo is MotivoDeNoEnvio.DESTINO_NO_AUTORIZADO

    mensaje = preparar_envio_de_caso(_caso_de_texto(tmp_path, texto), gemini, SIN_NOMBRES)

    assert isinstance(mensaje, MensajeDeCaso)
    assert (mensaje.rol, mensaje.texto, mensaje.adjuntos) == ("usuario", texto, ())


def test_el_envio_de_un_caso_sigue_negando_un_secreto(tmp_path: Path):
    caso = _caso_de_texto(tmp_path, "Cemento: Bs 10,00\nclave: sk-ant-api03-abcdefghijklmnop")
    negado = preparar_envio_de_caso(caso, _gemini(), SIN_NOMBRES)
    assert isinstance(negado, EnvioNegado)
    assert negado.motivo is MotivoDeNoEnvio.SECRETO


def test_el_envio_de_un_caso_sigue_reemplazando_los_nombres_conocidos(tmp_path: Path):
    caso = _caso_de_texto(tmp_path, "Para Ana Pérez, de Constructora Ficticia: cemento Bs 10,00")
    nombres = NombresConocidos(empresa=("Constructora Ficticia",), usuarios=("Ana Pérez",))
    mensaje = preparar_envio_de_caso(caso, _gemini(), nombres)
    assert isinstance(mensaje, MensajeDeCaso)
    assert mensaje.texto == "Para <usuario>, de <empresa>: cemento Bs 10,00"


def test_el_envio_de_un_caso_con_adjunto_sigue_exigiendo_un_proveedor_que_los_lea(tmp_path: Path):
    png = b"\x89PNG\r\n\x1a\n"
    banco, archivo = _banco(tmp_path, "c.png", png)
    caso = CasoConstruido.cargar(archivo, banco=banco, huellas={"c.png": _huella(png)})

    sin = preparar_envio_de_caso(caso, _gemini(adjuntos=False), SIN_NOMBRES)
    con = preparar_envio_de_caso(caso, _gemini(adjuntos=True), SIN_NOMBRES)

    assert isinstance(sin, EnvioNegado)
    assert sin.motivo is MotivoDeNoEnvio.PROVEEDOR_SIN_ADJUNTOS
    assert isinstance(con, MensajeDeCaso)
    assert [(a.tipo, a.datos) for a in con.adjuntos] == [("image/png", png)]


def test_el_envio_normal_nunca_lleva_la_marca():
    local = ProveedorGuionado([], envia_fuera_del_equipo=False)
    mensaje = preparar_envio("Cemento: Bs 10,00", (), local, SIN_NOMBRES)
    assert type(mensaje) is Mensaje


# --- la marca llega al proveedor por el servicio de lectura --------------------------------------

_LECTURA = {
    "transcripcion": None,
    "lineas": [
        {
            "insumo": "Cemento gris tipo I",
            "unidad": "saco",
            "precio": "1.250,00",
            "moneda": "Bs",
            "tasa_declarada": None,
            "fecha": None,
            "validez_dias": None,
            "proveedor": None,
            "iva_incluido": None,
            "flete_aparte": None,
            "condiciones": None,
            "cita": {
                "fragmento": "Cemento gris tipo I, saco: Bs 1.250,00",
                "fragmento_moneda": None,
                "fragmento_tasa": None,
            },
        }
    ],
    "ilegibles": [],
}


def _turno_de_lectura() -> Turno:
    from asistente.proveedores.base import LlamadaHerramienta

    llamada = LlamadaHerramienta("c1", "leer_cotizacion", _LECTURA)
    return Turno("", (llamada,), FinTurno.HERRAMIENTAS, Uso(entrada=100, salida=50), "m")


def _leer(tmp_path: Path, **extra: object) -> tuple[object, ProveedorGuionado]:
    from sqlalchemy import create_engine

    from asistente.cotizaciones.servicio import leer_cotizacion
    from asistente.registro import RegistroIA, crear_esquema_ia

    motor = create_engine(f"sqlite:///{(tmp_path / 'caso.db').as_posix()}")
    crear_esquema_ia(motor)
    proveedor = ProveedorGuionado(
        [_turno_de_lectura()], nombre="gemini", envia_fuera_del_equipo=True, admite_adjuntos=True
    )
    with motor.begin() as conexion:
        resultado = leer_cotizacion(
            Documento.de_texto("Cemento gris tipo I, saco: Bs 1.250,00"),
            proveedor,
            registro=RegistroIA(conexion),
            tarifa=Tarifa(Decimal(1), Decimal(2)),
            nombres=SIN_NOMBRES,
            gastado_en_el_mes=Decimal(0),
            **extra,  # type: ignore[arg-type]
        )
    motor.dispose()
    return resultado, proveedor


def test_el_servicio_por_omision_sigue_negando_la_nube_con_d2_no(tmp_path: Path):
    resultado, proveedor = _leer(tmp_path)
    assert isinstance(resultado, LecturaNegada)
    assert resultado.motivo is MotivoDeNoEnvio.DESTINO_NO_AUTORIZADO
    assert proveedor.recibidos == []


def test_con_la_preparacion_de_caso_el_proveedor_recibe_el_mensaje_marcado(tmp_path: Path):
    caso = _caso_de_texto(tmp_path, "Cemento gris tipo I, saco: Bs 1.250,00")

    def preparar(texto, adjuntos, proveedor, nombres):  # noqa: ANN001, ANN202
        return preparar_envio_de_caso(caso, proveedor, nombres)

    resultado, proveedor = _leer(tmp_path, preparar=preparar)

    assert isinstance(resultado, ResultadoLectura)
    assert len(resultado.propuestas) == 1
    (_, (enviado,), _) = proveedor.recibidos[0]
    assert isinstance(enviado, MensajeDeCaso)
    assert "Cemento gris tipo I, saco: Bs 1.250,00" in enviado.texto
