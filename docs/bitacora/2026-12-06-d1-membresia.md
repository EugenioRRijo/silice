# Membresía por caso (tarea 25 de D-1): construcción, revisión y unión (2026-12-06)

**Especificación:** [2026-12-05-membresia-por-caso-design.md](../especificaciones/2026-12-05-membresia-por-caso-design.md)
(enmendada tras la revisión adversarial, §14) · **Requisitos:** RF-243 y RF-244 (ERS, enmienda del 2026-12-06) ·
**Rama unida:** `feature/deuda-d1` (d2f7acfd) · **Sin fusionar:** nada entra a `main` antes de `medicion-v1`.

## Qué cambia para la persona

Quien solo arma presupuestos entra únicamente en las carpetas de trabajo de las que es miembro. Una carpeta sin
miembros sigue abierta a todas las cuentas que arman, como hasta hoy; el primer miembro que agrega el administrador la
cierra para los demás. Quien revisa y el administrador entran a todas (decisión 2 de Eugenio); las claves de API se
rigen por su alcance (decisión 3).

## Qué se construyó (rama `feature/deuda-d1-membresia`, 26 commits)

| Fase (spec §11) | Qué | Commits |
|---|---|---|
| 1. Base de datos | `caso_0027_identidad_caso` (identidad propia dentro de cada `.db`), `ins_0018_miembro_caso` (miembros por identidad en la instalación), `identidad_de` y `renovar_identidad` | dd5f232d (rojo), f41e37f0, 2f4afe6f, 8e6b00f6 (rojo), c3bf44b4 |
| 2. Contrato | Las cuatro rutas `/v1/casos/{caso}/miembros` con sus modelos, respondiendo 501, y `docs/api.json` | 151ac560 (rojo), 30b52670 |
| 3. La regla | `puede_entrar_al_caso` (una sola regla, `seguridad/permisos.py`), `leer`/`agregar`/`quitar`/`abrir`, la comprobación una vez por petición en `url_de_la_peticion`, las listas filtradas, los eventos, y `_preparar` antes de `_publicar` en la demostración (N1) | 36b1b5b2 (rojo), 47723b4b, c2992ebf |
| Arreglos de la revisión | Ver la tabla de abajo | e6fa2f0d a 72e5837f |

**Desviaciones de la especificación, aceptadas:**
- `quitar` lanza `UltimoMiembro`, subclase de `ValueError`: un `except ValueError` más en `api/rutas` pasaba el tope
  del trinquete (24). El texto y el 409 son los de la spec.
- El paso 3.2 fue en dos commits: el primero no cambia ningún acceso; el segundo pone la comprobación.
- Dos piezas nuevas: `carpeta_pedida` (el 422 y el 404 que comparten elegir carpeta y las rutas de miembros) y
  `caso_web.restringe`, para no escribir dos veces la exención.
- Tres pruebas de `test_api_obras_*` cambian lo esperado: para quien solo arma, una carpeta con identidad ilegible ya
  no se lista ni se cuenta como omitida (falla cerrada, spec §7.1). Para quien revisa se sigue contando. La revisión
  de pruebas lo confirmó como conducta pedida, no como prueba ablandada.
- `_restaurar` (`api/rutas/sesion.py`) bajó de 13 a 11 en el trinquete de complejidad al extraer `_obra_recordada`.

## Revisión antes de unir

Tres revisores independientes, en solo lectura: código (ECC, `code-reviewer`), seguridad adversarial y pruebas (con
mutantes sobre una copia del árbol). Veredictos: APROBADO, APROBADO CON CAMBIOS y APROBADO CON CAMBIOS. Ninguno
encontró una forma de que una cuenta que solo arma y no es miembro lea, escriba o liste el contenido de una carpeta
restringida, ni de hacerse miembro sin ser administrador.

