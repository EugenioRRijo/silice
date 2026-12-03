import type { Equivalencia } from "../api/mercado";
import { centesimasEsVe, formatoEsVe } from "../indicadores/formatoEsVe";

// La equivalencia de un precio del corte que se convirtio de otra moneda con la tasa del BCV (Tarea D2): precio
// original, tasa con su fecha y resultado, en una linea que quien revise despues pueda reconstruir. Lo que llega de la
// API es texto exacto con punto decimal; aqui solo se formatea (coma decimal, punto de miles), nunca se calcula: la
// operacion («×» o «÷») tambien la trae la API.
// (El tipo `Equivalencia` es el del contrato: vive en `api/mercado.ts`.)

// «31,50 USD × 36,50 Bs/USD (BCV, publicación del 20/10/2026) = 1.149,75 Bs». El resultado se lee en centésimas; el exacto va en el
// `title` de `LineaDeEquivalencia`.
export function textoDeEquivalencia(e: Equivalencia): string {
  return (
    `${formatoEsVe(e.precio_original)} ${e.moneda_original} ${e.operacion} ${formatoEsVe(e.tasa)} Bs/USD ` +
    `(${e.fuente_legible}) = ${centesimasEsVe(e.convertido)} ${e.moneda}`
  );
}

// Para las lineas de estado, que son texto: la linea y el resultado exacto aparte (la centesima redondea).
export function textoDeEquivalenciaExacta(e: Equivalencia): string {
  const exacto = `${formatoEsVe(e.convertido)} ${e.moneda}`;
  // Si la centesima ya es el exacto, no se repite.
  return textoDeEquivalencia(e).endsWith(`= ${exacto}`)
    ? textoDeEquivalencia(e)
    : `${textoDeEquivalencia(e)}. Resultado exacto: ${exacto}.`;
}

export function LineaDeEquivalencia({ equivalencia }: { equivalencia: Equivalencia }) {
  const exacto = `Resultado exacto: ${formatoEsVe(equivalencia.convertido)} ${equivalencia.moneda}. Fuente de la tasa: ${equivalencia.fuente_legible}.`;
  return (
    <span className="silice-cifra" title={exacto}>
      {textoDeEquivalencia(equivalencia)}
    </span>
  );
}
