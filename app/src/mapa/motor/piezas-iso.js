/**
 * piezas-iso.js: motor propio de Nexo para figuras isométricas de MUCHAS piezas (skill elementos-complejos).
 * Sin dependencias para dibujar; GSAP (global `gsap`) solo para la línea de tiempo y la reacción al puntero.
 *
 * Cada pieza es <g data-pieza="nombre" data-grupo="estacion"> con tres niveles anidados, para que nada se pise:
 *   g.pz  -> lo mueve la línea de tiempo maestra (llegar, separarse, volver a unirse)
 *   g.wk  -> lo mueve el "trabajo" de la figura (auricular que sube, tickets que avanzan)
 *   g.pt  -> lo mueve el puntero o la conversación (enfocar una estación)
 * El orden de pintado es el orden en que se declaran las piezas: de atrás hacia adelante y de abajo hacia arriba.
 *
 * Ejes: x baja hacia la derecha, y baja hacia la izquierda, z sube. Se ven la tapa, la cara x+ (derecha) y la y+ (izquierda).
 * Uso mínimo:
 *   const E = PiezasIso(svg, { escala: 40, origen: [514, 300] });
 *   E.caja("base", "telefono", [7, 1.2, 0.15], [4.2, 2.8, 0.7], { tono: "acero" });
 *   const tl = E.armar({ dur: 10, trabajo(tl, E) { ... } });
 *   E.vivir(tl, { escenario: document.querySelector("#escenario") });
 */
