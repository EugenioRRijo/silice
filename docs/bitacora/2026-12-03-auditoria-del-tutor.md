# 2026-12-03: auditoría técnica del tutor (H01 a H22, R1 a R15)

Rama `feature/etapa2-especificaciones`. Solo documentos: no cambia código. El informe del tutor
(«Auditoria_Silice_2026-12-03.pdf») es un documento de trabajo de Eugenio y **no se versiona**; aquí queda lo que dice
cada hallazgo en una línea, lo que se comprobó contra el código de hoy y lo que decidió Eugenio.

Documentos que salen de esta auditoría:
- [Expedientes AUD-E1 a AUD-E6](../expedientes/2026-12-03-expedientes-auditoria.md): lo que toca `core/` o
  `aplicacion/hoja.py` y pide el aval del tutor.
- [Plan de la deuda D-1, «Ola de la auditoría del tutor»](../planes/2026-12-02-plan-deuda-d1.md#ola-de-la-auditoría-del-tutor-desde-el-2026-12-17):
  tareas 21 a 27.
- [ESTADO §4](../ESTADO.md#4-lo-que-espera-a-eugenio), bloque del 2026-12-03.

## Resumen oral del tutor

«Las pruebas unitarias parecen bien; la base de datos es la que tiene mayores problemas con normalización, conexiones
y relaciones; el código se ve bien; tienes rate limit nada más en el login, no en lo demás, está mal; tienes RBAC; no
corrí el front».

## Decisiones de Eugenio (2026-12-03)

- **«Por fases».** **Ahora** va solo lo que no cambia el programa: R8 (vigilancia de dependencias) y la parte de CI de
  R13 (cobertura de `aplicacion/`). Los dos están en curso en la rama `feature/auditoria-tutor-ci`.
- **Desde el 2026-12-17, con D-1:** R6, R5, R12, R11, R7, R4 y R10 (tareas 21 a 27 del plan de D-1).
- **«Pedir el aval con un expediente»** para lo que toca `core/` o `aplicacion/hoja.py`: H02, H03, H06, H07 (los
  modelos y las fechas con zona), H13 y H15.
- **Aparte, en otra tarea:** las copias v2 del SQL propuesto y del documento al tutor (H01, H04, H05).
- **El front: «no hagas nada aún».** El e2e en navegador (H21) queda sin fecha.
- **Después de defender:** R14 (reorganizar el repositorio) y R15 (SaaS).

## Hallazgos

Columna «Decisión»: **ahora**, **17-12** (desde el 2026-12-17, con D-1), **expediente** (espera el aval del tutor),
**aparte** (copias v2 del SQL y del documento al tutor), **sin fecha** o **después de defender**. Columna «R»: la
recomendación que lo resuelve, cotejada con el PDF el 2026-12-03.

| H | Lo que dice la auditoría | Estado verificado (árbol de hoy) | Decisión | R |
|---|---|---|---|---|
| H01 | En la propuesta SQL P2, el `CHECK` deja pasar `NULL` | Vigente. Está en la propuesta SQL, fuera del repositorio | aparte | R1 |
| H02 | El SQL está escrito en el dialecto de PostgreSQL y el tipo de los montos no se adapta al motor | Vigente. `DecimalExacto` sin `load_dialect_impl` (`core/models/tipos.py:14`, `impl = String` en `:25`); `aplicacion/eleccion.py:15` importa `sqlalchemy.dialects.sqlite.insert` | expediente AUD-E3 | R2 |
| H03 | P2 se ata a `hallazgo.id`, que no es estable | Vigente. Cada guardado vuelve a crear los hallazgos (`core/budget/persistencia.py:226-237`) | expediente AUD-E4 | R1 |
| H04 | P3 apunta a `partida` y no a `partida_presupuestada` | Vigente (`partida_presupuestada` en `core/models/entidades.py:370`). Se corrige en la propuesta | aparte | R3 |
| H05 | P5 no está normalizada y P1 copia los umbrales | Vigente. Se corrige en la propuesta | aparte | R3 |
| H06 | Las cascadas borran evidencia forense | Vigente. `ondelete="CASCADE"` en `registro_cambio` (`core/models/entidades.py:546,551`) y en `eslabon_version` (`core/models/cadena.py:31,33`) | expediente AUD-E1 | — (el PDF no le asigna R; P6 y AUD-E1) |
| H07 | Claves foráneas sin índice y fechas sin zona | Vigente. 24 de 37 claves foráneas sin índice en la base y 46 de 75 en la última migración; 34 `datetime.now()` sin zona (p. ej. `core/budget/cadena.py:222`, `api/sesion_web.py:68`) | expediente AUD-E2 (modelos de `core/` y fechas); 17-12 lo que está fuera del núcleo (tarea 23) | R12 |
| H08 | Sin TLS en la red local; la cookie no es `Secure` | Vigente. `secure=False` en `api/sesion_web.py:59,63` | 17-12 (tarea 26) | R4 |
| H09 | La clave de API se salta el rol | Vigente. `api/sesion_web.py:127-129` acepta la clave y no mira el rol | 17-12 (tarea 22) | R5 |
| H10 | Límite de intentos solo en el login, y global | Vigente. `FrenoGlobal` en `seguridad/cuentas.py:88-119`. Parcial en `feature/front-b1`: tope por equipo en `seguridad/solicitudes.py:298-315`, pero `:594-595` reutiliza `FRENO`, con lo que la superficie crece | 17-12 (tarea 21) | R6 |
| H11 | No hay membresía por caso | Vigente. Los permisos son por rol, no por caso (`seguridad/permisos.py:78`) | 17-12 (tarea 25) | R7 |
| H12 | Sin dependabot, `npm audit` ni CodeQL; las Actions van por etiqueta | Vigente. En curso en `feature/auditoria-tutor-ci` | ahora | R8 |
| H13 | `aplicacion/hoja.py` es demasiado grande | Vigente. 3195 líneas; su cabecera (`:3-8`) cita `ui/hoja.py` y una prueba de paridad que ya no existen. Archivo que no cambia hasta `medicion-v1` (ESTADO, nota del 2026-11-25) | expediente AUD-E5 | R9 |
| H14 | Estado en la memoria del proceso | Vigente y declarado: `api/caso_web.py:27`, `aplicacion/hoja_borradores.py:308`. Es la decisión ADR 9 (`docs/arquitectura.md:1096`): un solo proceso | después de defender (con R15) | R15 |
| H15 | `core/` depende de SQLAlchemy y openpyxl | Vigente. `core/budget/excel.py:40`, `core/catalog/sesion.py:73,81-82`; 30 archivos de `core/` | expediente AUD-E6 | R10 |
| H16 | Una cadena de `if` elige el adaptador | Vigente (`api/rutas/computos.py:56-87`) | 17-12 (tarea 27) | R10 |
| H17 | Código repetido | Vigente. `aplicacion/consulta.py:123-128` frente a `aplicacion/cifras.py:85`; `aplicacion/plan_rendimientos.py:140`; `_parsear_especificaciones` en 4 adaptadores | 17-12 (tarea 24, unida a la tarea 20) | R11 |
| H18 | Consultas N+1 y listas sin paginar | Vigente. `aplicacion/tablero.py:171-173`; `/partidas` e `/insumos` sin paginar (`api/rutas/catalogo.py:21-29`) | 17-12 (tarea 23) | R12 |
| H19 | La cobertura no mide `aplicacion/`, `produccion/` ni `fusion/` | Vigente (`.github/workflows/ci.yml:95-96`). En curso en `feature/auditoria-tutor-ci` | ahora | R13 (CI) |
| H20 | Pruebas que leen documentos `.md` | Vigente: 91 líneas de prueba | sin fecha (Eugenio no la incluyó en ninguna fase) | R13 (pruebas) |
| H21 | Sin e2e en navegador, sin Hypothesis y con `time.sleep` | Vigente. 9 `time.sleep` (p. ej. `tests/unit/test_cuentas.py:358`) | sin fecha (el front no se toca aún) | R13 (pruebas) |
| H22 | Raíz saturada, `scripts/` plano y `docs/` de 20 MiB | Vigente | después de defender | R14 |

## Lo que la auditoría valoró bien (sección 6 del informe)

- **RBAC con una sola fuente:** los permisos por rol viven en un solo lugar (`seguridad/permisos.py`).
- **Autenticación.**
- **Defensa contra archivos** hostiles.
- **CSRF y CSP.**
- **Cálculo exacto** con `Decimal`.
- **81 pruebas de arquitectura**, que vigilan las fronteras entre capas.
- **Una suite sin mocks.**

## Lo que queda para Eugenio

1. Llevar los [expedientes AUD-E1 a AUD-E6](../expedientes/2026-12-03-expedientes-auditoria.md) al tutor y anotar su
   firma y la fecha.
2. Hecho el 2026-12-03: la columna «R» quedó cotejada con el PDF.
3. Decidir si H20 y la parte de H21 que no es el navegador (Hypothesis y los `time.sleep`) entran en alguna fase.

**2026-12-09:** el estado de cada hallazgo, verificado contra el código de ese día, está en [2026-12-09-cierre-hallazgos-tutor.md](2026-12-09-cierre-hallazgos-tutor.md).
