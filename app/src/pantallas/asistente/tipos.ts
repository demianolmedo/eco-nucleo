/** Lo que cada paso recibe del asistente. */
import type { Cliente } from "../../api/cliente";
import type { EstadoAsistente, Instalacion, Motor, SesionMotor } from "../../api/esquemas";
import type { AgenteBorrador } from "./maquina";

export interface PropsPaso {
  e: EstadoAsistente;
  cliente: Cliente;
  cambiar(c: Partial<EstadoAsistente>): void;
  agentes: AgenteBorrador[];
  setAgentes(a: AgenteBorrador[]): void;
  motor: Motor | null;
  instalacion: Instalacion | null;
  sesion: SesionMotor | null;
  setSesion(s: SesionMotor): void;
  error(texto: string | null, accion?: { texto: string; alHacer(): void }): void;
}
