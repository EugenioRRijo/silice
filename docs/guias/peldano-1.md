# Peldaño 1: probar Gemini con tres cotizaciones ficticias

**Para qué sirve.** Antes de la corrida oficial hay que comprobar que Google acepta la petición tal
como la arma Sílice y ver qué contesta. Se envían **3 cotizaciones inventadas** del banco de
desarrollo (ninguna cotización de la empresa sale del equipo) y Sílice escribe un informe para
Claude.

**No cuesta nada**: la clave es de un proyecto de Google **sin facturación** (capa gratuita).

**Tiempo:** unos 10 minutos la primera vez.

Todas las órdenes se escriben en **PowerShell**, abierto en la carpeta de Sílice (la que tiene el
archivo `README.md`). Copie cada orden tal cual.

---

## Paso 1. Crear la clave en Google AI Studio

1. Entre a <https://aistudio.google.com> con su cuenta de Google.
2. Busque **«Get API key»** (Obtener clave de API) y luego **«Create API key»** (Crear clave).
3. Cuando le pida un proyecto, cree uno **nuevo** solo para esto, por ejemplo
   `silice-tesis-gratis`. **No le active la facturación** ni le asocie una tarjeta.
4. En la lista de claves, la de ese proyecto debe decir **«Free»** (gratis) en el plan o nivel. Si
   dice otra cosa («Paid», «Tier 1»), no la use: avise a Claude.
5. Copie la clave (empieza por `AIza`).

> **La clave es como una contraseña.** No la pegue en un chat, un correo, un documento ni se la
> mande a Claude. Solo va en el paso 2.

Los nombres de los botones pueden cambiar un poco; lo importante es: proyecto nuevo y sin
facturación.

## Paso 2. Guardar la clave en el equipo

```powershell
uv run python -m scripts.medicion_ia.peldano_1 guardar-clave
```

- Le pedirá la clave. Péguela con **clic derecho** o **Ctrl+V**. **No verá nada** en la pantalla
  al pegarla: es a propósito. Pulse **Enter**.
- Debe decir: «Clave guardada en el Administrador de credenciales de Windows como
  «tesis-gemini-gratis»».
- Si dice que «no tiene la forma de una clave de Google», cópiela otra vez desde AI Studio y repita
  la orden.

La clave queda guardada en Windows (no en un archivo). Sílice nunca la muestra.

## Paso 3. Correr la prueba

```powershell
uv run python -m scripts.medicion_ia.peldano_1 correr --carpeta C:\SiliceCorridas\peldano-1
```

- La carpeta `C:\SiliceCorridas\peldano-1` se crea sola. Tiene que estar **fuera** de la carpeta de
  la tesis: si elige una dentro, Sílice se niega y no envía nada.
- Tarda alrededor de un minuto: entre un envío y otro espera 13 segundos, para respetar el límite
  de Google.
- Al final verá «Peldaño 1: completa.», una línea por cada cotización y dónde quedó el informe
  (`informe.md`, dentro de esa carpeta).

## Paso 4. Si dice «EN PAUSA»

**No es un error.** Google pidió esperar, o ya salieron las 3 peticiones de esta vez. La misma
pantalla dice cuándo volver a intentar:

- «dentro de 2 minutos»: espere 2 minutos y repita **la misma orden** del paso 3;
- «mañana, después de las 4:00 a. m.»: se acabó el cupo del día; repita la misma orden mañana.

Al repetirla **no se reenvía** lo que ya contestó Google. Si aparece un aviso de que una petición
«quedó en vuelo», también es normal.

**Otros mensajes:**

| Si dice… | Qué hacer |
|---|---|
| «La corrida se detuvo» | No la repita. Avise a Claude: el informe dice qué rechazó Google. |
| «No hay una clave guardada» | Haga el paso 2. |
| «Hay otra corrida en …» (`corrida.lock`) | Cierre las otras ventanas de PowerShell. Si no hay ninguna corriendo, borre el archivo `C:\SiliceCorridas\peldano-1\corrida.lock` y repita la orden. |
| «Falla inesperada» | Copie todo el texto de la pantalla y páseselo a Claude (la clave sale tapada). |

## Paso 5. Avisar a Claude

Cuando diga «completa» (o si se detuvo), escriba a Claude:

> Terminé el peldaño 1. La carpeta es `C:\SiliceCorridas\peldano-1`.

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
