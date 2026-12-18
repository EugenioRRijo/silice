# Auditoría ub-mode antes de integrar Gemini (2026-12-09)

Auditoría de solo lectura sobre `main` 503395ed, revisada después por un verificador de hechos que reprodujo cada hallazgo con
un guion propio. Sale de ahí la tabla de abajo. Las correcciones de seguridad (lote 16) van en la rama
`feature/pulido-antes-de-gemini`, creada desde `main` 01a19b3f. Las de números y de interfaz son el lote 17, de otro
constructor. Cada corrección lleva primero su prueba en rojo, en un commit propio, y después el arreglo en otro.

## Resultado verificado

| ID | Sev. | Qué | Destino |
|---|---|---|---|
| A1 | MAYOR | Una clave de API falsa escribe eventos «fallo» sin tope, también en las GET | **Lote 16: corregido** |
| A2 | MAYOR latente | La clave de Gemini (`AIza…`) y la cabecera `x-goog-api-key` no se enmascaran | **Lote 16: corregido en parte** (ver abajo) |
| A3 | MAYOR latente | La regla de MaPreX no protege nada: `de_maprex` nunca se fija en producción | **Detenido**: sus archivos están congelados |
| A4 | MENOR | El cambio de contraseña no frena los intentos fallidos | **Lote 16: corregido** |
| A5 | MENOR | El cuerpo de la petición se lee antes del 401 | Después |
| A6 | MENOR | Los 503 muestran rutas del equipo y el texto de SQLite | **Lote 16: corregido** |
| A7 | MENOR | Enumeración de cuentas en `/v1/solicitudes`, mitigada por el cupo | Después |
| A9 | MENOR | `.gitignore` no ignora la clave de IA cifrada ni la configuración de IA | **Lote 16: corregido** |
| A13 | MENOR | La ficha del respaldo no tiene firma ni contención de rutas | Después |
| N1 | MENOR | HALF_EVEN al presentar en `atipicos` y en `valor_ganado` | Lote 17 en `aplicacion/atipicos.py`; `core/budget/valor_ganado.py` después |
| N2 | MENOR | Tres lectores de números que no coinciden | Lote 17 |
| N3 | MENOR | `_decimal` deja pasar NaN e Infinity | Lote 17 |
| F1 | MENOR | Prueba de foco intermitente en Moneda | Lote 17 |
| F3 | MENOR | Carrera de la relectura en Componer | Lote 17 |
| F9 | MENOR | `npm audit` no bloquea y hay un `cross-spawn` crítico | Después |

## Lote 16: qué se corrigió y cómo se probó

| Hallazgo | Prueba en rojo | Arreglo |
|---|---|---|
| A2 | `tests/unit/test_formatos_de_clave.py` (nueva) y casos nuevos en `test_asistente_clave.py::test_enmascarar` y en `SEMBRADOS` de `test_registro.py`. Claves inventadas, armadas por partes | Una tabla, `seguridad/formatos_de_clave.py` (PEM, `sk-ant-`, `AIza` + 35, `x-goog-api-key`), con `contiene()` y `tapar()`. `asistente.clave.enmascarar` y `operacion.registro.limpiar` la usan |
| A9 | `tests/unit/test_gitignore_ia.py` (`git check-ignore --no-index`) | Dos líneas en `.gitignore`. `git check-ignore -v` las atribuye a `.gitignore:54` y `:55` |
| A1 | `tests/unit/test_freno_clave_api.py`: 20 GET con clave falsa desde 192.168.1.50 dan 401, las siguientes dan 429 y quedan 20 filas; cambiar de ruta no abre otro cupo | `exigir_clave` consulta `limites.FALLOS` antes de verificar y suma cada fallo con `registrar_fallo`. Todos los fallos de clave comparten un cupo (`RUTA_DE_LA_CLAVE`). El texto del freno se define una sola vez, en `api.limites.MENSAJE_FALLOS` |
| A4 | Dos pruebas en `test_api_sesion_contrasena.py`: con 5 contraseñas actuales erradas salen 403, 403, 403, 403 y 423, y la entrada queda bloqueada; con el tope del equipo en 2, el tercer intento da 429 | `cuentas.cambiar_contrasena` sigue los pasos de `autenticar`: `IntentoAcceso`, eventos «fallo» y «bloqueo», Argon2 antes de tomar el bloqueo de escritura. La ruta consulta `limites.FALLOS` y suma con `registrar_fallo`. `docs/api.json` solo añade 423 y 429 a esa ruta |
| A6 | `tests/unit/test_api_503_sin_detalles.py`: respaldar, el motor de un caso, la transacción de la instalación y la clave de API con la base rota; además, una prueba de estructura sobre `api/` | `api.errores.base_no_disponible` responde 503 con `MENSAJE_BASE` y deja el detalle en `silice.api`. `BaseOcupada` conserva su mensaje, que ya es fijo. Se aplica en los catorce sitios. Dos fallos llevan un texto fijo que dice qué hacer: `RespaldoFallido` (revisar espacio y permisos) y `BaseNoAdoptable` (restaurar un respaldo), sin interpolar la excepción. A6 no cambia `docs/api.json`; el único cambio del contrato es el de A4 |

