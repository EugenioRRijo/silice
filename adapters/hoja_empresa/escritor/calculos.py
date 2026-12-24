"""Calculador de fórmulas en `Decimal` para los valores guardados del libro devuelto.

XlsxWriter guarda cada fórmula con el valor que se le dé; ese valor tiene que ser el que daría Excel
(spec 1.5, F-D3: "valores guardados iguales a los de Silice"). Este módulo evalúa las fórmulas del
libro devuelto sobre el modelo en memoria (`hoja.LibroSalida`):

- las celdas sembradas (`fijo`) valen lo que calculó Silice: P.U., componentes de cada APU,
  cantidades y totales;
- el resto (descripciones por VLOOKUP, subtotales, montos, hojas derivadas) se calcula aquí, con la
  semántica de Excel para el subconjunto de funciones que usa la plantilla de la empresa.

Toda la aritmética es `Decimal` (NORMAS §2.3). Una función que el calculador no conoce lanza
`NoSoportado`; la celda toma entonces su valor guardado del libro recibido y queda anotada.

Semántica de Excel que se respeta: vacío = 0 en aritmética y "" en texto; comparación de textos sin
distinguir mayúsculas; números < textos < lógicos al comparar tipos distintos; errores que se
propagan (salvo en IFERROR/ISERROR); ROUND y ROUNDUP alejándose del cero; intersección implícita
cuando un rango se usa como escalar; `#NUM!` cuando un número sale del rango de Excel (desborde) y
`#VALUE!` cuando un texto pasa de 32 767 caracteres.

Defensas ante un libro hostil (revisión de seguridad 1.5). El libro viene de fuera y una fórmula
puede pedir un trabajo desmedido; ninguna defensa cambia el valor de una fórmula que termina:

- Los rangos se RECORREN solo hasta la última fila y columna usadas de la hoja destino: más allá
  todas las celdas están vacías, y lo que aportan se calcula sin visitarlas (COUNTIF cuenta las
  vacías de una vez). El rango conserva su tamaño nominal, porque la intersección implícita, INDEX,
  el número de columna de VLOOKUP y la forma de SUMPRODUCT dependen de él.
- Un presupuesto de celdas visitadas (`MAX_VISITAS`) y de tiempo (`MAX_SEGUNDOS`) por libro, y una
  profundidad máxima de referencias encadenadas (`MAX_PROFUNDIDAD`). Al pasarse, la fórmula se
  corta ENTERA (`NoSoportado`): la celda más externa toma su valor guardado del libro recibido y
  queda anotada, en vez de calcularse a medias con un número equivocado.
- Los números fuera del rango de Excel dan `#NUM!` (nunca se convierten a entero: `int()` de un
  `Decimal` de mil millones de cifras no termina) y los comodines de COUNTIF/SUMIF/MATCH/VLOOKUP se
  comparan sin expresiones regulares (un patrón como `*a*a*a*a*b` hacía retroceder sin fin).

Para que ningún módulo pase de mil líneas, el calculador vive en cuatro: `calculos_valores` (topes,
`Err`, `Rango` y conversiones), `calculos_sintaxis` (el analizador), `calculos_funciones` (las
funciones de hoja) y este, con el `Evaluador`, que sigue siendo la puerta: reexporta lo público.
"""

from __future__ import annotations

import math
import time
from collections.abc import Iterator
from decimal import Decimal

from adapters.hoja_empresa.escritor.calculos_funciones import _FUNCIONES, _PEREZOSAS
from adapters.hoja_empresa.escritor.calculos_sintaxis import _Analizador
from adapters.hoja_empresa.escritor.calculos_valores import (
    _CERO,
    _CIRC,
    _DIV0,
    _MAX_TEXTO,
    _MOTIVO_PROFUNDO,
    _NOMBRE,
    _NUM,
    _REF,
    _VALOR,
    MAX_PROFUNDIDAD,
    MAX_SEGUNDOS,
    MAX_VISITAS,
    Err,
    NoSoportado,
    Rango,
    _a_texto,
    _acotar,
    _comparar,
    _Corte,
    _Propaga,
    _texto_acotado,
    a_numero,
    texto_general,
)
from adapters.hoja_empresa.escritor.formulas import MAX_COL, MAX_FILA, Ref, analizar_ref
from adapters.hoja_empresa.escritor.hoja import NADA, LibroSalida

