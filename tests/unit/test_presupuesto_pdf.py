"""El presupuesto en PDF (RF-213, ola 2 línea 4, 2026-11-13): el documento y su dibujo.

Dos capas, cada una con su oráculo escrito a mano:

- `pdf_en_bytes` dibuja un `DocumentoPdf` FICTICIO construido aquí: el texto que se extrae del PDF
  con pdfplumber (otra biblioteca, no la que lo escribe) trae cada cifra y cada tilde tal cual,
  el encabezado de la tabla en cada página, «Página n de N» y el texto del usuario sin
  interpretarlo como marcas (`<b>&`).
- `documento_de_la_hoja` arma el documento desde el borrador vivo de OF-001: total 2 703,86 USD
  (memoria de OF-001), IVA 16 % = 432,62 y 3 136,48 con IVA (a mano: 2 703,86 × 0,16 = 432,6176);
  AF-LLAVE con PU 13,198738025 (memoria, NORMAS §4) que se lee 13,20 y 3 × PU = 39,60.
"""

from __future__ import annotations

import io
import shutil
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pdfplumber
import pytest

from aplicacion import hoja, hoja_vista
from aplicacion.desperdicio import TrazaDesperdicio
from aplicacion.hoja_borradores import Registro
from aplicacion.presupuesto_pdf import (
    ApuDelPdf,
    DocumentoPdf,
    Encabezado,
    Grupo,
    LineaDeCierre,
    PartidaSinApu,
    Renglon,
    TablaDeApu,
    documento_de_la_hoja,
    nombre_del_pdf,
    pdf_en_bytes,
    sin_agrupar,
)
from core.catalog import Catalogo, abrir_sesion, crear_motor
from tests.fixtures.esperas import Solapamiento
from tests.fixtures.hoja_en_base import NOMBRE_OF001, plantilla_of001

D = Decimal
HOY = date(2026, 11, 13)
PARAMETROS = "FCAS 6 · Bono de alimentación 5,81 · Administración 15 % · Utilidad 10 %"


def _texto(contenido: bytes) -> list[str]:
    with pdfplumber.open(io.BytesIO(contenido)) as pdf:
        return [pagina.extract_text() or "" for pagina in pdf.pages]


def _renglon(n: int, descripcion: str = "") -> Renglon:
    return Renglon(
        numero=str(n),
        partida=f"FIC-{n:03d}",
        descripcion=descripcion or f"Partida número {n}: excavación",
        unidad="m³",
        cantidad="1.234,5",
        precio_unitario="12.345,67",
        total=f"{n}.000,00",
    )


def _documento(renglones: int = 3, grupos: tuple[Grupo, ...] | None = None) -> DocumentoPdf:
    filas = tuple(_renglon(n) for n in range(1, renglones + 1))
    return DocumentoPdf(
        encabezado=Encabezado(
            titulo="Presupuesto",
            obra="Obra ficticia «El Ñandú»",
            version="Versión 002",
            fecha="13/11/2026",
            emitido="13/11/2026",
            moneda="USD",
            notas=("Versión 002 con 1 cambio sin guardar.",),
        ),
        grupos=grupos if grupos is not None else (Grupo("", filas, None),),
        totales=(
            LineaDeCierre("Subtotal sin IVA", "6.000,00"),
            LineaDeCierre("IVA (16 %)", "960,00"),
            LineaDeCierre("Total con IVA", "6.960,00"),
        ),
        notas_finales=("La alícuota del IVA: a cotejar con la Gaceta vigente.",),
        apus=(
            ApuDelPdf(
                codigo="FIC-001",
                descripcion="Concreto f'c ≤ 250 kgf/cm² <b>&</b> curado",
                unidad="m³",
                rendimiento="12,5",
                parametros=PARAMETROS,
                tablas=(
                    TablaDeApu(
                        "Materiales",
                        ("Descripción", "Unidad", "Cantidad", "Precio"),
                        (("Cemento gris ficticio", "saco", "7,5", "10,20"),),
                        "76,50",
                    ),
                    TablaDeApu(
                        "Equipos", ("Descripción", "Cantidad", "Precio", "Depreciación"), (), "0,00"
                    ),
                ),
                cierre=(
                    LineaDeCierre("= Costo directo", "76,50"),
                    LineaDeCierre("+ Administración", "11,48"),
                    LineaDeCierre("= Precio unitario", "96,78"),
                ),
            ),
        ),
    )


