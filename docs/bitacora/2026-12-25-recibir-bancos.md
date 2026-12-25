# 2026-12-25: la recepción de los bancos de evaluación

Rama `feature/recibir-bancos`. No usa datos reales, no abre la red y no toca `core/` ni los archivos congelados.

## 1. Lo que faltaba

Quien arma los bancos de evaluación entrega tres archivos, como pide la carta del 2026-12-12: `catalogos.xlsx`,
`banco_A.zip` y `banco_B.zip`, con las claves en hojas de Excel. `peldano_3 sellar` pide otra cosa: dos carpetas, cada una
con su índice, la verdad de cada caso en JSON y una lista de huellas. Nada convertía lo uno en lo otro, y a mano no se
podía: quien lo hiciera vería los casos, y nadie los ve antes del sello
([protocolo](../tesis/2026-11-29-protocolo-evaluacion-ia.md), §3.3).

Había otro riesgo. Un descuido de la clave contaría como un error del sistema, y después del sello ya no se puede
corregir. En A, cada línea se empareja por el nombre de su insumo: una errata en la clave da por fallada la línea entera.
En B, cada aviso se busca en la fila que dice la clave: con otra fila, el sistema queda como que no vio el error y como
que dio una falsa alarma.

## 2. Lo que hay ahora

`scripts/medicion_ia/recibir_bancos.py`, con el paquete `scripts/medicion_ia/entrega/`:

| Orden | Qué hace |
|---|---|
| `comprobar` | Dice de una vez todo lo que hay que corregir, los avisos y las tres huellas. No guarda nada |
| `preparar` | Exige además las tres huellas que llegaron por correo, deja los bancos como los pide `sellar` y escribe la orden del sello |

- **Lo que `comprobar` da por bueno se puede sellar.** Las dos órdenes arman los bancos y hacen con ellos el ensayo del
  peldaño 3: abrirlos con sus comprobaciones y armar cada petición, sin enviar nada.
- **No muestran ningún caso.** Dicen el archivo, la hoja, la fila, la columna y los conteos. Una falla del programa sale
  sin su mensaje, que podría citar lo que trae el banco, y los avisos de openpyxl y de pdfminer se callan.
- **Repetir la orden no cambia nada.** De los mismos tres archivos salen los mismos bytes, y la carpeta aparece entera o no
  aparece. Si ya tiene otros bancos, no se tocan.

El paso a paso está en la [guía del peldaño 3](../guias/peldano-3.md). Se borró `docs/guias/huellas-del-banco.md`: pedía
dos carpetas y dos listas de huellas, y la carta pide tres archivos y tres huellas.

## 3. Lo que decidió el orquestador

Se puede cambiar hasta el sello.

| Decisión | Por qué |
|---|---|
| Un **problema** impide preparar los bancos: lo que nadie podría leer, lo que no cuadra entre la clave y los archivos, y una foto que dice dónde se tomó, porque se envía a Google | Son cosas que quien armó el banco tiene que corregir en cualquier caso |
| Lo que el sistema no acepta y una persona sí puede leer (un PDF de seis páginas, por ejemplo) no es un problema: solo se cuenta | Es parte de lo que se mide. Pedir que lo cambien haría el examen más fácil |
| Un **aviso** no impide nada. Señala lo que parece un descuido: un insumo o un precio que no aparece en el texto de su cotización, una fecha distinta en una sola línea, menos casos de los que pide la carta | Quien armó el banco mira y decide. La herramienta no corrige ninguna clave |
| El insumo de la clave se busca en su cotización palabra por palabra, con la misma función de la métrica | Se avisa justo de lo que la métrica daría por fallado: «15x20» donde la cotización dice «15 x 20». Por un «Nº» en vez de «N°» no se avisa, porque para la métrica son iguales ([ensayo](2026-12-25-ensayo-en-miniatura.md), §3) |
| Una cifra se reconoce en todas sus lecturas: «1,250» vale por 1,25 y por 1250 | Cómo se escribe una cifra es lo que se examina, y el aviso no puede empujar a cambiarla |
| `--bases` es obligatoria: cada libro se compara con el libro sin errores del que salió, y se avisa si la clave nombra una partida que no cambió o calla una que sí | La clave pide el número de la fila de Excel, y es fácil escribir el de la partida. El ejemplo de la plantilla (fila 12, hoja «APU 12») invita a confundirlos |
| La comparación va fila por fila | Según la carta, una duplicada reescribe una partida que ya estaba: no se insertan filas |
| En el renglón del PRESUPUESTO vale la misma fórmula **o** el mismo valor; en la hoja del APU, el valor | El peso de una partida cambia con cualquier otra y su fórmula no. Excel, LibreOffice y Google Sheets escriben la misma fórmula de formas distintas |
| Una cifra entera con separador de miles, en el precio o en la tasa, da un aviso | Ver §4: «0,850» puede haber quedado como 850 |
| La verdad admite celdas vacías y líneas ilegibles | La carta pide dejar vacío lo que la cotización no dice. Lo correcto ante una línea ilegible es no proponer nada (protocolo, §3.4) |
| Un tipo de error que agregue quien siembra se cuenta en lo sembrado, en su propia fila del informe | Los cuatro tipos del catálogo son un mínimo (§4.3) y la detección es sobre todo lo sembrado (§4.5) |
| El formato del banco es texto, PDF o imagen; antes decía «png» | La carta admite fotos `.jpg`. Con «png» en el índice se sellaban y no se enviaban nunca: contaban como fallos de la IA |

