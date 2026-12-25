// Lógica pura de «Leer cotización» (capacidad A, T10; ficha en docs/planes/2026-12-13-ficha-leer-cotizacion.md). Sin React.
// Los textos que la pantalla le dice a la persona (por qué no hay lectura automática, qué unidad trae cada lado, a dónde va el
// documento) y el resaltado del precio dentro del fragmento citado. Ningún monto se calcula aquí: los precios llegan de la
// API como texto con punto y el resaltado solo compara texto (nunca pasa por Number).
import type { CategoriaSinLectura, CotizacionDisponible, FormatoLeido } from "../../api/cotizaciones";
import { monedaDe } from "../../comun/monedas";
import type { Moneda } from "../../comun/monedas";
import { plano } from "../../comun/normalizar";
import { unidadEscrita } from "../../comun/unidades";
import { leerCifra } from "../../indicadores/cifraEscrita";
import { DECIMAL, formatoEsVe } from "../../indicadores/formatoEsVe";

// --- Por qué no hay lectura automática ---------------------------------------------------------------------------------------

const TECLEAR = "Teclee la observación.";

// Una causa por categoría de la API (`CategoriaSinLectura`), dicha en llano, sin «IA», sin «modelo» y sin jerga del proyecto, y
// siempre con la salida: teclear. Con la decisión de la empresa de no enviar cotizaciones fuera del equipo, hoy sale
// «no_autorizado».
const SIN_LECTURA: Record<CategoriaSinLectura, string> = {
  apagado: "La lectura de cotizaciones está apagada en esta instalación; la enciende el administrador.",
  no_autorizado: "La empresa no autorizó enviar sus cotizaciones fuera de este equipo, y Sílice todavía no puede leerlas aquí.",
  sin_conexion: "No hay conexión con el servicio que lee las cotizaciones.",
  tope_mensual: "Se alcanzó el tope de gasto del mes para leer cotizaciones.",
  clave_invalida: "La clave del servicio que lee las cotizaciones no es válida; el administrador debe revisarla.",
  otro: "Sílice no puede leer cotizaciones por ahora.",
  tope_de_tiempo: "La lectura tardó más de lo permitido.",
};

export function textoSinLectura(categoria: CategoriaSinLectura | null): string {
  return `${SIN_LECTURA[categoria ?? "otro"]} ${TECLEAR}`;
}

// --- La unidad del insumo junto a la de la cotización (P11 del diseño) ---------------------------------------------------

export interface ExplicacionDeUnidades {
  texto: string;
  // Las dos unidades se conocen y no coinciden: el precio entra sin convertir (supuesto S2 de la ficha).
  advierte: boolean;
}

// «m2» y «m²», «Día» y «dia», «SACO» y «saco» son la misma unidad.
const mismaUnidad = (a: string, b: string): boolean => plano(unidadEscrita(a.trim().toLowerCase())) === plano(unidadEscrita(b.trim().toLowerCase()));

// Lo que se dice bajo el insumo de una línea. `insumo` es el elegido de la carpeta (`null` mientras no se elige). Conocer las
// dos unidades y que difieran es lo único que advierte: la API hoy no convierte (`aceptar_propuesta` no compara unidades).
export function explicacionDeUnidades(
  delaCotizacion: string | null,
  insumo: { unidad: string | null } | null,
): ExplicacionDeUnidades {
  const cotizada = delaCotizacion === null || delaCotizacion.trim() === "" ? null : delaCotizacion.trim();
  const dicha = (unidad: string) => `«${unidadEscrita(unidad)}»`;
  if (insumo === null) {
    return {
      texto:
        cotizada === null
          ? "La cotización no dice la unidad. Al elegir el insumo verá la suya."
          : `Unidad de la cotización: ${unidadEscrita(cotizada)}. Al elegir el insumo verá la suya.`,
      advierte: false,
    };
  }
  const propia = insumo.unidad === null || insumo.unidad.trim() === "" ? null : insumo.unidad.trim();
  if (cotizada === null && propia === null) return { texto: "Ni la cotización ni su insumo traen unidad.", advierte: false };
  if (cotizada === null && propia !== null) {
    return { texto: `La cotización no dice la unidad; su insumo se mide en ${dicha(propia)}.`, advierte: false };
  }
  if (cotizada !== null && propia === null) {
    return { texto: `Su insumo no tiene unidad en el catálogo; la cotización dice ${dicha(cotizada)}.`, advierte: false };
  }
  // Los dos nulos ya salieron arriba: aquí hay unidad de los dos lados.
  const [uno, otro] = [cotizada as string, propia as string];
  if (mismaUnidad(uno, otro)) {
    return { texto: `Unidad: ${unidadEscrita(otro)}, igual en la cotización y en su insumo.`, advierte: false };
  }
  return {
    texto: `La cotización dice ${dicha(uno)} y su insumo se mide en ${dicha(otro)}: el precio entra sin convertir. Revise antes de aceptar.`,
    advierte: true,
  };
}

// --- El precio resaltado dentro del fragmento -------------------------------------------------------------------------------

export interface Segmento {
  texto: string;
  resaltado: boolean;
}

// Un número dentro del fragmento: cifras con puntos o comas entre ellas. El punto o la coma que cierra la frase no cuenta.
const CANDIDATO = /\d[\d.,]*/g;
const ANGLO = /^\d{1,3}(?:,\d{3})+(?:\.\d+)?$/;