# --- el dibujo -----------------------------------------------------------------------------------


def test_el_pdf_trae_el_encabezado_las_partidas_y_los_totales_con_coma_decimal_y_tildes():
    contenido = pdf_en_bytes(_documento())
    assert contenido.startswith(b"%PDF-")
    paginas = _texto(contenido)
    todo = "\n".join(paginas)
    for esperado in (
        "Presupuesto",
        "Obra ficticia «El Ñandú»",
        "Versión 002",
        "Fecha del presupuesto: 13/11/2026",
        "Moneda: USD",
        "Versión 002 con 1 cambio sin guardar.",
        "FIC-002",
        "Partida número 2: excavación",
        "m³",
        "1.234,5",
        "12.345,67",
        "3.000,00",
        "Subtotal sin IVA",
        "IVA (16 %)",
        "960,00",
        "Total con IVA",
        "6.960,00",
        "La alícuota del IVA: a cotejar con la Gaceta vigente.",
    ):
        assert esperado in todo, esperado
    # el encabezado se parte en líneas en su columna (D3): «Precio unitario» y «(USD)»
    assert "Precio unitario" in paginas[0] and "Total (USD)" in paginas[0]


def test_el_apu_va_en_su_pagina_con_sus_grupos_y_el_texto_del_usuario_no_es_marcado():
    paginas = _texto(pdf_en_bytes(_documento()))
    apu = paginas[-1]
    assert "Análisis de precio unitario" in apu
    assert "FIC-001" in apu
    # «<b>&</b>» es texto de la persona: se ve tal cual, no se interpreta como negrita
    assert "Concreto f'c ≤ 250 kgf/cm² <b>&</b> curado" in apu
    assert "Rendimiento: 12,5 m³ por día" in apu
    assert PARAMETROS in apu
    for esperado in ("Materiales", "Cemento gris ficticio", "7,5", "10,20", "76,50", "Equipos"):
        assert esperado in apu, esperado
    assert "Sin líneas" in apu  # Equipos vacío lo dice
    assert "+ Administración" in apu and "= Precio unitario" in apu and "96,78" in apu
    assert not any("Análisis de precio unitario" in p for p in paginas[:-1])


def test_con_150_partidas_el_encabezado_de_la_tabla_se_repite_y_cada_pagina_se_numera():
    paginas = _texto(pdf_en_bytes(replace(_documento(150), apus=())))
    assert len(paginas) >= 3
    for n, pagina in enumerate(paginas, start=1):
        assert f"Página {n} de {len(paginas)}" in pagina
        assert "Obra ficticia «El Ñandú»" in pagina  # el pie dice de qué obra es la hoja suelta
    for pagina in paginas[:-1]:
        assert "Descripción" in pagina and "Precio unitario" in pagina and "Total (USD)" in pagina
    todo = "\n".join(paginas)
    assert all(f"FIC-{n:03d}" in todo for n in range(1, 151))


def test_una_descripcion_larga_se_parte_en_lineas_y_no_se_corta():
    largo = " ".join(f"palabra{n}" for n in range(60))
    documento = replace(_documento(1), grupos=(Grupo("", (_renglon(1, largo),), None),), apus=())
    todo = " ".join(_texto(pdf_en_bytes(documento))).split()
    assert all(f"palabra{n}" in todo for n in range(60))


