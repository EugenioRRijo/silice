// Logica pura del «Estudio de mercado» (plan de montar un presupuesto, Tarea 15; diseno §5.1 y §10): los tipos del
// contrato de `api/rutas/mercado.py`, los textos que dependen de una cuenta, la ruta del estudio y el buscador de
// insumos. Sin React. Ningun monto se convierte en numero: llegan como texto con punto y se formatean al pintarlos
// (`formatoEsVe`), y lo que la persona teclea se envia tal cual (lo interpreta `aplicacion/cifras.py`).
import { pedir } from "../../api/cliente";
import type { Equivalencia } from "../../comun/LineaDeEquivalencia";
import type { GrupoDeResultados } from "../../comun/logicaBusqueda";
import { plano } from "../../comun/normalizar";
import { ORDEN_DE_SLOTS } from "../../comun/paletaGraficos";
import { compararDecimales } from "../../comun/TablaDensa";
import { unidadEscrita } from "../../comun/unidades";
import { formatoEsVe } from "../../indicadores/formatoEsVe";

export type Lado = "compra" | "cobro";

export interface Estadisticas {
  n: number;
  minimo: string | null;
  q1: string | null;
  mediana: string | null;
  promedio: string | null;
  maximo: string | null;
  ids: number[]; // las observaciones de las que salen las cifras
  convertidas: number; // de las que entran en las cifras, las que estaban en otra moneda (convertidas)
  sin_tasa: number; // observaciones en otra moneda sin tasa del BCV de su dia (no entran)
  dias: number;
}

export interface Observacion {
  id: number;
  fuente_tipo: string;
  fuente: string;
  fecha: string;
  moneda: string;
  precio: string;
  nota: string;
  responsable: string;
  cuenta: boolean; // entra en las cifras: esta en la moneda de la carpeta o se convirtio
  equivalencia: Equivalencia | null; // en otra moneda con tasa de su dia: la cuenta (precio y moneda siguen siendo los originales)
  sin_tasa: string | null; // «sin tasa del BCV del dd/mm/aaaa»: en otra moneda sin tasa de su dia, no entra
}

export interface Estudio {
  lado: Lado;
  codigo: string;
  moneda: string;
  estadisticas: Estadisticas;
  propuesta: { precio: string | null; razon: string };
  piso: string | null; // cobro: costo directo + administracion
  precio_unitario: string | null; // cobro: con utilidad, sin IVA
  observaciones: Observacion[];
}

// Los tipos de fuente de la API (`FuenteTipo`), en el orden del selector, con su nombre visible.
export const FUENTES: readonly (readonly [string, string])[] = [
  ["proveedor", "Proveedor"],
  ["competidor", "Competidor"],
  ["cotizacion", "Cotización"],
  ["maprex", "MaPreX"],
  ["compra", "Compra hecha"],
];

export function nombreDeFuente(tipo: string): string {
  return FUENTES.find(([valor]) => valor === tipo)?.[1] ?? tipo;
}

// La fuente que se propone al anotar: en compra, un proveedor; en cobro, un competidor.
export function fuenteInicial(lado: Lado): string {
  return lado === "compra" ? "proveedor" : "competidor";
}

export const DIAS_POR_OMISION = "90";

// La razon con que la API dice que el primer cuartil quedo por debajo del piso (`RAZON_POR_DEBAJO` de
// aplicacion/mercado.py, que compara los montos exactos). La pagina no recalcula la regla: reconoce la razon.
export const RAZON_POR_DEBAJO = "La competencia cobra menos que su costo: se propone su costo.";

// De 1 a 3.650 dias, entero, sin signos ni ceros a la izquierda (el limite de la API). Se compara como texto: un numero
// de dias no es un monto, pero asi la pagina no convierte nada.
export function normalizarDias(texto: string): string {
  return texto.replace(/\./g, "");
}

export function diasValidos(texto: string): boolean {
  if (!/^(?:[1-9][0-9]{0,3}|[1-3]\.[0-9]{3})$/.test(texto)) return false;
  const limpio = normalizarDias(texto);
  return limpio.length < 4 || limpio <= "3650";
}

