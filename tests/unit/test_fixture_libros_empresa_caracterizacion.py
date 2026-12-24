"""Caracterización del fixture `construir_libro` (lote 5, ronda 3): fija el libro que genera.

El fixture lo usan muchas pruebas; cuando se parte en pasos, el libro debe quedar idéntico. La
huella SHA-256 cubre todas las piezas del `.xlsx` salvo `docProps/core.xml` (lleva la hora de
creación) y los atributos que el generador devuelve junto a los bytes (filas y valores guardados).
Cada caso activa un grupo de ramas del generador; las huellas son literales tomadas del código
anterior al refactor.
"""

from __future__ import annotations

import hashlib
import io
import zipfile
from decimal import Decimal

import pytest

from tests.fixtures.libros_empresa import (
    APUS_LIMPIOS,
    ApuSint,
    Construido,
    Insumo,
    PartidaSinApu,
    Siembra,
    con,
    construir_libro,
)

D = Decimal


def huella(c: Construido) -> str:
    h = hashlib.sha256()
    with zipfile.ZipFile(io.BytesIO(c.datos)) as z:
        for nombre in sorted(z.namelist()):
            if nombre == "docProps/core.xml":
                continue
            h.update(nombre.encode())
            h.update(z.read(nombre))
    for parte in (
        c.filas_apu,
        c.valores_apu,
        c.filas_partida,
        c.fila_subsiniva,
        c.subsiniva,
        c.iva,
        c.total,
        c.hojas,
    ):
        h.update(repr(parte).encode())
    return h.hexdigest()


def _apus_con_variantes() -> tuple[ApuSint, ...]:
    a1, a2, a3 = APUS_LIMPIOS
    return (
        con(
            a1,
            utilidad_literal=D("0.12"),
            divisor_equipos=D("12"),
            factores={"MO-01": "*1.1", "EQ-01": "/8"},
            mano_obra_destajo=(("MO-03", D("0.5")),),
        ),
        con(a2, cd_sin_equipos=True, delta_cd_guardado=D("0.5"), fila_titulo=5),
        con(a3, en_presupuesto=False, hoja="PLANTILLA"),
    )


def _apus_sin_secciones() -> tuple[ApuSint, ...]:
    return (
        ApuSint(
            numero=7,
            codigo="X.000.007",
            descripcion="Partida vacía (ficticia)",
            unidad="und",
            cantidad=D("3"),
            rendimiento=D("4"),
            hoja="HOJA ESPECIAL",
        ),
        con(APUS_LIMPIOS[0], numero=8),
    )


CASOS = {
    "limpio": (lambda: construir_libro()),
    "compacta": (lambda: construir_libro(siembra=Siembra(cabecera_compacta=True))),
    "apus_con_variantes": (lambda: construir_libro(_apus_con_variantes())),
    "apus_sin_secciones": (lambda: construir_libro(_apus_sin_secciones())),
    "desglose_y_presupuesto": (
        lambda: construir_libro(
            siembra=Siembra(
                p_guardado={1: D("99.5")},
                rend_guardado={2: D("7")},
                verificacion={3: D("0.25")},
                desglose_delta={1: D("1.5")},
                partidas_sin_apu=(
                    PartidaSinApu(9, "Z.9", "Partida a mano", "gl", D("2"), D("100")),
                    PartidaSinApu(10, "Z.10", "Otra a mano", "m", D("1"), D("5")),
                ),
            )
        )
    ),
    "filas_fijas": (
        lambda: construir_libro(
            siembra=Siembra(p_fila_fija=17, rend_fila_fija=17, cronograma_fila_rend=17)
        )
    ),
    "hojas_auxiliares": (
        lambda: construir_libro(
            siembra=Siembra(
                aux_escombro_celda={1: "G30", 2: "G31"},
                resumen_ref_rota=True,
                mediciones_literales=("=9.73*2.75", "=1.5*2", "=A1+B1"),
                formula_externa=True,
                procura_dif=D("2"),
                procura_dif_solo_total=D("3"),
                plan_dif=D("4"),
                resumen_composicion_delta=D("5"),
            )
        )
    ),
    "nombres_y_vinculo": (
        lambda: construir_libro(
            siembra=Siembra(
                nombres_externos=("MEDP1", "MEDP2"),
                nombres_rotos=("ROTO1",),
                sin_parametros=("VERT", "FLETE"),
                vinculo_externo="C:/otro/libro.xlsx",
                parches={
                    "PRESUPUESTO!Q5": (D("1"), "=1"),
                    "PORTADA!B4": ("Cliente parchado", None),
                },
            )
        )
    ),
    "portada_e_insumos": (
        lambda: construir_libro(
            siembra=Siembra(
                fecha_texto="Enero 2027",
                moneda="Bolívares",
                cliente="Otro cliente",
                contratista="Otra contratista",
                ubicacion="Otra parte",
                obra="Otra obra",
                autor="Otro autor",
                insumos=(*Siembra().insumos, Insumo("MT-09", "Extra", "und", D("1.25"), "Fuente")),
                parametros={**Siembra().parametros, "EXTRA": D("3")},
            )
        )
    ),
}

HUELLAS = {
    "limpio": ("2e821727785be1ad23f72bad6fbb3de127f1d39310ca910981ffe90975a8a9c8"),
    "compacta": ("48e0ee3f3e71526c39e45abdbb34f56f7dbdd52de999b1815e521942dac99f46"),
    "apus_con_variantes": ("b03170dd95d5a87a1c39282865f1518a107112fca51d71d767870d1019b9e57b"),
    "apus_sin_secciones": ("05c606034fef5e1cb1c54fcacf23d13498ddf727b687ffb28314abd9dc9c124c"),
    "desglose_y_presupuesto": ("1524d772d488a3bb6e4bd7a9f8d90a8ed360123ebbd62aaf5b0e762be6480027"),
    "filas_fijas": ("0e2a49bda7cf5884ad16519809108dd3dcb46c0ea8f9170dd7b70c7967626987"),
    "hojas_auxiliares": ("a2767c4e3422338353f708ffea719c72c0c885363c5ed46b3f03a6ac954bd61c"),
    "nombres_y_vinculo": ("1264c1e02ce649f065e8bead0c55190ba2341ba9b2ce6ed5654e5a66af7de927"),
    "portada_e_insumos": ("1c2e8c1bba758d176b7a2a12d0f4b32ee4f0e109254f97e6cdb7f9f9b054e27b"),
}


@pytest.mark.parametrize("caso", list(CASOS))
def test_construir_libro_deja_el_mismo_libro(caso: str) -> None:
    assert huella(CASOS[caso]()) == HUELLAS[caso]


def test_construir_libro_es_determinista() -> None:
    assert huella(construir_libro()) == huella(construir_libro())
