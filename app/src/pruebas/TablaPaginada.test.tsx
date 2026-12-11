import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { crearCliente, transporteDoble } from "../api/cliente";
import { nombreVisible } from "../api/doble";
import type { Aprobacion } from "../api/esquemas";
import { TablaPaginada, type Columna } from "../componentes/TablaPaginada";

const cliente = crearCliente(transporteDoble());
const columnas: Columna<Aprobacion>[] = [
  { id: "n", titulo: "Pedido", celda: (r) => r.id, primero: "desc", principal: true },
  { id: "agente", titulo: "Agente", celda: (r) => nombreVisible(r.agente) },
  { id: "quiere", titulo: "Quiere", ordena: false, celda: (r) => r.quiere },
  { id: "cuando", titulo: "Cuándo", der: true, primero: "desc", celda: (r) => r.cuando },
];
const filtros = [{ id: "estado", tipo: "chips" as const, titulo: "Estado", contar: true, opciones: [{ valor: "pendiente", texto: "Pendientes" }, { valor: "aprobada", texto: "Aprobadas" }] }];
function Tabla() {
  return <TablaPaginada<Aprobacion> titulo="Pedidos" columnas={columnas} filtros={filtros} cargar={(p) => cliente.listar("aprobaciones", p)}
    idDe={(r) => r.id} ordenInicial="cuando:desc" vacio={{ titulo: "Nada espera tu aprobación" }} />;
}
const contador = () => document.querySelector("[data-contador]")?.textContent;

beforeEach(() => { window.history.replaceState(null, "", "/#/componentes"); });
afterEach(cleanup);

describe("TablaPaginada con 1.000 filas", () => {
  it("el contador cuadra en la primera y en la última página", async () => {
    render(<Tabla />);
    await waitFor(() => expect(contador()).toBe("1-25 de 1.000"));
    fireEvent.click(screen.getByRole("button", { name: "Última" }));
    await waitFor(() => expect(contador()).toBe("976-1.000 de 1.000"));
    expect(window.location.hash).toBe("#/componentes?pagina=40");
    fireEvent.click(within(screen.getByRole("group", { name: "Por página" })).getByRole("button", { name: "100" }));
    await waitFor(() => expect(contador()).toBe("901-1.000 de 1.000"));
  });
  it("busca sin tildes ni mayúsculas, con espera, y vuelve a la página 1", async () => {
    window.history.replaceState(null, "", "/#/componentes?pagina=3");
    render(<Tabla />);
    await waitFor(() => expect(contador()).toBe("51-75 de 1.000"));
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "ADMINISTRACION" } });
    await waitFor(() => expect(window.location.hash).toContain("buscar=ADMINISTRACION"), { timeout: 1500 });
    expect(window.location.hash).not.toContain("pagina=");
    const conTilde = await cliente.listar("aprobaciones", { pagina: 1, por_pagina: 25, buscar: "Administración" });
    await waitFor(() => expect(contador()).toBe(`1-25 de ${conTilde.total}`));
    // "administracion" solo aparece en el nombre del agente: todas las filas son de Administración
    for (const f of screen.getAllByRole("row").slice(1)) expect(f).toHaveTextContent("Administración");
  });
  it("aria-sort cambia al ordenar y la dirección queda en la URL", async () => {
    render(<Tabla />);
    await waitFor(() => expect(contador()).toBe("1-25 de 1.000"));
    const th = () => screen.getByRole("columnheader", { name: /Pedido/ });
    expect(th()).toHaveAttribute("aria-sort", "none");
    expect(screen.getByRole("columnheader", { name: /Cuándo/ })).toHaveAttribute("aria-sort", "descending");
    fireEvent.click(within(th()).getByRole("button"));
    await waitFor(() => expect(th()).toHaveAttribute("aria-sort", "descending"));
    fireEvent.click(within(th()).getByRole("button"));
    await waitFor(() => expect(th()).toHaveAttribute("aria-sort", "ascending"));
    expect(window.location.hash).toContain("orden=n%3Aasc");
    await waitFor(() => expect(screen.getAllByRole("row")[1]).toHaveTextContent("P-1"));
    expect(screen.getByRole("columnheader", { name: /Quiere/ })).not.toHaveAttribute("aria-sort");
  });
  it("recargar conserva página, búsqueda, filtro y orden", async () => {
    window.history.replaceState(null, "", "/#/componentes?pagina=2&estado=aprobada&orden=n:asc&buscar=correo");
    const { unmount } = render(<Tabla />);
    await waitFor(() => expect(contador()).toMatch(/^26-50 de /));
    const antes = { hash: window.location.hash, contador: contador(), primera: screen.getAllByRole("row")[1].textContent };
    unmount(); // "recarga": se monta de cero leyendo solo la URL
    render(<Tabla />);
    await waitFor(() => expect(contador()).toBe(antes.contador));
    expect(window.location.hash).toBe(antes.hash);
    expect(screen.getAllByRole("row")[1].textContent).toBe(antes.primera);
    expect(screen.getByRole("button", { name: /Aprobadas/ })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("searchbox")).toHaveValue("correo");
  });
  it("con un filtro sin resultados muestra la causa y Limpiar filtros", async () => {
    window.history.replaceState(null, "", "/#/componentes?buscar=zzzz-no-existe");
    render(<Tabla />);
    await waitFor(() => expect(screen.getByText("No hay resultados con este filtro.")).toBeInTheDocument());
    await act(async () => { fireEvent.click(screen.getAllByRole("button", { name: "Limpiar filtros" })[0]); });
    await waitFor(() => expect(contador()).toBe("1-25 de 1.000"), { timeout: 1500 });
  });
  it("si falla la carga, ofrece Reintentar", async () => {
    let fallar = true;
    render(<TablaPaginada<Aprobacion> titulo="x" columnas={columnas} cargar={(p) => (fallar ? Promise.reject(new Error("x")) : cliente.listar("aprobaciones", p))}
      idDe={(r) => r.id} ordenInicial="cuando:desc" vacio={{ titulo: "v" }} />);
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("No pudimos cargar esta lista."));
    fallar = false;
    fireEvent.click(screen.getByRole("button", { name: "Reintentar" }));
    await waitFor(() => expect(contador()).toBe("1-25 de 1.000"));
  });
});
