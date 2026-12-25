"""Acceso por ruta, no por router (RM-3; ola 0a de la sesión 2b).

Cada ruta de la API acepta la clave de API (`X-Silice-Clave`, las integraciones) o la cookie de
sesión con el rol de la acción que corresponde a la página Streamlit que hace lo mismo. La tabla de
abajo es el oráculo, escrita a mano (no se lee de `api/acceso.py`), y los roles de cada acción
también (`seguridad.permisos.PERMISOS` es lo que se prueba, no la fuente):

- lectura (`LEER_PROYECTO`, arma y revisa): Catálogo, Histórico, Tablero y el libro de la empresa;
- escritura de la hoja (`EDITAR_HOJA`, arma): Elaborar, Actualizar precios (que es quien carga una
  lista con `crear_lista_desde_archivo`, `ui/paginas/actualizacion.py:121`), Escenarios, Componer;
- `POST /v1/auditorias` reaudita un paquete como «Revisar un paquete» (`REVISAR_PAQUETE`, revisa);
- `POST`/`DELETE /v1/casos/actual`, `ABRIR_CARPETA` (arma, revisa y administrador; enmienda
  2026-11-05); crear y subir carpetas, `CAMBIAR_CASO` (arma y administrador); `GET /v1/casos`,
  cualquier rol.

Tres pruebas: (1) la tabla cubre exactamente las rutas de la aplicación; (2) por rol, cada ruta deja
pasar o rechaza con 403 según la tabla; (3) ninguna ruta queda abierta salvo `/salud`, la entrada
(`POST /v1/sesion`), el tema de la empresa y el registro con código (`POST /v1/solicitudes` y
`POST /v1/solicitudes/canjear`, C9a), y fuera de las rutas de la API solo están la
documentación y `/app`. La
regresión «con clave, igual que antes» se mide contra una aplicación de referencia que monta los
mismos puntos finales con solo `exigir_clave_api` (el `CON_CLAVE` de antes de la ola 0a).

Para no depender de una base de caso, `sesion_api` se sustituye por una que responde 418: quien
llega a 418 pasó el acceso (la dependencia de acceso corre antes que las del punto final).
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import Depends, FastAPI, HTTPException
from fastapi.routing import APIRoute
from starlette.routing import Mount, Route

from api import dependencias
from api.dependencias import sesion_api
from api.main import (
    app,
    manejar_catalogo_incompleto,
    manejar_http_exception,
    manejar_lookup_error,
    manejar_value_error,
)
from api.proteccion import exigir_clave_api
from api.rutas import (
    auditorias,
    casos,
    catalogo,
    computos,
    listas,
    presupuestos,
    presupuestos_calculo,
    presupuestos_escenarios,
    rendimientos,
)
from core.catalog import CatalogoIncompleto
from tests.fixtures.claves_api import CABECERA, crear_clave_de_prueba
from tests.fixtures.sesion_web import (
    CUENTAS,
    MENSAJE_PERMISO,
    cliente,
    con_cuenta,
    copiar_instalacion,
    plantilla_con_cuentas,
    protegida,
)

LEER, EDITAR, REVISAR, CAMBIAR_CASO, CUALQUIERA, CUENTAS_ADM, CONTROLAR, DECIDIR = (
    "leer_proyecto",
    "editar_hoja",
    "revisar_paquete",
    "cambiar_caso",
    "cualquier rol",
    "administrar_cuentas",
    "control_de_obra",
    "decidir_recuperacion",
)
ENTREGAR = "entregar_paquete"
ABRIR = "abrir_carpeta"  # enmienda 2026-11-05: abrir y listar otras carpetas
REAJUSTAR = "convertir_y_reajustar"
OPERAR = "operar_arenera"
COSTOS = "registrar_costos_produccion"
PUBLICAR = "publicar_costo_propio"
VER_RIESGO = "ver_riesgo"
MODULOS = "activar_modulos"
PRECIOS = "administrar_precios"
APROBAR = "aprobar_version"
EMPRESA, RED_Y_API = (
    "administrar_empresa",
    "administrar_red_y_api",
)  # Administracion: solo administra
#: Los roles de cada acción, a mano (spec S3 §5.1).
ROLES = {
    LEER: {"arma", "revisa"},
    EDITAR: {"arma"},
    REVISAR: {"revisa"},
    APROBAR: {"arma", "revisa"},
    ENTREGAR: {"arma"},
    EMPRESA: {"administrador"},
    RED_Y_API: {"administrador"},
    REAJUSTAR: {"arma"},
    PRECIOS: {"administrador"},
    OPERAR: {"arma", "administrador"},
    COSTOS: {"arma", "administrador"},
    PUBLICAR: {"administrador"},
    VER_RIESGO: {"arma", "revisa", "administrador"},
    MODULOS: {"administrador"},
    ABRIR: {"arma", "revisa", "administrador"},
    CAMBIAR_CASO: {"arma", "administrador"},
    CONTROLAR: {"arma"},
    DECIDIR: {"arma"},
    CUALQUIERA: {"arma", "revisa", "administrador"},
    CUENTAS_ADM: {"administrador"},
}
#: (método, ruta) -> acción. Las rutas sin sesión (`/salud`, `/v1/sesion*`) van aparte.
TABLA = {
    ("GET", "/partidas"): LEER,
    ("GET", "/insumos"): LEER,
    ("GET", "/listas-precios"): LEER,
    ("POST", "/listas-precios"): EDITAR,
    ("POST", "/listas-precios/vista-previa"): EDITAR,  # ola 2: Actualizar precios
    ("GET", "/cambios-precio"): LEER,
    ("POST", "/computos/{dominio}"): EDITAR,
    ("POST", "/proyectos"): EDITAR,
    ("POST", "/presupuestos"): EDITAR,
    ("POST", "/presupuestos/importar"): EDITAR,
    ("GET", "/presupuestos"): LEER,
    ("GET", "/presupuestos/{codigo}"): LEER,
    ("GET", "/presupuestos/{codigo}/informe"): LEER,
    ("GET", "/presupuestos/{codigo}/excel"): LEER,
    ("POST", "/presupuestos/{codigo}/actualizacion"): EDITAR,
    ("POST", "/presupuestos/calcular"): EDITAR,  # ola 2: Elaborar
    ("POST", "/presupuestos/calcular/excel"): EDITAR,  # ola 2: Elaborar
    ("POST", "/presupuestos/calcular/declarar-rendimiento"): EDITAR,  # ola 2: Elaborar
    ("GET", "/presupuestos/{codigo}/escenarios/base"): LEER,  # ola 2: Escenarios
    ("POST", "/presupuestos/{codigo}/escenarios/csv"): EDITAR,  # ola 2: Escenarios
    ("POST", "/presupuestos/revalorar"): EDITAR,  # ola 2: Actualizar precios
    ("POST", "/presupuestos/{codigo}/descartar"): EDITAR,  # ola 2: Actualizar precios
    ("POST", "/presupuestos/{codigo}/escenarios"): EDITAR,
    ("POST", "/ejecuciones"): EDITAR,
    ("GET", "/ejecuciones"): LEER,
    ("GET", "/partidas/{codigo}/rendimientos"): LEER,
    ("POST", "/partidas/{codigo}/rendimientos"): EDITAR,
    ("POST", "/v1/auditorias"): REVISAR,
    ("POST", "/v1/libros/auditoria"): LEER,
    ("POST", "/v1/libros/devolucion"): LEER,
    ("POST", "/v1/libros/auditoria/pdf"): LEER,  # el informe de hallazgos en PDF
    ("POST", "/v1/libros/pdf"): LEER,
    ("POST", "/v1/libros/replica"): LEER,
    ("GET", "/v1/libros/que-hacer"): LEER,  # B2: el «Qué hacer» de cada hallazgo y alerta
    ("POST", "/v1/libros/apu-por-hoja"): LEER,  # F5 vial, tarea 6
    ("GET", "/v1/libros/perfiles-apu-por-hoja"): LEER,  # E2E-2: elegir el perfil
    ("POST", "/v1/libros/hojas"): LEER,  # libro por frentes: elegir las hojas del presupuesto
    ("GET", "/v1/tablero"): LEER,  # ola 4: Tablero
    ("GET", "/v1/control/linea-base"): CONTROLAR,  # ola 4: Control de obra
    ("POST", "/v1/control/linea-base"): CONTROLAR,
    ("POST", "/v1/control/parametros"): CONTROLAR,
    ("GET", "/v1/control/valuaciones"): CONTROLAR,
    ("GET", "/v1/control/partidas"): CONTROLAR,  # autocompletado AC2
    ("GET", "/v1/control/dias-por-periodo"): CONTROLAR,  # ola 2: los días salen del plan
    ("POST", "/v1/control/valuaciones"): CONTROLAR,
    ("POST", "/v1/control/valuaciones/{valuacion_id}/anular"): CONTROLAR,
    ("POST", "/v1/control/costos"): CONTROLAR,
    ("GET", "/v1/control/costos"): CONTROLAR,  # prueba en vivo 2026-11-18: ver los costos
    ("POST", "/v1/control/importar/informe"): CONTROLAR,
    ("POST", "/v1/control/importar"): CONTROLAR,
    ("GET", "/v1/control/calculo"): CONTROLAR,
    ("POST", "/v1/control/recuperacion/opciones"): CONTROLAR,
    ("POST", "/v1/control/recuperacion/elegir"): DECIDIR,
    ("GET", "/v1/casos"): CUALQUIERA,
    ("POST", "/v1/casos/actual"): ABRIR,
    ("DELETE", "/v1/casos/actual"): ABRIR,  # MOD-3a: volver a la carpeta de la empresa
    # BCP-2: carpetas de trabajo (C0 a C3)
    ("GET", "/v1/casos/actual"): CUALQUIERA,
    ("POST", "/v1/casos"): CAMBIAR_CASO,
    ("POST", "/v1/casos/subida"): CAMBIAR_CASO,
    ("POST", "/v1/casos/demostracion"): EDITAR,
    ("GET", "/v1/proyectos"): LEER,
    # MOD-0: lo que recuerda la cuenta; solo con sesión completa (401 con la clave de API)
    ("PUT", "/v1/sesion/proyecto"): CUALQUIERA,
    ("PUT", "/v1/sesion/preferencias"): CUALQUIERA,
    # MP-1 T2: moneda de la carpeta y lista para armar
    ("GET", "/v1/carpeta"): CUALQUIERA,
    ("PUT", "/v1/carpeta/moneda"): EDITAR,
    ("POST", "/v1/carpeta/lista-para-armar"): EDITAR,
    ("GET", "/v1/buscar/partidas"): LEER,  # T10: buscador de partidas del catálogo (C-1)
    ("GET", "/v1/consulta/{tabla}"): LEER,  # vial T20: autocompletado con tablas venezolanas
    ("GET", "/v1/consulta/unidades"): LEER,  # AC4: las unidades ya usadas en el catálogo
    ("GET", "/v1/consulta/proveedores"): LEER,  # AC4: los proveedores de las cotizaciones
    # MOD-4a: la mesa de control (inicio de Presupuestos y obras)
    ("GET", "/v1/obras/resumen"): LEER,
    ("GET", "/v1/obras/pendientes"): EDITAR,
    ("GET", "/v1/obras/todas"): LEER,  # rediseño del marco, T3; con la clave, solo el proceso
    ("GET", "/v1/obras/pendientes/todas"): LEER,  # rediseño F3, T1; el alcance lo da el rol
    ("GET", "/v1/obras/resumen/todas"): LEER,  # rediseño F6, T7; con la clave, solo el proceso
    ("GET", "/v1/obras/{codigo}/entrega"): LEER,  # Lote G5: fecha de entrega al cliente
    ("PUT", "/v1/obras/{codigo}/entrega"): EDITAR,
    ("GET", "/v1/mercado/{lado}/{codigo:path}"): EDITAR,  # T14: estudio de mercado
    ("POST", "/v1/mercado/observaciones"): EDITAR,
    ("POST", "/v1/mercado/observaciones/{observacion_id}/anular"): EDITAR,
    ("GET", "/v1/mercado/compra/{codigo:path}/afectados"): EDITAR,
    ("POST", "/v1/mercado/compra/{codigo:path}/usar"): EDITAR,
    ("POST", "/v1/mercado/cobro/{codigo:path}/usar"): EDITAR,
    ("GET", "/v1/mercado/objetivos"): LEER,  # F4 2b: quien revisa ve el objetivo en la Hoja
    # Capacidad A, T9: leer una cotización con IA y decidir sus propuestas (§3.12)
    # capacidad B (T7): la misma puerta de `/v1/libros` (ACCESO_LIBROS), especificación §3.8
    ("GET", "/v1/libros/sentido/disponible"): LEER,
    ("POST", "/v1/libros/sentido/vista-previa"): LEER,
    ("POST", "/v1/libros/sentido"): LEER,
    ("POST", "/v1/libros/sentido/{sesion}/avisos/{aviso}/decision"): LEER,
    ("GET", "/v1/cotizaciones/lectura/disponible"): EDITAR,
    ("POST", "/v1/cotizaciones/lecturas"): EDITAR,
    ("GET", "/v1/cotizaciones/lecturas/{sesion_id}"): EDITAR,
    ("POST", "/v1/cotizaciones/lecturas/{sesion_id}/propuestas/{propuesta_id}/aceptar"): EDITAR,
    ("POST", "/v1/cotizaciones/lecturas/{sesion_id}/propuestas/{propuesta_id}/rechazar"): EDITAR,
    # MP-7 T23: procura con fechas
    ("GET", "/v1/procura"): CONTROLAR,
    ("POST", "/v1/procura/compras"): CONTROLAR,
    ("PUT", "/v1/procura/plazos"): CONTROLAR,
    # MP-4 T18: ciclo de aprobación
    ("POST", "/v1/aprobaciones"): EDITAR,
    ("GET", "/v1/aprobaciones"): LEER,
    ("GET", "/v1/aprobaciones/pendientes"): APROBAR,
    ("GET", "/v1/aprobaciones/mias"): EDITAR,
    # C10: cada cuenta ve la suya; la de otra, solo con administrar_cuentas (403 en la ruta).
    ("GET", "/v1/actividad"): CUALQUIERA,
    # C11: notificaciones por persona (30 días); cada cuenta ve y toca solo las suyas
    # (clave -> 403).
    ("GET", "/v1/notificaciones"): CUALQUIERA,
    ("POST", "/v1/notificaciones"): CUALQUIERA,
    ("POST", "/v1/notificaciones/leidas"): CUALQUIERA,
    # C11b: qué categorías recibe cada cuenta; solo las propias (clave -> 403).
    ("GET", "/v1/notificaciones/preferencias"): CUALQUIERA,
    ("PUT", "/v1/notificaciones/preferencias"): CUALQUIERA,
    ("GET", "/v1/aprobaciones/resumen"): APROBAR,
    ("POST", "/v1/aprobaciones/abrir"): APROBAR,
    ("GET", "/v1/aprobaciones/{envio_id}"): APROBAR,
    ("POST", "/v1/aprobaciones/{envio_id}/dictamen"): APROBAR,
    ("POST", "/v1/proyectos"): EDITAR,
    ("POST", "/v1/similares"): EDITAR,
    ("POST", "/v1/simulador"): EDITAR,
    ("POST", "/v1/simulador/csv"): EDITAR,
    ("GET", "/v1/cuentas"): CUENTAS_ADM,
    ("POST", "/v1/cuentas"): CUENTAS_ADM,
    ("POST", "/v1/cuentas/{usuario_id}/roles"): CUENTAS_ADM,
    ("POST", "/v1/cuentas/{usuario_id}/desactivar"): CUENTAS_ADM,
    ("POST", "/v1/cuentas/{usuario_id}/reactivar"): CUENTAS_ADM,
    ("POST", "/v1/cuentas/{usuario_id}/desbloquear"): CUENTAS_ADM,
    ("POST", "/v1/cuentas/{usuario_id}/restablecer"): CUENTAS_ADM,
    # R7 (H11): quién entra en cada carpeta lo decide el administrador, como las cuentas
    ("GET", "/v1/casos/{caso}/miembros"): CUENTAS_ADM,
    ("DELETE", "/v1/casos/{caso}/miembros"): CUENTAS_ADM,
    ("PUT", "/v1/casos/{caso}/miembros/{usuario_id}"): CUENTAS_ADM,
    ("DELETE", "/v1/casos/{caso}/miembros/{usuario_id}"): CUENTAS_ADM,
    # C9a: las solicitudes de cuenta; las resuelve el administrador (spec registro con código)
    ("GET", "/v1/solicitudes"): CUENTAS_ADM,
    ("POST", "/v1/solicitudes/{solicitud_id}/aprobar"): CUENTAS_ADM,
    ("POST", "/v1/solicitudes/{solicitud_id}/rechazar"): CUENTAS_ADM,
    ("GET", "/v1/accesos"): CUENTAS_ADM,
    # Ola 3 (S2-B): «Componer una partida» es de quien arma (`ui/paginas/componer.py`)
    ("GET", "/v1/composicion/opciones"): EDITAR,
    # RF-200 (ola 2, 2026-11-13): los parámetros de omisión de Componer
    ("GET", "/v1/composicion/parametros"): EDITAR,
    ("POST", "/v1/composicion/evaluar"): EDITAR,
    ("GET", "/v1/composicion/partidas/{codigo:path}"): EDITAR,
    ("GET", "/v1/composicion/referencia"): EDITAR,
    ("GET", "/v1/composicion/similares"): EDITAR,
    ("POST", "/v1/composicion/guardar"): EDITAR,
    ("POST", "/v1/composicion/prever"): EDITAR,
    ("GET", "/v1/entregas/versiones"): ENTREGAR,
    ("GET", "/v1/entregas/resumen"): ENTREGAR,
    ("POST", "/v1/entregas"): ENTREGAR,
    ("GET", "/v1/admin/empresa"): EMPRESA,
    ("POST", "/v1/admin/empresa"): EMPRESA,
    ("POST", "/v1/admin/empresa/clave"): EMPRESA,
    ("GET", "/v1/admin/empresa/clave-publica"): EMPRESA,
    ("GET", "/v1/admin/empresa/respaldo-clave"): EMPRESA,
    ("POST", "/v1/admin/empresa/clave/retirar"): EMPRESA,
    ("POST", "/v1/admin/empresa/clave/revocar"): EMPRESA,
    ("POST", "/v1/admin/empresa/perfiles-libros"): EMPRESA,  # libro por frentes: perfil local
    ("GET", "/v1/admin/claves-api"): RED_Y_API,
    ("POST", "/v1/admin/claves-api"): RED_Y_API,
    ("POST", "/v1/admin/claves-api/{clave_id}/revocar"): RED_Y_API,
    ("GET", "/v1/admin/instalacion"): RED_Y_API,
    ("POST", "/v1/admin/instalacion/respaldos"): RED_Y_API,
    ("GET", "/v1/admin/instalacion/respaldos/{nombre}"): RED_Y_API,
    ("POST", "/v1/admin/instalacion/eventos/{nombre}/revisar"): RED_Y_API,
    ("GET", "/v1/reajuste/contexto"): REAJUSTAR,
    ("GET", "/v1/reajuste/parciales"): REAJUSTAR,
    ("GET", "/v1/reajuste/partidas"): REAJUSTAR,  # autocompletado AC2
    ("GET", "/v1/reajuste/series"): REAJUSTAR,
    ("POST", "/v1/reajuste/calcular"): REAJUSTAR,
    ("POST", "/v1/reajuste/guardar"): REAJUSTAR,
    ("POST", "/v1/reajuste/excel"): REAJUSTAR,
    ("GET", "/v1/indices/contexto"): PRECIOS,
    ("POST", "/v1/indices/leer"): PRECIOS,
    ("POST", "/v1/indices/confirmar"): PRECIOS,
    ("GET", "/v1/indices/en-usd/origenes"): PRECIOS,  # RF-214 (ola 2, linea 4)
    ("POST", "/v1/indices/en-usd/ver"): PRECIOS,
    ("POST", "/v1/indices/en-usd/confirmar"): PRECIOS,
    ("GET", "/v1/indices/series-viales"): PRECIOS,  # series del riesgo vial (ola 1119B)
    ("POST", "/v1/indices/series-viales/importar"): PRECIOS,
    ("GET", "/v1/precios-empresa"): PRECIOS,
    ("POST", "/v1/precios-empresa/referencia"): PRECIOS,
    ("POST", "/v1/precios-empresa/listas"): PRECIOS,
    ("POST", "/v1/precios-empresa/listas/revision"): PRECIOS,  # 2026-11-13: D-8
    ("GET", "/v1/precios-empresa/listas/{lista_id}/hallazgos"): PRECIOS,
    ("GET", "/v1/precios-empresa/listas/{lista_id}/atipicos"): PRECIOS,  # T4: atipicas
    ("GET", "/v1/admin/empresas-registradas"): EMPRESA,  # T5
    ("POST", "/v1/admin/empresas-registradas"): EMPRESA,
    ("POST", "/v1/admin/empresas-registradas/leer"): EMPRESA,
    ("POST", "/v1/admin/empresas-registradas/{empresa_id}/retirar"): EMPRESA,
    ("POST", "/v1/admin/empresas-registradas/{empresa_id}/revocar"): EMPRESA,
    ("GET", "/v1/admin/asistente"): EMPRESA,  # T6
    ("POST", "/v1/admin/asistente/configuracion"): EMPRESA,
    ("POST", "/v1/admin/asistente/clave"): EMPRESA,
    ("POST", "/v1/admin/asistente/clave/reactivar"): EMPRESA,
    ("POST", "/v1/admin/asistente/clave/olvidar"): EMPRESA,
    ("POST", "/v1/revision/paquete"): REVISAR,  # T7: Revisar un paquete
    ("POST", "/v1/revision/contra-lista"): REVISAR,
    ("POST", "/v1/revision/dictamen"): REVISAR,  # ademas, solo con sesion (403 con clave)
    ("POST", "/v1/revision/excel"): REVISAR,
    ("GET", "/v1/revision/plantilla"): REVISAR,
    ("POST", "/v1/revision/excel-externo"): REVISAR,
    ("GET", "/v1/acerca"): CUALQUIERA,
    ("GET", "/v1/auditorias-libro"): LEER,  # sesion 4: historial de auditorias del libro
    ("GET", "/v1/auditorias-libro/{auditoria_id}"): LEER,
    ("GET", "/v1/produccion/materiales"): OPERAR,  # sesion 4: arenera (UC-28, UC-29)
    ("POST", "/v1/produccion/materiales"): OPERAR,
    ("POST", "/v1/produccion/movimientos"): OPERAR,
    ("POST", "/v1/produccion/conteos/{movimiento_id}/anular"): OPERAR,  # tanda 2026-11-19
    ("GET", "/v1/produccion/existencias"): OPERAR,
    ("POST", "/v1/produccion/bascula/importar"): OPERAR,
    ("GET", "/v1/produccion/pesajes-sospechosos"): OPERAR,
    ("POST", "/v1/produccion/pesajes-sospechosos/{id_sospechoso}/resolver"): OPERAR,
    ("POST", "/v1/produccion/pesajes-sospechosos/{id_sospechoso}/descartar"): OPERAR,
    ("POST", "/v1/produccion/costos"): COSTOS,  # plan vial T1: costos del periodo
    ("GET", "/v1/produccion/costos"): COSTOS,
    ("GET", "/v1/produccion/costos/totales"): COSTOS,
    ("POST", "/v1/produccion/costos/{costo_id}/anular"): COSTOS,
    ("POST", "/v1/produccion/recetas"): OPERAR,  # plan vial T3: receta y consumos
    ("GET", "/v1/produccion/recetas/vigente"): OPERAR,
    ("GET", "/v1/produccion/recetas/vigentes"): OPERAR,
    ("POST", "/v1/produccion/producciones"): OPERAR,
    ("GET", "/v1/produccion/producido"): OPERAR,
    ("POST", "/v1/produccion/calculos"): COSTOS,  # plan vial T4: costo por tonelada
    ("GET", "/v1/produccion/calculos"): COSTOS,  # plan vial T4b: calculos anteriores
    ("GET", "/v1/produccion/calculos/{calculo_id}"): COSTOS,
    ("POST", "/v1/produccion/calculos/{calculo_id}/publicar"): PUBLICAR,  # plan vial T5
    ("GET", "/v1/produccion/reportes/produccion"): COSTOS,  # pantallas de informes; un xlsx
    ("POST", "/v1/riesgo/mejora"): VER_RIESGO,  # plan vial T15
    ("POST", "/v1/riesgo/proyeccion"): VER_RIESGO,  # plan vial T16; calcula, no guarda
    ("POST", "/v1/riesgo/comprobacion"): VER_RIESGO,  # plan vial T16; calcula, no guarda
    ("GET", "/v1/riesgo/insumos"): VER_RIESGO,  # plan vial T16; solo lee
    ("PUT", "/v1/riesgo/mapa"): VER_RIESGO,  # mejora de la DS-81; solo con sesion (403 con clave)
    ("GET", "/v1/modulos"): CUALQUIERA,  # plan vial T19; el marco oculta lo apagado
    ("PUT", "/v1/modulos/{clave}"): MODULOS,  # plan vial T19; solo con sesion
    ("GET", "/v1/riesgo/reportes/{tipo}"): VER_RIESGO,  # plan vial T21; descarga un xlsx
    ("POST", "/v1/fcas/calcular"): CUALQUIERA,  # plan vial T17; cuenta pura, cualquier rol
    ("GET", "/v1/fcas/componentes"): CUALQUIERA,  # plan vial T17; los valores por defecto
    # F4 2b: solo lectura para revisa. Las lecturas de la Hoja (y GET /v1/aprobaciones) son
    # LEER; todo lo que cambia el borrador o la base sigue en EDITAR.
    ("GET", "/v1/hoja/versiones"): LEER,  # T10 3b-1: Hoja del proyecto; clave o sesion
    ("GET", "/v1/hoja/importaciones"): LEER,  # F4 T10: registro de importaciones; clave o sesion
    ("POST", "/v1/hoja/borradores"): LEER,  # ademas, solo con sesion (403 con clave)
    ("GET", "/v1/hoja/borradores/{id}"): LEER,  # ademas, solo con sesion
    ("DELETE", "/v1/hoja/borradores/{id}"): LEER,  # ademas, solo con sesion
    ("POST", "/v1/hoja/borradores/{id}/guardar"): EDITAR,  # T10 3d-1 (S1); escribe; solo sesion
    ("POST", "/v1/hoja/borradores/{id}/partidas"): EDITAR,  # MP T9; solo con sesion
    ("POST", "/v1/hoja/borradores/{id}/partidas/quitar"): EDITAR,  # MP T9; solo con sesion
    ("POST", "/v1/hoja/llevar"): EDITAR,  # MP T12; solo con sesion
    ("POST", "/v1/hoja/libro"): EDITAR,  # libro por frentes: el libro auditado; solo con sesion
    ("GET", "/v1/hoja/borradores/{id}/vistas/frentes"): LEER,  # libro por frentes; solo sesion
    ("PUT", "/v1/hoja/borradores/{id}/frentes"): EDITAR,  # libro por frentes; solo con sesion
    ("GET", "/v1/hoja/borradores/{id}/excel"): LEER,  # T10 3e-1 (X1); ademas, solo con sesion
    ("GET", "/v1/hoja/borradores/{id}/pdf"): LEER,  # RF-213 (ola 2, linea 4): como el Excel
    ("POST", "/v1/hoja/borradores/{id}/plano"): EDITAR,  # T10 3e-2; ademas, solo con sesion
    ("POST", "/v1/hoja/borradores/{id}/plano/unidad"): EDITAR,  # T10 3e-2; ademas, solo con sesion
    ("POST", "/v1/hoja/borradores/{id}/plano/alturas"): EDITAR,  # T10 3e-2; ademas, solo con sesion
    ("POST", "/v1/hoja/borradores/{id}/plano/circuitos"): EDITAR,  # T10 3e-2; solo sesion
    ("POST", "/v1/hoja/borradores/{id}/plano/fusionar"): EDITAR,  # T10 3e-2; solo sesion
    ("DELETE", "/v1/hoja/borradores/{id}/plano"): EDITAR,  # T10 3e-2; ademas, solo con sesion
    ("PUT", "/v1/hoja/borradores/{id}/espacio"): EDITAR,  # T10 3c-1 (E1); ademas, solo con sesion
    ("PUT", "/v1/hoja/borradores/{id}/cantidades"): EDITAR,  # T10 3c-2 (E2); solo sesion
    ("PUT", "/v1/hoja/borradores/{id}/parametros"): EDITAR,  # E3; ademas, solo con sesion
    ("PUT", "/v1/hoja/borradores/{id}/plan"): EDITAR,  # E4; ademas, solo con sesion
    ("POST", "/v1/hoja/borradores/{id}/plan/secuencial"): EDITAR,  # E5; ademas, solo con sesion
    ("POST", "/v1/hoja/borradores/{id}/plan/rendimientos"): EDITAR,  # T21; ademas, solo con sesion
    ("PUT", "/v1/hoja/borradores/{id}/apu/{partida:path}"): EDITAR,  # T10 3c-3 (E6); solo sesion
    ("POST", "/v1/hoja/borradores/{id}/apu/{partida:path}/insumo"): EDITAR,  # E7; solo sesion
    ("POST", "/v1/hoja/borradores/{id}/apu/{partida:path}/lineas"): EDITAR,  # MP T26; solo sesion
    ("POST", "/v1/hoja/borradores/{id}/apu/{partida:path}/lineas/quitar"): EDITAR,  # T26; sesion
    ("GET", "/v1/hoja/antes-y-despues"): LEER,  # MP T26; clave o sesion (solo lee)
    ("GET", "/v1/hoja/borradores/{id}/insumos"): LEER,  # E8; solo sesion
    ("GET", "/v1/hoja/borradores/{id}/cambios"): LEER,  # E9; solo sesion
    ("GET", "/v1/hoja/borradores"): LEER,  # E10 (retomar); solo sesion
    ("GET", "/v1/hoja/borradores/{id}/vistas/espacio"): LEER,  # T10 3b-2 (R5); solo con sesion
    ("GET", "/v1/hoja/borradores/{id}/vistas/presupuesto"): LEER,  # R6; solo con sesion
    ("GET", "/v1/hoja/borradores/{id}/vistas/apu"): LEER,  # R7; solo con sesion
    ("GET", "/v1/hoja/borradores/{id}/vistas/plan"): LEER,  # R8; solo con sesion
    ("GET", "/v1/hoja/borradores/{id}/vistas/equilibrio"): LEER,  # T10 3b-3 (R9); solo con sesion
    ("GET", "/v1/hoja/borradores/{id}/vistas/parametros"): LEER,  # R10; solo con sesion
    ("GET", "/v1/hoja/borradores/{id}/vistas/auditoria"): LEER,  # R11; solo con sesion
    ("GET", "/v1/hoja/precios"): LEER,  # R12; clave o sesion (lee una version guardada)
    ("GET", "/v1/hoja/precios/atipicos"): LEER,  # R13; clave o sesion (solo lee)
    ("GET", "/v1/hoja/trazabilidad"): LEER,  # R14; clave o sesion (lee una version guardada)
    ("POST", "/v1/hoja/versiones/restaurar"): EDITAR,  # T10 3d-2 (S2); escribe; solo sesion
    ("POST", "/v1/hoja/versiones/cotizar"): EDITAR,  # S3; escribe; solo sesion
    ("POST", "/v1/hoja/versiones/retirar-cotizacion"): EDITAR,  # S4; escribe; solo sesion
    ("POST", "/v1/hoja/versiones/convertir"): REAJUSTAR,  # S5; escribe; solo sesion
    ("GET", "/v1/hoja/cadena"): LEER,  # S6; clave o sesion (solo lee)
    ("GET", "/v1/vial/tramos"): EDITAR,  # plan vial T8; clave o sesion (solo lee)
    ("PUT", "/v1/vial/tramos"): EDITAR,  # plan vial T8; escribe; solo sesion
    ("POST", "/v1/vial/tramos/importar"): EDITAR,  # plan vial T8; escribe; solo sesion
    ("POST", "/v1/vial/tramos/llevar"): EDITAR,  # plan vial T8b; al borrador; solo sesion
    ("GET", "/v1/vial/obras"): EDITAR,  # plan vial T8; clave o sesion (solo lee)
    ("GET", "/v1/vial/reportes/{tipo}"): EDITAR,  # plan vial T21; descarga un xlsx
}
#: Las de la puerta de entrada: la sesión misma (con su propia regla) y el ping.
DE_LA_SESION = {
    ("GET", "/salud"),
    ("POST", "/v1/sesion"),
    ("GET", "/v1/sesion"),
    ("DELETE", "/v1/sesion"),
    ("POST", "/v1/sesion/contrasena"),
    # BCP-1: el primer administrador; públicas, las protege el propio equipo, el `Origin` y el
    # código (las prueban `test_api_primer_arranque.py`: B2, B8, S1 a S8), no esta tabla
    ("GET", "/v1/primer-arranque"),
    ("POST", "/v1/primer-arranque/reclamo"),
    # Rediseño del marco, Tarea 1: el tema de la empresa; la pantalla de entrada lo pinta antes
    # de que haya sesión (lo prueba `test_api_tema.py`: colores, logo y archivos rotos)
    ("GET", "/v1/tema"),
    ("GET", "/v1/tema/logo"),
    # C9a: pedir una cuenta y canjear el código; públicas, las protegen el `Origin`, los
    # límites, el freno y el código (las prueba `tests/integration/test_api_solicitudes.py`)
    ("POST", "/v1/solicitudes"),
    ("POST", "/v1/solicitudes/canjear"),
}
SIN_NADA = {  # las únicas abiertas
    ("GET", "/salud"),
    ("POST", "/v1/sesion"),
    ("GET", "/v1/primer-arranque"),
    ("POST", "/v1/primer-arranque/reclamo"),
    ("GET", "/v1/tema"),
    ("GET", "/v1/tema/logo"),
    ("POST", "/v1/solicitudes"),
    ("POST", "/v1/solicitudes/canjear"),
}


def _rutas(router) -> Iterator[APIRoute]:
    """Como `tests/integration/test_api_clave.py`: FastAPI >= 0.140 no aplana `include_router`."""
    for ruta in router.routes:
        if isinstance(ruta, APIRoute):
            yield ruta
        elif hasattr(ruta, "original_router"):
            yield from _rutas(ruta.original_router)


def _pares(aplicacion: FastAPI) -> list[tuple[str, str]]:
    return sorted(
        (metodo, ruta.path)
        for ruta in _rutas(aplicacion.router)
        for metodo in ruta.methods - {"HEAD", "OPTIONS"}
    )


PARES = _pares(app)


def _concreta(ruta: str) -> str:
    return re.sub(r"\{[^}]+\}", "x", ruta)


@pytest.fixture(scope="module")
def _plantilla(tmp_path_factory) -> Path:
    return plantilla_con_cuentas(tmp_path_factory.mktemp("acceso_por_ruta"))


@pytest.fixture(autouse=True)
def _instalacion(_plantilla: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.delenv(dependencias.VARIABLE_BASE, raising=False)
    copiar_instalacion(_plantilla)
    yield
    dependencias.cerrar_motores()  # en Windows un motor abierto retiene el archivo del caso


def _llego() -> None:
    raise HTTPException(status_code=418, detail="llegó al punto final")


@pytest.fixture
def _sin_base() -> Iterator[None]:
    app.dependency_overrides[sesion_api] = _llego
    # BCP-2: la demostración no corre el proceso hijo en esta tabla (llegar al punto final basta)
    app.dependency_overrides[casos.ejecutor_de_demostracion] = lambda: _no_construir
    try:
        yield
    finally:
        app.dependency_overrides.pop(sesion_api, None)
        app.dependency_overrides.pop(casos.ejecutor_de_demostracion, None)


def _no_construir(_salida) -> None:
    raise HTTPException(status_code=418, detail="llegó al punto final")


def test_la_tabla_cubre_exactamente_las_rutas_de_la_api() -> None:
    assert set(PARES) == set(TABLA) | DE_LA_SESION


def test_fuera_de_las_rutas_de_la_api_solo_hay_documentacion_y_la_interfaz() -> None:
    """Lo que no es `APIRoute` (ni un router incluido) no lleva la dependencia de acceso: solo
    puede ser la documentación (que el producto apaga), el montaje estático de `/app` y la raíz,
    que redirige a `/app/` (la portada web solo existe con `SILICE_PORTADA_WEB=1`)."""
    otras = {
        (type(ruta), ruta.path)
        for ruta in app.router.routes
        if not isinstance(ruta, APIRoute) and not hasattr(ruta, "original_router")
    }
    documentacion = {"/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc"}
    permitidas = {(Route, camino) for camino in documentacion} | {
        (Route, "/"),
        (Route, "/app"),
        (Mount, "/app"),
    }
    assert otras <= permitidas and (Mount, "/app") in otras and (Route, "/") in otras


@pytest.mark.parametrize(("metodo", "ruta"), PARES, ids=[f"{m} {r}" for m, r in PARES])
def test_ninguna_ruta_queda_abierta_salvo_salud_y_la_entrada(metodo: str, ruta: str) -> None:
    respuesta = cliente(app).request(
        metodo, _concreta(ruta), json={}, headers={"Origin": "http://127.0.0.1:8000"}
    )
    if (metodo, ruta) in SIN_NADA:
        assert respuesta.status_code != 401
    else:
        assert respuesta.status_code == 401, respuesta.text
        assert "detalle" in respuesta.json()


@pytest.mark.usefixtures("_sin_base")
@pytest.mark.parametrize("login", ["admin", "ana", "rita"])
def test_cada_ruta_exige_el_rol_de_su_accion(login: str) -> None:
    navegador, ficha = con_cuenta(app, login)
    roles = CUENTAS[login][1]
    discrepancias = []
    for (metodo, ruta), accion in sorted(TABLA.items()):
        respuesta = navegador.request(metodo, _concreta(ruta), json={}, headers=protegida(ficha))
        if roles & ROLES[accion]:
            paso = respuesta.status_code not in (401, 403)
        else:
            paso = respuesta.status_code != 403 or respuesta.json() != {"detalle": MENSAJE_PERMISO}
        if paso != bool(roles & ROLES[accion]):
            discrepancias.append((metodo, ruta, accion, respuesta.status_code, respuesta.text))
    assert discrepancias == []


@pytest.mark.usefixtures("_sin_base")
def test_un_metodo_que_escribe_exige_csrf_con_la_cookie() -> None:
    navegador, _ = con_cuenta(app, "ana")
    for (metodo, ruta), accion in sorted(TABLA.items()):
        if metodo == "GET" or "arma" not in ROLES[accion]:
            continue
        respuesta = navegador.request(
            metodo, _concreta(ruta), json={}, headers={"Origin": "http://127.0.0.1:8000"}
        )
        assert respuesta.status_code == 403, (metodo, ruta, respuesta.text)


def _referencia() -> FastAPI:
    """Los puntos finales de los seis routers antiguos con solo `exigir_clave_api`, sin las
    dependencias por ruta de la ola 0a: lo que la API respondía antes con `CON_CLAVE`."""
    referencia = FastAPI()
    referencia.add_exception_handler(CatalogoIncompleto, manejar_catalogo_incompleto)
    referencia.add_exception_handler(HTTPException, manejar_http_exception)
    referencia.add_exception_handler(LookupError, manejar_lookup_error)
    referencia.add_exception_handler(ValueError, manejar_value_error)
    # 4.1 (desenredo): las rutas de presupuestos se repartieron en tres routers; son las mismas.
    routers = (presupuestos, presupuestos_calculo, presupuestos_escenarios)
    for modulo in (catalogo, listas, computos, *routers, rendimientos, auditorias):
        for ruta in _rutas(modulo.router):
            referencia.add_api_route(
                ruta.path,
                ruta.endpoint,
                methods=list(ruta.methods),
                response_model=ruta.response_model,
                status_code=ruta.status_code,
                response_class=ruta.response_class,
                dependencies=[Depends(exigir_clave_api)],
            )
    return referencia


REFERENCIA = _referencia()
ANTIGUAS = sorted(par for par in TABLA if par in set(_pares(REFERENCIA)))


def test_la_referencia_monta_las_rutas_de_los_routers_de_siempre() -> None:
    assert len(ANTIGUAS) == 20 + 8  # + ola 2 (vista previa, revalorar, ...)
    assert set(_pares(REFERENCIA)) == set(ANTIGUAS)


def test_con_clave_de_api_las_rutas_antiguas_responden_igual_que_antes() -> None:
    """Con una clave válida, una falsa y una vacía; sobre la base real del caso por defecto (la
    misma para las dos aplicaciones), cuerpo `{}` en los POST."""
    clave = crear_clave_de_prueba()
    distintas = []
    for cabecera in (clave, "AB12CD34.no-es-la-clave", ""):
        for metodo, ruta in ANTIGUAS:
            pedir = {"json": {}, "headers": {CABECERA: cabecera}}
            antes = cliente(REFERENCIA).request(metodo, _concreta(ruta), **pedir)
            ahora = cliente(app).request(metodo, _concreta(ruta), **pedir)
            if (antes.status_code, antes.content) != (ahora.status_code, ahora.content):
                distintas.append((cabecera[:8], metodo, ruta, antes.status_code, ahora.status_code))
    assert distintas == []
