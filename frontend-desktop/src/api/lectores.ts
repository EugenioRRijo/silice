// Lectores pequeños y combinables de la frontera con la API (ADR 18, A5). El contrato lo manda la API (`docs/api.json`);
// el front lo lee UNA vez, aquí, y lo que pasa es de un tipo conocido. Cada lector lanza un `Error` con la ruta del dato que
// falló («observaciones[2].precio»); `pedir(ruta, { leer })` lo vuelve `respuesta_invalida`. Los campos que un lector no
// declara se ignoran: la API puede crecer sin romper al front. Los montos son texto decimal con punto y NUNCA un `number`.

export type Lector<T> = (datos: unknown, ruta?: string) => T;

// La misma regla del decimal de máquina que escribe la API (`aplicacion/cifras.py`): dígitos ASCII, punto decimal, sin
// exponente, sin signo «+», sin separadores.
const DECIMAL_DE_MAQUINA = /^-?[0-9]+(\.[0-9]+)?$/;

function falla(ruta: string | undefined, esperado: string): Error {
  return new Error(`Se esperaba ${esperado} en ${ruta === undefined || ruta === "" ? "la respuesta" : ruta}.`);
}

export const texto: Lector<string> = (datos, ruta) => {
  if (typeof datos !== "string") throw falla(ruta, "un texto");
  return datos;
};

export const decimal: Lector<string> = (datos, ruta) => {
  if (typeof datos !== "string" || !DECIMAL_DE_MAQUINA.test(datos)) throw falla(ruta, "un decimal como texto");
  return datos;
};

export const entero: Lector<number> = (datos, ruta) => {
  if (typeof datos !== "number" || !Number.isSafeInteger(datos)) throw falla(ruta, "un entero");
  return datos;
};

export const booleano: Lector<boolean> = (datos, ruta) => {
  if (typeof datos !== "boolean") throw falla(ruta, "un booleano");
  return datos;
};

/** Un texto que es uno de los valores declarados (un `enum` de la API); el tipo queda acotado a ellos. */
export function uno<const V extends string>(...valores: readonly V[]): Lector<V> {
  return (datos, ruta) => {
    if (typeof datos !== "string" || !(valores as readonly string[]).includes(datos)) {
      throw falla(ruta, `uno de ${valores.join(", ")}`);
    }
    return datos as V;
  };
}

/** Acepta que el dato falte (`undefined`); un `null` no es «falta». */
export function opcional<T>(leer: Lector<T>): Lector<T | undefined> {
  return (datos, ruta) => (datos === undefined ? undefined : leer(datos, ruta));
}

/** Acepta `null`; que falte el campo sigue siendo un error. */
export function nulable<T>(leer: Lector<T>): Lector<T | null> {
  return (datos, ruta) => (datos === null ? null : leer(datos, ruta));
}

export function lista<T>(leer: Lector<T>): Lector<T[]> {
  return (datos, ruta) => {
    if (!Array.isArray(datos)) throw falla(ruta, "una lista");
    return datos.map((elemento: unknown, i) => leer(elemento, `${ruta ?? ""}[${i}]`));
  };
}

/** Lee solo los campos declarados; el tipo del resultado sale de ellos. */
export function objeto<T extends object>(campos: { [K in keyof T]-?: Lector<T[K]> }): Lector<T> {
  return (datos, ruta) => {
    if (typeof datos !== "object" || datos === null || Array.isArray(datos)) throw falla(ruta, "un objeto");
    const origen = datos as Record<string, unknown>;
    const leidos: Record<string, unknown> = {};
    for (const [nombre, leer] of Object.entries<Lector<unknown>>(campos)) {
      const valor = leer(origen[nombre], ruta ? `${ruta}.${nombre}` : nombre);
      if (valor !== undefined) leidos[nombre] = valor;
    }
    return leidos as T;
  };
}

/** Un diccionario de claves libres (por ejemplo, el conteo por severidad); cada valor se lee con `leer`. */
export function registro<T>(leer: Lector<T>): Lector<Record<string, T>> {
  return (datos, ruta) => {
    if (typeof datos !== "object" || datos === null || Array.isArray(datos)) throw falla(ruta, "un objeto");
    return Object.fromEntries(
      Object.entries(datos).map(([clave, valor]) => [clave, leer(valor, ruta ? `${ruta}.${clave}` : clave)]),
    );
  };
}
