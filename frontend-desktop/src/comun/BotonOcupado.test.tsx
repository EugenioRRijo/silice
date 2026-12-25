import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createRef } from "react";
import { describe, expect, test, vi } from "vitest";
import { BotonOcupado } from "./BotonOcupado";

// Un botón que está enviando no se deshabilita (`disabled` lo saca del orden de tabulación y suelta el foco): queda a la vista,
// marcado con aria-disabled y su clic se ignora.
describe("BotonOcupado", () => {
  test("libre: no marca nada y el clic llega", async () => {
    const alPulsar = vi.fn();
    render(
      <BotonOcupado ocupado={false} onClick={alPulsar}>
        Enviar
      </BotonOcupado>,
    );
    const boton = screen.getByRole("button", { name: "Enviar" });
    expect(boton).not.toHaveAttribute("aria-disabled");
    await userEvent.click(boton);
    expect(alPulsar).toHaveBeenCalledTimes(1);
  });

  test("ocupado: aria-disabled=true, sin disabled, con el foco, y el clic se ignora", async () => {
    const alPulsar = vi.fn();
    render(
      <BotonOcupado ocupado onClick={alPulsar}>
        Enviar
      </BotonOcupado>,
    );
    const boton = screen.getByRole("button", { name: "Enviar" });
    expect(boton).toHaveAttribute("aria-disabled", "true");
    expect(boton).not.toBeDisabled();
    await userEvent.click(boton);
    expect(boton).toHaveFocus();
    expect(alPulsar).not.toHaveBeenCalled();
  });

  test("pasa la referencia al botón de Carbon", () => {
    const ref = createRef<HTMLButtonElement>();
    render(
      <BotonOcupado ocupado={false} ref={ref}>
        Enviar
      </BotonOcupado>,
    );
    expect(ref.current).toBe(screen.getByRole("button", { name: "Enviar" }));
  });
});
