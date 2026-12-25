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
import json
from decimal import Decimal
from functools import partial
from pathlib import Path

import pytest
from reportlab.lib.pdfencrypt import StandardEncryption

from asistente.cotizaciones.casos_construidos import (
    BancoSellado,
    CasoConstruido,
    CasoInvalido,
    MensajeDeCaso,
    PeticionDeCaso,
    es_mensaje_de_caso,
    es_peticion_de_caso,
    preparar_envio_de_caso,
)
from asistente.cotizaciones.entrada import MENSAJE_PDF, ArchivoNoAdmitido, documento_de_archivo
from asistente.cotizaciones.envio import (
    D2,
    EnvioNegado,
    MotivoDeNoEnvio,
    NombresConocidos,
    _preparar_envio,
    preparar_envio,
)
from asistente.cotizaciones.servicio import (
    Documento,
    Formato,
    LecturaNegada,
    ResultadoLectura,
    armar_pedido,
)
from asistente.proveedores.base import FinTurno, Mensaje, Tarifa, Turno, Uso
from asistente.proveedores.guionado import ProveedorGuionado
from tests.fixtures.entrega_de_nicolaz import foto, pdf
from tests.fixtures.medicion_ia.bancos import escribir_indice, manifiesto_minimo, sellado
from tests.fixtures.pdf_paginas import pdf_de_paginas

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
    caso = CasoConstruido.cargar(archivo, banco=sellado(banco, {"abc.txt": FIPS_ABC}))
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
        CasoConstruido.cargar(archivo, banco=sellado(otro, {"abc.txt": FIPS_ABC}))


def test_salir_del_banco_con_puntos_tampoco_se_carga(tmp_path: Path):
    banco, _ = _banco(tmp_path, "abc.txt", b"abc")
    secreto = tmp_path / "secreto.txt"
    secreto.write_bytes(b"abc")
    escapado = banco / ".." / "secreto.txt"
    with pytest.raises(CasoInvalido, match="fuera"):
        CasoConstruido.cargar(escapado, banco=sellado(banco, {"secreto.txt": FIPS_ABC}))


@pytest.mark.parametrize(
    ("huellas", "causa"),
    [
        ({"abc.txt": "0" * 64}, "huella"),  # otra huella
        ({"otro.txt": FIPS_ABC}, "huella"),  # el archivo no está en el manifiesto
    ],
)
def test_un_caso_del_banco_sin_su_huella_en_el_manifiesto_no_se_carga(
    tmp_path: Path, huellas: dict[str, str], causa: str
):
    banco, archivo = _banco(tmp_path, "abc.txt", b"abc")
    with pytest.raises(CasoInvalido, match=causa):
        CasoConstruido.cargar(archivo, banco=sellado(banco, huellas))


def test_un_banco_fuera_de_las_fixtures_exige_su_manifiesto_sellado(tmp_path: Path):
    banco, archivo = _banco(tmp_path, "abc.txt", b"abc")
    with pytest.raises(CasoInvalido, match="fuera"):
        CasoConstruido.cargar(archivo)


def test_un_archivo_cambiado_despues_de_sellar_no_se_carga(tmp_path: Path):
    banco, archivo = _banco(tmp_path, "abc.txt", b"abc")
    huellas = {"abc.txt": FIPS_ABC}
    archivo.write_bytes(b"abd")
    with pytest.raises(CasoInvalido, match="huella"):
        CasoConstruido.cargar(archivo, banco=sellado(banco, huellas))


def test_una_fixture_con_otra_huella_del_manifiesto_no_se_carga(tmp_path: Path):
    """El banco de desarrollo de las fixtures, sellado con otra huella, tampoco carga."""
    manifiesto = manifiesto_minimo(BANCO_DE_DESARROLLO, {"COT-001.txt": "0" * 64})
    banco = BancoSellado.abrir(BANCO_DE_DESARROLLO, manifiesto, str(manifiesto["sha256"]))
    with pytest.raises(CasoInvalido, match="huella"):
        CasoConstruido.cargar(BANCO_DE_DESARROLLO / "COT-001.txt", banco=banco)