export function rutaDelEstudio(lado: Lado, codigo: string, dias: string, proyecto: string | null): string {
  const consulta = new URLSearchParams({ dias });
  if (proyecto) consulta.set("proyecto", proyecto);
  return `/v1/mercado/${lado}/${encodeURIComponent(codigo)}?${consulta.toString()}`;
}

export function rutaDeAfectados(codigo: string): string {
  return `/v1/mercado/compra/${encodeURIComponent(codigo)}/afectados`;
}

// Dos rutas distintas en la API (`/compra/{codigo}/usar` y `/cobro/{codigo}/usar`), escritas enteras para que la prueba
// de rutas del front (tests/unit/test_front_rutas_api.py) las reconozca.
export function rutaDeUsar(lado: Lado, codigo: string): string {
  const cual = encodeURIComponent(codigo);
  return lado === "compra" ? `/v1/mercado/compra/${cual}/usar` : `/v1/mercado/cobro/${cual}/usar`;
}

export function rutaDeAnular(id: number): string {
  return `/v1/mercado/observaciones/${id}/anular`;
}

// El TextInput de Carbon no enlaza su mensaje de error con el campo (solo la ayuda, y solo sin error): con error, el
// campo se describe con el mensaje, como hace CampoConBusqueda. Sin error no se pasa nada (queda la ayuda de Carbon).
export function describirError(id: string, invalido: boolean): { "aria-describedby"?: string } {
  return invalido ? { "aria-describedby": `${id}-error-msg` } : {};
}

// «A», «A y B», «A, B y C».
export function enumeracion(elementos: readonly string[]): string {
  if (elementos.length <= 1) return elementos.join("");
  return `${elementos.slice(0, -1).join(", ")} y ${elementos[elementos.length - 1]}`;
}

// Lo que se dice antes de confirmar un precio de compra (D-MP2: antes muestra que APU se moveran).
export function textoDeAfectados(apus: readonly string[]): string {
  if (apus.length === 0) return "Ninguna partida del catálogo usa este insumo: no cambiará el precio de ninguna.";
  return `Cambiará el precio en ${enumeracion(apus)}.`;
}

export function deObservaciones(n: number): string {
  return n === 1 ? "de 1 observación" : `de ${formatoEsVe(String(n))} observaciones`;
}

// Las que no tienen tasa del BCV de su dia: se ven, no entran.
export function sinTasaDelDia(n: number): string {
  return n === 1
    ? "1 observación en otra moneda sin tasa del BCV de su día no entra en las cifras."
    : `${formatoEsVe(String(n))} observaciones en otra moneda sin tasa del BCV de su día no entran en las cifras.`;
}

// Las que estaban en otra moneda y entran convertidas (la linea de cada una esta en la tabla).
export function convertidasConLaTasa(n: number): string {
  return n === 1
    ? "1 de las observaciones estaba en otra moneda y se convirtió con la tasa del BCV de su día."
    : `${formatoEsVe(String(n))} de las observaciones estaban en otra moneda y se convirtieron con la tasa del BCV de su día.`;
}

// Hoy, como lo da el selector de fecha (AAAA-MM-DD), en la hora local de quien usa la pagina.
export function hoyIso(ahora: Date = new Date()): string {
  const dos = (v: number) => String(v).padStart(2, "0");
  return `${ahora.getFullYear()}-${dos(ahora.getMonth() + 1)}-${dos(ahora.getDate())}`;
}

// --- Insumos del catalogo -------------------------------------------------------------------------------------------
// No hay una busqueda de insumos en el servidor (la de T10 es de partidas): se pide una vez `GET /insumos` (la lista del
// catalogo de la carpeta, la misma del «Catálogo de partidas e insumos») y se filtra en el navegador con la misma regla
// de palabras sin tildes ni mayusculas. Sirve para catalogos de cientos de insumos; con miles conviene la ruta propia.

export interface InsumoDelCatalogo {
  codigo: string;
  descripcion: string;
  tipo: string;
  unidad: string | null;
  precio_vigente: string | null;
}

const TIPO_DE_INSUMO: Record<string, string> = {
  material: "material",
  equipo: "equipo",
  mano_obra: "mano de obra",
};

function abortado(): Error {
  const error = new Error("Búsqueda cancelada");
  error.name = "AbortError";
  return error;
}