(function (global) {
  "use strict";
  var NS = "http://www.w3.org/2000/svg", C30 = 0.8660254, R2 = 1.41421356;
  // tapa, cara izquierda (y+), cara derecha (x+), trazo. Paleta "Noche y naranja": el naranja es solo acento.
  var TONOS = {
    noche: ["#15233A", "#0F1B2E", "#0A1424", "rgba(159,176,200,.42)"],
    acero: ["#2C4870", "#1E3350", "#172A44", "rgba(159,176,200,.55)"],
    acero2: ["#3D6194", "#2A4670", "#1F3757", "rgba(190,205,228,.6)"],
    vidrio: ["#A9B8CF", "#7C90AE", "#5F7391", "rgba(247,243,236,.55)"],
    papel: ["#F7F3EC", "#D9D3C6", "#BDB6A7", "rgba(11,19,32,.35)"],
    naranja: ["#FDA65B", "#F97316", "#C2570C", "rgba(255,226,196,.7)"],
  };

  function PiezasIso(svg, cfg) {
    cfg = cfg || {};
    var s = cfg.escala || 40, ox = (cfg.origen || [600, 300])[0], oy = (cfg.origen || [600, 300])[1];
    var tonos = Object.assign({}, TONOS, cfg.tonos || {});
    var piezas = [], grupos = {}, off = [0, 0, 0], defs = el("defs", {}, svg);
    var escena = el("g", { class: "pi-escena" }, svg), suelo = el("g", { class: "pi-capa" }, escena), aire = el("g", { class: "pi-capa pi-aire" }, escena);
    Object.keys(tonos).forEach(function (k) { // degradado horizontal para los cilindros
      var g = el("linearGradient", { id: "pi-cil-" + k, x1: 0, x2: 1, y1: 0, y2: 0 }, defs);
      el("stop", { offset: 0, "stop-color": tonos[k][1] }, g); el("stop", { offset: 0.55, "stop-color": tonos[k][0] }, g); el("stop", { offset: 1, "stop-color": tonos[k][2] }, g);
    });

    function el(tag, attrs, padre) { var e = document.createElementNS(NS, tag); for (var k in attrs) e.setAttribute(k, attrs[k]); if (padre) padre.appendChild(e); return e; }
    /** Mundo -> pantalla (unidades del viewBox). */
    function P(x, y, z) { return [ox + (x - y) * C30 * s, oy + ((x + y) * 0.5 - (z || 0)) * s]; }
    /** Un desplazamiento del mundo como {x, y} de pantalla: la proyección es lineal, así que mover una pieza es trasladar su <g>. */
    function D(v) { return { x: (v[0] - v[1]) * C30 * s, y: ((v[0] + v[1]) * 0.5 - (v[2] || 0)) * s }; }
    /** Desde acá, las posiciones que se declaren se corren [dx, dy, dz]: para ubicar una estación entera sin reescribirla. `L` da el punto ya corrido. */
    function correr(v) { off = v || [0, 0, 0]; }
    function L(x, y, z) { return [x + off[0], y + off[1], (z || 0) + off[2]]; }
    function pts(a) { return a.map(function (p) { return p[0].toFixed(1) + "," + p[1].toFixed(1); }).join(" "); }

    function nueva(nombre, grupo, centro, o) {
      o = o || {};
      if (o.en) return { g: o.en.pt, hija: true }; // dibuja dentro de otra pieza: no cuenta como pieza
      var pz = el("g", { class: "pz", "data-pieza": nombre, "data-grupo": grupo }, o.aire ? aire : suelo), wk = el("g", { class: "wk" }, pz), pt = el("g", { class: "pt" }, wk);
      var p = { nombre: nombre, grupo: grupo, pz: pz, wk: wk, pt: pt, g: pt, c: centro, exp: o.exp || null, desde: o.desde || null, llega: o.llega !== false, k: piezas.length, aire: !!o.aire };
      piezas.push(p); (grupos[grupo] = grupos[grupo] || []).push(p);
      return p;
    }
    /** Caja: esquina mínima [x, y, z] y tamaño [ancho x, fondo y, alto z]. */
    function caja(nombre, grupo, pos, tam, o) {
      o = o || {}; pos = L(pos[0], pos[1], pos[2]);
      var x = pos[0], y = pos[1], z = pos[2], w = tam[0], d = tam[1], h = tam[2], t = tonos[o.tono || "acero"];
      var p = nueva(nombre, grupo, [x + w / 2, y + d / 2, z + h / 2], o), g = p.g, a = { stroke: t[3], "stroke-width": 1, "stroke-linejoin": "round", "vector-effect": "non-scaling-stroke" };
      if (o.alfa != null) a["fill-opacity"] = o.alfa;
      el("polygon", Object.assign({ points: pts([P(x, y + d, z), P(x + w, y + d, z), P(x + w, y + d, z + h), P(x, y + d, z + h)]), fill: t[1], class: "c-izq" }, a), g);
      el("polygon", Object.assign({ points: pts([P(x + w, y, z), P(x + w, y + d, z), P(x + w, y + d, z + h), P(x + w, y, z + h)]), fill: t[2], class: "c-der" }, a), g);
      el("polygon", Object.assign({ points: pts([P(x, y, z + h), P(x + w, y, z + h), P(x + w, y + d, z + h), P(x, y + d, z + h)]), fill: t[0], class: "c-tapa" }, a), g);
      return p;
    }
    /** Cilindro de pie: centro de la base [x, y, z], radio y alto. */
    function cil(nombre, grupo, base, r, h, o) {
      o = o || {}; base = L(base[0], base[1], base[2]);
      var t = tonos[o.tono || "acero"], k = o.tono || "acero", p = nueva(nombre, grupo, [base[0], base[1], base[2] + h / 2], o), g = p.g;
      var a = P(base[0], base[1], base[2]), b = P(base[0], base[1], base[2] + h), rx = r * C30 * R2 * s, ry = r * 0.5 * R2 * s, st = { stroke: t[3], "stroke-width": 1, "vector-effect": "non-scaling-stroke" };
      if (o.alfa != null) st["fill-opacity"] = o.alfa;
      el("path", Object.assign({ d: "M" + (b[0] - rx) + "," + b[1] + "L" + (a[0] - rx) + "," + a[1] + "A" + rx + "," + ry + " 0 0 0 " + (a[0] + rx) + "," + a[1] + "L" + (b[0] + rx) + "," + b[1] + "Z", fill: "url(#pi-cil-" + k + ")", class: "c-lado" }, st), g);
      el("ellipse", Object.assign({ cx: b[0], cy: b[1], rx: rx, ry: ry, fill: t[0], class: "c-tapa" }, st), g);
      return p;
    }
    /** Anillo acostado en el plano (ondas, halos, pistas). */
    function anillo(nombre, grupo, centro, r, o) {
      o = o || {}; centro = L(centro[0], centro[1], centro[2]);
      var p = nueva(nombre, grupo, centro, o), c = P(centro[0], centro[1], centro[2]);
      p.forma = el("ellipse", { cx: c[0], cy: c[1], rx: r * C30 * R2 * s, ry: r * 0.5 * R2 * s, fill: "none", stroke: o.color || tonos.naranja[1], "stroke-width": o.grosor || 2, "vector-effect": "non-scaling-stroke", "stroke-dasharray": o.punteada ? "5 7" : "none" }, p.g);
      return p;
    }
    /** Línea por puntos del mundo (cables, conectores, arcos). `p.poner(puntos)` la redibuja; `p.largo` sirve para dibujarla de a poco. */
    function linea(nombre, grupo, puntos, o) {
      o = o || {}; puntos = puntos.map(function (v) { return L(v[0], v[1], v[2]); });
      var c = puntos[Math.floor(puntos.length / 2)], p = nueva(nombre, grupo, c, o);
      p.forma = el("path", { fill: "none", stroke: o.color || "rgba(159,176,200,.6)", "stroke-width": o.grosor || 1.6, "stroke-linecap": "round", "stroke-linejoin": "round", "vector-effect": "non-scaling-stroke", "stroke-dasharray": o.punteada ? "2 9" : "none" }, p.g);
      p.poner = function (q) { p.puntos = q; p.forma.setAttribute("d", "M" + q.map(function (v) { var u = P(v[0], v[1], v[2]); return u[0].toFixed(1) + "," + u[1].toFixed(1); }).join("L")); };
      p.poner(puntos);
      /** Punto del recorrido en u (0..1), como desplazamiento de pantalla desde el primer punto: para llevar paquetes por el conector. */
      p.en = function (u) { var q = p.puntos, f = Math.min(q.length - 1.0001, Math.max(0, u) * (q.length - 1)), i = Math.floor(f), m = f - i, a = q[i], b = q[i + 1]; return D([a[0] + (b[0] - a[0]) * m - q[0][0], a[1] + (b[1] - a[1]) * m - q[0][1], a[2] + (b[2] - a[2]) * m - q[0][2]]); };
      return p;
    }

    /** Centro de una estación y vector de separación automático de cada pieza: hacia afuera de su estación y hacia arriba por capas. */
    function calcular() {
      var todo = [0, 0, 0], n = 0;
      piezas.forEach(function (p) { if (!p.aire) { todo[0] += p.c[0]; todo[1] += p.c[1]; n++; } });
      todo[0] /= n; todo[1] /= n;
      Object.keys(grupos).forEach(function (k) {
        var g = grupos[k], c = [0, 0, 0];
        g.forEach(function (p) { c[0] += p.c[0] / g.length; c[1] += p.c[1] / g.length; c[2] += p.c[2] / g.length; });
        g.centro = c; var q = P(c[0], c[1], c[2]); g.px = q;
        g.forEach(function (p, i) {
          if (!p.exp) p.exp = [(p.c[0] - c[0]) * 0.55 + (c[0] - todo[0]) * 0.16, (p.c[1] - c[1]) * 0.55 + (c[1] - todo[1]) * 0.16, 0.35 + (i / g.length) * 2.6];
          p.expPx = D(p.exp);
        });
      });
    }

    /**
     * La línea de tiempo maestra, pausada y determinista (sirve igual para web, captura cuadro a cuadro y HyperFrames):
     * llegan -> [trabajo de la figura] -> se separan -> vuelven a unirse -> [cierre de la figura].
     */
    function armar(o) {
      o = Object.assign({ dur: 10, llegan: [0, 2.8], separan: [6.4, 7.5], unen: [7.9, 8.9] }, o || {});
      calcular();
      if (o.encuadrar !== false) { var bb = escena.getBBox(), m = o.margen != null ? o.margen : 36; svg.setAttribute("viewBox", [bb.x - m, bb.y - m, bb.width + 2 * m, bb.height + 2 * m].map(Math.round).join(" ")); } // el viewBox se ajusta a la figura en reposo
      var tl = gsap.timeline({ paused: true, defaults: { overwrite: false } }), N = piezas.filter(function (p) { return p.llega; }).length, i = 0;
      piezas.forEach(function (p) {
        if (!p.llega) { gsap.set(p.pz, { opacity: 0 }); return; }
        var de = D(p.desde || [0, 0, 6.5]), t = o.llegan[0] + (i++ / N) * (o.llegan[1] - o.llegan[0] - 0.7);
        tl.fromTo(p.pz, { x: de.x, y: de.y, opacity: 0 }, { x: 0, y: 0, opacity: 1, duration: 0.7, ease: "back.out(1.3)", immediateRender: true }, t);
      });
      if (o.trabajo) o.trabajo(tl, api);
      var paso = (o.separan[1] - o.separan[0] - 0.75) / piezas.length;
      piezas.forEach(function (p, k) {
        tl.to(p.pz, { x: p.expPx.x, y: p.expPx.y, duration: 0.75, ease: "power3.inOut" }, o.separan[0] + k * paso);
        tl.to(p.pz, { x: 0, y: 0, duration: 0.7, ease: "power3.inOut" }, o.unen[0] + (piezas.length - 1 - k) * ((o.unen[1] - o.unen[0] - 0.7) / piezas.length));
      });
      if (o.cierre) o.cierre(tl, api);
      tl.set({}, {}, o.dur); // fija la duración total
      api.tl = tl; api.dur = o.dur;
      return tl;
    }

    /** Enfoca una estación (puntero o conversación): sus piezas se separan un poco y se marcan; null suelta. */
    var foco = null, reducido = global.matchMedia && global.matchMedia("(prefers-reduced-motion: reduce)").matches;
    function enfocar(nombre) {
      if (nombre === foco) return; foco = nombre;
      Object.keys(grupos).forEach(function (k) {
        var on = k === nombre;
        grupos[k].forEach(function (p, i) {
          p.pz.classList.toggle("activa", on);
          gsap.to(p.pt, { x: on ? p.expPx.x * 0.42 : 0, y: on ? p.expPx.y * 0.42 : 0, duration: reducido ? 0 : 0.55, delay: reducido ? 0 : i * 0.012, ease: "power3.out", overwrite: true });
        });
      });
      svg.dispatchEvent(new CustomEvent("piezas:foco", { detail: nombre }));
    }

    /**
     * Pone la figura a vivir en una página. Modos por URL: ?captura=1 (pausada, se adelanta con __piezas.seek),
     * ?scroll=1 (la maneja ScrollTrigger con la sección anclada). Sin nada: se reproduce en bucle, se pausa fuera de
     * pantalla y responde al puntero. Con prefers-reduced-motion queda armada y quieta.
     */
    function vivir(tl, o) {
      o = o || {};
      var q = new URLSearchParams(global.location.search), captura = q.has("captura"), conScroll = q.has("scroll") && global.ScrollTrigger, esc = o.escenario || svg.parentNode;
      global.__piezas = { total: piezas.length, grupos: Object.keys(grupos), dur: api.dur, tl: tl, seek: function (t) { tl.seek(t, false); }, enfocar: enfocar, modo: captura ? "captura" : reducido ? "reducido" : conScroll ? "scroll" : "bucle" };
      if (captura) { tl.seek(0, false); return; }
      if (reducido) { tl.seek(o.quieta != null ? o.quieta : 6.2, false); } // armada y trabajando, sin moverse
      else if (conScroll) {
        gsap.registerPlugin(global.ScrollTrigger);
        global.ScrollTrigger.create({ trigger: esc, start: "top top", end: "+=" + (o.recorrido || 2400), pin: true, scrub: 0.6, animation: tl });
      } else {
        tl.repeat(-1).repeatDelay(0.8).play();
        if (global.IntersectionObserver) new IntersectionObserver(function (e) { e[0].isIntersecting && !document.hidden ? tl.play() : tl.pause(); }).observe(esc);
        document.addEventListener("visibilitychange", function () { document.hidden ? tl.pause() : tl.play(); });
      }
      // puntero: la estación más cercana se abre; la capa del aire se mueve más que la del suelo (profundidad)
      var mx = gsap.quickTo(suelo, "x", { duration: 0.6, ease: "power3" }), my = gsap.quickTo(suelo, "y", { duration: 0.6, ease: "power3" }), ax = gsap.quickTo(aire, "x", { duration: 0.6, ease: "power3" }), ay = gsap.quickTo(aire, "y", { duration: 0.6, ease: "power3" });
      function alMover(ev) {
        var m = svg.getScreenCTM(); if (!m) return;
        var pt = new DOMPoint(ev.clientX, ev.clientY).matrixTransform(m.inverse()), mejor = null, dm = o.radio || 170;
        Object.keys(grupos).forEach(function (k) { if (o.estaciones && o.estaciones.indexOf(k) < 0) return; var g = grupos[k], d = Math.hypot(pt.x - g.px[0], pt.y - g.px[1]); if (d < dm) { dm = d; mejor = k; } });
        enfocar(mejor);
        if (!reducido) { var vb = svg.viewBox.baseVal, nx = (pt.x - vb.x) / vb.width - 0.5, ny = (pt.y - vb.y) / vb.height - 0.5; mx(-nx * 10); my(-ny * 8); ax(-nx * 26); ay(-ny * 20); }
      }
      esc.addEventListener("pointermove", alMover); esc.addEventListener("pointerdown", alMover);
      esc.addEventListener("pointerleave", function () { enfocar(null); if (!reducido) { mx(0); my(0); ax(0); ay(0); } });
    }

    var api = { P: P, D: D, L: L, correr: correr, caja: caja, cil: cil, anillo: anillo, linea: linea, piezas: piezas, grupos: grupos, armar: armar, enfocar: enfocar, vivir: vivir, tonos: tonos, el: el, defs: defs };
    return api;
  }
  global.PiezasIso = PiezasIso;
})(window);