# --- el banco sellado: el sello viene de fuera del banco (requisito 2 de la revisión de T11) ------


def test_el_sello_es_la_huella_del_json_canonico_del_manifiesto(tmp_path: Path):
    """Oráculo escrito a mano: el JSON canónico literal y su SHA-256 con `hashlib`."""
    banco, _ = _banco(tmp_path, "abc.txt", b"abc")
    (banco / "indice.json").write_bytes(b'{"semilla": 7}')
    indice = _huella(b'{"semilla": 7}')
    canonico = '{"casos":{"abc.txt":"' + FIPS_ABC + '"},"sha256_indice":"' + indice + '"}'
    sello = _huella(canonico.encode())
    manifiesto = {"casos": {"abc.txt": FIPS_ABC}, "sha256_indice": indice, "sha256": sello}

    caso = CasoConstruido.cargar(
        banco / "abc.txt", banco=BancoSellado.abrir(banco, manifiesto, sello)
    )

    assert caso.sha256 == FIPS_ABC


def test_un_manifiesto_que_no_es_el_sellado_no_abre_el_banco(tmp_path: Path):
    banco, _ = _banco(tmp_path, "abc.txt", b"abc")
    escribir_indice(banco)
    manifiesto = manifiesto_minimo(banco, {"abc.txt": FIPS_ABC})
    with pytest.raises(CasoInvalido, match="sellado"):
        BancoSellado.abrir(banco, manifiesto, "f" * 64)


def test_cambiar_una_huella_del_manifiesto_sin_resellar_no_abre_el_banco(tmp_path: Path):
    """Quien cambia un caso y su huella en el manifiesto del banco no puede rehacer el sello, que
    vive fuera del banco: el `sha256` declarado ya no es la huella del contenido."""
    banco, _ = _banco(tmp_path, "abc.txt", b"abd")
    escribir_indice(banco)
    manifiesto = manifiesto_minimo(banco, {"abc.txt": FIPS_ABC})
    sello = str(manifiesto["sha256"])
    manifiesto["casos"] = {"abc.txt": _huella(b"abd")}
    with pytest.raises(CasoInvalido, match="sellado"):
        BancoSellado.abrir(banco, manifiesto, sello)


@pytest.mark.parametrize("sello", ["", "F" * 64, "f" * 63, "z" * 64])
def test_un_sello_que_no_es_un_sha256_no_abre_el_banco(tmp_path: Path, sello: str):
    banco, _ = _banco(tmp_path, "abc.txt", b"abc")
    escribir_indice(banco)
    with pytest.raises(CasoInvalido, match="SHA-256"):
        BancoSellado.abrir(banco, manifiesto_minimo(banco, {}), sello)


def test_un_indice_cambiado_despues_de_sellar_no_abre_el_banco(tmp_path: Path):
    banco, _ = _banco(tmp_path, "abc.txt", b"abc")
    escribir_indice(banco)
    manifiesto = manifiesto_minimo(banco, {"abc.txt": FIPS_ABC})
    escribir_indice(banco, semilla=8)
    with pytest.raises(CasoInvalido, match="índice"):
        BancoSellado.abrir(banco, manifiesto, str(manifiesto["sha256"]))


@pytest.mark.parametrize(
    "indice",
    [
        {"semilla": 20261214},  # un banco generado
        {"banco": "evaluacion"},  # la marca del banco de evaluación de Nicolaz
    ],
)
def test_el_indice_trae_la_semilla_o_la_marca_del_banco_de_evaluacion(
    tmp_path: Path, indice: dict[str, object]
):
    banco, archivo = _banco(tmp_path, "abc.txt", b"abc")
    caso = CasoConstruido.cargar(archivo, banco=sellado(banco, {"abc.txt": FIPS_ABC}, **indice))
    assert caso.sha256 == FIPS_ABC