// El decimal de máquina («1250.5») que dice un número escrito en el fragmento, o `null`: primero la regla de la interfaz
// (coma decimal, punto de miles), luego la forma anglosajona inequívoca («1,250.00») y, por último, el punto decimal («7.5»).
function valorDelCandidato(texto: string): string | null {
  const escrita = leerCifra(texto);
  if ("valor" in escrita) return escrita.valor;
  if (ANGLO.test(texto)) return texto.replace(/,/g, "");
  return DECIMAL.test(texto) ? texto : null;
}

// «1250.00» y «1250» son el mismo valor: se quitan ceros a la izquierda y los decimales de relleno.
function canonico(decimal: string): string | null {
  const m = DECIMAL.exec(decimal.trim());
  if (!m) return null;
  const [, signo, entera, fraccion = ""] = m;
  const resto = fraccion.replace(/0+$/, "");
  return `${signo === "-" ? "-" : ""}${entera!.replace(/^0+(?=\d)/, "")}${resto === "" ? "" : `.${resto}`}`;
}

// El fragmento partido en tramos, con resaltado el número que vale `precio` (el decimal de la API). No convierte nada en
// número: compara texto ya normalizado. Sin coincidencia queda un solo tramo sin resaltar; un fragmento vacío, ninguno.
export function resaltarPrecio(fragmento: string, precio: string): Segmento[] {
  const buscado = canonico(precio);
  const segmentos: Segmento[] = [];
  let desde = 0;
  const agregar = (texto: string, resaltado: boolean) => {
    if (texto !== "") segmentos.push({ texto, resaltado });
  };
  for (const hallado of fragmento.matchAll(CANDIDATO)) {
    const numero = hallado[0].replace(/[.,]+$/, "");
    const valor = valorDelCandidato(numero);
    if (buscado === null || valor === null || canonico(valor) !== buscado) continue;
    agregar(fragmento.slice(desde, hallado.index), false);
    agregar(numero, true);
    desde = hallado.index + numero.length;
  }
  agregar(fragmento.slice(desde), false);
  return segmentos;
}

// --- La moneda que dice el texto de una línea ----------------------------------------------------------------------------------

const DICE_DOLARES = /\$|\busd\b|\bdolar(?:es)?\b/;
const DICE_BOLIVARES = /\bbs\b|\bbolivar(?:es)?\b/;

// La moneda que nombran los textos de una línea que Sílice no pudo usar (lo que escribió el precio y el fragmento citado), o
// `undefined`: sin ninguna moneda dicha, o con las dos (no se adivina). Para que el formulario de teclear arranque en la moneda
// de la cotización y no en una supuesta (supuesto S3, resuelto el 2026-12-13). Solo compara texto: no convierte nada.
export function monedaLeida(...textos: (string | null)[]): Moneda | undefined {
  const dicho = textos.map((t) => plano(t ?? "")).join(" ");
  const monedas = [DICE_DOLARES.test(dicho) ? "USD" : null, DICE_BOLIVARES.test(dicho) ? "Bs" : null].filter((m) => m !== null);
  return monedas.length === 1 ? monedaDe(monedas[0]) : undefined;
}

// --- Textos cortos -------------------------------------------------------------------------------------------------------

export function deLineas(n: number): string {
  if (n === 0) return "ninguna línea";
  return n === 1 ? "1 línea" : `${formatoEsVe(String(n))} líneas`;
}

// Antes de enviar: a dónde va el documento (RF-94 en su versión de cotizaciones).
export function textoDeLaEntrada(disponible: Pick<CotizacionDisponible, "destino" | "envia_fuera_del_equipo">): string {
  const { destino, envia_fuera_del_equipo: fuera } = disponible;
  if (fuera === true) return `La cotización se envía a ${destino ?? "un servicio externo"} y sale de este equipo.`;
  if (destino === null || destino === "este equipo") {
    return fuera === false ? "La cotización se lee en este equipo y no sale de él." : "La cotización se lee en este equipo.";
  }
  return `La cotización se lee en ${destino}.`;
}

const EXTENSIONES: Record<Exclude<FormatoLeido, "texto">, string[]> = {
  pdf: [".pdf"],
  png: [".png"],
  jpeg: [".jpg", ".jpeg"],
};

// Las extensiones que admite la zona de archivos: las de los formatos que la API dice leer (el texto va pegado, no es archivo).
export function extensionesDe(formatos: readonly FormatoLeido[]): string[] {
  return formatos.flatMap((f) => (f === "texto" ? [] : EXTENSIONES[f]));
}

const NOMBRE_DE_FORMATO: Record<Exclude<FormatoLeido, "texto">, string> = { pdf: "PDF", png: "PNG", jpeg: "JPEG" };

// «PDF», «PDF y PNG»… como se dicen los formatos de archivo que lee la API: «PDF, PNG o JPEG».
export function formatosEscritos(formatos: readonly FormatoLeido[]): string {
  const nombres = formatos.flatMap((f) => (f === "texto" ? [] : [NOMBRE_DE_FORMATO[f]]));
  if (nombres.length <= 1) return nombres.join("");
  return `${nombres.slice(0, -1).join(", ")} o ${nombres[nombres.length - 1]}`;
}