def test_los_grupos_llevan_su_titulo_y_su_subtotal():
    """El punto de extensión del agrupado (por frente, en otra línea): cada grupo con su título y
    su subtotal; aquí se dibujan dos grupos ficticios."""
    grupos = (
        Grupo("Frente A: acceso norte", (_renglon(1), _renglon(2)), "3.000,00"),
        Grupo("Frente B: acceso sur", (_renglon(3),), "3.000,00"),
    )
    todo = "\n".join(_texto(pdf_en_bytes(replace(_documento(grupos=grupos), apus=()))))
    assert "Frente A: acceso norte" in todo and "Frente B: acceso sur" in todo
    assert todo.count("Subtotal de Frente") == 2


def test_el_nombre_del_pdf_es_seguro():
    assert nombre_del_pdf(None) == "presupuesto_borrador.pdf"
    assert nombre_del_pdf("001") == "presupuesto_001.pdf"
    assert nombre_del_pdf("001", partida="AF-LLAVE") == "apu_001_AF-LLAVE.pdf"
    assert nombre_del_pdf('a"\r\nc/d', partida="x/y") == "apu_a___c_d_x_y.pdf"
    assert len(nombre_del_pdf("ab" * 50_000, partida="c" * 50_000)) <= 260


# --- el documento desde la hoja ------------------------------------------------------------------


@pytest.fixture(scope="module")
def _of001(tmp_path_factory):
    carpeta = tmp_path_factory.mktemp("presupuesto_pdf")
    copia = carpeta / "copia.db"
    shutil.copyfile(plantilla_of001(carpeta / "of001.db"), copia)
    motor = crear_motor(f"sqlite:///{Path(copia).as_posix()}")
    try:
        with abrir_sesion(motor) as sesion:
            return hoja.abrir_version(
                sesion, Catalogo(sesion), NOMBRE_OF001, "001", fecha_evaluacion=HOY
            )
    finally:
        motor.dispose()


def _vivo(abierta, borrador=None, version="001"):
    return Registro().crear(
        "f", "caso", NOMBRE_OF001, version, borrador or abierta.borrador, abierta
    )


def test_el_documento_de_of001_trae_las_30_partidas_el_total_y_el_iva_de_la_memoria(_of001):
    documento = documento_de_la_hoja(_vivo(_of001), HOY)
    assert documento.encabezado.obra == NOMBRE_OF001
    assert documento.encabezado.version == "Versión 001"
    assert documento.encabezado.moneda == "USD"
    assert documento.encabezado.emitido == "13/11/2026"
    (grupo,) = documento.grupos
    assert grupo.titulo == "" and grupo.subtotal is None
    assert len(grupo.renglones) == 30
    assert [r.numero for r in grupo.renglones] == [str(n) for n in range(1, 31)]
    llave = next(r for r in grupo.renglones if r.partida == "AF-LLAVE")
    assert (llave.cantidad, llave.precio_unitario, llave.total) == ("3", "13,20", "39,60")
    assert documento.totales == (
        LineaDeCierre("Subtotal sin IVA", "2.703,86"),
        LineaDeCierre("IVA (16 %)", "432,62"),
        LineaDeCierre("Total con IVA", "3.136,48"),
    )
    assert len(documento.apus) == 30


def test_cada_apu_trae_sus_tres_grupos_sus_montos_es_ve_y_el_cierre_con_tildes(_of001):
    documento = documento_de_la_hoja(_vivo(_of001), HOY)
    llave = next(a for a in documento.apus if a.codigo == "AF-LLAVE")
    assert [t.rotulo for t in llave.tablas] == ["Materiales", "Equipos", "Mano de obra"]
    conceptos = [c.concepto for c in llave.cierre]
    assert "+ Administración" in conceptos and "= Con administración" in conceptos
    assert llave.cierre[-1] == LineaDeCierre("= Precio unitario", "13,20")
    assert llave.cierre[3] == LineaDeCierre("= Costo directo", "10,43")  # 10,433785
    for tabla in llave.tablas:
        for fila in tabla.filas:
            assert not any("." in celda and celda.replace(".", "").isdigit() for celda in fila)


