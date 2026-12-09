"""Caracterización de `scripts/recorrido_marco.py::mapa_del_marco` (lote 5, ronda 3).

El mapa se lee de los `.ts` del marco como texto. Aquí se escriben tres archivos mínimos con la
forma de los de `frontend-desktop/src/marco/` (sin depender de lo que digan hoy) y el mapa
esperado está escrito a mano. `mapa_del_marco` lleva `functools.cache`: se llama a `__wrapped__`.
"""

from __future__ import annotations

import pytest

from scripts import recorrido_marco as rm

SECCIONES = """
export const RUTA_DE_VISTA_GENERAL = "/obra/vista"
export const SECCION_DE_ENTRADA: SeccionId = "partidas"
export const SECCIONES_DE_OBRA: SeccionDef[] = [
  { id: "partidas", titulo: "Partidas", pagina: "pag_partidas" },
  { id: "notas", titulo: "Notas", pagina: null },
  { id: "mediciones", titulo: "Mediciones", pagina: "pag_med" },
]
export function seccionPorId(id: string) {}
"""

ESPACIOS = """
export const ESPACIOS: Record<string, EspacioDef> = {
  presupuestar: {
    titulo: "Presupuestar",
    herramientas: [
      { id: "h1", titulo: "Herramienta uno", pagina: "pag_h1" },
      { id: "h2", titulo: "Herramienta dos", pagina: "pag_h2" },
    ],
  },
  auditar: {
    titulo: "Auditar",
    herramientas: [{ id: "h3", titulo: "Herramienta tres", pagina: "pag_h3" }],
  },
}
export const SUBVISTAS: Record<string, SubvistaDef[]> = {
  partidas: [
    { id: "v1", titulo: "Vista uno", pagina: "pag_v1" },
    { id: "", titulo: "Sin id", pagina: "pag_sin_id" },
    { id: "v3", titulo: "Sin pagina", pagina: null },
  ],
  mediciones: [{ id: "v9", titulo: "Vista nueve", pagina: "pag_v9" }],
}
export function subvistaDeLaPagina(p: string) {}
export const SECCIONES_DE_CUENTA = [
  { id: "perfil", titulo: "Perfil", pagina: "pag_cuenta" },
  { id: "claves", titulo: "Claves", pagina: "pag_cuenta" },
  { id: "avisos", titulo: "Avisos", pagina: null },
  { id: "datos", titulo: "Datos", pagina: "pag_datos" },
]
export function esCuenta(x: string) {}
"""

HERRAMIENTAS = """
export const HERRAMIENTAS_DE_OBRA = [
  { id: "presupuestar", titulo: "Presupuestar", secciones: ["partidas", "mediciones"] },
  { id: "auditar", titulo: "Auditar", secciones: [] },
]
export function herramientaDe(s: string) {}
export const OPCIONES_DE_HERRAMIENTA: Record<string, OpcionDef[]> = {
  portada: [
    { id: "o1", titulo: "Opcion uno", seccion: "partidas", subvista: "v1" },
    { id: "o2", titulo: "Opcion dos", seccion: "notas", subvista: "" },
  ],
  presupuestar: [{ id: "o3", titulo: "Opcion tres", seccion: "mediciones", subvista: "v9" }],
}
export function rutaDeOpcion(o: string) {}
"""


def _falta(archivo: str, desde: str, hasta: str) -> str:
    return f"{archivo}: no se encuentra «{desde}» … «{hasta}»"


def _montar(
    monkeypatch, tmp_path, secciones=SECCIONES, espacios=ESPACIOS, herramientas=HERRAMIENTAS
):
    for nombre, texto, atributo in (
        ("secciones.ts", secciones, "SECCIONES_TS"),
        ("espacios.ts", espacios, "ESPACIOS_TS"),
        ("herramientas.ts", herramientas, "HERRAMIENTAS_TS"),
    ):
        ruta = tmp_path / nombre
        ruta.write_text(texto, encoding="utf-8")
        monkeypatch.setattr(rm, atributo, ruta)


