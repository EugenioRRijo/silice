# Líneas de seguridad y de datos de D-1: revisión, arreglos y unión (2026-12-06)

**Plan:** [docs/planes/2026-12-02-plan-deuda-d1.md](../planes/2026-12-02-plan-deuda-d1.md) · **Rama unida:**
`feature/deuda-d1` (e51d496e) · **Sin fusionar:** nada entra a `main` antes de `medicion-v1`.

## Qué se unió

| Línea | Rama | Tareas | CI de la rama |
|---|---|---|---|
| Datos | `feature/deuda-d1-datos` | 23: índices de claves foráneas (`caso_0026_indices_fk`), tablero sin N+1, paginación del catálogo (`aplicacion/catalogo_paginado.py`); dos pruebas intermitentes corregidas | run 47606722100, verde |
| Seguridad | `feature/deuda-d1-seguridad` | 21: límites por equipo y ruta (`seguridad/limites.py`, `api/limites.py`); 22: alcance de las claves de API (`ins_0017_clave_api_roles`); firma de la clave en la bitácora | run 47606718483, verde |

Se unieron en ese orden, con `--no-ff` y sin conflictos (5fc878af y e51d496e). La tarea 25 (membresía por caso) no está
aquí: su especificación se revisa antes de construirla.

## Revisión adversarial antes de unir

Cuatro revisores buscaron hallazgos en las dos ramas y otros agentes intentaron refutar cada uno. De 7 hallazgos, 4 se
sostuvieron, todos MENORES (uno llegó como MAYOR y los verificadores lo bajaron), y 3 se descartaron.

| # | Hallazgo | Arreglo | Commits |
|---|---|---|---|
| 1 | `Retry-After` decía 1 s aunque el lugar se liberaba hasta 60 s (escrituras) o 10 min (fallos) después: ni `tomar` ni el freno de acceso suman el intento rechazado, y la espera se calculaba con `2**exceso` | Una sola regla: la espera es lo que falta para que salga de la ventana el suceso que sobra. Sale la progresión, que no se alcanzaba por HTTP | ef9c5386 (rojo), b558e4e0 |
| 2 | La migración `ins_0017` prometía que el administrador podía restringir después las claves existentes, pero no hay ruta para hacerlo y el listado no mostraba el alcance | El docstring dice la verdad (se revoca y se crea otra con `roles`), y crear, listar y revocar devuelven `roles`. No se creó ruta de edición: sería una función nueva | 1f9da079 (rojo), 33ee390e, c9b175de |
| 3 | Una página web ajena abierta en el navegador llenaba el cupo sin credencial de las rutas de entrada, y la persona recibía 429 al entrar | `cupo_de` aparta las solicitudes con un `Origin` ajeno (incluido `null`) en su propio cupo. La regla del origen se movió a `api/origen.py` (`origen_propio`, `origen_ajeno`), porque importarla desde `api/sesion_web.py` creaba un ciclo, y hoy la usan cinco módulos | 1401c947 (rojo), d0b06437, 4796088a |
| 4 | La guarda de adopción de `caso_0026` no tenía prueba, aunque los docstrings la anunciaban | Dos pruebas de adopción. Como la guarda ya existía, el rojo se mostró quitándola un momento, sin commit («index ix_paq_dictamen_paquete_id already exists»). Los docstrings prometen solo lo alcanzable: los índices `ia_*` no pueden existir antes, porque `caso_0007` crea esas tablas sin guarda | b5b8f92a, 81c2abb9 |

Un revisor de ECC independiente aprobó cada rama en solo lectura, sin bloqueantes.

## Comprobaciones sobre la rama unida

- **Suite de Python** en el worktree `.worktrees/sf`: `14781 passed in 2913.39s`, salida 0.
- **Comprobaciones estáticas:**
  - `docs/api.json` es idéntico al que genera `scripts/exportar_openapi.py`.
  - El trinquete de complejidad sigue en 118 funciones.
  - mypy da «no issues found in 2 source files», y `ruff check .` sale limpio.
  - `guardia_nucleo.py --base origin/main` no encuentra cambios en `core/`, y `meta_datos.py` da 4/4.
- **CI de `feature/deuda-d1`** (run 47612707096): verde tras relanzar el trabajo de la interfaz. La primera corrida falló
  en una prueba del front que no se tocó (ver abajo).

## Lo que queda anotado

- **Prueba del front intermitente:** `frontend-desktop/src/marco/EspacioDeCuenta.test.tsx:161` («notificaciones tiene
  un único h1»).
  - Causa: `findByRole` encuentra el h1 del esqueleto de carga (`data-esqueleto`), y un instante después lo compara con
    el h1 ya cargado, que es otro elemento.
  - Arreglo: esperar a que se vaya el esqueleto antes de comparar. Se hará cuando se trabaje el front, que hoy no se
    toca.
- **Esperas largas en pantalla:** ahora que la espera es la real, el front puede decir «Espere 600 segundos».
  `MENSAJE_FRENO` y `MENSAJE_ESCRITURAS` siguen diciendo «Espere unos segundos». Conviene mostrar minutos cuando se
  toque el front.
- **El ERS y la especificación de bienvenida (2026-10-21)** todavía hablan de un «freno global con espera progresiva».
  Ese freno no existe desde la tarea 21; los corrige la próxima enmienda del ERS.
- **CI de datos del 2026-12-05 (run 47589427375):** un trabajo de Windows no terminó la suite en 54 minutos, y GitHub
  ya no guardaba su registro. Al relanzarlo pasó: fue la máquina, no la rama.
- **Siguen sin cambios:**
  - la tarea 5 y el `_rechazo` de `libros.py` esperan a después de `medicion-v1`;
  - `a_decimal` espera al próximo re-congelado;
  - los índices de `instalacion.db` van después de la tarea 25;
  - la tarea 26 (TLS) necesita probarse en la ventana real de pywebview.