def test_un_borrador_editado_lo_dice_y_trae_el_total_del_borrador_vivo(_of001):
    borrador = replace(
        _of001.borrador,
        parametros=replace(_of001.borrador.parametros, administracion=D("0.20")),
    )
    documento = documento_de_la_hoja(_vivo(_of001, borrador), HOY)
    assert documento.totales[0] == LineaDeCierre("Subtotal sin IVA", "2.821,42")
    assert "Versión 001 con 1 cambio sin guardar." in documento.encabezado.notas
    assert "Administración 20 %" in documento.apus[0].parametros


def test_con_partida_solo_va_su_apu_y_sin_ella_es_partida_sin_apu(_of001):
    documento = documento_de_la_hoja(_vivo(_of001), HOY, partida="AF-LLAVE")
    assert documento.grupos == () and documento.totales == ()
    assert [a.codigo for a in documento.apus] == ["AF-LLAVE"]
    assert documento.encabezado.titulo == "Análisis de precio unitario"
    with pytest.raises(PartidaSinApu, match="NO-EXISTE"):
        documento_de_la_hoja(_vivo(_of001), HOY, partida="NO-EXISTE")


def test_un_apu_sin_detalle_es_un_defecto_y_no_un_pdf_a_medias(_of001, monkeypatch):
    """La vista solo da un detalle None sin partidas, y `codigos` sale de ella: si aun así llega
    None, es un defecto del programa y se dice, en vez de seguir con un APU vacío (lote 13A)."""
    original = hoja_vista.vista_apu

    def sin_detalle(vivo, partida=None, *args, **kwargs):
        vista = original(vivo, partida, *args, **kwargs)
        return replace(vista, detalle=None) if partida is not None else vista

    monkeypatch.setattr(hoja_vista, "vista_apu", sin_detalle)
    with pytest.raises(RuntimeError, match="«AF-LLAVE» no trae el detalle de su APU"):
        documento_de_la_hoja(_vivo(_of001), HOY, partida="AF-LLAVE")


def test_un_borrador_sin_version_lo_dice():
    vivo = Registro().crear("f", "c", "Obra nueva ficticia", None, hoja.Borrador(fecha=HOY), None)
    documento = documento_de_la_hoja(vivo, HOY)
    assert documento.encabezado.version == "Borrador sin guardar"
    assert documento.grupos[0].renglones == ()
    assert documento.totales[0] == LineaDeCierre("Subtotal sin IVA", "0,00")
    assert pdf_en_bytes(documento).startswith(b"%PDF-")


def test_el_agrupador_reparte_los_renglones_y_el_servidor_suma_cada_subtotal(_of001):
    """El punto de extensión: un agrupador ficticio por el prefijo del código (AF, DT, EL...)."""

    def por_prefijo(filas):
        grupos: dict[str, list] = {}
        for fila in filas:
            grupos.setdefault(fila.partida.split("-")[0], []).append(fila)
        return [(f"Grupo {k}", v) for k, v in grupos.items()]

    documento = documento_de_la_hoja(_vivo(_of001), HOY, agrupar=por_prefijo)
    assert len(documento.grupos) > 1
    assert sum(len(g.renglones) for g in documento.grupos) == 30
    suma = sum(D(g.subtotal.replace(".", "").replace(",", ".")) for g in documento.grupos)
    assert abs(suma - D("2703.86")) <= D("0.02")
    # la numeración sigue de un grupo al otro
    numeros = [r.numero for g in documento.grupos for r in g.renglones]
    assert numeros == [str(n) for n in range(1, 31)]
    assert sin_agrupar([]) == [("", [])]


def test_un_control_un_sustituto_suelto_o_una_letra_que_vera_no_tiene_no_rompen_el_pdf():
    raro = "Tubo\x00 de \ud800 cobre 中 → fin"
    base = _documento(1)
    documento = replace(
        base,
        encabezado=replace(base.encabezado, obra=f"Obra {raro}"),  # también el título y el pie
        grupos=(Grupo("", (_renglon(1, raro),), None),),
        apus=(),
    )
    todo = "\n".join(_texto(pdf_en_bytes(documento)))
    assert "Tubo" in todo and "cobre" in todo and "fin" in todo
    assert "Obra Tubo" in todo


