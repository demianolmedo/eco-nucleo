/**
 * Fase C3 en el doble: la isla de mentira. En modo `?nexos` aprobar un plan, dar o quitar capacidades, aceptar una skill
 * y deshacer no se aplican con la llave: quedan como solicitud y se aplican cuando la isla dice que sí. Acá la isla dice
 * que sí sola a los 900 ms, salvo con `?isla_espera` (se queda esperando: sirve para probar "Confírmalo en la isla" y
 * Cancelar).
 */
import type { Solicitud } from "./esquemas";

const hex = (n: number) => n.toString(16).padStart(12, "0");

export function crearIslaDoble(op: { espera?: boolean }) {
  const solicitudes = new Map<string, { s: Solicitud; listo: number; accion: () => unknown; pasos?: Solicitud["ejecucion"][] }>();
  let n = 0;
  return {
    /** `pasos`: lo que informa el panel mientras instala o quita (fase C3), uno cada 600 ms después del sí. */
    solicitar(tipo: Solicitud["tipo"], titulo: string, detalle: string[], accion: () => unknown, pasos?: Solicitud["ejecucion"][]) {
      const id = "s-" + hex(++n + 0xabc000);
      const s: Solicitud = { id, tipo, titulo, detalle, huella: "c".repeat(64), pide: "dueño (app)", creada: "2026-11-27T14:00:00+00:00",
        vence: "2026-11-27T14:15:00+00:00", estado: "esperando" };
      solicitudes.set(id, { s, listo: Date.now() + 900, accion, pasos });
      return { solicitud: s, estado: "en_la_isla" as const };
    },
    async obtener(id: string): Promise<Solicitud> {
      const x = solicitudes.get(id);
      if (!x) throw new Error("404 no existe");
      if (x.pasos?.length && !op.espera && Date.now() >= x.listo && (x.s.estado === "esperando" || x.s.estado === "en_curso")) {
        const i = Math.floor((Date.now() - x.listo) / 600);
        if (i < x.pasos.length) { x.s = { ...x.s, estado: "en_curso", ejecucion: x.pasos[i] }; return { ...x.s }; }
        x.s = { ...x.s, estado: "esperando" };
        x.pasos = undefined;
      }
      if (x.s.estado === "esperando" && !op.espera && Date.now() >= x.listo) {
        x.s = { ...x.s, estado: "aplicando" };
        try { await x.accion(); x.s = { ...x.s, estado: "aplicada" }; } catch (e) { x.s = { ...x.s, estado: "fallo", motivo: String((e as Error).message).slice(0, 200) }; }
      }
      return { ...x.s };
    },
    descartar(id: string): Solicitud {
      const x = solicitudes.get(id);
      if (!x) throw new Error("404 no existe");
      if (x.s.estado === "esperando") x.s = { ...x.s, estado: "descartada" };
      return { ...x.s };
    },
    /** M4: con el sí de la isla, el panel para el cambio trabado: la solicitud original termina en "fallo". */
    pararCambio(id: string) {
      const x = solicitudes.get(id);
      if (!x) throw new Error("404 no existe");
      x.pasos = undefined;
      x.s = { ...x.s, estado: "fallo", motivo: "cancelado", ejecucion: { estado: "fallo", error: "cancelado" } };
    },
    titulo: (id: string) => solicitudes.get(id)?.s.titulo ?? "",
  };
}