export function gruposDeInsumos(
  insumos: readonly InsumoDelCatalogo[],
  q: string,
  limite: number,
): GrupoDeResultados<InsumoDelCatalogo>[] {
  const palabras = plano(q).split(/\s+/).filter(Boolean);
  const hallados = insumos.filter((i) => {
    const texto = plano(`${i.codigo} ${i.descripcion}`);
    return palabras.every((p) => texto.includes(p));
  });
  return [
    {
      rotulo: "Insumos del catálogo",
      hayMas: hallados.length > limite,
      opciones: hallados.slice(0, limite).map((i) => ({
        clave: `insumo:${i.codigo}`,
        principal: i.descripcion,
        secundaria: [i.codigo, ...(i.unidad ? [unidadEscrita(i.unidad)] : []), TIPO_DE_INSUMO[i.tipo] ?? i.tipo],
        valor: i,
      })),
    },
  ];
}

// La funcion `buscar` de CampoConBusqueda para los insumos. La lista se pide una vez por buscador; si falla, la
// siguiente busqueda la vuelve a pedir.
export function buscadorDeInsumos() {
  let lista: Promise<InsumoDelCatalogo[]> | null = null;
  return async (q: string, senal: AbortSignal, limite: number): Promise<GrupoDeResultados<InsumoDelCatalogo>[]> => {
    if (senal.aborted) throw abortado();
    const pedida = lista ?? pedir<InsumoDelCatalogo[]>("/insumos");
    lista = pedida;
    let insumos: InsumoDelCatalogo[];
    try {
      insumos = await pedida;
    } catch (error) {
      if (lista === pedida) lista = null;
      throw error;
    }
    if (senal.aborted) throw abortado();
    return gruposDeInsumos(insumos, q, limite);
  };
}

// La cotización de un precio la arma el núcleo como «proveedor, número, AAAA-MM-DD» (core/catalog/origen.py). Solo esa
// fecha final, la del sistema, se presenta en dd/mm/aaaa (prueba en vivo del 2026-11-18, hallazgo 8); el proveedor y el
// número son texto de la persona y quedan tal cual aunque tengan forma de fecha.
const FECHA_FINAL_DE_COTIZACION = /^(.+, )(\d{4})-(\d{2})-(\d{2})$/s;

export function cotizacionEsVe(texto: string): string {
  const m = FECHA_FINAL_DE_COTIZACION.exec(texto);
  return m ? `${m[1]}${m[4]}/${m[3]}/${m[2]}` : texto;
}


// --- Histórico de precios: la familia de un insumo y qué insumos se grafican --------------------------------------------
// El catálogo no trae una familia de material (solo el tipo: material, equipo o mano de obra), así que la familia sale de
// una regla simple y escrita: la primera palabra del nombre («Tubería PVC 4 pulg» y «Tuberia PVC 6 pulg» son de la familia
// Tubería; «Cemento Portland», de Cemento). Se agrupa sin tildes ni mayúsculas y se muestra con su primera mayúscula (con
// tilde si alguna de las grafías la trae). Un nombre sin palabra de dos letras o más cae en «Otros». Si el catálogo llega a
// traer una familia propia, solo cambia esta función.
export interface FamiliaDeInsumos {
  clave: string;
  nombre: string;
  insumos: string[];
}

const PALABRA = /\p{L}[\p{L}\p{M}]+/u;

const llevaTilde = (texto: string) => plano(texto) !== texto.toLowerCase();

export function familiaDelInsumo(descripcion: string): { clave: string; nombre: string } {
  const palabra = PALABRA.exec(descripcion)?.[0];
  if (palabra === undefined) return { clave: "otros", nombre: "Otros" };
  const minusculas = palabra.toLowerCase();
  return { clave: plano(palabra), nombre: minusculas.charAt(0).toUpperCase() + minusculas.slice(1) };
}

