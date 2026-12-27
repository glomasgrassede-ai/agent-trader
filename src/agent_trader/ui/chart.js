// Courbe SVG avec réticule, clavier et tableau. Les valeurs viennent du labo, déjà calculées.
import { h, table } from "/app.js";

const SPACE = "http://www.w3.org/2000/svg";
const HEIGHT = 250, TOP = 10, BOTTOM = 26, RIGHT = 14;

function s(tag, props, ...children) {
  const node = document.createElementNS(SPACE, tag);
  for (const [name, value] of Object.entries(props)) node.setAttribute(name, value);
  node.append(...children);
  return node;
}

function ticks(low, high, log) {
  if (log) {
    const found = [];
    for (let power = Math.floor(Math.log10(low)); power <= Math.ceil(Math.log10(high)); power += 1) {
      for (const step of [1, 3]) if (step * 10 ** power >= low && step * 10 ** power <= high) found.push(step * 10 ** power);
    }
    return found;
  }
  const raw = (high - low) / 4;
  const size = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].map((factor) => factor * size).find((value) => value >= raw);
  const found = [];
  for (let index = Math.ceil(low / step); index * step <= high; index += 1) found.push(index * step);
  return found;
}

const key = (color) => {
  const icon = s("svg", { viewBox: "0 0 18 8", "aria-hidden": "true" }, s("line", { x1: 1, x2: 17, y1: 4, y2: 4, class: `line s-${color}` }));
  return icon;
};

export function lineChart({ title, rows, series, band, format, day, log = false }) {
  const holder = h("div", { class: "chart" });
  const columns = [...series.map((item) => item.column), ...(band ? [band.low, band.high] : [])];
  const values = rows.flatMap((row) => columns.map((column) => row[column]));
  let low = Math.min(...values), high = Math.max(...values);
  if (log) { low *= 0.85; high *= 1.15; } else {
    const margin = Math.max((high - low) * 0.08, high * 0.0005);
    low -= margin; high += margin;
  }
  const scale = log ? Math.log : (value) => value;
  const marks = ticks(low, high, log);
  const gap = marks.length > 1 ? marks[1] - marks[0] : 1;
  const digits = log || gap >= 1 ? 0 : Math.max(2, Math.ceil(-Math.log10(gap) - 1e-9));
  const label = (value) => `${value.toLocaleString("fr-FR", { minimumFractionDigits: digits, maximumFractionDigits: Math.max(2, digits) })} $`;
  const left = 12 + Math.max(...marks.map((mark) => label(mark).length)) * 7;
  const [begin, end] = [rows[0][0], rows.at(-1)[0]];

  function draw(width) {
    const x = (time) => left + (time - begin) / (end - begin || 1) * (width - left - RIGHT);
    const y = (value) => TOP + (scale(high) - scale(value)) / (scale(high) - scale(low)) * (HEIGHT - TOP - BOTTOM);
    const path = (column) => rows.map((row, index) => `${index ? "L" : "M"}${x(row[0]).toFixed(1)} ${y(row[column]).toFixed(1)}`).join("");
    const svg = s("svg", { viewBox: `0 0 ${width} ${HEIGHT}`, role: "img", tabindex: "0", "aria-label": `${title}. Flèches gauche et droite pour lire les valeurs, tableau en dessous.` });
    for (const mark of marks) svg.append(
      s("line", { x1: left, x2: width - RIGHT, y1: y(mark), y2: y(mark), class: "grid" }),
      s("text", { x: left - 8, y: y(mark) + 4, "text-anchor": "end" }, label(mark)));
    svg.append(s("line", { x1: left, x2: width - RIGHT, y1: HEIGHT - BOTTOM, y2: HEIGHT - BOTTOM, class: "axis" }));
    const slots = Math.min(rows.length, Math.max(2, Math.floor((width - left) / 150)));
    const shown = [...new Set(Array.from({ length: slots }, (_, index) => Math.round(index * (rows.length - 1) / (slots - 1 || 1))))];
    shown.forEach((index, place) => svg.append(s("text", { x: x(rows[index][0]), y: HEIGHT - 7, "text-anchor": place === 0 ? "start" : place === shown.length - 1 ? "end" : "middle" }, day(rows[index][0]))));
    if (band) {
      const back = [...rows].reverse().map((row) => `L${x(row[0]).toFixed(1)} ${y(row[band.low]).toFixed(1)}`).join("");
      svg.append(s("path", { d: `${path(band.high)}${back}Z`, class: "band" }));
    }
    for (const item of [...series].reverse()) svg.append(
      s("path", { d: path(item.column), class: `line s-${item.color}` }),
      s("circle", { cx: x(end), cy: y(rows.at(-1)[item.column]), r: 4, class: `dot f-${item.color}` }));
    const cross = s("line", { y1: TOP, y2: HEIGHT - BOTTOM, class: "cross", visibility: "hidden" });
    svg.append(cross);
    const tip = h("div", { class: "tip", hidden: true });
    let current = rows.length - 1;
    const show = (index) => {
      current = Math.min(Math.max(index, 0), rows.length - 1);
      const row = rows[current], place = x(row[0]);
      cross.setAttribute("x1", place); cross.setAttribute("x2", place); cross.setAttribute("visibility", "visible");
      tip.replaceChildren(h("div", { class: "muted" }, day(row[0])),
        ...series.map((item) => h("div", { class: "key" }, key(item.color), h("span", {}, h("strong", {}, format(row[item.column])), item.name))),
        ...(band ? [h("div", {}, `${band.name} : ${format(row[band.low])} à ${format(row[band.high])}`)] : []));
      tip.hidden = false;
      tip.style.left = `${Math.max(0, Math.min(place > width / 2 ? place - tip.offsetWidth - 10 : place + 10, width - tip.offsetWidth))}px`;
    };
    const hide = () => { tip.hidden = true; cross.setAttribute("visibility", "hidden"); };
    svg.addEventListener("pointermove", (event) => {
      const box = svg.getBoundingClientRect();
      const time = begin + ((event.clientX - box.left) / box.width * width - left) / (width - left - RIGHT) * (end - begin);
      let nearest = 0;
      rows.forEach((row, index) => { if (Math.abs(row[0] - time) < Math.abs(rows[nearest][0] - time)) nearest = index; });
      show(nearest);
    });
    svg.addEventListener("pointerleave", hide);
    svg.addEventListener("blur", hide);
    svg.addEventListener("focus", () => { if (svg.matches(":focus-visible")) show(current); });
    svg.addEventListener("keydown", (event) => {
      const move = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
      if (move) { event.preventDefault(); show(current + move); }
    });
    holder.replaceChildren(svg, tip);
  }

  let known = 0;
  new ResizeObserver(([entry]) => {
    const width = Math.round(entry.contentRect.width);
    if (width && width !== known) { known = width; draw(width); }
  }).observe(holder);

  const legend = series.length < 2 ? null : h("div", { class: "legend" }, series.map((item) => h("span", { class: "key" }, key(item.color), item.name)), band ? h("span", {}, `Zone grise : ${band.name.toLowerCase()}`) : null);
  const head = ["Date", ...series.map((item) => item.name), ...(band ? [`${band.name}, bas`, "haut"] : [])];
  const body = () => table(head, [...rows].reverse().map((row) => [day(row[0]), ...columns.map((column) => format(row[column]))]), columns.map((_, index) => index + 1));
  const twin = h("details", { "data-key": title }, h("summary", {}, "Voir le tableau"));
  twin.addEventListener("toggle", () => { if (twin.open && twin.childElementCount === 1) twin.append(body()); });
  return h("figure", { class: "figure" }, legend, holder, twin);
}
