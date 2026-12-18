// Las llamadas de `/v1/libros/sentido/*` (capacidad B, T7 en la API y T8 aquí: «Revisión de sentido» de los APU de un libro)
// con su lector en la frontera (ADR 18): el contrato lo manda la API (`docs/api.json`, `api/rutas/libros_sentido.py`) y el
// front lo lee UNA vez, aquí. Una respuesta a la que le falta un campo, o con un código o un estado fuera de los declarados,
// llega a la pantalla como `ErrorDeApi` de código `respuesta_invalida`; lo que el lector no declara no pasa. El costo estimado
// viaja como texto con punto y nunca se convierte en número. Los textos de la evidencia (de la IA) y del contenido de cada
// celda (del libro) llegan como texto y la pantalla los pinta como texto (requisito H9). Los errores de la API (409 sin
// disponibilidad o aviso ya decidido, 422 por el tope de partidas o una clave en el libro, 503 por el tope del mes) llegan
// como `ErrorDeApi` con su `detalle`, que la pantalla muestra tal cual.
import { pedir } from "./cliente";
import { booleano, decimal, entero, lista, nulable, objeto, texto, uno } from "./lectores";

export type CodigoDeSentido = "S1" | "S2" | "S3" | "S4";
export type EstadoDeAviso = "pendiente" | "aceptada" | "rechazada";
// Lo que la persona decide: «Es un error» (aceptada) o «No lo es» (rechazada). «editada» no existe en B: no hay dato que corregir.
export type DecisionDeAviso = "aceptada" | "rechazada";

// Si se puede revisar el sentido; si no, por qué (`motivo`, vacío cuando sí se puede).
export interface SentidoDisponible {
  disponible: boolean;
  motivo: string;
  envia_fuera_del_equipo: boolean | null;
  permiso_empresa: boolean;
}

// Exactamente lo que se enviaría y la cota de su costo; no envía nada.
export interface VistaPreviaDeSentido {
  destino: string;
  texto: string;
  partidas: number;
  costo_estimado: string; // decimal con punto
  tope_revision: string; // lo más que puede costar la revisión entera, decimal con punto
}

// Una celda que el aviso cita, con el texto que vio el revisor: es contenido del LIBRO, no de la IA.
export interface CeldaCitada {
  ref: string; // «HOJA!REF»
  contenido: string;
}

export interface AvisoDeSentido {
  id: string;
  codigo: CodigoDeSentido;
  tipo: string;
  tipo_texto: string;
  fila: number;
  hoja: string | null; // la hoja de la fila (la del presupuesto), no la de la celda citada
  evidencia: string; // texto de la IA, no del libro
  celdas: CeldaCitada[];
  estado: EstadoDeAviso;
}

export interface RevisionDeSentido {
  sesion: number;
  revisor: string;
  motivo_fin: string;
  avisos: AvisoDeSentido[];
  rechazados: number;
  repetidos: number;
  descartados: number;
}

export interface AvisoDecidido {
  id: string;
  estado: DecisionDeAviso;
}

// --- Lectores -------------------------------------------------------------------------------------------------------

const leerDisponible = objeto<SentidoDisponible>({
  disponible: booleano,
  motivo: texto,
  envia_fuera_del_equipo: nulable(booleano),
  permiso_empresa: booleano,
});

const leerVistaPrevia = objeto<VistaPreviaDeSentido>({
  destino: texto,
  texto,
  partidas: entero,
  costo_estimado: decimal,
  tope_revision: decimal,
});

const leerRevision = objeto<RevisionDeSentido>({
  sesion: entero,
  revisor: texto,
  motivo_fin: texto,
  avisos: lista(
    objeto<AvisoDeSentido>({
      id: texto,
      codigo: uno("S1", "S2", "S3", "S4"),
      tipo: texto,
      tipo_texto: texto,
      fila: entero,
      hoja: nulable(texto),
      evidencia: texto,
      celdas: lista(objeto<CeldaCitada>({ ref: texto, contenido: texto })),
      estado: uno("pendiente", "aceptada", "rechazada"),
    }),
  ),
  rechazados: entero,
  repetidos: entero,
  descartados: entero,
});

const leerDecidido = objeto<AvisoDecidido>({ id: texto, estado: uno("aceptada", "rechazada") });

// --- Rutas y llamadas -----------------------------------------------------------------------------------------------

function cuerpoDelLibro(libro: File): FormData {
  const cuerpo = new FormData();
  cuerpo.set("libro", libro, libro.name);
  return cuerpo;
}

export function disponibilidadDeSentido(): Promise<SentidoDisponible> {
  return pedir("/v1/libros/sentido/disponible", { leer: leerDisponible });
}

export function vistaPreviaDeSentido(libro: File): Promise<VistaPreviaDeSentido> {
  return pedir("/v1/libros/sentido/vista-previa", { metodo: "POST", cuerpo: cuerpoDelLibro(libro), leer: leerVistaPrevia });
}

export function revisarSentido(libro: File): Promise<RevisionDeSentido> {
  return pedir("/v1/libros/sentido", { metodo: "POST", cuerpo: cuerpoDelLibro(libro), leer: leerRevision });
}

export function decidirAviso(sesion: number, avisoId: string, estado: DecisionDeAviso): Promise<AvisoDecidido> {
  return pedir(`/v1/libros/sentido/${sesion}/avisos/${encodeURIComponent(avisoId)}/decision`, {
    metodo: "POST",
    cuerpo: { estado },
    leer: leerDecidido,
  });
}
