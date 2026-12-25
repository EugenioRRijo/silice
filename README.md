# Sílice

Sistema de generación y auditoría de Análisis de Precios Unitarios (APU) multidominio, asistido por
modelo BIM‑5D y aprendizaje automático. Nombre del producto desde la versión 0.6.0; el prototipo de
septiembre de 2026 se llamó AREN.IA (hoy Sílice). Trabajo de grado; caso de estudio: obra civil del
sistema de drenaje de una clínica (ejercicio académico ficticio con el contenido y el formato de un APU
venezolano, no una obra ejecutada; ver [docs/linea_base.md](docs/linea_base.md)).

La hipótesis central del trabajo es que **un núcleo de costeo y verificación puede permanecer intacto
mientras se agregan dominios (civil, telecom, industrial, sistemas) mediante adaptadores**. La prueba
empírica es `git diff --stat core/` vacío al terminar los adaptadores (Sesión I5); la mide la meta M9
de `scripts/meta_alpha.py` —commit a commit y, además, con el `git diff core/` del **rango completo**
de cada rama que incorpora un dominio—, la vigila `tests/unit/test_arquitectura.py` y, en cada PR,
`scripts/guardia_nucleo.py` en la integración continua.

## Documentos rectores

| Documento | Para qué |
|---|---|
| [docs/ESTADO.md](docs/ESTADO.md) | **Estado actual**: qué está en `main`, qué vive en ramas y qué espera decisión. Fuente única; manda sobre los planes |
| [AGENTS.md](AGENTS.md) | Entrada para agentes de IA: qué leer, qué es vigente y qué es historia |
| [NORMAS.md](NORMAS.md) | Constitución del proyecto: principios, cálculo, contratos, estructura, reglas, compuertas |
| [PLAN_DESARROLLO.md](PLAN_DESARROLLO.md) | Histórico: las 20 sesiones de trabajo, con prompt, criterio de cierre y commit (completo) |
| [PLAN_CIERRE.md](PLAN_CIERRE.md) | Histórico (plan de septiembre): fases de corrección C0–C4, mediciones con personas (Med) y redacción; lo vigente está en [docs/ESTADO.md](docs/ESTADO.md) |
| [docs/metodologia.md](docs/metodologia.md) | Metodología Scrum‑Cascada y principio DRY aplicados al proyecto |
| [docs/README.md](docs/README.md) | Índice de toda la documentación, con los planes de cada sprint |

## Arranque rápido

**Para usar Sílice:** instale `Silice-<versión>.exe` (sin administrador, sin internet) después de
comprobar su huella y su firma ([manual de instalación](docs/manual_instalacion.md)) y abra
«Sílice» desde el menú Inicio.

**Para desarrollar:**

```powershell
uv sync --all-extras                      # crea .venv con las dependencias, el grupo dev y los extras (api, civil, ifc, planos, ml, anomalias, similitud, informes, bcv, ia)
uv run python scripts/descargar_modelo.py      # una vez: modelo de similitud (la suite corre sin red)
uv run pytest -W error                    # suite de pruebas (advertencia = error)
uv run ruff check .                       # estilo
uv run python -m operacion adoptar data/apu.db --nombre silice   # una vez, si trae una base de la 0.5.0: la copia a data/casos/silice.db y la migra (el original no se toca)
uv run python scripts/seed_demo.py --db data/casos/silice.db     # o, sin base anterior: el caso de demostración en el caso por defecto
uv run start.py                            # EL COMANDO: siembra los casos de demostración la primera vez y abre la app en 127.0.0.1
uv run uvicorn api.main:app --host 127.0.0.1            # solo la API y la interfaz, sin sembrar (documentación interactiva en http://127.0.0.1:8000/docs)
```

Un solo proceso (Uvicorn, `api.main:app`) sirve la API y la interfaz de React en `/app/`, por el
puerto de `[servidor]` de `silice.toml` (8501 por omisión con `start.py`), y escucha solo en
127.0.0.1. La interfaz está en `frontend-desktop/` y se compila con `npm run build` (la carpeta
`dist/` es lo que sirve Uvicorn). Streamlit ya no forma parte del producto.

