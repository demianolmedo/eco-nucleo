// Criterio 7 de la fase 3: el cliente real de la ventana (app/src/api/cliente.ts, fase 2), apuntado a este servicio en
// lugar del doble, lista aprobaciones y valida con sus propios esquemas zod. Uso: ECO_PUERTO=... ECO_LLAVE_PRUEBA=... node ...
import { crearCliente, transporteReal } from "../../../app/src/api/cliente.ts";

const puerto = Number(process.env.ECO_PUERTO);
const llave = process.env.ECO_LLAVE_PRUEBA ?? "";
const cliente = crearCliente(transporteReal(puerto, async () => llave));
const estado = await cliente.estado();
console.log("estado:", JSON.stringify(estado));
const r = await cliente.listar("aprobaciones", { pagina: 2, por_pagina: 25, buscar: "informe", filtros: {} });
console.log(`aprobaciones: total=${r.total} pagina=${r.pagina} por_pagina=${r.por_pagina} items=${r.items.length} primera=${r.items[0]?.id} (${r.items[0]?.estado})`);
const eq = await cliente.equipo();
console.log("equipo:", eq.agentes.map((a) => `${a.nombre}=${a.estado}`).join(", "), "despiertos_max", eq.despiertos_max);
const h = await cliente.herramientas();
console.log("herramientas:", h.length);
const cu = await cliente.cuentas();
console.log("cuentas:", cu.length);
try {
  await crearCliente(transporteReal(puerto, async () => "llave-que-no-es-del-dueno-123")).estado();
  console.log("SIN LLAVE: entró (MAL)");
} catch (e) { console.log("con otra llave:", (e as Error).message); }