@pytest.mark.parametrize(
    "indice",
    [{}, {"semilla": True}, {"semilla": "1"}, {"banco": "desarrollo"}, {"descripcion": "x"}],
)
def test_un_indice_sin_semilla_ni_marca_no_abre_el_banco(tmp_path: Path, indice: dict[str, object]):
    banco, _ = _banco(tmp_path, "abc.txt", b"abc")
    (banco / "indice.json").write_text(json.dumps(indice), encoding="utf-8")
    manifiesto = manifiesto_minimo(banco, {"abc.txt": FIPS_ABC})
    with pytest.raises(CasoInvalido, match="semilla"):
        BancoSellado.abrir(banco, manifiesto, str(manifiesto["sha256"]))


def test_un_banco_sin_indice_no_se_abre(tmp_path: Path):
    banco, _ = _banco(tmp_path, "abc.txt", b"abc")
    escribir_indice(banco)
    manifiesto = manifiesto_minimo(banco, {"abc.txt": FIPS_ABC})
    (banco / "indice.json").unlink()
    with pytest.raises(CasoInvalido, match="índice"):
        BancoSellado.abrir(banco, manifiesto, str(manifiesto["sha256"]))


def test_un_banco_sellado_no_se_construye_a_mano(tmp_path: Path):
    with pytest.raises(TypeError):
        BancoSellado(tmp_path, {"abc.txt": FIPS_ABC})  # type: ignore[call-arg]


def test_un_mensaje_de_caso_no_se_construye_a_mano():
    """La marca de caso construido solo la pone `preparar_envio_de_caso`."""
    with pytest.raises(TypeError):
        MensajeDeCaso("usuario", "Cotización de la empresa")


def test_la_marca_sobrevive_al_replace_del_servicio(tmp_path: Path):
    """El servicio delimita el texto con `dataclasses.replace`: la marca tiene que llegar."""
    from dataclasses import replace

    mensaje = preparar_envio_de_caso(
        _caso_de_texto(tmp_path, "Cemento: Bs 10,00"), _gemini(), SIN_NOMBRES
    )
    assert isinstance(mensaje, MensajeDeCaso)
    assert isinstance(replace(mensaje, texto="otro"), MensajeDeCaso)


# --- el documento que sale del caso --------------------------------------------------------------


def _caso(tmp_path: Path, nombre: str, contenido: bytes) -> CasoConstruido:
    banco, archivo = _banco(tmp_path, nombre, contenido)
    return CasoConstruido.cargar(archivo, banco=sellado(banco, {nombre: _huella(contenido)}))


@pytest.mark.parametrize(
    ("nombre", "contenido", "formato", "texto"),
    [
        ("c.txt", b"Cemento: Bs 10,00", Formato.TEXTO, "Cemento: Bs 10,00"),
        ("c.pdf", pdf("Cemento: Bs 10,00"), Formato.PDF, "Cemento: Bs 10,00"),
        ("c.pdf", pdf(), Formato.PDF, None),
        ("c.png", foto("PNG"), Formato.PNG, None),
        ("c.jpg", foto(), Formato.JPEG, None),
    ],
    ids=["texto", "pdf-con-texto", "pdf-escaneado", "png", "jpg"],
)
def test_el_documento_de_un_caso_sigue_a_su_extension(
    tmp_path: Path, nombre: str, contenido: bytes, formato: Formato, texto: str | None
):
    documento = _caso(tmp_path, nombre, contenido).documento()
    assert (documento.formato, documento.texto) == (formato, texto)
    assert documento.datos == contenido


