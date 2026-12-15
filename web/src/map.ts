/** Floor plans traced from where players really stood (pipeline/floor.py). No official map art. */
import { s } from "./dom";
import { iconPath } from "./icons";
import { shareStep, spread } from "./model";
import type { Cell, MapInfo, Point } from "./model";

const SIZE = 1000;
const PAD = 16;
const MARKER = 19; // half the side of a sign
const NAME = 12; // font size of a zone name

export interface ZoneValue { share: number; lines: string[] }
/** One habit drawn on the overview: a sign that fills up with the share of rounds, and a plate with the number. */
export interface Marker { key: string; icon: string; at: Point; share: number; text?: string; lines: string[]; onPick: () => void }
export interface MapOptions {
  info: MapInfo;
  label: string;
  values: Map<number, ZoneValue>;
  grid: Cell[] | null;
  markers: Marker[] | null;
  binCm: number;
  zoom: number; // icons and letters grow by this much where the map is drawn small
  selected: number | null;
  onSelect: (zone: number) => void;
  showTip: (target: Element, lines: string[]) => void;
  hideTip: () => void;
}

/** Same orientation as the in-game minimap: screen x = game y, screen y = -game x. */
const turn = ([x, y]: Point): Point => [y, -x];

/** A small outline of a map's floor, for lists: the shape is quicker to know than the name. */
export function thumb(info: MapInfo, size = 30): SVGElement {
  const floor = info.floor.map((ring) => ring.map(turn));
  const corners = floor.flat();
  const xs = corners.map((p) => p[0]), ys = corners.map((p) => p[1]);
  const x0 = Math.min(...xs), y0 = Math.min(...ys), span = Math.max(Math.max(...xs) - x0, Math.max(...ys) - y0);
  const d = floor.map((ring) => `M${ring.map(([x, y]) => `${((x - x0) / span * 100).toFixed(1)} ${((y - y0) / span * 100).toFixed(1)}`).join("L")}Z`).join("");
  return s("svg", { viewBox: "-4 -4 108 108", width: size, height: size, class: "thumb", "aria-hidden": "true" },
    s("path", { d, "fill-rule": "evenodd" }));
}

