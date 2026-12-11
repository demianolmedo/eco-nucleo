/** Para buscar sin distinguir tildes ni mayúsculas: "Administración" y "administracion" son iguales. */
export function normalizar(s: unknown): string {
  return String(s ?? "")
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .trim();
}

/** Celda CSV segura: comillas dobladas y sin fórmulas (una celda que empieza con = + - @ se antepone con '). */
export function celdaCSV(v: unknown): string {
  let s = String(v ?? "");
  if (/^[=+\-@\t\r]/.test(s)) s = "'" + s;
  return '"' + s.replace(/"/g, '""') + '"';
}

/** CSV que abre bien en Excel en español: separador ";" (la coma es el separador decimal) y BOM al guardar. */
export function aCSV(encabezados: string[], filas: unknown[][], sep = ";"): string {
  return [encabezados, ...filas].map((f) => f.map(celdaCSV).join(sep)).join("\r\n");
}

export function descargar(nombre: string, contenido: string, tipo = "text/csv;charset=utf-8"): void {
  const url = URL.createObjectURL(new Blob(["﻿" + contenido], { type: tipo }));
  const a = document.createElement("a");
  a.href = url;
  a.download = nombre;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 0);
}
