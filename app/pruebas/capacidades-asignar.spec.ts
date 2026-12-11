/**
 * Capacidades C2 y C4 con el núcleo de mentira en modo `?nexos`: "Dar a…" en la sección Capacidades (dar se aplica al
 * tocar; quitar pide confirmación), la pestaña Capacidades de la ficha (reemplaza a Herramientas con isla) y la regla de
 * fábrica (un conector nace solo para el coordinador). Sin isla, la ficha sigue con "Herramientas".
 */
import { expect, test } from "./vigilada";

test.describe("a 1280 de ancho", () => {
  test.use({ viewport: { width: 1280, height: 900 } });

  test("Dar a…: quitarle una skill a un agente y devolverla a todos", async ({ vigilada: p }) => {
    await p.goto("/?nexos#/capacidades");
    await p.getByRole("button", { name: "Dar a… Documentos" }).click();
    const cajon = p.getByRole("dialog", { name: "Quién usa Documentos" });
    await expect(cajon.getByRole("button", { name: /^La tiene 4/ })).toBeVisible();
    await cajon.getByRole("switch", { name: "Documentos: Ventas" }).click();                 // queda como cambio sin aplicar
    await expect(cajon.getByText("Un cambio sin aplicar")).toBeVisible();
    await expect(cajon.getByRole("button", { name: /^No la tiene 0/ })).toBeVisible();     // todavía no cambió nada
    await cajon.getByRole("button", { name: "Aplicar el cambio" }).click();
    await expect(p.getByText("Confírmalo en la isla")).toBeVisible();                      // la isla confirma (en el doble, sola)
    await expect(p.getByText("Documentos: Ventas ya no la tiene.")).toBeVisible();
    await expect(cajon.getByRole("switch", { name: "Documentos: Ventas" })).toHaveAttribute("aria-checked", "false");
    await expect(cajon.getByRole("button", { name: /^No la tiene 1/ })).toBeVisible();
    // devolvérsela uno por uno a Ventas: la tienen todos, pero NO pasa sola a "todos" (un agente nuevo no la recibiría)
    await cajon.getByRole("switch", { name: "Documentos: Ventas" }).click();
    await cajon.getByRole("button", { name: "Aplicar el cambio" }).click();
    await expect(p.getByText("Documentos: ahora la tiene Ventas.")).toBeVisible();
    const suave = cajon.getByRole("note").filter({ hasText: "La tienen todos. ¿Que la reciban también los agentes nuevos?" });
    await expect(suave).toBeVisible();
    await suave.getByRole("button", { name: "Todos, también los nuevos" }).click();
    await cajon.getByRole("button", { name: "Aplicar el cambio" }).click();
    await expect(p.getByText("Documentos: ahora la usan todos.")).toBeVisible();
    await expect(suave).toHaveCount(0);
    await expect(cajon.getByRole("switch", { name: "Documentos: Ventas" })).toHaveAttribute("aria-checked", "true");
  });

  test("regla de fábrica y dar un conector desde la ficha", async ({ vigilada: p }) => {
    await p.goto("/?nexos#/equipo?vista=lista&agente=ventas&pestana=herramientas");
    await expect(p.getByRole("tab", { name: "Capacidades" })).toBeVisible();
    await expect(p.getByRole("tab", { name: "Herramientas" })).toHaveCount(0);
    const fila = p.getByRole("switch", { name: "Informes semanales" });
    await expect(fila).toHaveAttribute("aria-checked", "true");                               // una skill: para todos
    await expect(p.getByRole("switch", { name: "Esta computadora" })).toBeDisabled();       // fija: viene con NexOS
    await expect(p.getByRole("switch", { name: "Correo (otro programa)" })).toBeDisabled(); // de otro programa: no se toca
    await expect(p.getByRole("heading", { name: "De fábrica" })).toBeVisible();
    await expect(p.getByRole("switch", { name: "Calendario" })).toHaveAttribute("aria-checked", "false");  // conector: no nace para Ventas
    await p.getByRole("switch", { name: "Calendario" }).click();                                         // dar: un cambio sin aplicar
    await p.getByRole("button", { name: "Aplicar el cambio" }).click();
    await expect(p.getByText("Calendario: ahora la tiene Ventas.")).toBeVisible();
    await expect(p.getByRole("switch", { name: "Calendario" })).toHaveAttribute("aria-checked", "true");
    await p.getByRole("switch", { name: "Calendario" }).click();
    await p.getByRole("button", { name: "Aplicar el cambio" }).click();
    await expect(p.getByText("Calendario: Ventas ya no la tiene.")).toBeVisible();
    await expect(p.getByRole("switch", { name: "Calendario" })).toHaveAttribute("aria-checked", "false");
    await p.goto("/?nexos#/capacidades");
    await expect(p.getByRole("row", { name: /Calendario/ })).toContainText("Solo Coordinador");    // conector: solo el coordinador
    await p.getByRole("button", { name: "Ver Blender" }).first().click();
    await expect(p.getByRole("dialog", { name: "Blender" }).locator('[data-parte="blender-conector"]')).toContainText("Nadie (apagada)");   // apagada: nadie la usa
  });

  test("Dar a… desde el cajón de un programa, y al cerrar vuelve al programa", async ({ vigilada: p }) => {
    await p.goto("/?nexos#/capacidades");
    await p.getByRole("button", { name: "Ver Blender" }).first().click();
    await p.getByRole("dialog", { name: "Blender" }).getByRole("button", { name: "Dar a… Blender (skill)" }).click();
    const cajon = p.getByRole("dialog", { name: "Quién usa Blender (skill)" });
    await cajon.getByRole("switch", { name: "Blender (skill): Ventas" }).click();
    await cajon.getByRole("switch", { name: "Blender (skill): Revisor" }).click();
    await expect(cajon.getByText("2 cambios sin aplicar")).toBeVisible();
    await cajon.getByRole("switch", { name: "Blender (skill): Revisor" }).click();          // volver a como estaba lo saca
    await cajon.getByRole("button", { name: "Aplicar el cambio" }).click();
    await expect(p.getByText("Blender (skill): Ventas ya no la tiene.")).toBeVisible();
    await expect(cajon.getByRole("switch", { name: "Blender (skill): Ventas" })).toHaveAttribute("aria-checked", "false");
    await cajon.getByRole("button", { name: "Cerrar", exact: true }).last().click();
    await expect(p.getByRole("dialog", { name: "Blender" }).locator('[data-parte="blender"]')).toContainText("La usan: 3 agentes");
  });

  test("la app de escritorio no cambia: la ficha sigue con Herramientas", async ({ vigilada: p }) => {
    await p.goto("/#/equipo?vista=lista&agente=ventas&pestana=herramientas");
    await expect(p.getByRole("tab", { name: "Herramientas" })).toBeVisible();
    await expect(p.getByRole("tab", { name: "Capacidades" })).toHaveCount(0);
    await expect(p.getByText("Skills, conectores y apps")).toHaveCount(0);
  });
});

