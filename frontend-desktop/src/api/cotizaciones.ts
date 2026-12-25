// Las llamadas de `/v1/cotizaciones/*` (capacidad A, T9: leer una cotización con IA y decidir cada propuesta) con su lector
// en la frontera (ADR 18): el contrato lo manda la API (`docs/api.json`, `api/rutas/cotizaciones.py`) y el front lo lee UNA
// vez, aquí. Una respuesta a la que le falta un campo, o con un precio que no es texto decimal, llega a la pantalla como
// `ErrorDeApi` de código `respuesta_invalida`. Los precios viajan como texto con punto y nunca se convierten en número; lo
// que la persona teclea al aceptar se envía tal cual (lo interpreta `aplicacion/cifras.py`). Sin IA, la API responde 503 con
// la `categoria`: `categoriaSinLectura` la lee y la pantalla ofrece «Teclear la observación» (RNF-31).
import { ErrorDeApi, pedir } from "./cliente";
import { booleano, decimal, entero, lista, nulable, objeto, texto, uno } from "./lectores";
import type { Lector } from "./lectores";
import type { Moneda } from "../comun/monedas";

const CATEGORIAS = [
  "apagado",
  "no_autorizado",
  "sin_conexion",
  "tope_mensual",
  "clave_invalida",
  "otro",
  "tope_de_tiempo",
] as const;
export type CategoriaSinLectura = (typeof CATEGORIAS)[number];
export type FormatoLeido = "texto" | "pdf" | "png" | "jpeg";
export type EstadoDeLectura = "completa" | "incompleta" | "fallida" | "en_curso";
export type EstadoDePropuesta = "pendiente" | "aceptada" | "editada" | "rechazada";

export interface TopesDeLectura {
  bytes: number;
  paginas: number;
  caracteres: number;
  lineas: number;
}

// Quién leería la cotización y a dónde va el documento («este equipo» o el servicio), o por qué no se puede.
export interface CotizacionDisponible {
  disponible: boolean;
  categoria: CategoriaSinLectura | null;
  motivo: string;
  proveedor: string | null;
  modelo: string | null;
  envia_fuera_del_equipo: boolean | null;
  destino: string | null;
  formatos: FormatoLeido[];
  topes: TopesDeLectura;
}

export interface CitaLeida {
  fragmento: string; // la línea de la cotización donde está el precio, tal cual
  fragmento_moneda: string | null;
  fragmento_tasa: string | null;
}

export interface PropuestaLeida {
  id: string;
  estado: EstadoDePropuesta;
  insumo: string;
  unidad: string | null;
  precio: string; // decimal con punto
  moneda: Moneda;
  tasa_declarada: string | null; // Bs por USD, decimal con punto; solo un dato
  fecha: string | null;
  validez_dias: number | null;
  proveedor: string | null;
  iva_incluido: boolean | null;
  flete_aparte: boolean | null;
  condiciones: string | null;
  cita: CitaLeida;
  aviso_de_tasa: string | null; // la tasa declarada no es la del BCV de esa fecha (RF-228); nunca bloquea
}

// Una línea que rechazó el validador: no es una propuesta; se teclea. `precio` va tal como lo escribió el modelo.
export interface LineaRechazadaLeida {
  insumo: string | null;
  precio: string | null;
  fragmento: string | null;
  causa: string;
  motivo: string;
}

export interface IlegibleLeido {
  fragmento: string;
  motivo: string;
}

export interface LecturaDeCotizacion {
  sesion_id: number;
  estado: EstadoDeLectura;
  motivo: string | null;
  mensaje: string;
  propuestas: PropuestaLeida[];
  rechazos: LineaRechazadaLeida[];
  ilegibles: IlegibleLeido[];
  rechazo_de_la_lectura: { causa: string; motivo: string } | null;
  segundos: number | null;
}

// Lo que decide la persona al aceptar: el insumo de su carpeta y el precio, la moneda y la fecha (los propuestos o los suyos).
export interface CuerpoDeAceptacion {
  codigo: string;
  precio: string;
  moneda: Moneda;
  fecha: string;
  nota: string | null;
}

export interface PropuestaAceptada {
  observacion_id: number;
  estado: "aceptada" | "editada";
  aviso_de_tasa: string | null;
}

export interface PropuestaRechazada {
  estado: "rechazada";
}

export type EntradaDeLectura = { texto: string } | { archivo: File };

// --- Lectores -------------------------------------------------------------------------------------------------------

const categoria = uno(...CATEGORIAS);

