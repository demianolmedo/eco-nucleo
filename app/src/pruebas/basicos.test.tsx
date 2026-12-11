import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it } from "vitest";
import { Aviso } from "../componentes/Aviso";
import { Boton } from "../componentes/Boton";
import { Cajon } from "../componentes/Cajon";
import { Campo } from "../componentes/Campo";
import { Interruptor } from "../componentes/Interruptor";
import { Pestanas } from "../componentes/Pestanas";

afterEach(cleanup);

describe("componentes base", () => {
  it("Interruptor es un switch con nombre y cambia", () => {
    function X() { const [v, set] = useState(false); return <Interruptor activo={v} alCambiar={set} nombre="Cambio automático" />; }
    render(<X />);
    const s = screen.getByRole("switch", { name: "Cambio automático" });
    expect(s).toHaveAttribute("aria-checked", "false");
    fireEvent.click(s);
    expect(s).toHaveAttribute("aria-checked", "true");
  });
  it("Pestanas siguen el patrón tablist con flechas", () => {
    function X() { const [a, set] = useState("uno"); return <Pestanas nombre="p" activa={a} alCambiar={set} pestanas={[{ id: "uno", texto: "Uno", contenido: "A" }, { id: "dos", texto: "Dos", contenido: "B" }]} />; }
    render(<X />);
    const uno = screen.getByRole("tab", { name: "Uno" });
    expect(uno).toHaveAttribute("aria-selected", "true");
    fireEvent.keyDown(uno, { key: "ArrowRight" });
    expect(screen.getByRole("tab", { name: "Dos" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tabpanel")).toHaveTextContent("B");
  });
  it("Cajon se cierra con Esc", () => {
    function X() { const [a, set] = useState(true); return <><Boton onClick={() => set(true)}>Abrir</Boton><Cajon abierto={a} alCerrar={() => set(false)} titulo="Ventas">x</Cajon></>; }
    render(<X />);
    expect(screen.getByRole("dialog", { name: "Ventas" })).toHaveAttribute("aria-hidden", "false");
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.getByRole("dialog", { hidden: true })).toHaveAttribute("aria-hidden", "true");
  });
  it("Campo muestra el error y marca aria-invalid", () => {
    render(<Campo etiqueta="Nombre" error="Escribe un nombre." />);
    expect(screen.getByLabelText("Nombre")).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByRole("alert")).toHaveTextContent("Escribe un nombre.");
  });
  it("Boton ocupado se bloquea; Aviso de error se anuncia", () => {
    render(<><Boton ocupado>Instalar</Boton><Aviso tipo="error">No hay conexión.</Aviso></>);
    expect(screen.getByRole("button", { name: "Instalar" })).toBeDisabled();
    expect(screen.getByRole("alert")).toHaveTextContent("No hay conexión.");
  });
});
