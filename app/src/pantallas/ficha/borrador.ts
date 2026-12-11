/**
 * Borrador de la ficha: cada pestaña edita una copia local; el pie cuenta los cambios y "Guardar" manda el borrador al núcleo,
 * que devuelve un plan. Un borrador de agente nuevo se puede cerrar y retomar: queda en sessionStorage (sin llaves ni tokens:
 * la ficha nunca lleva credenciales).
 */
import { useCallback, useMemo, useState } from "react";
import type { Ficha } from "../../api/esquemas";

const CLAVE = (id: string) => "agentesnexo.borrador." + id;

export function guardarBorradorLocal(id: string, f: Ficha | null) {
  try { if (f) sessionStorage.setItem(CLAVE(id), JSON.stringify(f)); else sessionStorage.removeItem(CLAVE(id)); } catch { /* sin almacenamiento: el borrador vive mientras esté abierto */ }
}
export function leerBorradorLocal(id: string): Ficha | null {
  try { const s = sessionStorage.getItem(CLAVE(id)); return s ? (JSON.parse(s) as Ficha) : null; } catch { return null; }
}

/** Cuenta los campos que cambiaron entre dos fichas (para "{n} cambios sin guardar"). */
export function contarCambios(a: Ficha | null, b: Ficha | null): number {
  if (!a || !b) return 0;
  const campos: [unknown, unknown][] = [
    [a.identidad.nombre_visible, b.identidad.nombre_visible], [a.identidad.tono, b.identidad.tono], [a.identidad.presentacion, b.identidad.presentacion],
    [a.identidad.foto, b.identidad.foto], [a.rol.tipo, b.rol.tipo], [a.rol.funcion, b.rol.funcion], [a.rol.reglas, b.rol.reglas], [a.rol.respaldo, b.rol.respaldo],
    [a.herramientas, b.herramientas], [a.escritura, b.escritura], [a.nivel, b.nivel], [a.permisos_extra, b.permisos_extra], [a.canal, b.canal],
  ];
  return campos.filter(([x, y]) => JSON.stringify(x) !== JSON.stringify(y)).length;
}

/** Ficha vacía con valores seguros por defecto (E4: nace leyendo y pidiendo permiso para cambiar; sin canal). */
export function fichaVacia(): Ficha {
  return {
    nombre: "nuevo",
    identidad: { nombre_visible: "", foto: null, tono: "cercano", presentacion: "" },
    rol: { tipo: "area", funcion: "", reglas: [], respaldo: [{ cuenta: "mi-plan", modelo: "media" }] },
    herramientas: ["carpeta", "memoria-empresa", "a2a"],
    escritura: [],
    nivel: "lee-pide",
    permisos_extra: [],
    canal: { tipo: "ninguno", via: null, permitidos: [] },
  };
}

/** Nombre interno a partir del nombre visible: minúsculas, sin tildes, con guiones (patrón de NombreAgente). */
export function nombreInterno(visible: string): string {
  const s = visible.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40);
  return /^[a-z0-9]/.test(s) ? s : "agente";
}

export function useBorrador(original: Ficha | null) {
  const [borrador, setBorrador] = useState<Ficha | null>(original);
  const cambios = useMemo(() => contarCambios(original, borrador), [original, borrador]);
  const cambiar = useCallback((f: (b: Ficha) => Ficha) => setBorrador((b) => (b ? f(structuredClone(b)) : b)), []);
  return { borrador, setBorrador, cambiar, cambios };
}