> **Pendiente:** una instalación nueva (sin cuentas) aún no puede crear su primer administrador desde la pantalla; el flujo de «primera vez» de React no está construido (véase el [manual de instalación](docs/manual_instalacion.md#primer-arranque)).

**Inicio rápido para el equipo de desarrollo** (un solo comando, para que otras máquinas prueben en esta):

```powershell
.venv\Scripts\Activate.ps1               # el entorno de siempre; el comando no crea ninguno
cd frontend-desktop; npm run dev          # compila la interfaz si hace falta y sirve API + /app en un puerto
```

Imprime la URL para esta máquina (`http://127.0.0.1:8000/app/`) y la de las otras (`http://<IP-LAN>:8000/app/`),
enciende la red local con el mecanismo del producto y avisa de la seguridad y del Firewall de Windows. Opciones:
`-- --ip <dir>`, `-- --puerto <n>`, `-- --abrir`, `-- --compilar`. Para el desarrollo con recarga en caliente (solo
este equipo, proxy a la API en el 8000): `npm run dev:vite`. Detalle en
[la bitácora](docs/bitacora/2026-10-21-inicio-rapido-npm-dev.md).

La operación completa está en el [manual de usuario](docs/manual_usuario.md); cómo mantener y
extender el sistema, en el [manual técnico](docs/manual_tecnico.md).

> Clone el repositorio fuera de carpetas sincronizadas (OneDrive, Dropbox): la sincronización copia
> `.venv/` y `node_modules/` y bloquea archivos durante las pruebas. El equipo de desarrollo lo tiene
> en `C:\dev\TESIS` desde el 2026-12-20. `.venv` está en `.gitignore` en cualquier caso.

## Estado de la suite

La suite corre en verde con `-W error` y 0 omitidas en Linux y Windows en cada PR
(`.github/workflows/ci.yml`). Este README no repite cifras ni estados (DRY,
[docs/metodologia.md §5.1](docs/metodologia.md#5-dry)):

- qué RF demuestra cada archivo de prueba y en qué estado está:
  [docs/plan_pruebas.md §8](docs/plan_pruebas.md);
- el número de pruebas y la cobertura, con la corrida de CI que los mide:
  [docs/plan_pruebas.md §10](docs/plan_pruebas.md);
- la evaluación de calidad sobre esos resultados: [docs/calidad_iso25010.md](docs/calidad_iso25010.md).

## Mapa del repositorio

Cada parte del programa es una **carpeta**, no una rama: todas viven juntas en `main`, que es el
programa completo.

| Área | Carpetas | Qué hay |
|---|---|---|
| Interfaz (front) | `frontend-desktop/` | React + TypeScript (Vite), compilada a `dist/`; la sirve la API en `/app/` |
| Servidor (back) | `api/`, `aplicacion/` | FastAPI (esquema en `docs/api.json`) y la lógica de la aplicación sin interfaz (hoja, composición, control, entrega...) |
| Núcleo de cálculo | `core/`, `adapters/`, `ml/` | núcleo cerrado (contracts, costing, models, catalog, budget, verification); un adaptador por dominio que solo importa `core.contracts`; normalización, anomalías y predicción |
| Producción y fusión | `produccion/`, `fusion/` | arenera: materiales, movimientos, existencias y costos; fusión con los libros de la empresa (Sílice 1.5) |
| Asistente de IA | `asistente/` | la IA propone datos de entrada en el borrador; el sistema deriva, valora y audita |
| Auditoría | `auditoria/`, `paquete/` | reauditoría de un documento ajeno y el paquete auditado que se exporta y se verifica |
| Base de datos | `migraciones/`, `operacion/`, `data/` | migraciones Alembic (caso e instalación), carpetas de datos, respaldo y adopción de bases; datos de muestra ficticios, línea base y precios MaPreX |
| Seguridad | `seguridad/` | cuentas, sesiones, secretos, firma y empresas (base de la instalación) |
| Pruebas | `tests/` | unit, integration y fixtures (la línea base vive en `tests/fixtures/apu_linea_base.py`); las del front están junto a cada componente (`*.test.tsx`) |
| Especificaciones y documentos | `docs/`, `NORMAS.md`, `PLAN_*.md` | ERS, specs, planes, manuales, arquitectura, modelo de datos, bitácoras ([índice](docs/README.md)) |
| Herramientas | `scripts/`, `instalador/`, `.github/` | siembra, medición, guardias y metas de la CI ([índice](scripts/README.md)); construcción del instalador de Windows; la CI |

## Ramas

- **`main` es el programa**: lo que está en `main` pasó la CI completa (Linux y Windows) y es la
  versión vigente de Sílice.
- **Una rama por tarea**, con nombre `<tipo>/<tema>` (`feature/`, `fix/`, `docs/`, `ci/`): se abre
  desde `main`, se trabaja, se une a `main` por PR con la CI en verde y **se borra** (GitHub la borra
  sola al fusionar). En todo momento debería haber `main` y unas pocas ramas vivas.
- El trabajo viejo que no entró al programa no se pierde: queda como etiqueta `archivo/<rama>`
  (`git tag -l "archivo/*"`), que se puede recuperar con `git switch -c <nombre> archivo/<rama>`.
