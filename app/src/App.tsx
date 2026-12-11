import { useEffect, useMemo, useState, type ComponentType } from "react";
import { clienteDeLaApp } from "./api/cliente";
import type { Estado } from "./api/esquemas";
import { Marco } from "./componentes/Marco";
import { Asistente } from "./pantallas/Asistente";
import { Proveedores } from "./pantallas/Proveedores";
import { Cuentas } from "./pantallas/Cuentas";
import { Capacidades } from "./pantallas/Capacidades";
import { Conversaciones } from "./pantallas/Conversaciones";
import { Actividad } from "./pantallas/Actividad";
import { Aprobaciones } from "./pantallas/Aprobaciones";
import { Memoria } from "./pantallas/Memoria";
import { Tareas } from "./pantallas/Tareas";
import { Ajustes } from "./pantallas/Ajustes";
import { Equipo } from "./pantallas/Equipo";
import { ProveedorFranja } from "./componentes/Franja";
import { ConfirmarEnIsla } from "./componentes/ConfirmarEnIsla";
import { Componentes } from "./pantallas/Componentes";
import { irA, useUbicacion, type Ruta } from "./rutas";
import { Recorrido } from "./recorrido/Recorrido";
import { es } from "./textos/es";

const TITULOS: Record<Exclude<Ruta, "asistente">, string> = {
  equipo: es.marco.secciones.equipo, cuentas: es.cuentas.titulo, capacidades: es.marco.secciones.capacidades, conversaciones: es.marco.secciones.conversaciones, aprobaciones: es.marco.secciones.aprobaciones, tareas: es.marco.secciones.tareas,
  memoria: es.marco.secciones.memoria, actividad: es.marco.secciones.actividad, ajustes: es.marco.secciones.ajustes, componentes: es.extra.componentes, proveedores: es.asistente.paso3.enlace, recorrido: es.asistente.recorrido.ver,
};

export function App() {
  const cliente = useMemo(clienteDeLaApp, []);
  const { ruta, params } = useUbicacion();
  // el recorrido de prueba no habla con el núcleo: mientras está abierto, la app no le pide nada (fase 11b)
  const enRecorrido = ruta === "recorrido";
  const [estado, setEstado] = useState<Estado | null>(null);
  const [pendientes, setPendientes] = useState(0);
  // sin el asistente terminado, la app abre en el asistente (y vuelve al paso donde quedó)
  // el "Ver" de la isla con la app ya abierta (panel/app-ir-a.json -> evento app.ir_a): ir a esa sección
  useEffect(() => cliente.eventos((e) => { if (e.tipo === "app.ir_a") window.location.hash = "#" + e.ruta; }), [cliente]);
  useEffect(() => { if (enRecorrido) return; cliente.asistente().then((a) => { if (!a.hecho && ruta !== "asistente") irA("asistente"); }).catch(() => {}); }, [cliente, enRecorrido]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (enRecorrido) return;
    // La salud se vuelve a pedir cada 10 s: antes se pedía una sola vez y un fallo al abrir (el núcleo todavía arrancando)
    // dejaba "Sin conexión" fijo. Un fallo suelto no cambia lo que se ve; recién con 3 seguidos (unos 20 s sin respuesta) se avisa.
    let vivo = true, fallos = 0;
    const pedirEstado = () => cliente.estado()
      .then((e) => { if (vivo) { fallos = 0; setEstado(e); } })
      .catch(() => { if (vivo && ++fallos >= 3) setEstado((a) => ({ version: a?.version ?? "0.0.0", raiz: a?.raiz ?? "", salud: "sin-motor", detenidos: 0 })); });
    pedirEstado();
    const reloj = window.setInterval(pedirEstado, 10_000);
    cliente.listar("aprobaciones", { pagina: 1, por_pagina: 10, filtros: { estado: "pendiente" } }).then((r) => setPendientes(r.total)).catch(() => setPendientes(0));
    return () => { vivo = false; window.clearInterval(reloj); };
  }, [cliente, enRecorrido]);

  if (enRecorrido) {
    // al cerrar el recorrido (Saltar, Armar el mío o Esc) recién ahí se guarda en el asistente: visto y el paso al que va
    const salir = (paso: 1 | 2 | 3) => { const c = paso === 1 ? { recorrido_visto: true } : { recorrido_visto: true, paso };
      cliente.guardarAsistente(c).catch(() => {}).finally(() => irA("asistente")); };
    return <Recorrido contestado={params.get("contestado") === "1"} alSalir={salir} />;
  }
  if (ruta === "asistente") return <ProveedorFranja><Asistente cliente={cliente} /></ProveedorFranja>;
  const PANTALLAS: Partial<Record<Ruta, ComponentType>> = {};
  const CON_CLIENTE: Partial<Record<Ruta, ComponentType<{ cliente: typeof cliente }>>> = { proveedores: Proveedores, cuentas: Cuentas, capacidades: Capacidades, conversaciones: Conversaciones, equipo: Equipo, ajustes: Ajustes, aprobaciones: Aprobaciones, tareas: Tareas, memoria: Memoria, actividad: Actividad };
  // Elemento, no una función nueva por render: si no, la pantalla se volvería a montar con cada cambio de la URL y perdería su estado.
  const Pantalla = PANTALLAS[ruta] ?? null;
  return (
    <ProveedorFranja>
      <Marco ruta={ruta} titulo={TITULOS[ruta]} pendientes={pendientes} salud={estado?.salud ?? "actualizando"} detenidos={estado?.detenidos ?? 0} isla={!!estado?.isla}>
        {Pantalla ? <Pantalla /> : CON_CLIENTE[ruta] ? (() => { const P = CON_CLIENTE[ruta]!; return <P cliente={cliente} />; })() : <Componentes cliente={cliente} />}
        <ConfirmarEnIsla cliente={cliente} />
      </Marco>
    </ProveedorFranja>
  );
}
