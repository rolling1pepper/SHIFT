import { h, s } from "./dom";
import type { Band } from "./model";
import { percent, plural } from "./text";

/** Promised against happened: dots on the dashed line are promises that come true as often as we say. The bar through a dot is
 * the 95% interval of what happened: a bar that crosses the line is within noise. */
export function calibrationChart(bands: Band[]) {
  const size = 300, pad = 34;
  const at = (v: number) => pad + v * (size - 2 * pad);
  const most = Math.max(...bands.map((b) => b.rounds));
  const chart = s("svg", { viewBox: `0 0 ${size} ${size}`, class: "calibration", role: "img",
    "aria-label": `Promised against happened: ${bands.map((b) => `${percent(b.promised)} promised, ${percent(b.happened)} happened (95% interval ${percent(b.low)} to ${percent(b.high)})`).join("; ")}` },
  ...[0, 0.25, 0.5, 0.75, 1].flatMap((v) => [
    s("path", { class: "gridline", d: `M${at(0)} ${at(1 - v)}H${at(1)}` }),
    s("text", { x: at(v), y: size - 16, "text-anchor": "middle" }, percent(v)),
    s("text", { x: pad - 6, y: at(1 - v) + 4, "text-anchor": "end" }, percent(v))]),
  s("path", { class: "ideal", d: `M${at(0)} ${at(1)}L${at(1)} ${at(0)}` }),
  ...bands.map((b) => s("circle", { cx: at(b.promised), cy: at(1 - b.happened), r: 4 + 5 * Math.sqrt(b.rounds / most) },
    s("title", {}, `Promised ${percent(b.promised)}, happened ${percent(b.happened)} (95% interval ${percent(b.low)} to ${percent(b.high)}): ${plural(b.claims, "claim")}, ${plural(b.rounds, "round")}`))),
  ...bands.map((b) => s("path", { class: "interval", d: `M${at(b.promised)} ${at(1 - b.low)}V${at(1 - b.high)}M${at(b.promised) - 4} ${at(1 - b.low)}h8M${at(b.promised) - 4} ${at(1 - b.high)}h8` })),
  s("text", { x: size / 2, y: size - 2, "text-anchor": "middle" }, "Promised"),
  s("text", { x: at(0), y: 14 }, "Happened"));
  return h("figure", { class: "calibration-figure" }, chart,
    h("figcaption", { class: "muted" }, "Each dot is a group of claims. On the dashed line they came true as often as promised; the bar is the 95% interval of what happened."));
}
