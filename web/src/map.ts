/** Our own schematic of a VALORANT map, drawn from callout points. No official art. */
import { s } from "./dom";
import { centroid, schematicRadius, shareStep, zoneShapes } from "./model";
import type { Cell, MapInfo, Point } from "./model";

const SIZE = 820;
const PAD = 14;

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

export function drawMap(o: MapOptions): SVGElement {
  // Same orientation as the in-game minimap: screen x = game y, screen y = -game x.
  const points = o.info.zones.map(([, x, y]): Point => [y, -x]);
  const shapes = zoneShapes(points, schematicRadius(points));
  const extent = [...shapes.flat(), ...(o.grid ?? []).map((c): Point => [c.y, -c.x])];
  const xs = extent.map((p) => p[0]), ys = extent.map((p) => p[1]);
  const x0 = Math.min(...xs), y0 = Math.min(...ys);
  const spanX = Math.max(...xs) - x0, spanY = Math.max(...ys) - y0;
  const scale = (SIZE - 2 * PAD) / Math.max(spanX, spanY);
  const px = ([x, y]: Point): Point => [PAD + (x - x0) * scale, PAD + (y - y0) * scale];

  const areas = s("g"), labels = s("g", { class: "labels", "aria-hidden": "true" }), dots = s("g", o.grid ? { class: "dots" } : {});
  shapes.forEach((shape, i) => {
    // Callouts at the very same point are one zone: the pipeline counts it under the first name.
    const twins = points.flatMap(([x, y], j) => (x === points[i]![0] && y === points[i]![1] ? [j] : []));
    if (twins[0] !== i) return;
    const name = twins.map((j) => o.info.zones[j]![0]).join(" / ");
    const value = o.values.get(i);
    const step = o.grid ? 0 : shareStep(value?.share ?? 0);
    const lines = [name, ...(value?.lines ?? ["not used from here"])];
    const tip = (e: Event) => o.showTip(e.currentTarget as Element, lines);
    areas.append(s("polygon", {
      points: shape.map((p) => px(p).map((v) => v.toFixed(1)).join(",")).join(" "),
      class: `zone step-${step}${o.selected === i ? " selected" : ""}`,
      ...(value ? { tabindex: 0, role: "button", "data-key": `zone:${i}`, "aria-label": lines.join(", ") } : {}),
      onpointerenter: tip, onpointerleave: o.hideTip, onfocus: tip, onblur: o.hideTip,
      onclick: () => value && o.onSelect(i),
      onkeydown: (e) => {
        if (!value || !["Enter", " "].includes((e as KeyboardEvent).key)) return;
        e.preventDefault();
        o.onSelect(i);
      },
    }));
    // Label in the middle of the visible shape, which is more central than the callout point.
    const [cx, cy] = px(centroid(shape));
    const showShare = value !== undefined && !o.grid && step >= 2;
    const short = name.replace(/^(Att|Def)\w+ Side /, "$1. ");
    labels.append(s("text", { x: cx, y: showShare ? cy - 3 : cy + 4, class: `name on-${step}` }, short));
    if (showShare) labels.append(s("text", { x: cx, y: cy + 14, class: `pct on-${step}` }, `${Math.round(value.share * 100)}%`));
  });

  const cells = [...(o.grid ?? [])].sort((a, b) => b.casts - a.casts);
  for (const c of cells) {
    const [cx, cy] = px([c.y, -c.x]);
    dots.append(s("circle", {
      cx, cy, r: Math.max(3, Math.sqrt(c.casts / cells[0]!.casts) * 15), class: "dot",
      onpointerenter: (e) => o.showTip(e.currentTarget as Element,
        [`Square of ${o.binCm / 100} m`, c.casts === 1 ? "1 use" : `${c.casts} uses`]),
      onpointerleave: o.hideTip,
    }));
  }
  const box = [spanX, spanY].map((span) => (span * scale + 2 * PAD).toFixed(0));
  return s("svg", { viewBox: `0 0 ${box.join(" ")}`, class: "map", role: "group", "aria-label": o.label }, areas, dots, labels);
}
