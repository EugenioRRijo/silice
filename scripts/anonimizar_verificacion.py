"""La verificacion del anonimizador: relee la SALIDA entrada por entrada (XML crudo y binarios) y
cuenta lo que sobrevive de cada dato descubierto, de lo que se quita y de las relaciones rotas
(partido de `anonimizar_libro.py` el 2026-12-09, sin cambiar conducta ni el orden de las
comprobaciones). `anonimizar_libro.py` la reexporta y es quien borra la SALIDA si algo falla."""

from __future__ import annotations

import posixpath
import re
import zipfile
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import unquote

import openpyxl
from defusedxml import DefusedXmlException
from defusedxml.ElementTree import ParseError
from defusedxml.ElementTree import fromstring as xml_seguro

from scripts.anonimizar_base import (
    _APERTURA,
    _ATRIBUTO,
    _ATRS,
    _GUID,
    _REF_RELACION,
    _RELACION,
    ANONIMO,
    CAMPOS_CORE,
    MEDIA,
    PNG_NEUTRO,
    QUITADAS,
    RIF,
    RIF_NEUTRO,
    TIPOS_REL_QUITADOS,
    Dato,
    _atributos,
    _des_ooxml,
    _des_xml,
    _es_lista_literal,
    _es_parte_de_comentarios,
    _es_xml,
    _origen_de_rels,
    _resolver,
    _tiene_letra,
)

# --- Verificacion ------------------------------------------------------------------------------


def _vistas(xml: str) -> Iterator[str]:
    """El texto de una parte XML tal como se buscaria a mano: los tramos de formato unidos, cada
    elemento en su linea; y, aparte, cada valor de atributo (salvo los GUID)."""
    sin_formato = re.sub(
        rf"<(?P<p>(?:\w+:)?)rPr\b{_ATRS}(?:/>|>.*?</(?P=p)rPr>)", "", xml, flags=re.S
    )
    sin_tramos = re.sub(r"</?(?:\w+:)?[rt](?:\s[^>]*)?/?>", "", sin_formato)
    yield _des_ooxml(_des_xml(re.sub(r"<[^>]*>", "\n", sin_tramos)))
    valores = []
    for m in _APERTURA.finditer(xml):
        for a in _ATRIBUTO.finditer(m.group("attrs")):
            valor = _des_xml(a.group("valor"))
            if _tiene_letra(valor) and not _GUID.fullmatch(valor):
                valores.append(valor)
    yield "\n".join(valores)


def _comprobar_estructura(nombre: str, xml: str, restos: dict[str, int]) -> None:
    if re.search(r"<(?:\w+:)?(?:hyperlinks|hlinkClick|hlinkHover)\b", xml):
        restos["hipervinculo"] += 1
    if re.search(r"<(?:\w+:)?externalReferences?\b|absPath\b", xml):
        restos["vinculo externo o ruta de origen"] += 1
    if nombre == "xl/workbook.xml":
        for m in re.finditer(r"<(?:\w+:)?definedName\b[^>]*>([^<]*)<", xml):
            if re.search(r"\[\d+\]", _des_xml(m.group(1))):
                restos["nombre definido externo"] += 1
    for m in re.finditer(
        rf"<(?P<p>(?:\w+:)?)dataValidation\b(?P<attrs>{_ATRS})(?:/>|>(?P<cuerpo>.*?)"
        rf"</(?P=p)dataValidation>)",
        xml,
        flags=re.S,
    ):
        if _es_lista_literal(m.group("cuerpo") or "", m.group("attrs")):
            restos["lista de validacion literal"] += 1
    if nombre.endswith(".rels"):
        for m in _RELACION.finditer(xml):
            if _atributos(m.group("attrs")).get("Type", "").endswith(TIPOS_REL_QUITADOS):
                restos["relacion que debia quitarse"] += 1
    if nombre == "docProps/core.xml":
        campos = "|".join(CAMPOS_CORE)
        for m in re.finditer(rf"<((?:\w+:)?(?:{campos}))\b[^>]*>([^<]*)</\1>", xml):
            if m.group(2).strip() not in ("", ANONIMO):
                restos["propiedad del documento"] += 1
    if nombre == "docProps/app.xml":
        if re.search(r"<(?:\w+:)?HyperlinkBase\b", xml):
            restos["propiedad del documento"] += 1
        for m in re.finditer(r"<((?:\w+:)?(?:Company|Manager))\b[^>]*>([^<]*)</\1>", xml):
            if m.group(2).strip() not in ("", ANONIMO):
                restos["propiedad del documento"] += 1
    if nombre == "docProps/custom.xml" and "<property" in xml:
        restos["propiedad personalizada"] += 1
    if nombre.startswith("xl/comments"):
        for autor in re.findall(r"<(?:\w+:)?author>([^<]*)</", xml):
            if autor not in ("", ANONIMO):
                restos["autor de comentario"] += 1


