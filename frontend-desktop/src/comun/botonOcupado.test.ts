import { describe, expect, test, vi } from "vitest";
import { botonOcupado } from "./botonOcupado";

// Un botón que está enviando no se deshabilita (`disabled` lo saca del orden de tabulación y suelta el foco): queda a la vista,
// marcado con aria-disabled y su clic se ignora.
describe("botonOcupado", () => {
  test("libre: no marca nada y el clic llega", () => {
    const alPulsar = vi.fn();
    const props = botonOcupado(false, alPulsar);
    expect(props["aria-disabled"]).toBeUndefined();
    props.onClick();
    expect(alPulsar).toHaveBeenCalledTimes(1);
  });

  test("ocupado: aria-disabled=true y el clic se ignora", () => {
    const alPulsar = vi.fn();
    const props = botonOcupado(true, alPulsar);
    expect(props["aria-disabled"]).toBe("true");
    props.onClick();
    expect(alPulsar).not.toHaveBeenCalled();
  });
});
