"use strict";
const num = (n) => n.toLocaleString("es-CR");
const $ = (id) => document.getElementById(id);
const hora = (h) => (h === 0 ? "12 a. m." : h < 12 ? `${h} a. m.` : h === 12 ? "12 m. d." : `${h - 12} p. m.`);
const fecha = (s) => `${s.slice(6, 8)}/${s.slice(4, 6)}/${s.slice(0, 4)}`;
const el = (tag, text, parent) => {
  const node = document.createElement(tag);
  node.textContent = text;
  parent.append(node);
  return node;
};

function textos(d) {
  const t = d.totales;
  const menos = Math.round((1 - t.viajes_domingo / t.viajes_laborable) * 100);
  const pocas = Math.round((t.paradas_poco_servicio / t.paradas) * 100);
  const pico = d.horas.reduce((a, b) => (b.laborable > a.laborable ? b : a));
  const tarde = d.horas.slice(12).reduce((a, b) => (b.laborable > a.laborable ? b : a));
  $("entrada").textContent = `${num(t.viajes_laborable)} viajes programados en un día entre semana. Pero tener parada no es lo mismo que tener bus: en el ${pocas} % de las paradas salen menos de 16 al día.`;
  for (const [valor, nombre] of [[t.rutas, "rutas (ramales)"], [t.paradas, "paradas"], [t.viajes_semana, "viajes por semana"], [t.operadores, "operadores"]]) {
    const li = el("li", "", $("cifras"));
    el("b", num(valor), li);
    li.append(nombre);
  }
  $("p-mapa").textContent = `Cada punto es una parada; entre más oscuro, más salidas en un día laborable. ${num(t.paradas_poco_servicio)} paradas tienen menos de 16, o sea menos de una por hora en una jornada de 16 horas.`;
  $("t-horas").textContent = `El país madruga: el pico es a las ${hora(pico.hora)}`;
  $("p-horas").textContent = `Viajes según la hora en que salen de su primera parada. Entre semana hay otro pico a las ${hora(tarde.hora).replace(/\.$/, "")}. El domingo se programan ${menos} % menos viajes que un día laborable.`;
  $("p-provincias").textContent = `Rutas con al menos una parada en cada provincia. ${num(t.rutas_entre_provincias)} cruzan de provincia y se cuentan en cada una, así que la suma pasa de ${num(t.rutas)}.`;
  const sj = d.paradas_top.filter((p) => p.provincia === "San José").length;
  if (sj === d.paradas_top.length) $("t-paradas").textContent = `Las ${sj} paradas con más servicio están en San José`;
  $("version").textContent = `Versión del feed: ${d.feed.version}. Vigencia: ${fecha(d.feed.desde)} a ${fecha(d.feed.hasta)}.`;
}

function barras(id, filas) {
  const max = Math.max(...filas.map((f) => f[1]));
  for (const [nombre, valor] of filas) {
    const fila = el("div", "", $(id));
    fila.className = "fila";
    el("span", nombre, fila);
    el("i", "", el("span", "", fila)).style.width = `${(valor / max) * 100}%`;
    el("span", num(valor), fila);
  }
}

function lineas(horas) {
  const series = [["laborable", "Entre semana (martes)", "var(--serie-1)"], ["sabado", "Sábado", "var(--serie-2)"], ["domingo", "Domingo", "var(--serie-3)"]];
  const max = Math.ceil(Math.max(...horas.flatMap((h) => series.map(([k]) => h[k]))) / 1000) * 1000;
  const ancho = $("horas").clientWidth; // se dibuja al ancho real para que la letra no se encoja
  const paso = ancho < 500 ? 6 : 4;
  const x = (h) => 40 + (h / 23) * (ancho - 66);
  const y = (v) => 250 - (v / max) * 220;
  let svg = `<svg viewBox="0 0 ${ancho} 275" role="img" aria-label="Viajes que salen cada hora">`;
  for (let v = 0; v <= max; v += 1000) svg += `<line x1="40" x2="${ancho - 15}" y1="${y(v)}" y2="${y(v)}" stroke="var(--linea)"/><text x="34" y="${y(v) + 4}" text-anchor="end">${num(v)}</text>`;
  for (let h = 0; h < 24; h += paso) svg += `<text x="${x(h)}" y="270" text-anchor="middle">${hora(h)}</text>`;
  for (const [clave, , color] of series) {
    svg += `<polyline fill="none" stroke="${color}" stroke-width="2.5" points="${horas.map((h) => `${x(h.hora)},${y(h[clave])}`).join(" ")}"/>`;
  }
  $("horas").innerHTML = `${svg}</svg>`; // solo números y textos propios
  const leyenda = el("figcaption", "", $("horas"));
  for (const [, nombre, color] of series) {
    const marca = el("span", "", leyenda);
    marca.className = "punto";
    marca.style.background = color;
    leyenda.append(nombre);
  }
}

