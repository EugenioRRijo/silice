// Lectores pequeños de la frontera con la API (ADR 18, A5): cada uno valida un dato desconocido y dice DÓNDE falló.
import { describe, expect, test } from "vitest";
import { booleano, decimal, entero, lista, nulable, objeto, opcional, registro, texto, uno } from "./lectores";

function mensajeDe(fn: () => unknown): string {
  try {
    fn();
  } catch (e) {
    return (e as Error).message;
  }
  throw new Error("no lanzó");
}

describe("decimal", () => {
  test("devuelve el texto tal cual, sin convertirlo en número", () => {
    expect(objeto({ precio: decimal })({ precio: "12.50" })).toEqual({ precio: "12.50" });
    expect(decimal("-0.5")).toBe("-0.5");
    expect(decimal("12345678901234567890.123456789012345")).toBe("12345678901234567890.123456789012345");
  });

  test("rechaza un número JSON y los textos que no son un decimal de máquina, nombrando el campo", () => {
    const leer = objeto({ precio: decimal });
    expect(mensajeDe(() => leer({ precio: 12.5 }))).toContain("precio");
    for (const malo of ["1e3", "1_000", "+5", "1,5", ".5", "5.", "", " 5", "١٢", "Infinity", "NaN"]) {
      expect(mensajeDe(() => leer({ precio: malo })), malo).toContain("precio");
    }
  });
});

describe("rutas de error", () => {
  test("una lista nombra el índice y el campo que falló", () => {
    const leer = lista(objeto({ id: entero }));
    expect(leer([{ id: 1 }, { id: 2 }])).toEqual([{ id: 1 }, { id: 2 }]);
    expect(mensajeDe(() => leer([{ id: 1 }, { id: "2" }]))).toContain("[1].id");
  });

  test("anidar objetos y listas arma la ruta completa", () => {
    const leer = objeto({ observaciones: lista(objeto({ precio: decimal })) });
    expect(mensajeDe(() => leer({ observaciones: [{ precio: "1" }, { precio: "1" }, { precio: 3 }] }))).toContain(
      "observaciones[2].precio",
    );
  });

  test("un campo que falta se nombra; algo que no es objeto o lista también", () => {
    expect(mensajeDe(() => objeto({ faltante: texto })({}))).toContain("faltante");
    expect(() => objeto({ a: texto })(null)).toThrow();
    expect(() => objeto({ a: texto })([])).toThrow();
    expect(() => lista(texto)({})).toThrow();
  });
});

describe("combinadores", () => {
  test("los campos que el lector no declara se ignoran y no pasan al resultado", () => {
    expect(objeto({ a: texto })({ a: "x", nuevo: 1 })).toEqual({ a: "x" });
  });

  test("opcional acepta que falte (undefined) y nulable acepta null, pero no al revés", () => {
    const leer = objeto({ a: opcional(texto), b: nulable(texto) });
    expect(leer({ b: null })).toEqual({ a: undefined, b: null });
    expect(leer({ a: "x", b: "y" })).toEqual({ a: "x", b: "y" });
    expect(() => leer({ a: null, b: null })).toThrow();
    expect(() => leer({ a: "x" })).toThrow();
  });

  test("entero rechaza fraccionarios, NaN y textos; booleano solo true o false", () => {
    expect(entero(3)).toBe(3);
    for (const malo of [1.5, Number.NaN, "3", null]) expect(() => entero(malo)).toThrow();
    expect(booleano(false)).toBe(false);
    expect(() => booleano("true")).toThrow();
    expect(() => texto(3)).toThrow();
  });
});

describe("uno y registro", () => {
  test("uno acepta solo los valores declarados y el tipo queda acotado", () => {
    const lado = uno("compra", "cobro");
    expect(lado("cobro")).toBe("cobro");
    expect(mensajeDe(() => objeto({ lado })({ lado: "venta" }))).toContain("lado");
    expect(() => lado(1)).toThrow();
  });

  test("registro lee un diccionario de claves libres y nombra la clave que falló", () => {
    const leer = registro(entero);
    expect(leer({ CRITICO: 1, ERROR: 0 })).toEqual({ CRITICO: 1, ERROR: 0 });
    expect(mensajeDe(() => objeto({ por_severidad: leer })({ por_severidad: { CRITICO: "1" } }))).toContain(
      "por_severidad.CRITICO",
    );
    expect(() => leer([])).toThrow();
  });
});
