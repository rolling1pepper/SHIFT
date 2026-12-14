/** Floor plans traced from where players really stood (pipeline/floor.py). No official map art. */
import { s } from "./dom";
import { iconPath } from "./icons";
import { shareStep, spread, zoneShapes } from "./model";
import type { Cell, MapInfo, Point } from "./model";

const SIZE = 1000;
const PAD = 16;
const MARKER = 19; // radius
const FAR = 50_000; // cm: zone shapes are cut by the floor outline, not by a radius

export interface ZoneValue { share: number; lines: string[] }
/** One habit drawn on the overview: an icon with a ring that fills up with the share of rounds. */
export interface Marker { key: string; icon: string; at: Point; share: number; text?: string; lines: string[]; onPick: () => void }
export interface MapOptions {
  info: MapInfo;
  label: string;
  values: Map<number, ZoneValue>;
  grid: Cell[] | null;
  markers: Marker[] | null;
  binCm: number;
  compact: boolean; // narrow screens: bigger icons
  selected: number | null;
  onSelect: (zone: number) => void;
  showTip: (target: Element, lines: string[]) => void;
  hideTip: () => void;
}

/** Same orientation as the in-game minimap: screen x = game y, screen y = -game x. */
const turn = ([x, y]: Point): Point => [y, -x];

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
  const sites = s("g", { "clip-path": "url(#floor)", class: "sites" });
  const dots = s("g"), labels = s("g", { class: "labels", "aria-hidden": "true" });

  const radius = o.compact ? MARKER * 1.7 : MARKER;
  const width = spanX * scale + 2 * PAD, height = spanY * scale + 2 * PAD;
  const homes = (o.markers ?? []).map((m) => px(turn(m.at)));
  const places = spread(homes, 2 * radius + (o.compact ? 26 : 18), width, height);

  const points = o.info.zones.map(([, x, y]) => turn([x, y]));
  zoneShapes(points, FAR).forEach((shape, i) => {
    // Callouts at the very same point are one zone: the pipeline counts it under the first name.
    const twins = points.flatMap(([x, y], j) => (x === points[i]![0] && y === points[i]![1] ? [j] : []));
    const spot = o.info.labels[i];
    if (twins[0] !== i || !spot) return; // no label point: nobody ever stood in this zone
    const name = twins.map((j) => o.info.zones[j]![0]).join(" / ");
    const value = o.values.get(i);
    const step = o.grid || o.markers ? 0 : shareStep(value?.share ?? 0);
    const lines = [name, ...(value?.lines ?? ["not seen here in 3 or more matches"])];
    const tip = () => o.showTip(label, lines);
    const label = s("g", { class: `label on-${step}${value ? " used" : ""}` });
    areas.append(s("path", {
      d: path([shape]), class: `zone step-${step}${o.selected === i ? " selected" : ""}`,
      ...(value ? { tabindex: 0, role: "button", "data-key": `zone:${i}`, "aria-label": lines.join(", ") } : {}),
      onpointerenter: tip, onpointerleave: o.hideTip, onfocus: tip, onblur: o.hideTip,
      onclick: () => value && o.onSelect(i),
      onkeydown: (e) => {
        if (!value || !["Enter", " "].includes((e as KeyboardEvent).key)) return;
        e.preventDefault();
        o.onSelect(i);
      },
    }));
    borders.append(s("path", { d: path([shape]), class: o.selected === i ? "selected" : "" }));

    const [cx, cy] = px(turn(spot));
    const showShare = value !== undefined && !o.grid && step >= 2;
    const short = name.replace(/^(Att|Def)\w+ Side /, "$1. ");
    // Names near the edge of the drawing are anchored so that they stay inside it.
    const half = short.length * 3.6;
    const x = Math.min(Math.max(cx, half + 2), width - half - 2);
    // On the overview a name steps aside for the icons, or is left out: the tooltip still has it.
    const free = (y: number) => places.every(([mx, my]) =>
      Math.abs(mx - x) > radius + half || y < my - radius - 4 || y - 12 > my + radius + 16);
    const y = [0, -16, 16, -32, 32, -48, 48].map((d) => cy + d + (showShare ? -4 : 4)).find(free);
    if (y !== undefined) label.append(s("text", { x, y, class: "name" }, short));
    if (showShare) label.append(s("text", { x, y: cy - 2, dy: "1em", class: "pct" }, `${Math.round(value.share * 100)}%`));
    labels.append(label);
  });

  for (const [letter, ring] of Object.entries(o.info.site_areas)) {
    sites.append(s("path", { d: path([ring.map(turn)]) }, s("title", {}, `Plant area ${letter}`)));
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
    const around = 2 * Math.PI * radius;
    const node = s("g", { transform: `translate(${x.toFixed(1)} ${y.toFixed(1)})`, class: "marker", tabindex: 0, role: "button",
      "data-key": `marker:${m.key}`, "data-marker": m.key, "aria-label": m.lines.join(", "),
      onclick: m.onPick, onpointerleave: o.hideTip, onblur: o.hideTip,
      onpointerenter: () => o.showTip(node, m.lines), onfocus: () => o.showTip(node, m.lines),
      onkeydown: (e) => {
        if (!["Enter", " "].includes((e as KeyboardEvent).key)) return;
        e.preventDefault();
        m.onPick();
      },
    },
    s("circle", { r: radius, class: "disc" }),
    s("circle", { r: radius, class: "ring", transform: "rotate(-90)", "stroke-dasharray": `${m.share * around} ${around}` }),
    iconPath(m.icon, radius),
    s("text", { y: radius + (o.compact ? 20 : 14) }, m.text ?? `${Math.round(m.share * 100)}%`));
    marks.append(node);
  });
  const box = [spanX, spanY].map((span) => (span * scale + 2 * PAD).toFixed(0));
  return s("svg", { viewBox: `0 0 ${box.join(" ")}`, class: `map${o.grid || o.markers ? " covered" : ""}`, role: "group", "aria-label": o.label },
    s("defs", {}, s("clipPath", { id: "floor" }, s("path", { d: outline, "clip-rule": "evenodd" }))),
    areas, borders, sites, s("path", { d: outline, class: "walls" }), dots, labels, marks);
}