test.describe("fase I1, a 1280 de ancho", () => {
  test.use({ viewport: { width: 1280, height: 900 } });

  test("una skill de afuera pide tu OK: nadie la usa hasta que la aceptas", async ({ vigilada: p }) => {
    await p.goto("/?nexos#/equipo?vista=lista&agente=ventas&pestana=herramientas");
    await expect(p.getByRole("switch", { name: "Receta de presupuestos" })).toBeDisabled();
    await expect(p.getByRole("switch", { name: "Receta de presupuestos" })).toHaveAttribute("aria-checked", "false");
    await p.goto("/?nexos#/capacidades");
    const fila = p.getByRole("row", { name: /Receta de presupuestos/ });
    await expect(fila).toContainText("Pide tu OK");
    await expect(fila).toContainText("Agregada por fuera");
    await expect(fila).toContainText("Nadie, hasta que la aceptes");
    await expect(fila.getByRole("button", { name: /^Dar a…/ })).toHaveCount(0);
    await fila.getByRole("button", { name: "Aceptar Receta de presupuestos" }).click();
    const d = p.getByRole("alertdialog").filter({ hasText: "No vino de NexOS" });
    await expect(d).toBeVisible();
    await d.getByRole("button", { name: "Aceptar" }).click();
    await expect(p.getByText("Receta de presupuestos: aceptada. Los agentes la usan desde su próximo turno.")).toBeVisible();
    await expect(fila).toContainText("Todos");
    await expect(fila.getByRole("button", { name: "Dar a… Receta de presupuestos" })).toBeVisible();
  });

  test("una app agregada por fuera aparece marcada y se puede usar", async ({ vigilada: p }) => {
    await p.goto("/?nexos#/capacidades");
    await p.getByRole("button", { name: "Ver Inkscape" }).first().click();
    const cajon = p.getByRole("dialog", { name: "Inkscape" });
    await expect(cajon.getByText("Agregada por fuera").first()).toBeVisible();
    await expect(cajon.locator('[data-parte="inkscape"]')).toContainText("Se quita desde donde la instalaste");
    await expect(cajon.locator('[data-parte="inkscape"]')).toContainText("La usan: Todos");
  });
});

test.describe("fase C3, a 1280 de ancho", () => {
  test.use({ viewport: { width: 1280, height: 900 } });

  test("los cambios juntos se confirman en la isla; Cancelar no cambia nada", async ({ vigilada: p }) => {
    await p.goto("/?nexos&isla_espera#/capacidades");
    await p.getByRole("button", { name: "Dar a… Documentos" }).click();
    const cajon = p.getByRole("dialog", { name: "Quién usa Documentos" });
    await cajon.getByRole("switch", { name: "Documentos: Ventas" }).click();
    await cajon.getByRole("switch", { name: "Documentos: Revisor" }).click();
    await cajon.getByRole("button", { name: "Aplicar 2 cambios" }).click();
    const aviso = p.locator(".confirmar-isla");
    await expect(aviso).toContainText("Confírmalo en la isla");
    await expect(aviso).toContainText("Confirmar 2 cambios");
    await expect(aviso).toContainText("Quitar Documentos a Ventas");
    await expect(p.getByRole("button", { name: /^Aprobar|^Confirmar$/ })).toHaveCount(0);   // la app no aprueba: solo la isla
    await aviso.getByRole("button", { name: "Cancelar" }).click();
    await expect(p.getByText("Cancelado: no se cambió nada.")).toBeVisible();
    await expect(aviso).not.toContainText("Confírmalo en la isla");
    await expect(cajon.getByRole("button", { name: /^No la tiene 0/ })).toBeVisible();
  });
});
