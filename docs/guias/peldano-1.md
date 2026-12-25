# Peldaño 1: probar Gemini con tres cotizaciones y un libro ficticios

**Para qué sirve.** Antes de la corrida oficial hay que comprobar que Google acepta la petición tal
como la arma Sílice y ver qué contesta, en las dos capacidades: **A**, la lectura de cotizaciones
(se envían **3 cotizaciones inventadas**), y **B**, la revisión de sentido de un presupuesto (se
envía **1 libro inventado**, `LIB-01`, en una o dos peticiones; solo cuando A terminó). Todo es del
banco de desarrollo: ninguna cotización ni libro de la empresa sale del equipo. Sílice escribe un
informe para Claude.

**No cuesta nada**: la clave es de un proyecto de Google **sin facturación** (capa gratuita).

**Tiempo:** unos 10 minutos la primera vez.

Todas las órdenes se escriben en **PowerShell**, abierto en la carpeta de Sílice (la que tiene el
archivo `README.md`). Copie cada orden tal cual.

---

## Paso 0. Preparar el equipo (una sola vez)

Abra PowerShell **normal** (no «como administrador») y entre a la carpeta con `cd`:

```powershell
cd C:\dev\TESIS\.worktrees\sf
uv sync --all-extras
```

Instala todo lo que Sílice necesita, incluido el componente que guarda la clave en el
Administrador de credenciales de Windows. **No use `uv sync --extra ia`**: deja solo lo de la IA y
quita paquetes que el programa también usa (el 2026-12-21 salió «No module named 'shapely'»).
Puede tardar unos minutos con la pantalla quieta: espere a que vuelva a aparecer `PS C:\dev\...>`.
Si más adelante una orden dice «Falta el componente que guarda la clave», repita esta.

## Paso 1. Crear la clave en Google AI Studio

1. Entre a <https://aistudio.google.com> con su cuenta de Google.
2. Busque **«Get API key»** (Obtener clave de API) y luego **«Create API key»** (Crear clave).
3. Cuando le pida un proyecto, cree uno **nuevo** solo para esto, por ejemplo
   `silice-tesis-gratis`. **No le active la facturación** ni le asocie una tarjeta.
4. En la lista de claves, la de ese proyecto debe decir **«Free»** (gratis) en el plan o nivel. Si
   dice otra cosa («Paid», «Tier 1»), no la use: avise a Claude.
5. Copie la clave. Empieza por `AIza` o por `AQ.`: las dos sirven.

> **La clave es como una contraseña.** No la pegue en un chat, un correo, un documento ni se la
> mande a Claude. Solo va en el paso 2.

Los nombres de los botones pueden cambiar un poco; lo importante es: proyecto nuevo y sin
facturación.

## Paso 2. Guardar la clave en el equipo

```powershell
uv run python -m scripts.medicion_ia.peldano_1 guardar-clave
```

- **Espere** a que aparezca «Pegue la clave de Google…» (tarda unos segundos). Recién entonces
  péguela desde el **menú de la ventana**: el icono de PowerShell arriba a la izquierda →
  **Editar** → **Pegar**. **No use Ctrl+V**: en esa pregunta llega la tecla y no la clave (el
  2026-12-21 llegó un solo carácter, U+0016). **No verá nada** al pegarla: es a propósito. Pulse
  **Enter**.
- Debe decir: «Clave guardada en el Administrador de credenciales de Windows como
  «tesis-gemini-gratis»».
- Si dice que «no tiene la forma de una clave de Google», cópiela otra vez desde AI Studio y repita
  la orden.
- Después copie cualquier otra cosa (una palabra de este documento, por ejemplo), para que la
  clave no se quede en el portapapeles.
- **Si la pegó por error fuera de la pregunta** (por ejemplo, directamente en PowerShell, que la
  guarda en su historial), no la use: bórrela en AI Studio (paso 6), cree otra y vuelva a empezar
  este paso.
- Si dice que el almacén de claves «no es el Administrador de credenciales de Windows», la clave no
  se guardó: avise a Claude.

La clave queda guardada en Windows (no en un archivo). Sílice nunca la muestra.

## Paso 3. Correr la prueba

```powershell
uv run python -m scripts.medicion_ia.peldano_1 correr --carpeta C:\SiliceCorridas\peldano-1f
```

