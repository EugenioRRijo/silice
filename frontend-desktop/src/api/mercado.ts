// Las llamadas de `/v1/mercado/*` (estudio de mercado, plan de montar un presupuesto) con su lector en la frontera
// (ADR 18): el contrato lo manda la API (`docs/api.json`, `api/rutas/mercado.py`) y el front lo lee UNA vez, aquí. Una
// respuesta a la que le falta un campo, o con un monto que no es texto decimal, llega a la pantalla como
// `ErrorDeApi` de código `respuesta_invalida`, no como una pantalla rota. Los montos viajan como texto con punto y nunca
// se convierten en número; lo que la persona teclea se envía tal cual (lo interpreta `aplicacion/cifras.py`).
import { pedir } from "./cliente";
import { booleano, decimal, entero, lista, nulable, objeto, opcional, texto, uno } from "./lectores";
import type { Lector } from "./lectores";
import type { Moneda } from "../comun/monedas";

export type Lado = "compra" | "cobro";

// La cuenta de un precio que estaba en otra moneda: precio original, tasa del BCV con su fecha y resultado. La operación
// («×» o «÷») también la trae la API; la pantalla solo la presenta (`comun/LineaDeEquivalencia`).
export interface Equivalencia {
  precio_original: string;
  moneda_original: string;
  tasa: string;
  fecha_tasa: string;
  fuente_tasa: string;
  // «BCV, publicacion del dd/mm/aaaa»: lo que se muestra; `fuente_tasa` es la referencia interna del rastro.
  fuente_legible: string;
  convertido: string;
  moneda: string;
  operacion: string;
}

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

export interface ObjetivoDeMercado {
  codigo: string;
  precio: string;
  moneda: string;
  // (objetivo − precio unitario) / precio unitario, en % con una cifra decimal; null si la API no lo pudo comparar.
  margen: string | null;
  // La cuenta de un objetivo en otra moneda que la obra (null en la misma moneda o sin tasa de su día).
  equivalencia?: Equivalencia | null;
  // «sin tasa del BCV del dd/mm/aaaa» si estaba en otra moneda y no hay tasa de ese día.
  sin_tasa?: string | null;
}

export interface RespuestaObjetivos {
  objetivos: ObjetivoDeMercado[];
}

export interface Afectados {
  apus: string[];
}

export interface ObservacionAnotada {
  id: number;
}

export interface ObservacionAnulada {
  id: number;
  anulada_por: number;
}

export interface PrecioDeCompraUsado {
  lista: string;
  corte?: string | null;
  equivalencia?: Equivalencia | null;
}

export interface PrecioDeCobroUsado {
  codigo: string;
  precio: string;
  moneda: string;
}

// Lo que se envía (la persona lo tecleó: el servidor lo lee con `cifra_escrita`).
export interface CuerpoDeObservacion {
  lado: Lado;
  codigo: string;
  fuente_tipo: string;
  fuente: string;
  fecha: string;
  precio: string;
  // RF-230: la moneda del precio, Bs o USD aunque la carpeta tenga la otra (la API la cita convertida con la tasa del BCV
  // de su día). La API admite también `null` (la de la carpeta); la pantalla siempre envía la que eligió la persona.
  moneda: Moneda;
  nota: string;
}

export interface CuerpoDePrecioDeCompra {
  precio: string;
  observacion_id: number | null;
  declarar_en?: string;
}

export interface CuerpoDePrecioDeCobro {
  precio: string;
  observaciones: number[];
}

// --- Lectores -------------------------------------------------------------------------------------------------------

const equivalencia: Lector<Equivalencia> = objeto<Equivalencia>({
  precio_original: decimal,
  moneda_original: texto,
  tasa: decimal,
  fecha_tasa: texto,
  fuente_tasa: texto,
  fuente_legible: texto,
  convertido: decimal,
  moneda: texto,
  operacion: texto,
});

const estadisticas = objeto<Estadisticas>({
  n: entero,
  minimo: nulable(decimal),
  q1: nulable(decimal),
  mediana: nulable(decimal),
  promedio: nulable(decimal),
  maximo: nulable(decimal),
  ids: lista(entero),
  convertidas: entero,
  sin_tasa: entero,
  dias: entero,
});