export function drawMap(o: MapOptions): SVGElement {
  const floor = o.info.floor.map((ring) => ring.map(turn));
  const corners = floor.flat();
  const xs = corners.map((p) => p[0]), ys = corners.map((p) => p[1]);
  const x0 = Math.min(...xs), y0 = Math.min(...ys);
  const spanX = Math.max(...xs) - x0, spanY = Math.max(...ys) - y0;
  const scale = (SIZE - 2 * PAD) / Math.max(spanX, spanY);
  const px = ([x, y]: Point): Point => [PAD + (x - x0) * scale, PAD + (y - y0) * scale];
  const path = (rings: Point[][]) =>
    rings.map((ring) => `M${ring.map((p) => px(p).map((v) => v.toFixed(1)).join(" ")).join("L")}Z`).join("");
  const outline = path(floor);

  const areas = s("g", { "clip-path": "url(#floor)" });
  const borders = s("g", { "clip-path": "url(#floor)", class: "borders" });
  const sites = s("g", { "clip-path": "url(#floor)", class: "plants" });
  const dots = s("g"), labels = s("g", { class: "labels", "aria-hidden": "true" });

  const radius = MARKER * o.zoom, font = NAME * o.zoom, plate = 17 * o.zoom;
  const width = spanX * scale + 2 * PAD, height = spanY * scale + 2 * PAD;
  const homes = (o.markers ?? []).map((m) => px(turn(m.at)));
  const places = spread(homes, 2 * radius + plate + 2, width, height);

  const written: { x: number; y: number; half: number }[] = [];
  const points = o.info.zones.map(([, x, y]) => turn([x, y]));
  // Zones come from the pipeline: a place belongs to the callout one reaches first on foot, so borders never cross a wall.
  o.info.zone_shapes.forEach((rings, i) => {
    // Callouts at the very same point are one zone: the pipeline counts it under the first name.
    const twins = points.flatMap(([x, y], j) => (x === points[i]![0] && y === points[i]![1] ? [j] : []));
    const spot = o.info.labels[i];
    if (twins[0] !== i || !spot || !rings.length) return; // no label point: nobody ever stood in this zone
    const shape = path(rings.map((ring) => ring.map(turn)));
    const name = twins.map((j) => o.info.zones[j]![0]).join(" / ");
    const value = o.values.get(i);
    const step = o.grid || o.markers ? 0 : shareStep(value?.share ?? 0);
    const lines = [name, ...(value?.lines ?? ["not seen here in 3 or more matches"])];
    const tip = () => o.showTip(label, lines);
    const label = s("g", { class: `label on-${step}${value ? " used" : ""}` });
    areas.append(s("path", {
      d: shape, "fill-rule": "evenodd", class: `zone step-${step}${o.selected === i ? " selected" : ""}`,
      ...(value ? { tabindex: 0, role: "button", "data-key": `zone:${i}`, "aria-label": lines.join(", ") } : {}),
      onpointerenter: tip, onpointerleave: o.hideTip, onfocus: tip, onblur: o.hideTip,
      onclick: () => value && o.onSelect(i),
      onkeydown: (e) => {
        if (!value || !["Enter", " "].includes((e as KeyboardEvent).key)) return;
        e.preventDefault();
        o.onSelect(i);
      },
    }));
    borders.append(s("path", { d: shape, class: o.selected === i ? "selected" : "" }));

    const [cx, cy] = px(turn(spot));
    const showShare = value !== undefined && !o.grid && step >= 2;
    const short = name.replace(/^(Att|Def)\w+ Side /, "$1. ");
    // Names near the edge of the drawing are anchored so that they stay inside it.
    const half = short.length * font * .28;
    const x = Math.min(Math.max(cx, half + 2), width - half - 2);
    // On the overview a name steps aside for the icons, or is left out: the tooltip still has it.
    const free = (y: number) => places.every(([mx, my]) =>
      Math.abs(mx - x) > radius + half || y < my - radius - 4 || y - font > my + radius + plate) &&
      written.every((w) => Math.abs(w.x - x) > w.half + half + 4 || Math.abs(w.y - y) > font);
    const y = [0, -16, 16, -32, 32, -48, 48].map((d) => cy + d * o.zoom + (showShare ? -4 : 4)).find(free);
    if (y !== undefined) {
      label.append(s("text", { x, y, class: "name", "font-size": font }, short));
      written.push({ x, y, half });
    }
    if (showShare) {
      label.append(s("text", { x, y: cy - 2, dy: "1em", class: "pct", "font-size": font * 1.45 }, `${Math.round(value.share * 100)}%`));
      written.push({ x, y: cy - 2 + font * 1.45, half: font * 1.3 });
    }
    labels.append(label);
  });

  for (const [letter, rings] of Object.entries(o.info.site_areas)) {
    sites.append(s("path", { d: path(rings.map((ring) => ring.map(turn))), "fill-rule": "evenodd" }, s("title", {}, `Plant area ${letter}`)));
  }

  const cells = [...(o.grid ?? [])].sort((a, b) => b.casts - a.casts);
  for (const c of cells) {
    const [cx, cy] = px(turn([c.x, c.y]));
    dots.append(s("circle", {
      cx, cy, r: Math.max(4, Math.sqrt(c.casts / cells[0]!.casts) * 17), class: "dot",
      onpointerenter: (e) => o.showTip(e.currentTarget as Element,
        [`Square of ${o.binCm / 100} m`, c.casts === 1 ? "1 use" : `${c.casts} uses`]),
      onpointerleave: o.hideTip,
    }));
  }
  const marks = s("g", { class: "marks" });
  // Lines first, so that no line crosses an icon.
  places.forEach(([x, y], i) => {
    const [hx, hy] = homes[i]!;
    if (Math.hypot(x - hx, y - hy) > 6) marks.append(s("path", { class: "leader", d: `M${hx} ${hy}L${x} ${y}` }), s("circle", { class: "anchor", cx: hx, cy: hy, r: 3.5 }));
  });
  o.markers?.forEach((m, i) => {
    const [x, y] = places[i]!;
    const text = m.text ?? `${Math.round(m.share * 100)}%`, side = 2 * radius;
    const wide = Math.max(side, text.length * plate * .52 + 8 * o.zoom), filled = side * Math.min(m.share, 1);
    const node = s("g", { transform: `translate(${x.toFixed(1)} ${y.toFixed(1)})`, class: "marker", tabindex: 0, role: "button", style: `--i:${i}`,
      "data-key": `marker:${m.key}`, "data-marker": m.key, "aria-label": m.lines.join(", "),
      onclick: m.onPick, onpointerleave: o.hideTip, onblur: o.hideTip,
      onpointerenter: () => o.showTip(node, m.lines), onfocus: () => o.showTip(node, m.lines),
      onkeydown: (e) => {
        if (!["Enter", " "].includes((e as KeyboardEvent).key)) return;
        e.preventDefault();
        m.onPick();
      },
    },
    s("rect", { x: -radius, y: -radius, width: side, height: side, class: "back" }),
    s("rect", { x: -radius, y: radius - filled, width: side, height: filled, class: "fill" }),
    iconPath(m.icon, radius * 1.35),
    s("rect", { x: -radius, y: -radius, width: side, height: side, class: "frame" }),
    s("rect", { x: -wide / 2 - 1.2, y: radius, width: wide + 2.4, height: plate, class: "plate" }),
    s("text", { y: radius + plate * .79, "font-size": plate * .82 }, text));
    marks.append(node);
  });
  const box = [spanX, spanY].map((span) => (span * scale + 2 * PAD).toFixed(0));
  return s("svg", { viewBox: `0 0 ${box.join(" ")}`, class: `map${o.grid || o.markers ? " covered" : ""}`, role: "group", "aria-label": o.label },
    s("defs", {}, s("clipPath", { id: "floor" }, s("path", { d: outline, "clip-rule": "evenodd" }))),
    areas, borders, sites, s("path", { d: outline, class: "walls" }), dots, labels, marks);
}