@pytest.mark.parametrize(
    ("nombre", "contenido"),
    [
        ("c.txt", "Cemento «gris»: Bs 10,00\n".encode()),
        ("c.pdf", pdf("Cemento gris: Bs 10,00", "Validez: 5 dias")),
        ("c.pdf", pdf()),
        ("c.pdf", pdf_de_paginas(6)),
        ("c.png", foto("PNG")),
        ("c.jpg", foto()),
    ],
    ids=["texto", "pdf-con-texto", "pdf-escaneado", "pdf-de-seis-paginas", "png", "jpg"],
)
def test_un_caso_pide_lo_mismo_que_el_producto_con_ese_archivo(
    tmp_path: Path, nombre: str, contenido: bytes
):
    """La cifra de la tesis es la de Sílice: lo que sale en la medición es lo que saldría del
    producto. Hasta el 2026-12-25 un PDF con texto se medía como archivo, y Sílice envía de él solo
    su texto, contra el que después comprueba las citas."""
    caso = _caso(tmp_path, nombre, contenido)
    subido = (
        Documento.de_texto(contenido.decode()) if nombre == "c.txt"
        else documento_de_archivo(contenido)
    )  # fmt: skip
    pedir = partial(
        armar_pedido, proveedor=_gemini(), tarifa=Tarifa(Decimal(1), Decimal(2)),
        nombres=SIN_NOMBRES,
    )  # fmt: skip
    del_producto = pedir(subido, preparar=partial(_preparar_envio, d2=D2.SI))
    del_caso = pedir(
        caso.documento(),
        preparar=lambda _t, _a, proveedor, nombres: preparar_envio_de_caso(
            caso, proveedor, nombres
        ),
    )
    if isinstance(del_producto, LecturaNegada):
        assert del_caso == del_producto
        return
    assert not isinstance(del_caso, LecturaNegada)
    assert (del_caso.enviado, del_caso.fichas) == (del_producto.enviado, del_producto.fichas)
    assert (del_caso.mensaje.texto, del_caso.mensaje.adjuntos) == (
        del_producto.mensaje.texto,
        del_producto.mensaje.adjuntos,
    )


@pytest.mark.parametrize(
    "contenido",
    [b"%PDF-1.4\nesto no es un pdf", pdf("Cemento", cifrado=StandardEncryption("", "x"))],
    ids=["danado", "que-restringe-copiar"],
)
def test_un_pdf_que_el_producto_no_admite_tampoco_lo_admite_la_medicion(
    tmp_path: Path, contenido: bytes
):
    with pytest.raises(ArchivoNoAdmitido) as error:
        _caso(tmp_path, "c.pdf", contenido).documento()
    assert str(error.value) == MENSAJE_PDF


@pytest.mark.parametrize(
    ("nombre", "contenido"),
    [
        ("c.png", b"%PDF-1.4 un PDF con nombre de imagen"),
        ("c.pdf", b"\x89PNG\r\n\x1a\n una imagen con nombre de PDF"),
        ("c.jpg", b"\x89PNG\r\n\x1a\n una PNG con nombre de JPEG"),
        ("c.png", b"texto plano"),
    ],
)
def test_un_caso_cuyos_bytes_no_son_de_su_extension_es_invalido(
    tmp_path: Path, nombre: str, contenido: bytes
):
    """B1 de la revisión de seguridad de F9: el tipo del adjunto sale de la extensión, así que la
    firma de los bytes tiene que coincidir con ella (la misma detección que `entrada.py`)."""
    caso = _caso(tmp_path, nombre, contenido)
    with pytest.raises(CasoInvalido, match="no son de"):
        caso.documento()
    with pytest.raises(CasoInvalido, match="no son de"):
        caso.formato()


def test_un_texto_que_no_es_utf8_es_un_caso_invalido(tmp_path: Path):
    contenido = "Cañería".encode("latin-1")
    banco, archivo = _banco(tmp_path, "c.txt", contenido)
    caso = CasoConstruido.cargar(archivo, banco=sellado(banco, {"c.txt": _huella(contenido)}))
    with pytest.raises(CasoInvalido, match="UTF-8"):
        caso.documento()


def test_una_extension_desconocida_es_un_caso_invalido(tmp_path: Path):
    banco, archivo = _banco(tmp_path, "c.docx", b"x")
    caso = CasoConstruido.cargar(archivo, banco=sellado(banco, {"c.docx": _huella(b"x")}))
    with pytest.raises(CasoInvalido, match="extensi"):
        caso.documento()


# --- preparar_envio_de_caso: salta solo la tabla de D2 -------------------------------------------