| # | Hallazgo | Origen | Arreglo | Commits |
|---|---|---|---|---|
| 1 | La prueba (j) de notificaciones solo afirmaba 200: el mutante que quita la comprobación sobrevivía (MAYOR) | Pruebas | Se siembra un aviso en la carpeta ajena y se afirma que no llega, con un testigo siendo miembro. Al probarlo apareció una defensa en profundidad: el abridor perezoso vuelve a comprobar, así que el mutante solo deja de barrer con los dos cambios juntos; la prueba ahora mata a ambos | e6fa2f0d |
| 2 | «Sin identidad, abierta» no tenía prueba para quien arma | Pruebas | Carpeta sin tabla de identidad y con la tabla vacía: ana la lista y la abre | 59ac6c2a |
| 3 | (f) comprobaba con «contiene» | Pruebas | Conjuntos exactos por ruta | 87f2d39d |
| 4 | Las cuatro rutas de miembros, con huecos (los dos `DELETE`, el orden de errores, el 503, la cuenta que arma y administra) | Pruebas | Parametrizadas sobre las cuatro, con el orden de §8.2 | f17f3e62 |
| 5 | Oráculo de identidad leído con la función de producción; gemelas al entrar sin prueba | Pruebas | Lectura con SQLite directo; prueba de que las gemelas comparten miembros | 10efa7d9, fc51a019 |
| 6 | M1: el 404 al elegir carpeta repetía el nombre tal como está en el disco (en Windows, sus mayúsculas reales) y así revelaba que existía | Seguridad | El mensaje nombra lo que pidió la persona; `nombre_pedido` decide ese nombre en un solo lugar | aabe68f4 (rojo), 6b78a8a7 |
| 7 | M3: una identidad con una sola fila que no es la 1 dejaba la carpeta abierta | Seguridad | Falla cerrada: `BaseIlegible` | 4e7f5d76 (rojo), b4a8bcfb |
| 8 | M4: nada vigilaba los otros atajos a una carpeta sin la comprobación | Seguridad | Prueba con el conjunto exacto de módulos que usan `elegido`, `url_del_proceso`, `url_de_ruta` y `obtener_motor` | f85062a3 |
| 9 | `usuario_id` sin tope respondía «un importe esta mal formado» | Seguridad | `le=MAYOR_ID` (2⁶³−1), común con notificaciones | 0bf32765 (rojo), 6943b189, 819078d7 |
| 10 | `DELETE` de un miembro responde `gemelas: []` y el esquema no lo decía | Código | La descripción del campo lo dice | 86bcafed |
| 11 | `GEMELAS` y `ULTIMO` parecían los mensajes y eran descripciones de OpenAPI | Código | `DESCRIPCION_409_GEMELAS` y `DESCRIPCION_409_ULTIMO` | 72e5837f |

**Lo que no se cambió, con su razón:**
- **Una clave de API con alcance «arma» ve todas las filas de «Por aprobar».** Es la decisión 3 de Eugenio (las claves
  se rigen por su alcance, no por la membresía) y la §7.3 lo dice («con la clave… todas, como hoy»).
- **El aviso «Dictamen» llega a quien envió aunque haya dejado de ser miembro.** Es coherente con «Mis envíos», que la
  spec deja sin filtrar. Se suma a los riesgos aceptados de la §13.
- **Crear una obra en otra carpeta y restaurar la sesión leen los miembros dos veces en la misma petición.** Es
  correcto; la §7.2 promete una sola lectura en `url_de_la_peticion`, y eso lo mide la prueba (k).
- **Un `OSError` al leer la identidad** (por ejemplo, un permiso del sistema) daría 500 en vez de 403. Falla cerrado
  igual; no se pudo reproducir y no se escribió una prueba falsa para él.

## Comprobaciones

- **Suite de la rama** antes de los arreglos (c2992ebf): `14928 passed in 2341.36s`.
- **Después de los arreglos:** la suite del constructor dio `1 failed, 14964 passed, 1 error`. Los dos son
  `test_verificar_sumas_independiente.py`, causados por `PYTHONUTF8=1` exportado en su terminal. Sin esa variable,
  esa prueba, las de membresía y las tres protecciones dieron `320 passed in 140.91s`, con salida 0.
- **CI:** 47641186594 sobre c2992ebf, verde. 47652617074 sobre 72e5837f, verde en los siete trabajos (calidad, Ubuntu,
  interfaz y los cuatro de Windows).
- **Unión:** `--no-ff` en d2f7acfd. El árbol unido es idéntico al de 72e5837f (`git diff` vacío); CI 47657003293.
- **Protecciones:** ni `core/` ni los sellados ni los congelados ni `frontend-desktop/` cambiaron. Ningún trinquete
  subió.

## Lo que queda anotado

- `tests/unit/test_verificar_sumas_independiente.py` depende de la codificación del proceso que la lanza: darle un
  `encoding` explícito.
- `api/rutas/notificaciones.py` no estaba formateado con `ruff format` desde antes de esta tarea.
- **Para el front, cuando se trabaje:** la pantalla para dar y quitar miembros usa estas rutas; si la carpeta `actual`
  no está en la lista, mostrar el selector (§13).
- Siguiente en D-1: los índices de `instalacion.db` (`ins_0019`), ya en construcción en
  `feature/deuda-d1-indices-instalacion`.
