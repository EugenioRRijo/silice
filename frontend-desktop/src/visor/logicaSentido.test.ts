// Lo puro de «Revisión de sentido» (capacidad B, T8; ficha: docs/planes/2026-12-14-ficha-revisar-sentido.md): qué se le dice a
// la persona cuando no hay revisión o cuando terminó antes de tiempo, y a qué celda lleva un aviso. Sin red ni pantalla.
import { describe, expect, test } from "vitest";
import type { AvisoDeSentido } from "../api/sentido";
import {
  celdaDelAviso,
  cotaEnCentesimas,
  deAvisos,
  decisionDeEnviar,
  destinoEnPalabras,
  descartadosEnPalabras,
  filaEnPalabras,
  finDeLaRevision,
  MOTIVO_FIJO,
  motivoParaLaPersona,
  resumenDeDecisiones,
} from "./logicaSentido";

const aviso = (celdas: { ref: string; contenido: string }[]): AvisoDeSentido => ({
  id: "A1",
  codigo: "S2",
  tipo: "rendimiento_fuera_de_rango",
  tipo_texto: "Rendimiento fuera de rango",
  fila: 12,
  hoja: null,
  evidencia: "x",
  celdas,
  estado: "pendiente",
});

describe("motivoParaLaPersona", () => {
  test("un motivo llano del servidor se dice tal cual", () => {
    const motivo = "Ya se gastó este mes lo previsto para las revisiones automáticas; vuelva el mes que viene.";
    expect(motivoParaLaPersona(motivo)).toBe(motivo);
  });

  test("un motivo con «IA», «modelo» o «D2» se cambia por la frase fija, sin esas palabras", () => {
    for (const motivo of [
      "No hay un modelo local configurado.",
      "El asistente de IA está apagado.",
      "Nada de la empresa sale del equipo (D2 = «No»): solo corre en este equipo.",
      "Falta el MODELO.",
    ]) {
      expect(motivoParaLaPersona(motivo), motivo).toBe(MOTIVO_FIJO);
    }
    expect(MOTIVO_FIJO).not.toMatch(/\bIA\b|modelo|\bD2\b/i);
  });

  test("«todavía» y «Sílice» no son «IA»: las palabras se miden enteras", () => {
    const motivo = "La revisión todavía no está conectada; Sílice sigue con la auditoría por reglas.";
    expect(motivoParaLaPersona(motivo)).toBe(motivo);
  });

  test("un motivo vacío o de puros espacios también da la frase fija", () => {
    expect(motivoParaLaPersona("")).toBe(MOTIVO_FIJO);
    expect(motivoParaLaPersona("   ")).toBe(MOTIVO_FIJO);
  });
});

describe("finDeLaRevision", () => {
  test("terminar y fin_del_modelo son el fin normal: no se dice nada", () => {
    expect(finDeLaRevision("terminar")).toBeNull();
    expect(finDeLaRevision("fin_del_modelo")).toBeNull();
  });

  test("cada fin anticipado se dice en palabras de la persona, sin «IA» ni «modelo»", () => {
    for (const fin of [
      "tope_de_turnos",
      "tope_de_llamadas",
      "tope_de_costo",
      "rechazos_seguidos",
      "rehusado",
      "limite_de_salida",
      "cancelado",
      "error_de_proveedor",
      "tope_de_tiempo",
      "esperando_respuesta",
    ]) {
      const texto = finDeLaRevision(fin);
      expect(texto, fin).not.toBeNull();
      expect(texto, fin).not.toMatch(/\bIA\b|modelo/i);
    }
    expect(finDeLaRevision("tope_de_costo")).toContain("costo");
    expect(finDeLaRevision("tope_de_tiempo")).toContain("tiempo");
  });

  test("un fin que la pantalla no conoce no se oculta: sale la frase general", () => {
    const texto = finDeLaRevision("fin_nuevo_de_la_api");
    expect(texto).toContain("antes de tiempo");
    expect(texto).not.toContain("fin_nuevo_de_la_api");
  });
});

describe("deAvisos", () => {
  test("singular y plural", () => {
    expect(deAvisos(0)).toBe("0 avisos");
    expect(deAvisos(1)).toBe("1 aviso");
    expect(deAvisos(2)).toBe("2 avisos");
  });
});

describe("descartadosEnPalabras", () => {
  test("sin nada descartado no hay frase", () => {
    expect(descartadosEnPalabras(0, 0, 0)).toBeNull();
  });

  test("dice cuántos no se muestran y por qué, con singular y plural", () => {
    expect(descartadosEnPalabras(2, 1, 4)).toBe("No se muestran 7 avisos: 2 no pasaron la validación, 1 repetía otro y 4 pasaron el tope.");
    expect(descartadosEnPalabras(1, 0, 0)).toBe("No se muestra 1 aviso: 1 no pasó la validación.");
    expect(descartadosEnPalabras(0, 2, 1)).toBe("No se muestran 3 avisos: 2 repetían otro y 1 pasó el tope.");
  });
});