**La carta y la herramienta.** La carta pide compartir «los dos .zip» el 8 de enero, y hace falta también
`catalogos.xlsx`: de él salen los tipos de error que se hayan agregado. Tiene que ser el mismo archivo cuya huella se
mandó, porque cada descarga de la hoja de Google tiene otra huella.

## 4. Lo que hace Google Sheets

Las plantillas están en Google Sheets, y los libros también pueden pasar por ahí. Se midió con tres hojas inventadas,
descargadas como `.xlsx`:

- **En la hoja de plantillas la coma separa los miles.** «12,50» y «1.250,00» quedan como texto y se leen bien. Pero
  «0,850» se guarda como 850 y «36,512» como 36512, que en la pantalla se sigue viendo «36,512». Ni la clave ni el texto de
  la cotización lo delatan. Lo que queda en el archivo es el formato de la celda, y con él se da el aviso. Se evita con un
  apóstrofo delante de la cifra, o poniendo la hoja en español de Venezuela (Archivo, Configuración).
- **Exporta `INDIRECT` como fórmula de matriz.** Así están escritos los renglones del PRESUPUESTO: antes de corregirlo,
  todas las partidas de un libro sin tocar salían distintas.
- **Exporta el error de una fórmula como un texto** («#REF!»): se habría leído como el nombre de un insumo.

## 5. Cómo se comprobó

- **Pruebas antes del código**, en `tests/unit/test_recibir_bancos.py`, `test_recibir_bancos_avisos.py` y
  `test_recibir_bancos_preparar.py`. La entrega de mentira la arma `tests/fixtures/entrega_de_nicolaz.py`, y una prueba la
  arma del tamaño que pide la carta (60 cotizaciones y 7 libros con 30 errores): no da ni un aviso.
- **Ninguna prueba deja pasar un valor.** La mesa de pruebas mira que la pantalla no diga nada de lo que traen los bancos.
- **Libros guardados por Excel y por LibreOffice.** Un libro base vuelto a guardar no da ninguna partida distinta, y con
  una partida cambiada en Excel solo sale esa.
- **Un ensayo de punta a punta con programas de verdad.** Una entrega inventada del tamaño que pide la carta: la plantilla
  llena y los libros sembrados en Excel, diez PDF exportados por Excel, diez fotos y los `.zip` de Windows. Se corrieron
  las órdenes de la guía en PowerShell, hasta sellar en una carpeta de prueba: 60 cotizaciones, 7 libros y 31 errores, y
  de los libros solo salieron distintas las partidas de la clave.

## 6. Dos límites de la comprobación de la conexión

Los dejó anotados la segunda revisión de la cadena (#261) y no estaban escritos en ningún sitio. Cuando una petición falla
antes de los 90 s y sin código, Sílice comprueba si la dirección de Google contesta desde el equipo.

- **Un corte de internet muy breve cuenta como una falla de Google.** Si la conexión vuelve antes de la comprobación, la
  dirección contesta y la falla se le anota al servicio. La petición se repite al día siguiente, como cualquier falla
  rápida.
- **Si la dirección de Google no contesta, nunca cuenta como falla.** La pantalla dice «No hay conexión con Google desde
  este equipo» aunque el problema sea de Google. La petición sigue por enviar, y mientras falte una la medición no se
  puede cerrar.