__all__ = [
    "MAX_PROFUNDIDAD",
    "MAX_SEGUNDOS",
    "MAX_VISITAS",
    "Err",
    "Evaluador",
    "NoSoportado",
    "a_numero",
    "texto_general",
]

# --- Evaluador -----------------------------------------------------------------------------------


def _clave_nombre(nombre: str) -> str:
    """''CONTROL DE GASTOS'!PRECIOS' y 'CONTROL DE GASTOS!PRECIOS' → la misma clave."""
    if "!" in nombre:
        hoja, _, local = nombre.rpartition("!")
        if hoja.startswith("'") and hoja.endswith("'"):
            hoja = hoja[1:-1].replace("''", "'")
        return f"{hoja}!{local}".upper()
    return nombre.upper()


class Evaluador:
    """Evalúa celdas del `LibroSalida` con memoria. `nombres`: nombre → texto ('=HOJA!$A$1')."""

    def __init__(self, libro: LibroSalida, nombres: dict[str, str]) -> None:
        self.libro = libro
        self.nombres = {_clave_nombre(k): v for k, v in nombres.items()}
        self._memo: dict[tuple[str, int, int], object] = {}
        self._curso: set[tuple[str, int, int]] = set()
        self._nombres_curso: set[str] = set()
        self._ast: dict[str, tuple] = {}
        self._ctx: list[tuple[str, int, int]] = []
        self.rota_blanca = False
        self.respaldos: list[tuple[str, int, int, str]] = []
        self._max: dict[str, tuple[int, int, int]] = {}
        # Presupuesto de todo el libro: `olvidar` no lo repone.
        self._visitas = 0
        self._inicio: float | None = None
        self._agotado: str | None = None

    def olvidar(self) -> None:
        self._memo.clear()
        self._max.clear()

    # -- celdas --

    def _gastar(self) -> None:
        """Cuenta una visita; al agotarse el presupuesto, corta la fórmula en curso.

        Solo corta si hay una fórmula en curso (`_ctx`): la celda más externa nunca lanza, toma su
        valor guardado. El reloj se mira cada 1 024 visitas para que medir no cueste.
        """
        self._visitas += 1
        if self._agotado is None:
            if self._inicio is None:
                self._inicio = time.monotonic()
            if self._visitas > MAX_VISITAS:
                self._agotado = (
                    f"se agotó el presupuesto de cálculo ({MAX_VISITAS:,} celdas visitadas)"
                ).replace(",", ".")
            elif not self._visitas & 0x3FF and time.monotonic() - self._inicio > MAX_SEGUNDOS:
                self._agotado = f"se agotó el tiempo de cálculo ({MAX_SEGUNDOS:g} s por libro)"
        if self._agotado is not None and self._ctx:
            raise _Corte(self._agotado)

    def _conservar(self, hoja: str, f: int, c: int, respaldo: object, motivo: str) -> object:
        self.respaldos.append((hoja, f, c, motivo))
        return respaldo

    def celda(self, hoja: str, f: int, c: int) -> object:
        clave = (hoja, f, c)
        self._gastar()
        if clave in self._memo:
            return self._memo[clave]
        h = self.libro.hojas.get(hoja)
        cel = h.celdas.get((f, c)) if h is not None else None
        if cel is None:
            return None
        if cel.fijo is not NADA:
            v = cel.fijo
        elif cel.formula:
            if clave in self._curso:
                return _CIRC
            if self._agotado is not None:  # solo llega aquí la celda más externa
                v = self._conservar(hoja, f, c, cel.respaldo, self._agotado)
            elif len(self._curso) >= MAX_PROFUNDIDAD:
                raise _Corte(_MOTIVO_PROFUNDO)  # hay celdas en curso: alguna la contiene
            else:
                self._curso.add(clave)
                try:
                    v = self.formula(cel.formula, hoja, f, c)
                except _Corte as exc:
                    if self._ctx:  # una fórmula contiene a esta: el corte sube entero
                        raise
                    v = self._conservar(hoja, f, c, cel.respaldo, str(exc))
                except RecursionError:
                    if self._ctx:
                        raise _Corte(_MOTIVO_PROFUNDO) from None
                    v = self._conservar(hoja, f, c, cel.respaldo, _MOTIVO_PROFUNDO)
                except NoSoportado as exc:
                    v = self._conservar(hoja, f, c, cel.respaldo, str(exc) or type(exc).__name__)
                except ArithmeticError:  # desborde de Decimal que escapó: Excel da #NUM!
                    v = _NUM
                finally:
                    self._curso.discard(clave)
        else:
            v = cel.valor
            if isinstance(v, int | float) and not isinstance(v, bool):
                v = Decimal(str(v))
        self._memo[clave] = v
        return v

    def formula(self, formula: str, hoja: str, f: int = 0, c: int = 0) -> object:
        """Valor escalar de una fórmula evaluada en la celda (hoja, f, c)."""
        ast = self._ast.get(formula)
        if ast is None:
            ast = _Analizador(formula).analizar()
            self._ast[formula] = ast
        self._ctx.append((hoja, f, c))
        try:
            try:
                v = self._ev(ast)
                v = self._escalar(v)
            except _Propaga as p:
                v = p.err
            except ArithmeticError:  # decimal.Overflow, InvalidOperation...: como Excel, #NUM!
                v = _NUM
        finally:
            self._ctx.pop()
        if v is None:
            return _CERO
        return v

    # -- núcleo --

    @property
    def _hoja(self) -> str:
        return self._ctx[-1][0]

    def _maximo(self, hoja: str) -> tuple[int, int]:
        """Última fila y columna usadas de la hoja, en memoria mientras no cambie su número de
        celdas: de ellas depende qué parte de cada rango se recorre (`_usado`), así que una celda
        añadida después de calcularlas no puede quedar fuera."""
        h = self.libro.hojas.get(hoja)
        if h is None:
            return 0, 0
        m = self._max.get(hoja)
        if m is None or m[0] != len(h.celdas):
            m = (len(h.celdas), h.max_fila, h.max_col)
            self._max[hoja] = m
        return m[1], m[2]

    def _usado(self, r: Rango) -> tuple[int, int]:
        """Filas y columnas del rango, desde su esquina, que caen dentro de lo usado de su hoja.

        Más allá todas las celdas están vacías: recorrer solo esto da el mismo resultado y acota el
        trabajo de `=COUNTIF(A1:XFC1000000;">0")` a lo que la hoja tiene.
        """
        mf, mc = self._maximo(r.hoja)
        return max(0, min(r.f2, mf) - r.f1 + 1), max(0, min(r.c2, mc) - r.c1 + 1)

    def _rango_de_ref(self, r: Ref) -> Rango | Err:
        if r.externa:
            return _REF
        if r.rota:
            return _REF
        hoja = r.hoja if r.hoja is not None else self._hoja
        if hoja not in self.libro.hojas:
            return _REF
        f2, c2 = r.f2, r.c2
        if f2 == MAX_FILA or c2 == MAX_COL:
            mf, mc = self._maximo(hoja)
            f2 = min(f2, max(mf, r.f1))
            c2 = min(c2, max(mc, r.c1))
        return Rango(hoja, r.f1, r.c1, f2, c2)

    def _nombre(self, nombre: str) -> object:
        """Valor de un nombre definido. Uno que se usa a sí mismo, directamente (`DSEM` =
        `=DSEM+1`) o por otro nombre, es una referencia circular, como la de las celdas."""
        local = f"{self._hoja}!{nombre}".upper()
        clave = local if self.nombres.get(local) else nombre.upper()
        texto = self.nombres.get(clave)
        if texto is None:
            return _NOMBRE
        texto = texto.lstrip("=")
        r = analizar_ref(texto)
        if isinstance(r, Ref):
            return self._rango_de_ref(r)
        if clave in self._nombres_curso:
            return _CIRC
        self._nombres_curso.add(clave)
        try:
            return self._ev(_Analizador("=" + texto).analizar())
        finally:
            self._nombres_curso.discard(clave)

    def _escalar(self, v: object) -> object:
        if isinstance(v, Rango):
            if v.filas == 1 and v.cols == 1:
                return self.celda(v.hoja, v.f1, v.c1)
            _, f, c = self._ctx[-1]
            if v.cols == 1 and v.f1 <= f <= v.f2:
                return self.celda(v.hoja, f, v.c1)
            if v.filas == 1 and v.c1 <= c <= v.c2:
                return self.celda(v.hoja, v.f1, c)
            return _VALOR
        return v

    def _val(self, nodo: tuple | None) -> object:
        """Evalúa y reduce a escalar; los errores se devuelven (no se propagan)."""
        if nodo is None:
            return None
        return self._escalar(self._ev(nodo))

    def _ev(self, nodo: tuple) -> object:
        tipo = nodo[0]
        if tipo == "n" or tipo == "s" or tipo == "b":
            return nodo[1]
        if tipo == "e":
            if nodo[1] == "#REF!" and self.rota_blanca:
                return None
            return Err(nodo[1])
        if tipo == "ref":
            r: Ref = nodo[1]
            if r.rota and self.rota_blanca:
                return None
            return self._rango_de_ref(r)
        if tipo == "nom":
            return self._nombre(nodo[1])
        if tipo == "u":
            v = self._val(nodo[2])
            if nodo[1] == "+":
                if isinstance(v, Err):
                    raise _Propaga(v)
                return v  # el + unario de Excel no convierte: =+A1 con texto da el texto
            return _acotar(-a_numero(v))
        if tipo == "pct":
            return _acotar(a_numero(self._val(nodo[1])) / 100)
        if tipo == "bin":
            return self._binario(nodo[1], self._val(nodo[2]), self._val(nodo[3]))
        if tipo == "f":
            v = self._funcion(nodo[1], nodo[2])
            if isinstance(v, Decimal):
                return _acotar(v)
            if isinstance(v, str):
                return _texto_acotado(v)
            return v
        raise NoSoportado(tipo)

    def _binario(self, op: str, a: object, b: object) -> object:
        if op == "&":
            ta, tb = _a_texto(a), _a_texto(b)
            if len(ta) + len(tb) > _MAX_TEXTO:
                raise _Propaga(_VALOR)
            return ta + tb
        if op in ("=", "<>", "<", ">", "<=", ">="):
            k = _comparar(a, b)
            return {
                "=": k == 0,
                "<>": k != 0,
                "<": k < 0,
                ">": k > 0,
                "<=": k <= 0,
                ">=": k >= 0,
            }[op]
        x, y = a_numero(a), a_numero(b)
        try:
            if op == "+":
                return _acotar(x + y)
            if op == "-":
                return _acotar(x - y)
            if op == "*":
                return _acotar(x * y)
            if op == "/":
                if y == 0:
                    raise _Propaga(_DIV0)
                return _acotar(x / y)
            if op == "^":
                if y == y.to_integral_value() and abs(y) < 1000:
                    return _acotar(x ** int(y))
                return _acotar(Decimal(str(math.pow(float(x), float(y)))))
        except (ArithmeticError, ValueError) as exc:  # Overflow, InvalidOperation, dominio de pow
            raise _Propaga(_NUM) from exc
        raise NoSoportado(op)

    # -- rangos --

    def _celdas(self, v: object) -> Iterator[object]:
        """Valores de un argumento: las celdas de un rango, o el escalar mismo.

        De un rango salen solo las celdas de la parte usada (`_usado`): las demás están vacías y
        ninguna función que llama a `_celdas` las cuenta (COUNTIF suma las vacías aparte).
        """
        if isinstance(v, Rango):
            nf, nc = self._usado(v)
            for f in range(v.f1, v.f1 + nf):
                for c in range(v.c1, v.c1 + nc):
                    yield self.celda(v.hoja, f, c)
        else:
            yield v

    # -- funciones --

    def _funcion(self, nombre: str, args: list[tuple | None]) -> object:
        """Llama a la función con sus argumentos. Con argumentos de menos (`=IF()`, `=MOD(1)`, que
        Excel no deja escribir pero un archivo puede traer) la función pide uno que no está: da
        `#VALUE!` en vez de tumbar la devolución entera con un `IndexError`."""
        perezosa = _PEREZOSAS.get(nombre)
        f = _FUNCIONES.get(nombre)
        if perezosa is None and f is None:
            raise NoSoportado(f"función {nombre}")
        try:
            if perezosa is not None:
                return perezosa(self, args)
            valores = [self._ev(a) if a is not None else None for a in args]
            return f(self, valores)
        except IndexError:
            raise _Propaga(_VALOR) from None