def test_un_sustituto_suelto_en_una_celda_corta_del_apu_tampoco_rompe_el_pdf():
    """La unidad y la modalidad del APU van como texto llano en la tabla (no como párrafo)."""
    raro = "m\ud800x"
    base = _documento(1)
    (apu,) = base.apus
    tabla = replace(apu.tablas[0], filas=(("Cemento", raro, "7,5", "10,20"),))
    documento = replace(base, apus=(replace(apu, tablas=(tabla, *apu.tablas[1:])),))
    assert "Cemento" in "\n".join(_texto(pdf_en_bytes(documento)))


def test_un_control_o_un_sustituto_en_una_celda_corta_del_apu_se_dibuja_como_el_reemplazo(
    monkeypatch,
):
    """Hallazgo 13 (2026-11-20), revisado: la tabla del Presupuesto cambia un carácter de control
    o un sustituto suelto por «�» (`_limpio`) y la del APU los pasa tal cual a ReportLab. El PDF
    sale idéntico byte a byte: la letra no tiene ninguno de los tres y ReportLab dibuja el mismo
    glifo vacío. Si una versión de ReportLab lo cambiara, esta prueba lo dice."""
    from reportlab import rl_config

    monkeypatch.setattr(rl_config, "invariant", 1)  # sin fecha ni identificador al azar

    def pdf(unidad: str) -> bytes:
        base = _documento(1)
        (apu,) = base.apus
        tabla = replace(apu.tablas[0], filas=(("Cemento", unidad, "7,5", "10,20"),))
        return pdf_en_bytes(replace(base, apus=(replace(apu, tablas=(tabla, *apu.tablas[1:])),)))

    reemplazo = pdf("sa" + chr(0xFFFD) + "co")
    assert pdf("sa" + chr(1) + "co") == reemplazo
    assert pdf("sa" + chr(0xD800) + "co") == reemplazo


def test_las_cifras_del_apu_se_leen_con_coma_decimal_y_punto_de_miles(_of001):
    """Hallazgo de Hydrogen (2026-11-13): las celdas del APU ya vienen en es-VE («1.000», «10,5»);
    leerlas con `Decimal` daba 1 por 1.000 y dejaba «10,5» sin sus dos decimales."""
    composicion = _of001.borrador.composiciones["AF-LLAVE"]
    primera, *resto = composicion.materiales
    lineas = (
        replace(primera, cantidad=D("1000"), precio=D("1000")),
        replace(primera, descripcion="Otra ficticia", cantidad=D("2"), precio=D("10.5")),
        *resto,
    )
    borrador = replace(
        _of001.borrador,
        composiciones={
            **_of001.borrador.composiciones,
            "AF-LLAVE": replace(composicion, materiales=lineas),
        },
    )
    documento = documento_de_la_hoja(_vivo(_of001, borrador), HOY, partida="AF-LLAVE")
    filas = documento.apus[0].tablas[0].filas
    assert filas[0][2:] == ("1.000", "1.000,00")
    assert filas[1][2:] == ("2", "10,50")


# --- maquetación y desperdicio (pasada en navegador de la ola 2, D3) ---------------------------

LLAVE = "Llave de paso de bola PVC 1/2 pulg [PLOG26]"
TRAZA_LLAVE = TrazaDesperdicio(LLAVE, "pieza", D("0.8"), D("25"), D("1.000"))


def _lineas(contenido: bytes) -> list[str]:
    return [linea for pagina in _texto(contenido) for linea in pagina.splitlines()]