def test_el_mapa_sale_como_esta_escrito_en_los_archivos(monkeypatch, tmp_path):
    _montar(monkeypatch, tmp_path)
    assert rm.mapa_del_marco.__wrapped__() == {
        "vista_general": "/obra/vista",
        "entrada": "partidas",
        "herramientas": [
            {
                "id": "presupuestar",
                "titulo": "Presupuestar",
                "secciones": ["partidas", "mediciones"],
            },
            {"id": "auditar", "titulo": "Auditar", "secciones": []},
        ],
        "opciones": {
            "portada": [
                {"id": "o1", "titulo": "Opcion uno", "seccion": "partidas", "subvista": "v1"},
                {"id": "o2", "titulo": "Opcion dos", "seccion": "notas", "subvista": ""},
            ],
            "presupuestar": [
                {"id": "o3", "titulo": "Opcion tres", "seccion": "mediciones", "subvista": "v9"}
            ],
        },
        "obra": {"pag_partidas": "partidas", "pag_med": "mediciones"},
        "subvista": {"pag_v1": ("partidas", "v1"), "pag_v9": ("mediciones", "v9")},
        "espacio": {
            "pag_h1": ("presupuestar", "h1"),
            "pag_h2": ("presupuestar", "h2"),
            "pag_h3": ("auditar", "h3"),
        },
        "cuenta": {"pag_cuenta": "perfil", "pag_datos": "datos"},
        "secciones_de_cuenta": {
            "perfil": "pag_cuenta",
            "claves": "pag_cuenta",
            "avisos": "",
            "datos": "pag_datos",
        },
        "titulos": {
            "seccion": {"partidas": "Partidas", "notas": "Notas", "mediciones": "Mediciones"},
            "subvista": {
                ("partidas", "v1"): "Vista uno",
                ("partidas", ""): "Sin id",
                ("partidas", "v3"): "Sin pagina",
                ("mediciones", "v9"): "Vista nueve",
            },
            "espacio": {"presupuestar": "Presupuestar", "auditar": "Auditar"},
            "herramienta": {
                ("presupuestar", "h1"): "Herramienta uno",
                ("presupuestar", "h2"): "Herramienta dos",
                ("auditar", "h3"): "Herramienta tres",
            },
            "cuenta": {
                "perfil": "Perfil",
                "claves": "Claves",
                "avisos": "Avisos",
                "datos": "Datos",
            },
        },
    }


@pytest.mark.parametrize(
    ("cambio", "mensaje"),
    [
        (
            {"secciones": SECCIONES.replace("RUTA_DE_VISTA_GENERAL", "OTRA")},
            "secciones.ts: no se encuentra RUTA_DE_VISTA_GENERAL",
        ),
        (
            {"secciones": SECCIONES.replace("SECCION_DE_ENTRADA", "OTRA")},
            "secciones.ts: no se encuentra SECCION_DE_ENTRADA",
        ),
        (
            {"secciones": SECCIONES.replace("export function seccionPorId", "")},
            _falta(
                "secciones.ts", "export const SECCIONES_DE_OBRA", "export function seccionPorId"
            ),
        ),
        (
            {"espacios": ESPACIOS.replace("export const SUBVISTAS", "export const OTRAS")},
            _falta("espacios.ts", "export const SUBVISTAS", "export function subvistaDeLaPagina"),
        ),
        (
            {"espacios": ESPACIOS.replace("export function esCuenta", "")},
            _falta("espacios.ts", "export const SECCIONES_DE_CUENTA", "export function esCuenta"),
        ),
        (
            {"herramientas": HERRAMIENTAS.replace("export function herramientaDe", "")},
            _falta(
                "herramientas.ts",
                "export const HERRAMIENTAS_DE_OBRA",
                "export function herramientaDe",
            ),
        ),
        (
            {"herramientas": HERRAMIENTAS.replace("portada:", "otra:")},
            "herramientas.ts: no se leen las herramientas de la obra",
        ),
        (
            {
                "herramientas": HERRAMIENTAS.replace(
                    'id: "presupuestar", titulo', 'idd: "x", titulo'
                ).replace('id: "auditar", titulo', 'idd: "y", titulo')
            },
            "herramientas.ts: no se leen las herramientas de la obra",
        ),
    ],
)
def test_si_falta_algo_dice_que_y_donde(monkeypatch, tmp_path, cambio, mensaje):
    _montar(monkeypatch, tmp_path, **cambio)
    with pytest.raises(ValueError) as e:
        rm.mapa_del_marco.__wrapped__()
    assert str(e.value) == mensaje
