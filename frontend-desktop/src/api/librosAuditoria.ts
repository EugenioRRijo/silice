// `POST /v1/libros/auditoria` (la auditoría de un libro de Excel) con su lector en la frontera (ADR 18): el contrato lo manda
// la API (`docs/api.json`, `LibroAuditadoRespuesta` de `api/rutas/libros.py`) y el front lo lee UNA vez, aquí. Una respuesta
// a la que le falta un campo, o con un monto que no es texto decimal, llega a la pantalla como `ErrorDeApi` de código
// `respuesta_invalida`. Lo que el lector no declara no pasa (la API puede crecer sin romper al front). Los avisos «S» de
// la IA B no se mezclan con los hallazgos de las reglas: este lector no les reserva lugar (su forma la decide la Etapa 3).
import { pedir } from "./cliente";
import { booleano, decimal, entero, lista, nulable, objeto, opcional, registro, texto, uno } from "./lectores";
import type { CausaRaizRespuesta, HallazgoLibroRespuesta, IndicadorRespuesta } from "./tipos";

// Una alerta de precio (`alertas`). Los montos van como texto con punto; la pantalla solo los formatea.
export interface AlertaDePrecio {
  codigo: string;
  descripcion: string;
  // «sin fuente», «base de la empresa», «otra versión» o «USD-Bs» (`fusion/alertas.py`).
  tipo: string;
  moneda: string;
  precio: string;
  fecha: string;
  fuente: string;
  tasa?: string | null;
  precio_bs?: string | null;
  variacion?: string | null;
  mensaje: string;
}

export interface LibroAuditadoRespuesta {
  libro: { nombre: string; sha256: string };
  fecha_libro: string | null;
  fecha_devolucion: string | null;
  cumple: boolean;
  por_severidad: Record<string, number>;
  totales_libro: Record<string, string>;
  totales_silice: Record<string, string>;
  hallazgos: HallazgoLibroRespuesta[];
  // Campos aditivos: una API anterior no los trae (la 2.3b, V-16, RF-144 y la agrupación por causa raíz).
  indicadores?: IndicadorRespuesta[];
  // Números de las partidas con el costo directo incompleto (L4).
  partidas_con_omision?: number[];
  // Aviso cuando no se pudo guardar la auditoría en el historial.
  aviso_historial?: string | null;
  // Los hallazgos agrupados por causa raíz y las posiciones en `hallazgos` de los avisos de regla no aplicable (R2 y R7 sin
  // curva ni plan).
  causas?: CausaRaizRespuesta[];
  no_aplicables?: number[];
  // Alertas de precio (B2).
  alertas?: AlertaDePrecio[];
}

const hallazgo = objeto<HallazgoLibroRespuesta>({
  codigo: texto,
  severidad: texto,
  descripcion: texto,
  celda: texto,
  impacto: nulable(texto),
  accion: texto,
  nombre_regla: opcional(texto),
});

const indicador = objeto<IndicadorRespuesta>({
  clave: texto,
  titulo: texto,
  actual: decimal,
  meta: decimal,
  delta: decimal,
  delta_pct: nulable(decimal),
  sentido: uno("costo", "rendimiento", "exactitud"),
});

const causa = objeto<CausaRaizRespuesta>({
  codigo: texto,
  nombre_regla: opcional(texto),
  severidad: texto,
  descripcion: texto,
  ocurrencias: entero,
  indices: lista(entero),
  celdas: opcional(lista(texto)),
  observado: opcional(nulable(texto)),
  esperado: opcional(nulable(texto)),
});

const alerta = objeto<AlertaDePrecio>({
  codigo: texto,
  descripcion: texto,
  tipo: texto,
  moneda: texto,
  precio: decimal,
  fecha: texto,
  fuente: texto,
  tasa: opcional(nulable(decimal)),
  precio_bs: opcional(nulable(decimal)),
  variacion: opcional(nulable(decimal)),
  mensaje: texto,
});

const leerAuditoria = objeto<LibroAuditadoRespuesta>({
  libro: objeto({ nombre: texto, sha256: texto }),
  fecha_libro: nulable(texto),
  fecha_devolucion: nulable(texto),
  cumple: booleano,
  por_severidad: registro(entero),
  totales_libro: registro(decimal),
  totales_silice: registro(decimal),
  hallazgos: lista(hallazgo),
  indicadores: opcional(lista(indicador)),
  partidas_con_omision: opcional(lista(entero)),
  aviso_historial: opcional(nulable(texto)),
  causas: opcional(lista(causa)),
  no_aplicables: opcional(lista(entero)),
  alertas: opcional(lista(alerta)),
});

// `cuerpo` es el del libro (`cuerpoDeLibro`: el `.xlsx` y, si hay, la fecha de devolución).
export function auditarLibro(cuerpo: FormData, senal?: AbortSignal): Promise<LibroAuditadoRespuesta> {
  return pedir("/v1/libros/auditoria", { metodo: "POST", cuerpo, senal, leer: leerAuditoria });
}
