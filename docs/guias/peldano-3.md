# Peldaño 3: la corrida oficial con Gemini

**Para qué sirve.** Es la medición que va a la tesis. Sílice envía a Gemini las cotizaciones y los
libros **inventados** que armó Nicolaz (el banco de evaluación), guarda cada respuesta y, al final,
calcula las cifras. Ningún documento de la empresa sale del equipo.

**No cuesta nada**: se usa la misma clave **gratuita** del peldaño 1. Google deja enviar 20
peticiones por día, así que la corrida se reparte en varios días: **del 9 al 23 de enero**, una
orden por día.

**Tiempo:** unos 10 minutos el día del sello y unos 5 minutos cada día de la corrida.

Todas las órdenes se escriben en **PowerShell**, abierto en la carpeta de Sílice (la que tiene el
archivo `README.md`). Copie cada orden tal cual, en **una sola línea**.

---

## Paso 0. Preparar el equipo (una sola vez)

```powershell
uv sync --all-extras
```

La clave del peldaño 1 sigue guardada y sirve. Si la borró, guárdela otra vez (como en el paso 2
del peldaño 1):

```powershell
uv run python -m scripts.medicion_ia.peldano_3 guardar-clave
```

## Paso 1. Poner los bancos de Nicolaz en su sitio

Nicolaz le entrega **dos carpetas** (las cotizaciones y los libros de sentido) y **dos listas de
huellas** (un archivo de texto por carpeta, con una línea por archivo; cómo las saca él está en
[huellas-del-banco.md](huellas-del-banco.md)). Cópielas así:

- `C:\SiliceCorridas\bancos\cotizaciones` (la carpeta de cotizaciones, tal cual);
- `C:\SiliceCorridas\bancos\sentido` (la carpeta de los libros, tal cual);
- `C:\SiliceCorridas\bancos\huellas-cotizaciones.txt` y `C:\SiliceCorridas\bancos\huellas-sentido.txt`.

> **No abra los libros (`.xlsx`) con Excel** ni cambie nada dentro de esas carpetas. Excel deja un
> archivo escondido (`~$…`) y Sílice lo tomaría como un archivo de más. Las carpetas tampoco van
> dentro de la carpeta de la tesis ni de OneDrive.

## Paso 2. Sellar la tanda (una sola vez, antes del primer envío)

```powershell
uv run python -m scripts.medicion_ia.peldano_3 sellar --carpeta C:\SiliceCorridas\peldano-3 --banco-a C:\SiliceCorridas\bancos\cotizaciones --banco-b C:\SiliceCorridas\bancos\sentido --huellas-a C:\SiliceCorridas\bancos\huellas-cotizaciones.txt --huellas-b C:\SiliceCorridas\bancos\huellas-sentido.txt
```

- No envía nada a Google. Comprueba que cada archivo sea el que entregó Nicolaz y fija todo lo que
  la corrida usará (los bancos, las instrucciones al modelo, el programa).
- Debe decir «Tanda sellada…» y tres líneas: dos sellos (letras y números) y el commit. **Copie esas
  tres líneas y páseselas a Claude**: van al acta del sello.
- Claude le devuelve, del acta, los **dos sellos** (el de la lectura de cotizaciones y el de la
  revisión de sentido). Desde aquí, cada orden los lleva: en las órdenes de abajo, cambie
  `SELLO-A` y `SELLO-B` por ellos (bastan los primeros 16 caracteres de cada uno). Así Sílice
  comprueba que la carpeta tiene la tanda sellada y no otra.
- La carpeta `C:\SiliceCorridas\peldano-3` se crea sola. Tiene que estar **fuera** de la carpeta de
  la tesis y **fuera de OneDrive** (OneDrive sube sus archivos a internet).
- El sello se hace **una sola vez**: si lo repite, dice que «ya está sellada» y no cambia nada. Una
  carpeta que ya envió algo no se vuelve a sellar nunca.

## Paso 3. Ensayo sin enviar nada

```powershell
uv run python -m scripts.medicion_ia.peldano_3 estado --carpeta C:\SiliceCorridas\peldano-3 --sello-a SELLO-A --sello-b SELLO-B
```

Muestra cuántas peticiones hay, cuántas faltan, cuántas salieron en las últimas 24 horas y cuántos
días quedan hasta el 23 de enero. No muestra el contenido de ningún caso. Puede usarla cuando
quiera.

## Paso 4. Correr (una vez por día, del 9 al 23 de enero)

```powershell
uv run python -m scripts.medicion_ia.peldano_3 correr --carpeta C:\SiliceCorridas\peldano-3 --sello-a SELLO-A --sello-b SELLO-B
```

- Entre un envío y otro espera 13 segundos. Además, Sílice espera cada respuesta de Google hasta
  5 minutos en vez de cortarla: un día de 20 peticiones puede tardar media hora o más. No cierre la
  ventana mientras trabaja.
- Primero van las cotizaciones; cuando ya salieron todas, empiezan los libros de sentido.
- Al terminar escribe `progreso.md` en la carpeta y lo muestra en pantalla.

**Lo normal es que diga «EN PAUSA».** No es un error: ya salieron las 20 peticiones del día. La
pantalla dice **desde qué día y hora** puede volver a correr **la misma orden**. Al repetirla no se
reenvía nada de lo que ya contestó Google.

Si una petición tuvo una falla rápida de Google (por ejemplo, «sobrecargado» a los pocos segundos),
Sílice la repite **una vez por día**, con la misma orden, hasta el 23 de enero; las demás peticiones
siguen saliendo. **Siga corriendo la orden cada día aunque solo falten esas.** Si Google no la
contesta en ninguno de esos días, cuenta como fallida y el informe la dice aparte, como falla del
servicio de Google. Si la falla llegó con **90 segundos o más** (o Google no respondió en 300
segundos), **no se repite**: el producto la habría cortado a los 90 segundos, y cuenta como fallida
por el tope de tiempo. `progreso.md` dice cuántas hubo.

