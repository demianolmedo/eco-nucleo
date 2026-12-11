/**
 * Historial de conversaciones en el doble (sección Conversaciones): todo pedido, de todos los agentes y canales, con su
 * estado. La forma de GET /v1/conversaciones y GET /v1/conversaciones/{id}.
 */
import type { Conversacion, ConversacionDetalle } from "./esquemas";

const PEDIDOS = [
  ["coordinador", "isla", "armá el informe semanal de ventas", "hecho", "Listo: lo dejé en Documentos/Informes, con el resumen de la semana."],
  ["coordinador", "isla", "abrí la calculadora", "fallo", ""],
  ["ventas", "telegram", "mandá el presupuesto a Juan Pérez", "hecho", "Enviado por correo a Juan, con copia a vos."],
  ["ventas", "telegram", "borrá los clientes viejos de la planilla", "ahora_no", ""],
  ["coordinador", "app", "¿qué tareas quedaron para mañana?", "hecho", "Quedan 3: el cierre de caja, llamar al proveedor y revisar el stock."],
  ["administracion", "isla", "pagá la factura del proveedor de papel", "pide_permiso", ""],
  ["soporte", "telegram", "respondé el reclamo de la clienta del pedido 1042", "hecho", "Respondido: le ofrecí el cambio sin cargo."],
  ["coordinador", "voz", "poné música tranquila", "hecho", "Listo."],
] as const;

const conv: ConversacionDetalle[] = Array.from({ length: 36 }, (_, i) => {
  const [agente, canal, pedido, estado, respuesta] = PEDIDOS[i % PEDIDOS.length];
  const t = Date.UTC(2026, 10, 27, 13, 0, 0) - i * 47 * 60_000;
  const cuando = new Date(t).toISOString().replace(".000Z", "+00:00");
  const historia = estado === "hecho" && i % 5 === 2
    ? [{ estado: "pide_permiso" as const, cuando: new Date(t - 120_000).toISOString().replace(".000Z", "+00:00") }, { estado: "hecho" as const, cuando }]
    : [{ estado, cuando }];
  return {
    id: `${agente}-${100 - i}`, agente, nombre_visible: agente === "administracion" ? "Administración" : agente[0].toUpperCase() + agente.slice(1),
    canal, estado, motor: canal === "isla" && estado === "fallo" ? "directo" : "claude", cuando, inicio: cuando, dia: cuando.slice(0, 10),
    pedido_corto: pedido, pedido, respuesta, pasos: estado === "hecho" ? ["Busqué en la memoria", "Armé la respuesta"] : [],
    error: estado === "fallo" ? "La calculadora no está instalada." : null, historia,
  };
});

export const conversacionesDoble = (): Conversacion[] => conv.map(({ pedido: _p, respuesta: _r, pasos: _s, historia: _h, ...x }) => x);
export const conversacionDoble = (id: string): ConversacionDetalle | undefined => conv.find((c) => c.id === id);
