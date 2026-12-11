/** GSAP como global y después el motor (copia sin cambios de la skill), que se registra en `window.PiezasIso`. */
import { gsap } from "./global-gsap";
import "./piezas-iso.js";
export { gsap };
export const motor = () => window.PiezasIso;