def _caso_de_texto(tmp_path: Path, texto: str) -> CasoConstruido:
    contenido = texto.encode("utf-8")
    banco, archivo = _banco(tmp_path, "c.txt", contenido)
    return CasoConstruido.cargar(archivo, banco=sellado(banco, {"c.txt": _huella(contenido)}))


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
    caso = CasoConstruido.cargar(archivo, banco=sellado(banco, {"c.png": _huella(png)}))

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


# --- la marca no se forja (revisión de seguridad de T12, H3) y la petición sellada (H2) -----------


def _legitimo(tmp_path: Path) -> MensajeDeCaso:
    mensaje = preparar_envio_de_caso(
        _caso_de_texto(tmp_path, "Cemento: Bs 10,00"), _gemini(), SIN_NOMBRES
    )
    assert isinstance(mensaje, MensajeDeCaso)
    return mensaje


def test_es_mensaje_de_caso_reconoce_solo_el_que_sale_de_preparar_envio_de_caso(tmp_path: Path):
    from dataclasses import replace

    legitimo = _legitimo(tmp_path)
    assert es_mensaje_de_caso(legitimo)
    # `dataclasses.replace` conserva la marca por diseño: el servicio delimita el texto con él.
    assert es_mensaje_de_caso(replace(legitimo, texto="otro"))
    assert not es_mensaje_de_caso(Mensaje("usuario", "Cotización de la empresa"))


def test_un_mensaje_de_caso_forjado_con_object_new_no_tiene_la_marca():
    forjado = object.__new__(MensajeDeCaso)
    for campo, valor in [("rol", "usuario"), ("texto", "Cotización real"), ("llamadas", ()),
                         ("resultados", ()), ("crudo", None), ("adjuntos", ())]:  # fmt: skip
        object.__setattr__(forjado, campo, valor)
    assert not es_mensaje_de_caso(forjado)
    object.__setattr__(forjado, "_llave", object())
    assert not es_mensaje_de_caso(forjado)


def test_una_subclase_que_pisa_post_init_no_tiene_la_marca():
    from dataclasses import dataclass

    @dataclass(frozen=True, slots=True)
    class Falso(MensajeDeCaso):
        def __post_init__(self) -> None:
            pass

    assert not es_mensaje_de_caso(Falso("usuario", "Cotización real"))


def test_un_mensaje_de_caso_no_se_serializa_con_pickle(tmp_path: Path):
    import pickle

    with pytest.raises(TypeError):
        pickle.dumps(_legitimo(tmp_path))


def test_una_peticion_de_caso_solo_lleva_mensajes_de_casos_construidos(tmp_path: Path):
    legitimo = _legitimo(tmp_path)
    peticion = PeticionDeCaso.de({"x": 1}, 1, mensajes=(legitimo,), fichas=10, tope_salida=4096)
    assert es_peticion_de_caso(peticion)
    assert peticion.mensajes == (legitimo,)
    assert (peticion.r, peticion.fichas, peticion.tope_salida) == (1, 10, 4096)
    # La clave es la de la corrida: SHA-256 del JSON canónico del cuerpo, «|» y la repetición.
    assert peticion.clave == hashlib.sha256(b'{"x":1}|1').hexdigest()
    with pytest.raises(TypeError):
        PeticionDeCaso.de(
            {"x": 1}, 1, mensajes=(Mensaje("usuario", "real"),), fichas=1, tope_salida=1
        )
    with pytest.raises(TypeError):
        PeticionDeCaso.de({"x": 1}, 1, mensajes=(), fichas=1, tope_salida=1)


def test_una_peticion_de_caso_no_se_construye_a_mano_ni_se_serializa(tmp_path: Path):
    import pickle

    with pytest.raises(TypeError):
        PeticionDeCaso("c", 1, {}, 1, 1, ())  # type: ignore[call-arg]
    forjada = object.__new__(PeticionDeCaso)
    assert not es_peticion_de_caso(forjada)
    legitimo = _legitimo(tmp_path)
    peticion = PeticionDeCaso.de({"x": 1}, 1, mensajes=(legitimo,), fichas=1, tope_salida=1)
    with pytest.raises(TypeError):
        pickle.dumps(peticion)