Si dice **«No hay conexión con Google desde este equipo»**, revise su internet y repita la orden. Eso
no cuenta como una falla de Google.

Si después del 23 de enero todavía faltan peticiones que nunca salieron, avise a Claude y siga
corriendo la orden cada día: salen igual, y el informe dice cuántas salieron después de esa fecha.

**No deje que el equipo se suspenda mientras corre la orden.** En Windows, en Configuración →
Sistema → Inicio/apagado y suspensión (o «Energía»), ponga «Suspender» en **Nunca** mientras dura la
corrida, con el cargador conectado. Tampoco cierre la ventana de PowerShell ni pulse Ctrl+C mientras
espera una respuesta. Si se apaga el equipo o se cierra la ventana a mitad de una petición, repita la
orden: Sílice guarda lo que ya había llegado y reenvía esa petición. No se sabe cuánto habría tardado
Google, así que `progreso.md` y el informe la cuentan como «reenviada tras quedar en vuelo» (un límite
de la medición). Si el equipo se **suspende**, Sílice sigue esperando al despertar y cuenta todo ese
tiempo: la petición puede quedar como fallida por el tope de tiempo, y **no se repite**.

**Use siempre la misma carpeta.** Las 20 peticiones por día son de la clave, no de la carpeta:
Sílice anota en el equipo cada carpeta que usó la clave y suma lo que salió de todas, así que otra
carpeta no da más cupo.

Cuando diga «la corrida está completa», siga con el paso 5.

## Paso 5. Medir (al final, una vez)

```powershell
uv run python -m scripts.medicion_ia.peldano_3 medir --carpeta C:\SiliceCorridas\peldano-3 --sello-a SELLO-A --sello-b SELLO-B
```

No envía nada a Google: calcula las cifras con las respuestas guardadas. Si dice que «un envío quedó a
medias», corra «correr» una vez más y repita esta orden. Escribe los resultados en
`C:\SiliceCorridas\peldano-3\salida\medicion-…` (cuatro archivos `.json` y un `informe.md`). El
informe dice cuántas lecturas de cotizaciones pasaron el tope de 90 s: cuentan como fallidas, igual
que en Sílice. Escriba a Claude:

> Terminé el peldaño 3. La carpeta es `C:\SiliceCorridas\peldano-3`.

**No le mande la clave.**

## Paso 6. Borrar la clave (solo cuando Claude lo diga)

```powershell
uv run python -m scripts.medicion_ia.peldano_3 borrar-clave
```

Después, en AI Studio, borre también la clave (el ícono de la papelera o «Delete»).

---

## Si dice…

| Si dice… | Qué hacer |
|---|---|
| «EN PAUSA» y «Vuelva a correr la misma orden desde el …» | Espere a ese día y hora y repita la orden del paso 4. |
| «Google pidió esperar un minuto» | Espere 2 minutos y repita la orden del paso 4. |
| «Google dice que se acabó el cupo del día» | Repita la orden mañana, después de las 4:00 a. m. |
| «… se repiten solas desde el …» | Corra la orden del paso 4 ese día, desde esa hora: esas peticiones salen solas. |
| «algo cambió desde el sello» | No siga. Avise a Claude con el mensaje completo (dice qué cambió). |
| «el sello de la … no es el del acta» o «no tiene la forma de un sello» | Revise que copió bien los dos sellos del acta. Si están bien, no siga y avise a Claude. |
| «Sílice tiene cambios sin commit» | No siga. Avise a Claude: el programa tiene cambios sin guardar. |
| «ya envió peticiones» (al sellar) | Esa carpeta ya se usó. Avise a Claude antes de sellar otra. |
| «están uno dentro del otro» (al sellar) | La carpeta de la corrida y las de Nicolaz van por separado: use `C:\SiliceCorridas\peldano-3`. |
| «respuestas que no son de esta tanda» | No siga. Avise a Claude. |
| «pasan del tope de … fichas por minuto» | No siga. Avise a Claude: hay un caso demasiado grande para la capa gratuita. |
| «la corrida se detuvo» | No la repita. Avise a Claude con el archivo `progreso.md`. (Una falla rápida de Google no la detiene; la clave o el formato de una petición, sí.) |
| «no tiene la huella que dio Nicolaz», «sobra» o «falta» (al sellar) | Copie otra vez las carpetas de Nicolaz sin abrirlas (paso 1) y repita el paso 2. Si sigue, avise a Claude. |
| «no trae la marca del banco de evaluación» | Avise a Claude: el banco no es el de evaluación. |
| «está dentro de OneDrive u otra nube» o «está dentro del repositorio» | Use `C:\SiliceCorridas\peldano-3`, como en las órdenes de arriba. |
| «ya tiene archivos que no son de esta prueba» | Use una carpeta nueva o vacía (por ejemplo `C:\SiliceCorridas\peldano-3b`) y selle otra vez. |
| «no hay una tanda sellada» | Haga el paso 2. |
| «la corrida no está completa» (al medir) | Siga con el paso 4 cada día hasta que diga «completa». |
| «Hay otra corrida abierta en esta carpeta (corrida.lock)» | Cierre las otras ventanas de PowerShell. Si no hay ninguna corriendo, borre `C:\SiliceCorridas\peldano-3\corrida.lock` y repita la orden. |
| «No hay una clave guardada» | Haga el paso 0 (guardar la clave). |
| «Falta el componente que guarda la clave» | Corra `uv sync --all-extras` y repita la orden. |
| «Falla inesperada» | Copie todo el texto de la pantalla y páseselo a Claude (la clave sale tapada). |
