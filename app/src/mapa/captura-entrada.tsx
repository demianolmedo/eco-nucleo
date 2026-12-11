/**
 * Página del mapa en modo captura, para `verificar.py` de la skill elementos-complejos (se abre como archivo, file://).
 * Se compila a un solo script clásico (`npm run captura` -> src/mapa/captura.js). Equipo de ejemplo de 4 agentes del núcleo doble.
 * Modo "demo": la línea maestra trae el trabajo de cada puesto y el despiece de una ficha (Ventas, pestaña Memoria).
 */
import { createRoot } from "react-dom/client";
import { crearEquipoDoble } from "../api/doble-equipo";
import { Mapa, paraElMapa } from "./Mapa";

const q = new URLSearchParams(location.search);
const n = Math.max(1, Math.min(20, Number(q.get("agentes")) || 4));
const eq = crearEquipoDoble(n).equipo();
const { dibujados, mas } = paraElMapa(eq.agentes);
const tema = q.get("tema") === "claro" ? "claro" : "oscuro";
document.documentElement.setAttribute("data-modo", tema);
createRoot(document.getElementById("raiz")!).render(
  <Mapa agentes={dibujados} mas={mas} alMas={() => {}} tema={tema} abierto={null} pestana="identidad" sitioBorrador={false} modo={q.has("app") ? "app" : "demo"} alAbrir={() => {}} />,
);
