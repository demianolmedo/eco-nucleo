/**
 * El recorrido en modo captura, para `verificar.py` de la skill elementos-complejos (se abre como archivo, file://).
 * Se compila a un solo script clásico (`npm run captura:recorrido` -> salida/captura-recorrido/recorrido.js).
 * window.__piezas maneja el guion entero (120 s): seek(t) deja la figura como está en el segundo t.
 */
import { createRoot } from "react-dom/client";
import { Recorrido } from "./Recorrido";

const q = new URLSearchParams(location.search);
document.documentElement.setAttribute("data-modo", q.get("tema") === "oscuro" ? "oscuro" : "claro");
createRoot(document.getElementById("raiz")!).render(<Recorrido contestado={false} alSalir={() => {}} captura={q.has("captura")} />);