// Las familias de una lista de insumos, ordenadas por nombre; cada una con sus insumos en el orden en que llegan.
export function familiasDeInsumos(insumos: readonly string[]): FamiliaDeInsumos[] {
  const porClave = new Map<string, FamiliaDeInsumos>();
  for (const insumo of insumos) {
    const { clave, nombre } = familiaDelInsumo(insumo);
    const previa = porClave.get(clave);
    if (previa === undefined) {
      porClave.set(clave, { clave, nombre, insumos: [insumo] });
      continue;
    }
    previa.insumos.push(insumo);
    // Entre «Tuberia» y «Tubería» se muestra la que lleva tilde.
    if (!llevaTilde(previa.nombre) && llevaTilde(nombre)) previa.nombre = nombre;
  }
  return [...porClave.values()].sort((a, b) => a.nombre.localeCompare(b.nombre, "es"));
}

// Cuántos insumos caben a la vez en el gráfico: uno por cada tono de la paleta, que no se recicla.
export const MAXIMO_DE_INSUMOS = ORDEN_DE_SLOTS.length;

// Los insumos que se grafican cuando la persona no eligió: todos si caben en `tope`; si no, los `tope` de mayor variación
// (en valor absoluto, sube o baja, la mayor de sus cambios del período), que se muestran en el orden de `orden` (la lista
// completa del período). El empate lo decide ese orden. `fuera` son los que no entraron. Se compara el texto de la API, sin
// convertirlo en número.
export function insumosPorOmision(
  cambios: readonly { insumo: string; variacion: string }[],
  orden: readonly string[],
  tope: number = MAXIMO_DE_INSUMOS,
): { mostrados: string[]; fuera: string[] } {
  if (orden.length <= tope) return { mostrados: [...orden], fuera: [] };
  const mayor = new Map<string, string>();
  for (const { insumo, variacion } of cambios) {
    const absoluta = variacion.replace(/^-/, "");
    const previa = mayor.get(insumo);
    if (previa === undefined || compararDecimales(absoluta, previa) > 0) mayor.set(insumo, absoluta);
  }
  const clasificados = [...orden].sort((a, b) => compararDecimales(mayor.get(b) ?? "0", mayor.get(a) ?? "0") || orden.indexOf(a) - orden.indexOf(b));
  const quedan = new Set(clasificados.slice(0, tope));
  return { mostrados: orden.filter((n) => quedan.has(n)), fuera: orden.filter((n) => !quedan.has(n)) };
}

// Lo que muestra el histórico de precios con la familia y los insumos elegidos. `orden` es la lista completa del período
// (la identidad de cada insumo: de ahí sale su color); `elegidos` es nulo mientras la persona no eligió insumos uno a uno.
// Con una elección, se grafica esa (lo de otra familia se descarta); sin ella, todos los de la familia si caben en ocho, y si
// no, los ocho de mayor variación (`fuera` dice cuáles no entraron).
export interface VistaDelHistorico {
  presentes: string[]; // los insumos de los cambios que llegaron, en el orden de `orden`
  familias: FamiliaDeInsumos[];
  familiaActiva: string; // la clave de la familia elegida ("" = todas)
  enFamilia: string[]; // los insumos entre los que se puede elegir
  visibles: string[]; // los que se grafican
  fuera: string[]; // los de la familia que no caben por omisión
}

export function vistaDelHistorico(
  cambios: readonly { insumo: string; variacion: string }[],
  orden: readonly string[],
  familia: string,
  elegidos: readonly string[] | null,
): VistaDelHistorico {
  const hay = new Set(cambios.map((c) => c.insumo));
  const presentes = [...orden.filter((n) => hay.has(n)), ...[...hay].filter((n) => !orden.includes(n))];
  const familias = familiasDeInsumos(presentes);
  const familiaActiva = familias.some((f) => f.clave === familia) ? familia : "";
  const enFamilia = familiaActiva === "" ? presentes : (familias.find((f) => f.clave === familiaActiva)?.insumos ?? presentes);
  const propios = new Set((elegidos ?? []).filter((n) => enFamilia.includes(n)));
  if (propios.size > 0) return { presentes, familias, familiaActiva, enFamilia, visibles: enFamilia.filter((n) => propios.has(n)), fuera: [] };
  const { mostrados, fuera } = insumosPorOmision(
    cambios.filter((c) => enFamilia.includes(c.insumo)),
    enFamilia,
  );
  return { presentes, familias, familiaActiva, enFamilia, visibles: mostrados, fuera };
}