def test_un_codigo_una_unidad_y_un_porcentaje_no_se_parten_a_media_palabra():
    """En la pasada se leía «unida/d», «AF-PICADO-P/ARED», «DT-FACEPLAT/E» y «0 /%»: el código
    entra en su columna (o se parte en un guion), la unidad «unidad» entra entera y el número no
    se separa de su «%»."""
    renglones = tuple(
        replace(
            _renglon(n),
            partida=codigo,
            unidad="unidad",
            descripcion='Codo de agua fría 1/2" (desperdicio 0 %: supuesto declarado)',
        )
        for n, codigo in enumerate(
            ("AF-PICADO-PARED", "DT-FACEPLATE", "DR-TUB-PVC-1-1/2", "DT-CAN-EMT-3/4"), start=1
        )
    )
    documento = replace(_documento(), grupos=(Grupo("", renglones, None),), apus=())
    lineas = _lineas(pdf_en_bytes(documento))
    todo = "\n".join(lineas)
    for codigo in ("AF-PICADO-PARED", "DT-FACEPLATE", "DR-TUB-PVC-1-1/2", "DT-CAN-EMT-3/4"):
        assert codigo in todo, codigo
    assert not any(linea.split()[-1:] == ["unida"] for linea in lineas), todo
    assert not any(linea.lstrip().startswith("%") for linea in lineas), todo
    assert todo.count("0 %") == 4


def test_las_unidades_se_escriben_como_en_la_interfaz():
    """La interfaz escribe «m²», «m³» y «día» (`comun/unidades.ts`); el PDF decía «m2» y «m3»."""
    renglones = (
        replace(_renglon(1), unidad="m2"),
        replace(_renglon(2), unidad="m3"),
        replace(_renglon(3), unidad="dia"),
    )
    base = _documento()
    (apu,) = base.apus
    materiales = replace(apu.tablas[0], filas=(("Arena ficticia", "m3", "0,5", "10,00"),))
    documento = replace(
        base,
        grupos=(Grupo("", renglones, None),),
        apus=(replace(apu, unidad="m2", tablas=(materiales, *apu.tablas[1:])),),
    )
    lineas = _lineas(pdf_en_bytes(documento))
    todo = "\n".join(lineas)
    assert "m2" not in todo.replace("cm²", "") and "m3" not in todo, todo
    assert "Rendimiento: 12,5 m² por día" in todo
    assert sum(1 for linea in lineas if " m³ " in f" {linea} ") >= 2  # el renglón y el material
    assert any(" día " in f" {linea} " for linea in lineas)


def test_el_apu_con_traza_lleva_la_neta_el_porcentaje_y_la_cantidad_con_desperdicio(_of001):
    """Como la pestaña APU: «Cantidad» es la neta, «Desperdicio (%)» el porcentaje y «Cantidad con
    desperdicio» la que multiplica el precio; una línea sin traza deja esas dos vacías."""
    documento = documento_de_la_hoja(
        _vivo(_of001),
        HOY,
        partida="AF-LLAVE",
        trazas=lambda codigo: [TRAZA_LLAVE] if codigo == "AF-LLAVE" else [],
    )
    (materiales, *_) = documento.apus[0].tablas
    assert materiales.columnas == (
        "Descripción",
        "Unidad",
        "Cantidad",
        "Desperdicio (%)",
        "Cantidad con desperdicio",
        "Precio",
    )
    assert materiales.filas[0][:5] == (LLAVE, "pieza", "0,8", "25", "1")
    todo = "\n".join(_texto(pdf_en_bytes(documento)))
    # los encabezados se parten en su columna: «Desperdicio» / «(%)», «Cantidad» / «con» / ...
    assert "Desperdicio" in todo and "(%)" in todo
    assert "pieza 0,8 25 1 7,75" in todo
    # sin traza, las columnas de siempre
    sin = documento_de_la_hoja(_vivo(_of001), HOY, partida="AF-LLAVE")
    assert sin.apus[0].tablas[0].columnas == ("Descripción", "Unidad", "Cantidad", "Precio")


