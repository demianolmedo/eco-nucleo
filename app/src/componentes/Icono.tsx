/** Un solo juego de íconos: Lucide (ISC), trazo de 1,5 px, 16 y 20 px (DISENO 2.3). Siempre decorativos: el texto va al lado. */
import {
  Activity, Brain, Check, Folder, Send, Zap, ChevronDown, ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight, Download, Ellipsis, KeyRound,
  ListChecks, MessagesSquare, Monitor, Puzzle, Moon, Plus, Search, Settings, ShieldCheck, SlidersHorizontal, Sun, Users, X, type LucideIcon,
} from "lucide-react";

const ICONOS = {
  equipo: Users, cuentas: KeyRound, aprobaciones: ShieldCheck, tareas: ListChecks, memoria: Brain, actividad: Activity, ajustes: Settings,
  buscar: Search, cerrar: X, primera: ChevronsLeft, anterior: ChevronLeft, siguiente: ChevronRight, ultima: ChevronsRight,
  puntos: Ellipsis, filtro: SlidersHorizontal, exportar: Download, mas: Plus, claro: Sun, oscuro: Moon, sistema: Monitor,
  flecha: ChevronDown, listo: Check, carpeta: Folder, telegram: Send, rayo: Zap, capacidades: Puzzle, conversaciones: MessagesSquare,
} satisfies Record<string, LucideIcon>;
export type NombreIcono = keyof typeof ICONOS;

export function Icono({ nombre, grande = false }: { nombre: NombreIcono; grande?: boolean }) {
  const C = ICONOS[nombre];
  return <C className={grande ? "ico g" : "ico"} size={grande ? 20 : 16} strokeWidth={1.5} aria-hidden="true" focusable="false" />;
}
