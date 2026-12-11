/**
 * Capacidades con el núcleo de mentira en modo `?nexos`. Fase C1 (lo que informa la isla más las de fábrica, "Sin datos
 * de la isla", "la isla es más nueva") y por programa: un renglón por programa con lo que tiene y lo que
 * puede tener, "Nada conocido", las generales y "Para instalar" aparte, y "Instalar", que solo abre la tarjeta de la isla.
 * Sin `?nexos` (la app de escritorio) la sección no está en la barra.
 */
import { expect, test } from "./vigilada";

for (const ancho of [1280, 480]) {
  test.describe(`a ${ancho} de ancho`, () => {
    test.use({ viewport: { width: ancho, height: 900 } });

    test("por programa: Blender con sus tres partes en un renglón", async ({ vigilada: p }) => {
      await p.goto("/?nexos#/capacidades");
      const programas = p.getByRole("region", { name: "Programas", exact: true }).first();
      await expect(programas.getByText(ancho < 600 ? /^1 de 1$/ : /^1-6 de 6$/).first()).toBeVisible();
      await expect(programas.getByRole("button", { name: "Ver Blender" }).first()).toBeVisible();
      // Blender no aparece tres veces: la skill y el conector no están en Generales
      const generales = p.getByRole("region", { name: "Generales", exact: true }).first();
      await expect(generales.getByText("Blender (conector)")).toHaveCount(0);
      await expect(generales.getByText("Blender (skill)")).toHaveCount(0);
      await programas.getByRole("button", { name: "Ver Blender" }).first().click();
      const cajon = p.getByRole("dialog", { name: "Blender" });
      await expect(cajon.locator("[data-parte]")).toHaveCount(3);
      await expect(cajon.locator('[data-parte="blender-app"]')).toContainText("La usan: Todos");
      await expect(cajon.locator('[data-parte="blender-conector"]')).toContainText("Nadie (apagada)");
      await expect(cajon.getByText("Abrirlo y manejarlo por la pantalla, con el control de apps. Comprobado.")).toBeVisible();
      await expect(cajon.getByText("Hacerlo por detrás, con su skill.")).toBeVisible();
      await expect(cajon.getByText("No hay nada más para sumar en el catálogo.")).toBeVisible();
      await expect(cajon.getByRole("button", { name: "Dar a… Blender (conector)" })).toHaveCount(0);   // apagado: no se da
    });

    test("una app del sistema sin skill ni conector: nada conocido, sin afirmar lo que no se probó", async ({ vigilada: p }) => {
      await p.goto("/?nexos#/capacidades");
      await p.getByRole("region", { name: "Programas", exact: true }).first().getByRole("button", { name: "Ver Firefox" }).first().click();
      const cajon = p.getByRole("dialog", { name: "Firefox" });
      await expect(cajon.getByText("Del sistema")).toBeVisible();
      await expect(cajon.getByText(/^Nada conocido: el catálogo no tiene skill ni conector para este programa\. Se puede abrir; manejarlo por la pantalla, sin probar\.$/)).toBeVisible();
      await expect(cajon.getByText(/Comprobado/)).toHaveCount(0);
      await expect(cajon.getByRole("button", { name: "Dar a… Firefox" })).toBeVisible();                // una app del sistema se da como cualquier app
    });

    test("puede tener: Instalar abre la tarjeta en Agentes, se confirma en la isla y lo hace el sistema", async ({ vigilada: p }) => {
      await p.goto("/?nexos#/capacidades");
      await p.getByRole("region", { name: "Programas", exact: true }).first().getByRole("button", { name: "Ver LibreOffice" }).first().click();
      const cajon = p.getByRole("dialog", { name: "LibreOffice" });
      await expect(cajon.getByText("Se puede abrir; por la pantalla no se pudo manejar.")).toBeVisible();
      const parte = cajon.locator('[data-parte="libreoffice-conector"]');
      await expect(parte).toContainText("Revisada por NexOS");
      await parte.getByRole("button", { name: "Instalar Conector de LibreOffice" }).click();
      const tarjeta = p.getByRole("dialog", { name: "Instalar Conector de LibreOffice" });
      await expect(tarjeta).toContainText("Pesa 12 MB para bajar y 40 MB en el disco.");
      await expect(tarjeta).toContainText("Lee tus carpetas, sin cambiar nada");
      await expect(tarjeta).toContainText("Como viene de fábrica: solo Nexo");          // un conector nace para Nexo
      await tarjeta.getByLabel("Solo algunos agentes").check();
      await expect(tarjeta.getByRole("button", { name: "Pedir en la isla" })).toBeDisabled();
      await tarjeta.getByLabel("Ventas").check();
      await tarjeta.getByRole("button", { name: "Pedir en la isla" }).click();
      const aviso = p.locator(".confirmar-isla");
      await expect(aviso).toContainText("Confírmalo en la isla");
      await expect(aviso.locator("[data-avance]")).toContainText(/En cola|Bajando… 40 %|Aplicando…/);   // lo hace el sistema
      await expect(p.getByText("Conector de LibreOffice: instalado.")).toBeVisible({ timeout: 10_000 });
      await p.getByRole("region", { name: "Programas", exact: true }).first().getByRole("button", { name: "Ver LibreOffice" }).first().click();
      await expect(p.getByRole("dialog", { name: "LibreOffice" }).locator('[data-parte="libreoffice-conector"]')).toContainText("La usan: Solo Ventas");
    });

    test("quitar, prender y apagar se confirman en la isla", async ({ vigilada: p }) => {
      test.skip(ancho < 600, "las mismas acciones; en angosto lo cubre la prueba anterior");
      await p.goto("/?nexos#/capacidades");
      const programas = p.getByRole("region", { name: "Programas", exact: true }).first();
      await programas.getByRole("button", { name: "Ver Blender" }).first().click();
      let cajon = p.getByRole("dialog", { name: "Blender" });
      await expect(cajon.getByRole("button", { name: "Quitar Blender", exact: true })).toHaveCount(0);       // la app de Blender no la instaló NexOS
      await cajon.getByRole("button", { name: "Prender Blender (conector)" }).click();
      await expect(p.getByText("Blender (conector): prendido.")).toBeVisible({ timeout: 10_000 });
      await expect(cajon.locator('[data-parte="blender-conector"]')).toContainText("Prendida");
      await p.keyboard.press("Escape");
      await programas.getByRole("button", { name: "Ver Editor de fotos" }).first().click();
      cajon = p.getByRole("dialog", { name: "Editor de fotos" });
      await cajon.getByRole("button", { name: "Quitar Editor de fotos" }).click();
      await expect(p.getByText("Editor de fotos: quitado.")).toBeVisible({ timeout: 10_000 });
      await expect(p.getByRole("region", { name: "Para instalar", exact: true }).first().getByText("Editor de fotos")).toBeVisible();
    });

    test("permiso por herramienta de un conector y quitar una skill propia, con el sí de la isla", async ({ vigilada: p }) => {
      test.skip(ancho < 600, "las mismas acciones; en angosto lo cubre la prueba anterior");
      await p.goto("/?nexos#/capacidades");
      const generales = p.getByRole("region", { name: "Generales", exact: true }).first();
      await generales.getByRole("button", { name: "Ver Calendario" }).first().click();
      let cajon = p.getByRole("dialog", { name: "Calendario" });
      const sel = cajon.getByRole("combobox", { name: "Permiso de crear_evento" });
      await expect(sel).toHaveValue("importante");
      await expect(cajon.getByRole("combobox", { name: "Permiso de borrar_evento" })).toHaveValue("siempre");
      await sel.selectOption("apagada");
      await expect(p.getByText("Calendario: «crear_evento» apagada").first()).toBeVisible();          // la tarjeta en la isla
      await expect(p.getByText("crear_evento: Apagada.")).toBeVisible({ timeout: 10_000 });
      await expect(sel).toHaveValue("apagada");
      await p.keyboard.press("Escape");
      await generales.getByRole("button", { name: "Ver Receta de presupuestos" }).first().click();
      cajon = p.getByRole("dialog", { name: "Receta de presupuestos" });
      await cajon.getByRole("button", { name: "Quitar Receta de presupuestos" }).click();
      await expect(p.getByText("Queda guardada por si la querés de vuelta").first()).toBeVisible();
      await expect(p.getByText("Receta de presupuestos: quitado.")).toBeVisible({ timeout: 10_000 });
    });

    test("\"No ofrecer más\": se marca en Para instalar y se puede volver a ofrecer", async ({ vigilada: p }) => {
      await p.goto("/?nexos#/capacidades");
      const instalar = p.getByRole("region", { name: "Para instalar", exact: true }).first();
      await expect(instalar.getByText("No se ofrece").first()).toBeVisible();
      await instalar.getByRole("button", { name: "Volver a ofrecer: Ajedrez" }).first().click();
      await expect(p.getByText("Ajedrez: Nexo la puede volver a proponer.")).toBeVisible();
      await expect(instalar.getByText("No se ofrece")).toHaveCount(0);
    });

    test("generales y para instalar, aparte", async ({ vigilada: p }) => {
      await p.goto("/?nexos#/capacidades");
      const generales = p.getByRole("region", { name: "Generales", exact: true }).first();
      await expect(generales.getByText(ancho < 600 ? /^1 de 2$/ : /^1-13 de 13$/).first()).toBeVisible();
      await expect(generales.getByText("Documentos", { exact: true }).first()).toBeVisible();
      await expect(generales.getByText("Firefox", { exact: true })).toHaveCount(0);
      const instalar = p.getByRole("region", { name: "Para instalar", exact: true }).first();
      await expect(instalar.getByText("Suite de oficina")).toBeVisible();
      await expect(instalar.getByRole("button", { name: "Instalar Suite de oficina" })).toBeVisible();
      await expect(p.getByText("Una capacidad de la isla no se muestra porque no se pudo leer.")).toBeVisible();
      await expect(p.getByText("Sin datos de la isla")).toHaveCount(0);
      // sin prender ni apagar desde acá
      await expect(p.getByRole("button", { name: /^(Prender|Apagar|Quitar|Actualizar)$/ })).toHaveCount(0);
      // buscador sin tildes ni mayúsculas
      await generales.getByRole("searchbox").fill("IMAGENES");
      await expect(generales.getByText(/^(1-1 de 1|1 de 1)$/).first()).toBeVisible();
      await expect(generales.getByText("Achica, recorta y convierte imágenes").first()).toBeVisible();
      await expect(p).toHaveURL(/#\/capacidades/);
    });

    test("filtros de programas en la dirección: tipo y puede sumar algo", async ({ vigilada: p }) => {
      test.skip(ancho < 600, "en angosto los filtros van en la hoja inferior (los cubre la prueba R2 de Tareas)");
      await p.goto("/?nexos#/capacidades");
      const programas = p.getByRole("region", { name: "Programas", exact: true }).first();
      await programas.getByRole("button", { name: /^Conector 2/ }).click();
      await expect(programas.getByText("1-2 de 2")).toBeVisible();
      await expect(p).toHaveURL(/pg_tipos=conector/);
      await programas.getByRole("button", { name: "Limpiar filtros" }).click();
      await programas.getByRole("button", { name: /^Puede sumar algo 1/ }).click();
      await expect(programas.getByText("1-1 de 1")).toBeVisible();
      await expect(programas.getByRole("button", { name: "Ver LibreOffice" }).first()).toBeVisible();
      await programas.getByRole("searchbox").fill("blender");
      await expect(programas.getByRole("button", { name: "Ver LibreOffice" })).toHaveCount(0);
      await expect(programas.getByRole("button", { name: "Limpiar filtros" }).first()).toBeVisible();
    });

    test("sin datos de la isla: solo las de fábrica, y lo dice", async ({ vigilada: p }) => {
      await p.goto("/?nexos&capacidades_sin_datos#/capacidades");
      await expect(p.locator('[data-isla="sin_datos"]')).toContainText("Sin datos de la isla");
      await expect(p.getByRole("region", { name: "Generales", exact: true }).first().getByText(/^(1-4 de 4|1 de 1)$/).first()).toBeVisible();
      await expect(p.getByRole("region", { name: "Programas", exact: true }).first().getByText("No hay programas con estos filtros")).toBeVisible();
    });

    test("otra versión: no se lee y lo dice", async ({ vigilada: p }) => {
      await p.goto("/?nexos&capacidades_version#/capacidades");
      await expect(p.locator('[data-isla="version_distinta"]')).toContainText("La isla es más nueva");
      await expect(p.getByRole("region", { name: "Generales", exact: true }).first().getByText(/^(1-4 de 4|1 de 1)$/).first()).toBeVisible();
    });

    test("la app de escritorio no cambia: no hay sección Capacidades", async ({ vigilada: p }) => {
      await p.goto("/#/equipo");
      await expect(p.getByRole("link", { name: "Equipo" })).toBeVisible();
      await expect(p.getByRole("link", { name: "Capacidades" })).toHaveCount(0);
    });
  });
}