def test_dos_descargas_en_frio_a_la_vez_registran_la_letra_una_sola_vez(monkeypatch):
    """`_registrar_letras` se llama desde hilos distintos (cada petición va en el suyo): con la
    letra aún sin registrar, solo uno la registra."""
    import threading

    from reportlab.pdfbase import pdfmetrics

    from aplicacion import presupuesto_pdf

    guardadas = {
        n: pdfmetrics._fonts.pop(n, None)  # noqa: SLF001
        for n in (presupuesto_pdf._LETRA, presupuesto_pdf._NEGRITA)  # noqa: SLF001
    }
    registros: list[str] = []
    real = pdfmetrics.registerFont
    # ensancha la carrera sin dormir: quien registra espera a que OTRO hilo también esté
    # registrando. Sin el cerrojo el otro llega y se sueltan al instante; con él, el otro espera
    # afuera y el primero agota el plazo.
    ventana = Solapamiento(plazo_s=0.05)

    def contado(fuente):
        registros.append(fuente.fontName)
        with ventana:
            real(fuente)

    monkeypatch.setattr(pdfmetrics, "registerFont", contado)
    try:
        hilos = [
            threading.Thread(target=presupuesto_pdf._registrar_letras)  # noqa: SLF001
            for _ in range(6)
        ]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()
    finally:
        for nombre, fuente in guardadas.items():
            pdfmetrics._fonts.pop(nombre, None)  # noqa: SLF001
            if fuente is not None:
                pdfmetrics._fonts[nombre] = fuente  # noqa: SLF001
    assert sorted(registros) == ["SiliceVera", "SiliceVera-Negrita"]
    assert not ventana.coincidieron  # nunca dos registros a la vez


def test_dinero_y_celda_del_pdf_no_fallan_con_montos_de_27_o_mas_cifras_enteras():
    """L2: `_dinero` y `_celda` en `presupuesto_pdf` cuantizan con precisión ampliada."""
    from aplicacion import presupuesto_pdf

    grande = D("1" + "0" * 29 + ".125")
    assert presupuesto_pdf._dinero(grande) == "100.000.000.000.000.000.000.000.000.000,13"
    assert (
        presupuesto_pdf._celda("precio", "100.000.000.000.000.000.000.000.000.000,5")
        == "100.000.000.000.000.000.000.000.000.000,50"
    )


def test_dinero_del_pdf_de_un_monto_con_exponente_no_falla():
    """1E+58 tiene una cifra en el coeficiente pero 61 a céntimos: la precisión mira la magnitud."""
    from aplicacion import presupuesto_pdf

    assert presupuesto_pdf._dinero(D("1E+58")) == "10" + ".000" * 19 + ",00"


# Juez F2 (2026-11-23): una partida pendiente no siempre es «sin APU en el catálogo»; a menudo
# le faltan precios en la lista de la versión. La nota del PDF dice lo que siempre es cierto: no
# tiene precio con esa lista y no suma al total.
def test_la_nota_de_pendientes_dice_sin_precio_con_la_lista_de_la_version():
    from types import SimpleNamespace

    from aplicacion import presupuesto_pdf

    resumen = SimpleNamespace(cambios=0, hallazgos=[])
    notas = presupuesto_pdf._notas(SimpleNamespace(version=None), resumen, 2)
    assert "2 partidas sin precio con la lista de esta versión: no suman al total." in notas
    assert not any("sin APU" in nota for nota in notas)


# --- Caracterización previa al refactor de `pdf_en_bytes` (lote 4, ronda 3) ---------------------

_ENCABEZADO = [
    "Presupuesto",
    "Obra ficticia «El Ñandú»",
    "Versión 002",
    "Fecha del presupuesto: 13/11/2026",
    "Emitido el 13/11/2026",
    "Moneda: USD",
    "Versión 002 con 1 cambio sin guardar.",
]
_APU_FICTICIO = [
    "Análisis de precio unitario",
    "FIC-001 · Concreto f'c ≤ 250 kgf/cm² <b>&</b> curado",
    "Unidad: m³ · Rendimiento: 12,5 m³ por día",
    PARAMETROS,
    "Materiales",
    "Descripción Unidad Cantidad Precio",
    "Cemento gris ficticio saco 7,5 10,20",
    "Por unidad de partida 76,50",
    "Equipos",
    "Descripción Cantidad Precio Depreciación",
    "Sin líneas",
    "Por unidad de partida 0,00",
    "Cierre",
    "= Costo directo 76,50 USD",
    "+ Administración 11,48 USD",
    "= Precio unitario 96,78 USD",
]
_PIE = "Sílice · Obra ficticia «El Ñandú» · Versión 002 Página {n} de {total}"