describe("resumenDeDecisiones", () => {
  test("dice cuántos quedan por decidir y cuántos se marcaron como error, con singular y plural", () => {
    expect(resumenDeDecisiones(3, 0)).toBe("Quedan 3 por decidir. 0 marcados como error.");
    expect(resumenDeDecisiones(2, 1)).toBe("Quedan 2 por decidir. 1 marcado como error.");
    expect(resumenDeDecisiones(1, 2)).toBe("Queda 1 por decidir. 2 marcados como error.");
    expect(resumenDeDecisiones(0, 2)).toBe("No queda ninguno por decidir. 2 marcados como error.");
    expect(resumenDeDecisiones(0, 0)).toBe("No queda ninguno por decidir. 0 marcados como error.");
  });
});

describe("celdaDelAviso", () => {
  test("lleva a la primera celda citada que es una celda de la hoja", () => {
    const destino = celdaDelAviso(aviso([{ ref: "APU-01!Rendimiento", contenido: "a" }, { ref: "APU-01!F12", contenido: "b" }]));
    expect(destino).toEqual({ hoja: "APU-01", fila0: 11, columna0: 5 });
  });

  test("sin celdas citadas, o con referencias que no son celdas, no hay a dónde ir", () => {
    expect(celdaDelAviso(aviso([]))).toBeNull();
    expect(celdaDelAviso(aviso([{ ref: "APU-01!Rendimiento", contenido: "a" }]))).toBeNull();
  });
});

describe("filaEnPalabras (D8)", () => {
  test("con la hoja de la fila dice «Fila N de la hoja X»", () => {
    expect(filaEnPalabras({ ...aviso([]), hoja: "PRESUPUESTO" })).toBe("Fila 12 de la hoja PRESUPUESTO");
  });

  test("sin la hoja dice solo «Fila N» (no la adivina de la celda citada, que puede ser de su APU)", () => {
    expect(filaEnPalabras(aviso([{ ref: "APU-01!F12", contenido: "0,004" }]))).toBe("Fila 12");
    expect(filaEnPalabras({ ...aviso([]), hoja: "   " })).toBe("Fila 12");
  });
});

describe("cotaEnCentesimas (RF-240)", () => {
  test("una cota se redondea HACIA ARRIBA a centésimas: nunca dice menos de lo que puede costar", () => {
    expect(cotaEnCentesimas("0.0125")).toBe("0.02");
    expect(cotaEnCentesimas("0.0100")).toBe("0.01");
    expect(cotaEnCentesimas("0.0001")).toBe("0.01");
    expect(cotaEnCentesimas("1.999")).toBe("2.00");
    expect(cotaEnCentesimas("1234.5")).toBe("1234.50");
    expect(cotaEnCentesimas("0")).toBe("0.00");
  });

  test("lo que no es un decimal con punto se devuelve tal cual", () => {
    expect(cotaEnCentesimas("abc")).toBe("abc");
  });
});

describe("destinoEnPalabras (E9)", () => {
  test("fuera del equipo dice el destino del servidor y cuántas partidas", () => {
    expect(destinoEnPalabras("otro servicio, fuera del equipo", 3, true)).toBe(
      "Esto es exactamente lo que se enviaría a otro servicio, fuera del equipo: 3 partidas.",
    );
    expect(destinoEnPalabras("otro servicio, fuera del equipo", 1, true)).toMatch(/: 1 partida\.$/);
  });

  test("un destino con jerga («IA», «modelo», «D2») o vacío se dice en lenguaje llano", () => {
    for (const destino of ["el modelo de Google", "la IA de Gemini", "D2", "  "]) {
      const frase = destinoEnPalabras(destino, 3, true);
      expect(frase).toBe("Esto es exactamente lo que se enviaría a otro servicio, fuera del equipo: 3 partidas.");
      expect(frase).not.toMatch(/\bIA\b|modelo|\bD2\b/i);
    }
  });

  test("en este equipo lo dice por el dato de la disponibilidad, no por comparar el texto", () => {
    expect(destinoEnPalabras("lo que diga el servidor", 2, false)).toBe(
      "Esto es exactamente lo que se revisaría en este equipo, sin salir de él: 2 partidas.",
    );
  });
});

describe("decisionDeEnviar (E2)", () => {
  test("fuera del equipo: pulsar si está de acuerdo; si no, el libro no sale", () => {
    expect(decisionDeEnviar(true)).toBe(
      "Si está de acuerdo, pulse «Revisar el sentido»; si no, no pulse nada: el libro no sale del equipo.",
    );
  });

  test("en este equipo: lo mismo, sin hablar de salir", () => {
    expect(decisionDeEnviar(false)).toBe(
      "Si está de acuerdo, pulse «Revisar el sentido»; si no, no pulse nada: no se revisa nada.",
    );
  });
});
