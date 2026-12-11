/**
 * NexOS: motores a pedido (se bajan cuando la persona los elige, por la puerta única) y el login sin terminal de una cuenta
 * del panel (con el sí de la isla; la app muestra el enlace, el código de un solo uso y el campo para pegar el código).
 */
import { expect, test } from "./vigilada";

test.use({ viewport: { width: 1280, height: 900 } });

test("Codex no está: se baja con el sí de la isla, con el avance", async ({ vigilada: p }) => {
  await p.goto("/?nexos#/cuentas");
  const m = p.locator("[data-motores]");
  await expect(m).toContainText("Codex");
  await expect(m).toContainText("120 MB");
  await m.getByRole("button", { name: "Bajar Codex" }).click();
  await expect(p.getByText("Instalar Codex").first()).toBeVisible();                     // la tarjeta en la isla
  await expect(p.getByText("Codex: listo para iniciar sesión.")).toBeVisible({ timeout: 10_000 });
  await expect(p.locator("[data-motores]")).toHaveCount(0);
});

test("iniciar sesión en una cuenta del panel sin terminal", async ({ vigilada: p }) => {
  await p.goto("/?nexos#/cuentas");
  await p.getByRole("button", { name: "Iniciar sesión: Codex" }).click();
  const c = p.locator("[data-sesion]");
  await expect(c.locator("[data-codigo-usuario]")).toHaveText("QRST-WXYZ", { timeout: 10_000 });
  await expect(c.getByRole("link", { name: "Abrir el inicio de sesión" })).toHaveAttribute("href", "https://auth.openai.com/codex/device");
  await c.getByLabel("Cuando la página te dé un código, pégalo aquí.").fill("bueno-123456");
  await c.getByRole("button", { name: "Enviar código" }).click();
  await expect(c).toContainText("Listo: la cuenta quedó con la sesión iniciada.");
});

test("cancelar en la isla no abre ningún login", async ({ vigilada: p }) => {
  await p.goto("/?nexos&isla_espera#/cuentas");
  await p.getByRole("button", { name: "Iniciar sesión: Codex" }).click();
  await expect(p.locator("[data-sesion]")).toContainText("Confírmalo en la isla para empezar.");
  await p.locator(".confirmar-isla").getByRole("button", { name: "Cancelar" }).click();
  await expect(p.locator("[data-sesion]")).toContainText("Se canceló el inicio de sesión.");
});

test("un cambio trabado se cancela desde el aviso, con el sí de la isla", async ({ vigilada: p }) => {
  await p.goto("/?nexos#/cuentas");
  await p.locator("[data-motores]").getByRole("button", { name: "Bajar Codex" }).click();
  const cancelar = p.locator(".confirmar-isla [data-cancelar-cambio]");
  await expect(cancelar).toBeVisible({ timeout: 5_000 });                              // en cola o bajando
  await cancelar.click();
  await expect(p.getByText("Cancelar: Instalar Codex").first()).toBeVisible();          // la tarjeta de cancelar en la isla
  await expect(p.getByText("Cancelado: no se cambió nada.")).toBeVisible({ timeout: 10_000 });
  await expect(p.locator("[data-motores]")).toContainText("Codex");                     // no quedó instalado
});
