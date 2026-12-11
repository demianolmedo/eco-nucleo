import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./diseno/tokens.css";
import "./diseno/base.css";
import "./mapa/mapa.css";
import { App } from "./App";
import { abrirEnlacesAfuera } from "./util/enlaces";

abrirEnlacesAfuera();
createRoot(document.getElementById("raiz")!).render(<StrictMode><App /></StrictMode>);