def test_sin_renglones_el_presupuesto_lo_dice_y_conserva_los_totales():
    documento = replace(_documento(), grupos=(Grupo("", (), None),), apus=())
    (pagina,) = _texto(pdf_en_bytes(documento))
    assert pagina.split("\n") == [
        *_ENCABEZADO,
        "N° Código Descripción Unidad Cantidad Precio unitario Total (USD)",
        "(USD)",
        "El presupuesto no tiene renglones todavía.",
        "Subtotal sin IVA 6.000,00 USD",
        "IVA (16 %) 960,00 USD",
        "Total con IVA 6.960,00 USD",
        "La alícuota del IVA: a cotejar con la Gaceta vigente.",
        _PIE.format(n=1, total=1),
    ]


def test_solo_apus_el_primero_va_en_la_primera_hoja_y_cada_otro_en_la_suya():
    uno = replace(_documento(), grupos=(), totales=())
    (pagina,) = _texto(pdf_en_bytes(uno))
    assert pagina.split("\n") == [
        *_ENCABEZADO,
        *_APU_FICTICIO,
        _PIE.format(n=1, total=1),
    ]
    dos = replace(uno, apus=uno.apus * 2)
    primera, segunda = _texto(pdf_en_bytes(dos))
    assert primera.split("\n") == [*_ENCABEZADO, *_APU_FICTICIO, _PIE.format(n=1, total=2)]
    assert segunda.split("\n") == [*_APU_FICTICIO, _PIE.format(n=2, total=2)]


def test_con_presupuesto_y_apu_el_apu_empieza_hoja_nueva():
    primera, segunda = _texto(pdf_en_bytes(_documento()))
    assert "Análisis de precio unitario" not in primera and "Precio unitario" in primera
    assert segunda.split("\n") == [*_APU_FICTICIO, _PIE.format(n=2, total=2)]


def test_solo_totales_sin_grupos_ni_apus_dibuja_la_tabla_vacia_y_los_totales():
    (pagina,) = _texto(pdf_en_bytes(replace(_documento(), grupos=(), apus=())))
    lineas = pagina.split("\n")
    assert "El presupuesto no tiene renglones todavía." in lineas
    assert "Total con IVA 6.960,00 USD" in lineas and "Análisis de precio unitario" not in lineas


def test_un_grupo_sin_titulo_con_subtotal_y_otro_titulado_sin_renglones():
    grupos = (Grupo("", (_renglon(1),), "1.000,00"), Grupo("Frente Z", (), None))
    (pagina,) = _texto(pdf_en_bytes(replace(_documento(grupos=grupos), apus=())))
    lineas = pagina.split("\n")
    assert "1 FIC-001 Partida número 1: excavación m³ 1.234,5 12.345,67 1.000,00" in lineas
    assert "Subtotal de 1.000,00" in lineas and "Frente Z" in lineas
    assert "El presupuesto no tiene renglones todavía." not in lineas  # hay un grupo con renglones


def test_con_grupos_y_sin_totales_el_dibujo_falla_como_hasta_hoy():
    """Pin de la conducta actual: reportlab no admite la tabla de totales sin filas. Quien llama
    (`documento_de_la_hoja`) siempre arma al menos un total."""
    with pytest.raises(ValueError, match="at least a row and column"):
        pdf_en_bytes(replace(_documento(), totales=()))


def test_el_pie_se_corta_a_150_caracteres_y_el_titulo_del_pdf_lleva_la_obra():
    documento = replace(
        _documento(), encabezado=replace(_documento().encabezado, obra="O" * 200), apus=()
    )
    contenido = pdf_en_bytes(documento)
    (pagina,) = _texto(contenido)
    pie = pagina.split("\n")[-1]
    assert pie.startswith("Sílice · " + "O" * 20)
    assert pie.count("O") < 200 and "Versión 002" not in pie  # el pie no llega a la versión
    assert b"/Author (S" in contenido and b"/Title" in contenido
