"""Análisis sintáctico de las fórmulas del libro devuelto: de texto a árbol.

`_Analizador` recorre los tokens de `formulas.tokens` con la precedencia de operadores de Excel y
devuelve un árbol de tuplas que evalúa `calculos.Evaluador`. No calcula nada.
"""

from __future__ import annotations

from decimal import Decimal

from openpyxl.formula.tokenizer import Token

from adapters.hoja_empresa.escritor.calculos_valores import (
    _CERO,
    _MAX_EXPONENTE,
    NoSoportado,
)
from adapters.hoja_empresa.escritor.formulas import analizar_ref, tokens

_PRECEDENCIA = {
    "=": 1,
    "<>": 1,
    "<": 1,
    ">": 1,
    "<=": 1,
    ">=": 1,
    "&": 2,
    "+": 3,
    "-": 3,
    "*": 4,
    "/": 4,
    "^": 5,
}


class _Analizador:
    def __init__(self, formula: str) -> None:
        self.t = [x for x in tokens(formula) if x.type != Token.WSPACE]
        self.i = 0

    def _ver(self) -> Token | None:
        return self.t[self.i] if self.i < len(self.t) else None

    def _tomar(self) -> Token:
        t = self.t[self.i]
        self.i += 1
        return t

    def analizar(self) -> tuple:
        if not self.t:
            return ("n", _CERO)
        nodo = self._expr(0)
        if self.i != len(self.t):
            raise NoSoportado("sobran tokens")
        return nodo

    def _expr(self, minimo: int) -> tuple:
        izq = self._unario()
        while True:
            t = self._ver()
            if t is None or t.type != Token.OP_IN:
                return izq
            if t.value == ":":
                raise NoSoportado("operador de rango")
            p = _PRECEDENCIA.get(t.value)
            if p is None:
                raise NoSoportado(f"operador {t.value}")
            if p < minimo:
                return izq
            self._tomar()
            der = self._expr(p + 1)
            izq = ("bin", t.value, izq, der)

    def _unario(self) -> tuple:
        t = self._ver()
        if t is not None and t.type == Token.OP_PRE:
            self._tomar()
            return ("u", t.value, self._unario())
        x = self._primario()
        while (t := self._ver()) is not None and t.type == Token.OP_POST:
            self._tomar()
            x = ("pct", x)
        return x

    def _primario(self) -> tuple:
        t = self._tomar()
        if t.type == Token.OPERAND:
            if t.subtype == Token.NUMBER:
                n = Decimal(t.value)
                if n and n.adjusted() > _MAX_EXPONENTE:
                    return ("e", "#NUM!")  # Excel no admite 1E999 en una fórmula
                return ("n", n if not n or n.adjusted() >= -_MAX_EXPONENTE else _CERO)
            if t.subtype == Token.TEXT:
                return ("s", t.value[1:-1].replace('""', '"'))
            if t.subtype == Token.LOGICAL:
                return ("b", t.value.upper() == "TRUE")
            if t.subtype == Token.ERROR:
                return ("e", t.value.upper())
            if t.subtype == Token.RANGE:
                r = analizar_ref(t.value)
                if r is None:
                    raise NoSoportado(f"referencia {t.value}")
                if isinstance(r, str):
                    return ("nom", r)
                return ("ref", r)
            raise NoSoportado("operando")
        if t.type == Token.FUNC and t.subtype == Token.OPEN:
            nombre = t.value[:-1].upper()
            if nombre.startswith("_XLFN."):
                nombre = nombre[6:]
            args: list[tuple | None] = []
            if (s := self._ver()) is not None and s.type == Token.FUNC and s.subtype == Token.CLOSE:
                self._tomar()
                return ("f", nombre, args)
            while True:
                s = self._ver()
                if s is not None and (
                    (s.type == Token.SEP and s.subtype == Token.ARG)
                    or (s.type == Token.FUNC and s.subtype == Token.CLOSE)
                ):
                    args.append(None)
                else:
                    args.append(self._expr(0))
                s = self._tomar()
                if s.type == Token.FUNC and s.subtype == Token.CLOSE:
                    return ("f", nombre, args)
                if not (s.type == Token.SEP and s.subtype == Token.ARG):
                    raise NoSoportado("argumentos")
        if t.type == Token.PAREN and t.subtype == Token.OPEN:
            x = self._expr(0)
            c = self._tomar()
            if c.type != Token.PAREN:
                raise NoSoportado("paréntesis")
            return x
        raise NoSoportado(f"token {t.value}")
