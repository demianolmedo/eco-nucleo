import { useEffect, useState, type ReactNode } from "react";
import { irA, seccionesVisibles, type Ruta } from "../rutas";
import { es } from "../textos/es";
import { BarraLateral } from "./BarraLateral";
import { Icono } from "./Icono";

export type Modo = "claro" | "oscuro" | "sistema";
const CLAVE_MODO = "agentesnexo.modo";

function leerModo(): Modo {
  try { const m = localStorage.getItem(CLAVE_MODO); return m === "claro" || m === "oscuro" ? m : "sistema"; } catch { return "sistema"; }
}
function aplicarModo(m: Modo) {
  if (m === "sistema") document.documentElement.removeAttribute("data-modo");
  else document.documentElement.setAttribute("data-modo", m);
  try { if (m === "sistema") localStorage.removeItem(CLAVE_MODO); else localStorage.setItem(CLAVE_MODO, m); } catch { /* sin almacenamiento: sigue al sistema */ }
}

/** Selector Claro · Oscuro · Como el sistema (DISENO 7.1), como grupo de radios. */
export function SelectorModo() {
  const [modo, setModo] = useState<Modo>(leerModo);
  useEffect(() => aplicarModo(modo), [modo]);
  const ops: { m: Modo; icono: "claro" | "oscuro" | "sistema"; texto: string }[] = [
    { m: "claro", icono: "claro", texto: es.marco.modo.claro },
    { m: "oscuro", icono: "oscuro", texto: es.marco.modo.oscuro },
    { m: "sistema", icono: "sistema", texto: es.marco.modo.sistema },
  ];
  return (
    <div className="segmentado" role="radiogroup" aria-label={es.extra.modo}>
      {ops.map((o) => (
        <button key={o.m} type="button" role="radio" aria-checked={modo === o.m} aria-label={o.texto} title={o.texto} onClick={() => setModo(o.m)}>
          <Icono nombre={o.icono} />
        </button>
      ))}
    </div>
  );
}

interface Props { ruta: Ruta; titulo: string; accion?: ReactNode; pendientes: number; salud: "ok" | "detenido" | "sin-motor" | "actualizando"; detenidos: number; isla?: boolean; children: ReactNode }

/** Marco de la app (DISENO 3): barra lateral, encabezado con título, acción principal y modo; atajos 1 a 6. */
export function Marco({ ruta, titulo, accion, pendientes, salud, detenidos, isla = false, children }: Props) {
  useEffect(() => {
    function tecla(e: KeyboardEvent) {
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      if ((e.target as HTMLElement).closest("input, textarea, select, [contenteditable='true'], [role='dialog']")) return;
      const n = Number(e.key);
      const secciones = seccionesVisibles(isla).filter((s) => !s.abajo);
      if (n >= 1 && n <= secciones.length) { e.preventDefault(); irA(secciones[n - 1].ruta); }
    }
    document.addEventListener("keydown", tecla);
    return () => document.removeEventListener("keydown", tecla);
  }, [isla]);
  useEffect(() => { document.getElementById("titulo-pantalla")?.focus({ preventScroll: true }); }, [ruta]);
  return (
    <div className="marco">
      <BarraLateral actual={ruta} pendientes={pendientes} salud={salud} detenidos={detenidos} isla={isla} />
      <main className="zona-principal">
        <header className="encabezado">
          <h1 id="titulo-pantalla" tabIndex={-1}>{titulo}</h1>
          <div className="acciones">{accion}<SelectorModo /></div>
        </header>
        <div className="contenido">{children}</div>
      </main>
    </div>
  );
}
