import { unidadEscrita } from "../../comun/unidades";
import { formatoEsVe } from "../../indicadores/formatoEsVe";
import type { Similar } from "./cliente";

// Ficha de Componer, lote 2 (supuesto S1, aprobado por Eugenio el 2026-11-23). Eugenio: «no sabía qué datos colocar
// porque no domino el lenguaje de este tema». Cada campo con palabras del oficio dice qué es en una línea. Un ejemplo
// con cifra solo sale de una partida real del catálogo (las similares); si no hay, la línea explica sin cifra. Los
// ejemplos de texto (qué escribir) no llevan números.

export const AYUDA_DESCRIPCION = "Como en el pliego o el cómputo. Al escribirla, Sílice muestra abajo partidas parecidas del catálogo.";

// RF-168: la cabecera de una partida elegida de la lista no se edita desde aquí (el servidor tampoco deja guardarla con otra:
// 422). Esto es lo que se lee en el campo de solo lectura en lugar de su ayuda, para que se sepa por qué no responde.
export function ayudaDeLaCabeceraBloqueada(campo: "descripción" | "unidad"): string {
  return `Esta partida ya existe: su ${campo} no se cambia desde aquí. Si quiere otra, cambie el código.`;
}

// Lo que anuncia la región viva de la cabecera al elegir (o volver a) una partida existente: el campo pasa a solo lectura sin que
// nadie lo toque, y quien no ve la pantalla debe enterarse.
export const AVISO_CABECERA_BLOQUEADA = "La descripción y la unidad quedaron bloqueadas: la partida ya existe.";

export const AYUDA_CONDICIONES =
  "Obligatorio. Diga cómo se logra ese rendimiento; por ejemplo: «cuadrilla de un albañil y un ayudante, a poca altura y con el material a pie de obra».";

const QUE_ES_EL_RENDIMIENTO = "Cuánto de esta partida hace la cuadrilla en un día de trabajo";

// La ayuda del rendimiento: qué es, en la unidad de la partida, y el rendimiento real de la primera parecida que lo trae.
export function ayudaDelRendimiento(similares: readonly Similar[], unidad: string): string {
  const escrita = unidadEscrita(unidad.trim());
  const base = escrita === "" ? `${QUE_ES_EL_RENDIMIENTO}.` : `${QUE_ES_EL_RENDIMIENTO}, en ${escrita} por día.`;
  const parecida = similares.find((s) => s.rendimiento !== null && s.rendimiento.trim() !== "");
  if (parecida === undefined) return base;
  const suUnidad = unidadEscrita((parecida.unidad ?? "").trim());
  const rinde = `${formatoEsVe(parecida.rendimiento!)}${suUnidad === "" ? "" : ` ${suUnidad}`} por día`;
  return `${base} Por ejemplo, la partida parecida ${parecida.codigo} (${parecida.descripcion}) rinde ${rinde}.`;
}

// La ayuda de la columna «Consumo por unidad» de las tres tablas, en la unidad de la partida.
export function ayudaDelConsumo(unidad: string): string {
  const escrita = unidadEscrita(unidad.trim());
  const una = escrita === "" ? "una unidad" : `un ${escrita}`;
  return `En «Consumo por unidad» escriba cuánto de cada insumo entra en ${una} de la partida; por ejemplo, cuántos sacos de cemento lleva ${una}.`;
}