### Decisiones tomadas en el lote y lo que cuestan

- **A2, la tabla en `seguridad/`.** `operacion/` no puede importar `asistente/`, y `seguridad/` es el paquete más bajo que
  importan los dos. Ya existían las aristas `asistente → seguridad` y `operacion → seguridad`, así que no se añadió ninguna.
  Costo: `operacion/registro.py` importa ahora un módulo de `seguridad/`, aunque ese módulo solo usa la biblioteca estándar.
- **A1, un cupo para todas las rutas.** Si cada ruta tuviera su cupo, rotar de ruta daría veinte fallos más en cada una.
  Costo: desde una IP que ya agotó el tope, también una clave válida espera hasta 10 minutos. En el escritorio, eso incluye
  cualquier integración local que llegue por 127.0.0.1. El acceso con contraseña tiene la misma regla.
- **A4, el bloqueo de la cuenta.** Cinco contraseñas actuales erradas bloquean también la entrada durante 15 minutos, igual
  que cinco fallos al entrar. Costo: quien se equivoca cinco veces al cambiar su contraseña queda fuera ese tiempo o tiene
  que pedir al administrador que lo desbloquee.
- **A6, los catorce sitios y no solo tres.** El encargo nombraba `admin_instalacion.py:97` y `dependencias.py:147` y `:227`.
  El mismo `detail=str(error)` de un `ErrorDeBase` aparecía en `proteccion`, `sesion_web`, `cuentas`, `sesion` y
  `solicitudes`, así que se corrigió la causa en todos. Costo: la persona deja de ver los textos que explicaban qué hacer,
  como el de `BaseNoAdoptable`, y tiene que buscarlos en `silice.log`. Tres pruebas que fijaban el texto filtrado esperan ahora
  el mensaje fijo. `api/rutas/casos.py` se dejó como estaba porque sus 503 ya llevan mensajes fijos de `aplicacion/casos.py`.

### Lo que el lote no tocó y por qué

- **A2 en `asistente/privacidad.py` (`MARCAS_DE_SECRETO`, `contiene_secreto`).** El archivo está en `archivos_del_auditor`
  del experimento congelado (`asistente/experimento/protocolo.json`, RS-9). Cambiarlo rompe
  `test_experimento_congelado_vigente`. `contiene_secreto` sigue sin reconocer `AIza…` ni `x-goog-api-key`. Hay dos caminos:
  volver a congelar a propósito, cambiando `privacidad.py` para que use `formatos_de_clave.contiene`, o que el conector de
  Gemini filtre fuera de los archivos congelados. Decide Eugenio. `test_formatos_de_clave.py` nombra `privacidad.py` como la
  única excepción.
- **A3, completo.** Hay dos sitios donde corregirlo y los dos están congelados: `describir_partida` en
  `asistente/privacidad.py:152` y el valor por omisión `de_maprex=False` de `PartidaVista` en `asistente/catalogo.py:24`.
  Además, ningún código de producción construye hoy un `PartidaVista` ni un `CatalogoDeLaBase`, porque el catálogo del
  asistente aún no está conectado. `core/models` guarda el origen de la lista (`ListaPrecios.origen`) y no el de cada partida,
  así que no hay de dónde sacar una fuente fiable sin tocar `core/`. Lo que se recomienda es fallar cerrado: en modo nube, una
  partida de origen desconocido se trata como de MaPreX. Hay que hacerlo al conectar el catálogo para Gemini, o al volver a
  congelar. Decide Eugenio.

## Lo que queda para después y por qué

| ID | Por qué no entra ahora |
|---|---|
| A5 | Para leer el cuerpo después de autenticar hay que reordenar el tope de 20 MiB de `api/proteccion.py` respecto de las dependencias de cada ruta. Es un cambio de arquitectura del middleware, y el riesgo es MENOR porque el tope ya acota la lectura |
| A13 | Firmar los respaldos y contener sus rutas pide diseñar la clave de firma de la ficha (`operacion/respaldo.py`) y migrar los juegos que ya existen. Necesita su propia especificación |
| A7 | La enumeración ya está limitada por `SOLICITUDES_DE_CUENTA`: 5 por hora por equipo. Igualar las respuestas cambia el contrato de `/v1/solicitudes` y el texto que lee la persona |
| F9 | Para que `npm audit` bloquee hay que actualizar primero la cadena que trae `cross-spawn`. Es trabajo del front, aparte de este lote |
| N1 en `core/budget/valor_ganado.py` | `core/` no cambia sin expediente y sin el aval del tutor (NORMAS, `scripts/guardia_nucleo.py`) |

## Verificación del lote 16

- Pruebas nuevas y las de cada módulo tocado, con `-W error -n 4`: verdes. Las salidas literales están en el informe del
  lote.
- `uv run ruff check .`: «All checks passed!».
- `uv run mypy`: «Success: no issues found in 272 source files».
- Antes de cada commit se cruzó `git diff --name-only origin/main...HEAD` con `core/`, `SELLOS` y `archivos_del_auditor`.
  Resultado: «CHOQUES: ninguno».