- **Cada intento nuevo va en una carpeta nueva, que no exista todavía**, y la carpeta se crea sola. Ya están usadas
  `peldano-1` (el intento del 2026-12-21 con Hydrogen, que no respondió), `peldano-1b` (el del 400 por el esquema),
  `peldano-1c`, `peldano-1d` y `peldano-1e` (el del [turno 2 de B](../bitacora/2026-12-25-peldano-1e.md)): no las
  borre ni las reuse. El que sigue es `peldano-1f`; si ese también se usa, siga con `peldano-1g`.
  **Para reanudar un intento cortado, repita la orden con la misma carpeta**, no con una nueva.
  Tiene que estar **fuera** de la carpeta de la tesis: si elige una dentro, Sílice se niega y no envía nada.
- Tarda uno o dos minutos: entre un envío y otro espera 13 segundos, para respetar el límite de
  Google. Como mucho salen 5 peticiones: 3 de A y 2 de B.
- La primera vez arma el libro de B dentro de la carpeta (`banco-b`), y antes de enviar comprueba
  que es el del banco de desarrollo. Si dice «no es el del banco de desarrollo», no se envió nada:
  avise a Claude.
- Al final verá «Peldaño 1: completa.», una línea por cada cotización (`COT-001` a `COT-003`), una
  por cada turno de B (`LIB-01, turno 1` y, si el revisor lo pide, `turno 2`) y dónde quedó el
  informe (`informe.md`, dentro de esa carpeta).

## Paso 4. Si dice «EN PAUSA»

**No es un error.** Google pidió esperar, o ya salieron las 3 peticiones de esta vez. La misma
pantalla dice cuándo volver a intentar:

- «dentro de 2 minutos»: espere 2 minutos y repita **la misma orden** del paso 3;
- «mañana, después de las 4:00 a. m.»: se acabó el cupo del día; repita la misma orden mañana.
- **Si las líneas dicen «503 (UNAVAILABLE)… high demand»**, Google está saturado: **no repita a los
  2 minutos**. Espere al menos 30 minutos, o mejor hasta el día siguiente. Cada intento fallido se
  descuenta de las 20 peticiones del día y, a la segunda ronda fallida, la corrida se detiene y esa
  carpeta ya no envía más (pasó el 2026-12-21).

Al repetirla **no se reenvía** lo que ya contestó Google. Si aparece un aviso de que una petición
«quedó en vuelo», también es normal.

**Otros mensajes:**

| Si dice… | Qué hacer |
|---|---|
| «La corrida se detuvo» | No la repita. Avise a Claude: el informe dice qué rechazó Google. |
| «No hay una clave guardada» | Haga el paso 2. |
| «Hay otra corrida abierta en esta carpeta (corrida.lock)» | Cierre las otras ventanas de PowerShell. Si no hay ninguna corriendo, borre el archivo `corrida.lock` de esa carpeta (por ejemplo `C:\SiliceCorridas\peldano-1e\corrida.lock`) y repita la orden. |
| «ya tiene archivos que no son de esta prueba» | Elija una carpeta nueva, que no exista (por ejemplo `C:\SiliceCorridas\peldano-1f`). |
| «Falta el componente que guarda la clave» | Haga el paso 0 y repita la orden. |
| «Falla inesperada» | Copie todo el texto de la pantalla y páseselo a Claude (la clave sale tapada). |

## Paso 5. Avisar a Claude

Cuando diga «completa» (o si se detuvo), escriba a Claude:

> Terminé el peldaño 1. La carpeta es `C:\SiliceCorridas\peldano-1f` (o la que haya usado).

Claude lee el informe y las respuestas de esa carpeta, y decide lo que sigue. **No le mande la
clave.**

## Paso 6. Borrar la clave (solo al acabar la corrida oficial)

La misma clave sirve para la corrida oficial de enero: **no la borre ahora.** Cuando Claude le diga
que la corrida oficial terminó:

```powershell
uv run python -m scripts.medicion_ia.peldano_1 borrar-clave
```

Debe decir «Clave «tesis-gemini-gratis» borrada…». Después, en AI Studio, borre también la clave
(junto a la clave, el ícono de la papelera o «Delete»): así deja de servir aunque alguien la
tuviera.
