/** Floor plans traced from where players really stood (pipeline/floor.py). No official map art. */
import { s } from "./dom";
import { shareStep, zoneShapes } from "./model";
import type { Cell, MapInfo, Point } from "./model";

const SIZE = 1000;
const PAD = 16;
const FAR = 50_000; // cm: zone shapes are cut by the floor outline, not by a radius

export interface ZoneValue { share: number; lines: string[] }
export interface MapOptions {
  info: MapInfo;
  label: string;
  values: Map<number, ZoneValue>;
  grid: Cell[] | null;
  binCm: number;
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

  const points = o.info.zones.map(([, x, y]) => turn([x, y]));
  zoneShapes(points, FAR).forEach((shape, i) => {
    // Callouts at the very same point are one zone: the pipeline counts it under the first name.
    const twins = points.flatMap(([x, y], j) => (x === points[i]![0] && y === points[i]![1] ? [j] : []));
    const spot = o.info.labels[i];
    if (twins[0] !== i || !spot) return; // no label point: nobody ever stood in this zone
    const name = twins.map((j) => o.info.zones[j]![0]).join(" / ");
    const value = o.values.get(i);
    const step = o.grid ? 0 : shareStep(value?.share ?? 0);
    const lines = [name, ...(value?.lines ?? ["not used from here"])];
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
    const half = short.length * 3.6, width = spanX * scale + 2 * PAD;
    const x = Math.min(Math.max(cx, half + 2), width - half - 2);
    label.append(s("text", { x, y: showShare ? cy - 4 : cy + 4, class: "name" }, short));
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
  const box = [spanX, spanY].map((span) => (span * scale + 2 * PAD).toFixed(0));
  return s("svg", { viewBox: `0 0 ${box.join(" ")}`, class: `map${o.grid ? " with-dots" : ""}`, role: "group", "aria-label": o.label },
    s("defs", {}, s("clipPath", { id: "floor" }, s("path", { d: outline, "clip-rule": "evenodd" }))),
    areas, borders, sites, s("path", { d: outline, class: "walls" }), dots, labels);
}