const leerDisponible = objeto<CotizacionDisponible>({
  disponible: booleano,
  categoria: nulable(categoria),
  motivo: texto,
  proveedor: nulable(texto),
  modelo: nulable(texto),
  envia_fuera_del_equipo: nulable(booleano),
  destino: nulable(texto),
  formatos: lista(uno("texto", "pdf", "png", "jpeg")),
  topes: objeto<TopesDeLectura>({ bytes: entero, paginas: entero, caracteres: entero, lineas: entero }),
});

const propuesta: Lector<PropuestaLeida> = objeto<PropuestaLeida>({
  id: texto,
  estado: uno("pendiente", "aceptada", "editada", "rechazada"),
  insumo: texto,
  unidad: nulable(texto),
  precio: decimal,
  moneda: uno("Bs", "USD"),
  tasa_declarada: nulable(decimal),
  fecha: nulable(texto),
  validez_dias: nulable(entero),
  proveedor: nulable(texto),
  iva_incluido: nulable(booleano),
  flete_aparte: nulable(booleano),
  condiciones: nulable(texto),
  cita: objeto<CitaLeida>({ fragmento: texto, fragmento_moneda: nulable(texto), fragmento_tasa: nulable(texto) }),
  aviso_de_tasa: nulable(texto),
});

const leerLectura = objeto<LecturaDeCotizacion>({
  sesion_id: entero,
  estado: uno("completa", "incompleta", "fallida", "en_curso"),
  motivo: nulable(texto),
  mensaje: texto,
  propuestas: lista(propuesta),
  rechazos: lista(
    objeto<LineaRechazadaLeida>({
      insumo: nulable(texto),
      precio: nulable(texto),
      fragmento: nulable(texto),
      causa: texto,
      motivo: texto,
    }),
  ),
  ilegibles: lista(objeto<IlegibleLeido>({ fragmento: texto, motivo: texto })),
  rechazo_de_la_lectura: nulable(objeto({ causa: texto, motivo: texto })),
  segundos: nulable(entero),
});

const leerAceptada = objeto<PropuestaAceptada>({
  observacion_id: entero,
  estado: uno("aceptada", "editada"),
  aviso_de_tasa: nulable(texto),
});
const leerRechazada = objeto<PropuestaRechazada>({ estado: uno("rechazada") });
const leerSinLectura = objeto({ categoria });

// --- Rutas y llamadas -----------------------------------------------------------------------------------------------

export function disponibilidadDeLectura(): Promise<CotizacionDisponible> {
  return pedir("/v1/cotizaciones/lectura/disponible", { leer: leerDisponible });
}

// Uno solo: el texto pegado o el archivo (PDF, PNG o JPEG). La API mira el tipo real del archivo en sus bytes.
export function leerCotizacion(entrada: EntradaDeLectura): Promise<LecturaDeCotizacion> {
  const cuerpo = new FormData();
  if ("texto" in entrada) cuerpo.set("texto", entrada.texto);
  else cuerpo.set("archivo", entrada.archivo);
  return pedir("/v1/cotizaciones/lecturas", { metodo: "POST", cuerpo, leer: leerLectura });
}

export function lecturaDeCotizacion(sesionId: number): Promise<LecturaDeCotizacion> {
  return pedir(`/v1/cotizaciones/lecturas/${sesionId}`, { leer: leerLectura });
}

export function aceptarPropuesta(sesionId: number, propuestaId: string, cuerpo: CuerpoDeAceptacion): Promise<PropuestaAceptada> {
  return pedir(`/v1/cotizaciones/lecturas/${sesionId}/propuestas/${encodeURIComponent(propuestaId)}/aceptar`, {
    metodo: "POST",
    cuerpo,
    leer: leerAceptada,
  });
}

export function rechazarPropuesta(sesionId: number, propuestaId: string): Promise<PropuestaRechazada> {
  return pedir(`/v1/cotizaciones/lecturas/${sesionId}/propuestas/${encodeURIComponent(propuestaId)}/rechazar`, {
    metodo: "POST",
    leer: leerRechazada,
  });
}

// La categoría de un 503 de la lectura (sin IA, tope mensual o proveedor que no contestó); `null` en cualquier otro error.
export function categoriaSinLectura(error: unknown): CategoriaSinLectura | null {
  if (!(error instanceof ErrorDeApi) || error.estado !== 503) return null;
  try {
    return leerSinLectura(error.cuerpo).categoria;
  } catch {
    return null;
  }
}
