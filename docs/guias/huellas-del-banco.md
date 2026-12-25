# Cómo sacar la lista de huellas de un banco (para quien arma los bancos)

Esta guía es para Nicolaz, que arma en su equipo los dos bancos de evaluación: las cotizaciones (A) y los libros de
sentido (B). Por cada banco entrega una carpeta y **una lista de huellas**: un archivo de texto con una línea por
archivo. Con esa lista, Sílice comprueba al sellar que cada archivo es exactamente el que él entregó (paso 1 de
`docs/guias/peldano-3.md`).

No necesita el repositorio ni instalar nada: basta con la PowerShell que trae Windows.

## La orden

1. Abra **Windows PowerShell** (menú Inicio, escriba «PowerShell»).
2. Copie el bloque entero de abajo y cambie **solo** las dos primeras rutas: la carpeta del banco y dónde guardar la
   lista. Las dos rutas deben ser completas (empiezan por `C:\`), y la lista debe quedar **fuera** de la carpeta.
3. Péguelo en la ventana y pulse Intro. Al final dice cuántos archivos contó y dónde quedó la lista.

```powershell
& {
$carpeta = 'C:\Banco\cotizaciones'
$salida  = 'C:\Banco\huellas-cotizaciones.txt'
$ErrorActionPreference = 'Stop'
$raiz = (Get-Item -LiteralPath $carpeta).FullName.TrimEnd('\')
$destino = [IO.Path]::GetFullPath($salida)
if ($destino.StartsWith($raiz + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'La lista debe quedar FUERA de la carpeta.' }
$archivos = @(Get-ChildItem -LiteralPath $raiz -Recurse -File -Force)
if ($archivos.Count -eq 0) { throw 'La carpeta no tiene archivos.' }
$sobran = @($archivos | Where-Object { $_.Name -like '~$*' -or @('Thumbs.db','desktop.ini','.DS_Store') -contains $_.Name })
if ($sobran.Count) { throw ('Quite estos archivos y repita: ' + (($sobran | ForEach-Object { $_.FullName }) -join ', ')) }
$lineas = foreach ($f in $archivos) { (Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash.ToLower() + '  ' + $f.FullName.Substring($raiz.Length + 1).Replace('\', '/') }
[IO.File]::WriteAllText($destino, (($lineas -join [char]10) + [char]10), (New-Object Text.UTF8Encoding($false)))
'{0} archivos -> {1}' -f $archivos.Count, $destino
}
```

Para el segundo banco, repita con `$carpeta = 'C:\Banco\sentido'` y `$salida = 'C:\Banco\huellas-sentido.txt'`.

## Cuidados

- **Después de sacar la lista no abra ni vuelva a guardar ningún archivo del banco.** Abrir un libro en Excel y
  guardarlo, o cambiar los finales de línea de un `.txt`, cambia su huella, y la lista deja de valer.
- **No use `>` ni `Out-File` para guardar la lista.** En Windows PowerShell escriben el archivo en otra codificación
  (UTF-16) y Sílice no lo puede leer. La orden de arriba ya lo guarda bien (UTF-8 sin BOM, una línea por archivo).
- Si la orden dice «Quite estos archivos y repita», son archivos que crean Office o Windows (`~$…`, `Thumbs.db`,
  `desktop.ini`): bórrelos y repita. No son parte del banco.
- La orden cuenta también los archivos ocultos y los de subcarpetas, como lo hace Sílice al sellar.

## Lo que se entrega

Las dos carpetas y las dos listas, sin comprimir y sin abrir nada después de sacar las listas.

Probada el 2026-12-23 con Windows PowerShell 5.1 sobre una copia de los casos construidos del repositorio. El lector
de Sílice (`leer_huellas`, `scripts/medicion_ia/tanda.py`) aceptó la lista, y la huella de un archivo coincidió con la
de `sha256sum`.
