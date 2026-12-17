// Lo puro de «Revisión de sentido» (capacidad B, T8; ficha: docs/planes/2026-12-14-ficha-revisar-sentido.md): qué se le dice a la
// persona cuando no hay revisión o cuando terminó antes de tiempo, y a qué celda lleva un aviso. Sin red ni pantalla.
import type { AvisoDeSentido } from "../api/sentido";
import { DECIMAL } from "../indicadores/formatoEsVe";
import { parsearCelda } from "./celdas";
import type { CeldaRef } from "./hojaVisor";

// Lo que se dice cuando el motivo del servidor trae jerga que la persona no domina (S2 de la ficha).
export const MOTIVO_FIJO = "La revisión de sentido no está disponible en esta instalación. La auditoría por reglas sigue igual.";

// «IA», «modelo» y «D2» son palabras del equipo que construye Sílice (H5 de la capacidad A): se miden como palabra entera, para
// que «todavía» o «Sílice» no cuenten.
const JERGA = /\bIA\b|modelo|\bD2\b/i;

// El motivo sin disponibilidad, en lenguaje llano: el del servidor si no tiene jerga; si la tiene o viene vacío, la frase fija.
export function motivoParaLaPersona(motivo: string): string {
  const limpio = motivo.trim();
  return limpio === "" || JERGA.test(limpio) ? MOTIVO_FIJO : limpio;
}

const NORMAL = new Set(["terminar", "fin_del_modelo"]);

const ANTES_DE_TIEMPO: Record<string, string> = {
  tope_de_turnos: "se alcanzó el límite de pasos de la revisión",
  tope_de_llamadas: "se alcanzó el límite de consultas de la revisión",
  tope_de_costo: "se alcanzó el tope de costo de la revisión",
  tope_de_tiempo: "se acabó el tiempo de la revisión",
  rechazos_seguidos: "varios avisos seguidos no pasaron la validación",
  rehusado: "el servicio de revisión no quiso revisar este libro",
  limite_de_salida: "la respuesta de la revisión se cortó por su largo",
  cancelado: "la revisión se canceló",
  error_de_proveedor: "el servicio de revisión no respondió bien",
};

// Por qué terminó la revisión si no fue con normalidad; `null` si terminó bien. Un fin que la pantalla no conoce no se oculta.
export function finDeLaRevision(motivoFin: string): string | null {
  if (NORMAL.has(motivoFin)) return null;
  return `La revisión terminó antes de tiempo${ANTES_DE_TIEMPO[motivoFin] === undefined ? "" : `: ${ANTES_DE_TIEMPO[motivoFin]}`}.`;
}

// Cuántos avisos faltan por decidir y cuántos se marcaron como error (D4): la persona sabe dónde va sin contar a mano.
export function resumenDeDecisiones(pendientes: number, marcados: number): string {
  const quedan = pendientes === 0 ? "No queda ninguno por decidir" : pendientes === 1 ? "Queda 1 por decidir" : `Quedan ${pendientes} por decidir`;
  return `${quedan}. ${marcados === 1 ? "1 marcado" : `${marcados} marcados`} como error.`;
}

export function deAvisos(n: number): string {
  return `${n} ${n === 1 ? "aviso" : "avisos"}`;
}

// Lo que la API contó y no mostró (§3.8): no pasaron la validación, repetían otro aviso o pasaron el tope de avisos. Una frase,
// o `null` si no se descartó nada: la revisión nunca esconde en silencio lo que dejó fuera.
export function descartadosEnPalabras(rechazados: number, repetidos: number, descartados: number): string | null {
  const total = rechazados + repetidos + descartados;
  if (total === 0) return null;
  const partes = [
    rechazados > 0 ? `${rechazados} ${rechazados === 1 ? "no pasó" : "no pasaron"} la validación` : null,
    repetidos > 0 ? `${repetidos} ${repetidos === 1 ? "repetía" : "repetían"} otro` : null,
    descartados > 0 ? `${descartados} ${descartados === 1 ? "pasó" : "pasaron"} el tope` : null,
  ].filter((parte): parte is string => parte !== null);
  const dichas = partes.length > 1 ? `${partes.slice(0, -1).join(", ")} y ${partes[partes.length - 1]}` : partes[0];
  return `${total === 1 ? "No se muestra" : "No se muestran"} ${deAvisos(total)}: ${dichas}.`;
}

// La primera celda citada que es una celda de la hoja («APU-01!F12»); una referencia como «APU-01!Rendimiento» no se puede marcar.
export function celdaDelAviso(aviso: AvisoDeSentido): CeldaRef | null {
  for (const celda of aviso.celdas) {
    const destino = parsearCelda(celda.ref);
    if (destino) return destino;
  }
  return null;
}

// «Fila 12 de la hoja PRESUPUESTO» (D8): la fila del aviso es la del presupuesto y la hoja la trae la API. Sin hoja no se adivina
// de la celda citada, que puede ser de la hoja de su APU: se dice solo «Fila 12».
export function filaEnPalabras(aviso: AvisoDeSentido): string {
  const hoja = aviso.hoja?.trim() ?? "";
  return hoja === "" ? `Fila ${aviso.fila}` : `Fila ${aviso.fila} de la hoja ${hoja}`;
}

// La cota del costo («0.0125», con punto) en centésimas redondeadas HACIA ARRIBA («0.02»): es un máximo y no puede decir menos
// de lo que puede costar. Solo texto y BigInt, nunca float. Lo que no es un decimal se devuelve tal cual.
export function cotaEnCentesimas(exacto: string): string {
  const m = DECIMAL.exec(exacto.trim());
  if (!m || m[1] === "-") return exacto;
  const [, , entera, fraccion = ""] = m;
  const resto = fraccion.slice(2);
  const centesimas = BigInt(entera + (fraccion + "00").slice(0, 2)) + (/[1-9]/.test(resto) ? 1n : 0n);
  const texto = centesimas.toString().padStart(3, "0");
  return `${texto.slice(0, -2)}.${texto.slice(-2)}`;
}

const FUERA_DEL_EQUIPO = "otro servicio, fuera del equipo";

// A dónde iría el texto y cuántas partidas (E9). Si va fuera del equipo lo dice la disponibilidad (`fueraDelEquipo`), no una
// comparación con el texto del servidor; el destino del servidor se usa si es llano y, si trae jerga o viene vacío, se dice
// «otro servicio, fuera del equipo» (la misma regla que `motivoParaLaPersona`).
export function destinoEnPalabras(destino: string, partidas: number, fueraDelEquipo: boolean): string {
  const cuantas = `${partidas} ${partidas === 1 ? "partida" : "partidas"}`;
  if (!fueraDelEquipo) return `Esto es exactamente lo que se revisaría en este equipo, sin salir de él: ${cuantas}.`;
  const limpio = destino.trim();
  const llano = limpio === "" || JERGA.test(limpio) ? FUERA_DEL_EQUIPO : limpio;
  return `Esto es exactamente lo que se enviaría a ${llano}: ${cuantas}.`;
}

// La decisión que se le pide a la persona al ver lo que se enviaría (E2), y qué pasa si no hace nada.
export function decisionDeEnviar(fueraDelEquipo: boolean): string {
  return `Si está de acuerdo, pulse «Revisar el sentido»; si no, no pulse nada: ${
    fueraDelEquipo ? "el libro no sale del equipo" : "no se revisa nada"
  }.`;
}