function mapa(puntos) {
  const canvas = $("mapa"), globo = $("globo");
  const tema = getComputedStyle(document.documentElement); // el canvas no entiende var()
  const niveles = [[0, "sin salidas ese día"], [1, "1 a 15"], [16, "16 a 99"], [100, "100 o más"]]
    .map(([desde, texto], i) => [desde, tema.getPropertyValue(`--mapa-${i}`).trim(), texto]);
  for (const [, color, texto] of niveles) {
    const marca = el("span", "", $("leyenda"));
    marca.className = "punto";
    marca.style.background = color;
    $("leyenda").append(texto);
  }
  // Se encuadra el territorio continental; la Isla del Coco queda fuera.
  const dentro = puntos.filter((p) => p[0] > -861000 && p[1] > 79000);
  const xs = dentro.map((p) => p[0]), ys = dentro.map((p) => p[1]);
  const [x0, x1, y0, y1] = [Math.min, Math.max].flatMap((f) => [xs.reduce((a, b) => f(a, b)), ys.reduce((a, b) => f(a, b))]).reduce((r, v, i) => { r[[0, 2, 1, 3][i]] = v; return r; }, []);
  const k = Math.cos((((y0 + y1) / 2 / 10000) * Math.PI) / 180); // corrige la longitud por latitud
  let pos = [];
  function dibujar() {
    const ancho = canvas.clientWidth, alto = canvas.clientHeight, dpr = window.devicePixelRatio || 1;
    canvas.width = ancho * dpr;
    canvas.height = alto * dpr;
    const c = canvas.getContext("2d");
    c.scale(dpr, dpr);
    const escala = Math.min((ancho - 16) / ((x1 - x0) * k), (alto - 16) / (y1 - y0));
    const mx = (ancho - (x1 - x0) * k * escala) / 2, my = (alto - (y1 - y0) * escala) / 2;
    pos = dentro.map(([lon, lat, n]) => [mx + (lon - x0) * k * escala, my + (y1 - lat) * escala, n]);
    const radio = Math.max(0.9, ancho / 700);
    for (const [px, py, n] of pos) { // vienen ordenados: las de más servicio quedan encima
      c.fillStyle = niveles.findLast((v) => n >= v[0])[1];
      c.beginPath();
      c.arc(px, py, radio, 0, 7);
      c.fill();
    }
  }
  canvas.addEventListener("pointermove", (e) => {
    let mejor = null, dist = 64;
    for (const p of pos) {
      const q = (p[0] - e.offsetX) ** 2 + (p[1] - e.offsetY) ** 2;
      if (q <= dist) [mejor, dist] = [p, q];
    }
    globo.hidden = !mejor;
    if (mejor) {
      globo.textContent = `${num(mejor[2])} salidas al día`;
      globo.style.left = `${Math.min(mejor[0] + 8, canvas.clientWidth - 140)}px`;
      globo.style.top = `${mejor[1] - 30}px`;
    }
  });
  canvas.addEventListener("pointerleave", () => (globo.hidden = true));
  let ultimo = 0;
  new ResizeObserver(() => {
    if (canvas.clientWidth !== ultimo) { ultimo = canvas.clientWidth; dibujar(); }
  }).observe(canvas);
}

async function leer(ruta) {
  const r = await fetch(ruta);
  if (!r.ok) throw new Error(`${ruta}: ${r.status}`);
  return r.json();
}

leer("data/resumen.json").then((d) => {
  textos(d);
  lineas(d.horas);
  barras("provincias", d.provincias.map((p) => [p.provincia, p.rutas]));
  barras("paradas", d.paradas_top.map((p) => [p.parada, p.salidas]));
  return leer("data/paradas.json").then(mapa);
}).catch((e) => {
  $("entrada").textContent = "No se pudieron cargar los datos.";
  console.error(e);
});