def _comprobar_relaciones(contenido: dict[str, bytes], restos: dict[str, int]) -> None:
    """Cada relacion interna y cada tipo de contenido apuntan a una parte que existe, y cada
    `r:id` de una parte esta en sus relaciones."""
    for nombre, datos in contenido.items():
        if not nombre.endswith(".rels"):
            continue
        origen, base = _origen_de_rels(nombre)
        ids = set()
        for m in _RELACION.finditer(datos.decode("utf-8")):
            a = _atributos(m.group("attrs"))
            ids.add(a.get("Id"))
            if (
                a.get("TargetMode") != "External"
                and _resolver(base, a.get("Target", "")) not in contenido
            ):
                restos["relacion rota"] += 1
        if origen in contenido and _es_xml(origen):
            usados = _REF_RELACION.findall(contenido[origen].decode("utf-8", "replace"))
            restos["referencia rota"] += sum(1 for r in usados if r not in ids)
    for nombre, datos in contenido.items():
        if (
            _es_xml(nombre)
            and not nombre.endswith(".rels")
            and f"{posixpath.dirname(nombre)}/_rels/{posixpath.basename(nombre)}.rels".lstrip("/")
            not in contenido
        ):
            if _REF_RELACION.search(datos.decode("utf-8", "replace")):
                restos["referencia rota"] += 1
    tipos = contenido.get("[Content_Types].xml", b"").decode("utf-8")
    for m in re.finditer(r"<(?:\w+:)?Override\b[^>]*PartName\s*=\s*\"([^\"]*)\"", tipos):
        if unquote(m.group(1)).lstrip("/") not in contenido:
            restos["tipo de contenido huerfano"] += 1


def verificar(salida: Path, datos: list[Dato], autores: list[Dato] | None = None) -> dict[str, int]:
    """Relee la SALIDA entrada por entrada (XML crudo) y cuenta lo que sobrevive, por tipo."""
    autores = autores or []
    restos: dict[str, int] = defaultdict(int)
    with zipfile.ZipFile(salida) as paquete:
        contenido = {n: paquete.read(n) for n in paquete.namelist()}
    for nombre, binario in contenido.items():
        if nombre.startswith(QUITADAS):
            restos["parte que debia quitarse"] += 1
        if nombre.startswith(MEDIA):
            if binario != PNG_NEUTRO:
                restos["imagen"] += 1
            continue
        if _es_xml(nombre):
            try:
                xml = binario.decode("utf-8")
            except UnicodeDecodeError:
                restos["parte ilegible"] += 1
                continue
            if not nombre.endswith(".vml"):
                try:
                    xml_seguro(binario, forbid_dtd=True)
                except (ParseError, DefusedXmlException):
                    restos["XML invalido"] += 1
            _comprobar_estructura(nombre, xml, restos)
            vistas = list(_vistas(xml))
        else:
            vistas = [
                binario.decode("latin-1"),
                binario.decode("utf-16-le", "ignore"),
                binario[1:].decode("utf-16-le", "ignore"),
            ]
        buscados = datos + autores if _es_parte_de_comentarios(nombre) else datos
        for vista in vistas:
            for dato in buscados:
                if dato.patron.search(vista):
                    restos[dato.tipo] += 1
            if any(m.group(0) != RIF_NEUTRO for m in RIF.finditer(vista)):
                restos["rif"] += 1
    _comprobar_relaciones(contenido, restos)
    try:
        openpyxl.load_workbook(salida, keep_links=False).close()
    except Exception:  # noqa: BLE001 - cualquier fallo de lectura invalida el caso
        restos["no abre con openpyxl"] += 1
    return {tipo: n for tipo, n in restos.items() if n}