const observacion = objeto<Observacion>({
  id: entero,
  fuente_tipo: texto,
  fuente: texto,
  fecha: texto,
  moneda: texto,
  precio: decimal,
  nota: texto,
  responsable: texto,
  cuenta: booleano,
  equivalencia: nulable(equivalencia),
  sin_tasa: nulable(texto),
});

const leerEstudio = objeto<Estudio>({
  lado: uno("compra", "cobro"),
  codigo: texto,
  moneda: texto,
  estadisticas,
  propuesta: objeto({ precio: nulable(decimal), razon: texto }),
  piso: nulable(decimal),
  precio_unitario: nulable(decimal),
  observaciones: lista(observacion),
});

const leerObjetivos = objeto<RespuestaObjetivos>({
  objetivos: lista(
    objeto<ObjetivoDeMercado>({
      codigo: texto,
      precio: decimal,
      moneda: texto,
      margen: nulable(decimal),
      equivalencia: opcional(nulable(equivalencia)),
      sin_tasa: opcional(nulable(texto)),
    }),
  ),
});

const leerAfectados = objeto<Afectados>({ apus: lista(texto) });
const leerAnotada = objeto<ObservacionAnotada>({ id: entero });
const leerAnulada = objeto<ObservacionAnulada>({ id: entero, anulada_por: entero });
const leerCompraUsada = objeto<PrecioDeCompraUsado>({
  lista: texto,
  corte: opcional(nulable(texto)),
  equivalencia: opcional(nulable(equivalencia)),
});
const leerCobroUsado = objeto<PrecioDeCobroUsado>({ codigo: texto, precio: decimal, moneda: texto });

// --- Rutas y llamadas -----------------------------------------------------------------------------------------------

export function rutaDelEstudio(lado: Lado, codigo: string, dias: string, proyecto: string | null): string {
  const consulta = new URLSearchParams({ dias });
  if (proyecto) consulta.set("proyecto", proyecto);
  return `/v1/mercado/${lado}/${encodeURIComponent(codigo)}?${consulta.toString()}`;
}

// `ruta` es la de `rutaDelEstudio`: la pantalla la usa también como clave de lo que ya leyó.
export function estudioDelLado(ruta: string, senal?: AbortSignal): Promise<Estudio> {
  return pedir(ruta, { senal, leer: leerEstudio });
}

export function anotarObservacion(cuerpo: CuerpoDeObservacion): Promise<ObservacionAnotada> {
  return pedir("/v1/mercado/observaciones", { metodo: "POST", cuerpo, leer: leerAnotada });
}

export function anularObservacion(id: number): Promise<ObservacionAnulada> {
  return pedir(`/v1/mercado/observaciones/${id}/anular`, { metodo: "POST", leer: leerAnulada });
}

export function afectadosDeCompra(codigo: string): Promise<Afectados> {
  return pedir(`/v1/mercado/compra/${encodeURIComponent(codigo)}/afectados`, { leer: leerAfectados });
}

// Dos rutas distintas en la API (`/compra/{codigo}/usar` y `/cobro/{codigo}/usar`) con dos respuestas distintas, escritas
// enteras para que la prueba de rutas del front (tests/unit/test_front_rutas_api.py) las reconozca.
export function usarPrecioDeCompra(codigo: string, cuerpo: CuerpoDePrecioDeCompra): Promise<PrecioDeCompraUsado> {
  return pedir(`/v1/mercado/compra/${encodeURIComponent(codigo)}/usar`, { metodo: "POST", cuerpo, leer: leerCompraUsada });
}

export function usarPrecioDeCobro(codigo: string, cuerpo: CuerpoDePrecioDeCobro): Promise<PrecioDeCobroUsado> {
  return pedir(`/v1/mercado/cobro/${encodeURIComponent(codigo)}/usar`, { metodo: "POST", cuerpo, leer: leerCobroUsado });
}

// `ruta` es una de las de `consultasDeObjetivos` (la Hoja pide por tandas: `partidas` y `pu` tienen largo máximo).
export function objetivosDeMercado(ruta: string): Promise<RespuestaObjetivos> {
  return pedir(ruta, { leer: leerObjetivos });
}
