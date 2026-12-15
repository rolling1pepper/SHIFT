/** A read saved as a picture for a team chat: the sign, the headline, what was chosen, and the map. Aggregates only. */
import { h, s } from "./dom";
import { say } from "./frame";

const WIDTH = 1200;
const PAD = 48;
const INK = "#141615", SIGN = "#ffc60a", GROUND = "#e6e8e5", GREY = "#565c58";
const FONT = '"Overpass Variable", "Segoe UI", sans-serif';
// The styles the map takes from the page; a picture of an SVG cannot see the page's CSS.
const KEEP = ["fill", "fill-opacity", "fill-rule", "stroke", "stroke-width", "stroke-opacity", "stroke-dasharray", "stroke-linecap",
  "stroke-linejoin", "opacity", "font-family", "font-size", "font-weight", "paint-order", "text-anchor", "display", "visibility"];

export interface Snapshot { svg: SVGSVGElement; title: string; lines: string[]; file: string }

let fontCss: Promise<string> | null = null;
/** The typeface as a data address, so the map's names keep it inside the picture. */
function embeddedFont(): Promise<string> {
  fontCss ??= (async () => {
    for (const sheet of Array.from(document.styleSheets)) {
      for (const rule of Array.from(sheet.cssRules)) {
        if (!(rule instanceof CSSFontFaceRule) || !rule.style.getPropertyValue("font-family").includes("Overpass")) continue;
        const url = /url\(["']?([^"')]+)["']?\)/.exec(rule.style.getPropertyValue("src"))?.[1];
        if (!url) continue;
        const blob = await (await fetch(new URL(url, sheet.href ?? location.href))).blob();
        const data = await new Promise<string>((done) => { const r = new FileReader(); r.onload = () => done(String(r.result)); r.readAsDataURL(blob); });
        return `@font-face{font-family:"Overpass Variable";font-weight:100 900;src:url(${data}) format("woff2");}`;
      }
    }
    return "";
  })();
  return fontCss;
}

async function mapImage(svg: SVGSVGElement, width: number): Promise<HTMLImageElement> {
  const copy = svg.cloneNode(true) as SVGSVGElement;
  const from = [svg, ...svg.querySelectorAll("*")], to = [copy, ...copy.querySelectorAll("*")];
  from.forEach((node, i) => {
    const style = getComputedStyle(node), target = to[i] as SVGElement;
    target.setAttribute("style", KEEP.map((k) => `${k}:${style.getPropertyValue(k)}`).join(";"));
    target.removeAttribute("class");
  });
  const [, , w, h] = svg.getAttribute("viewBox")!.split(" ").map(Number);
  copy.setAttribute("width", String(width));
  copy.setAttribute("height", String(Math.round((width * h!) / w!)));
  copy.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  copy.insertAdjacentHTML("afterbegin", `<style>${await embeddedFont()}</style>`);
  const url = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(copy)], { type: "image/svg+xml" }));
  try {
    const img = new Image();
    img.src = url;
    await img.decode();
    return img;
  } finally {
    URL.revokeObjectURL(url);
  }
}

/** Lines of at most `width` pixels. */
function wrap(c: CanvasRenderingContext2D, text: string, width: number): string[] {
  const out: string[] = [];
  let line = "";
  for (const word of text.split(" ")) {
    const next = line ? `${line} ${word}` : word;
    if (line && c.measureText(next).width > width) { out.push(line); line = word; } else line = next;
  }
  return line ? [...out, line] : out;
}

/** The logo as on the site: cut along the middle, the lower half moved right. */
function logo(c: CanvasRenderingContext2D, x: number, y: number, size: number) {
  c.font = `900 ${size}px ${FONT}`;
  c.fillStyle = INK;
  const cut = y - size * 0.36;
  c.save(); c.beginPath(); c.rect(x - 4, y - size, size * 4, cut - (y - size)); c.clip(); c.fillText("SHIFT", x, y); c.restore();
  c.save(); c.beginPath(); c.rect(x - 4, cut, size * 4, size); c.clip(); c.fillText("SHIFT", x + size * 0.16, y); c.restore();
}

export async function saveImage(o: Snapshot) {
  await document.fonts.load(`800 40px ${FONT}`);
  const map = await mapImage(o.svg, WIDTH - 2 * PAD);
  const scratch = document.createElement("canvas").getContext("2d")!;
  scratch.font = `850 40px ${FONT}`;
  const title = wrap(scratch, o.title, WIDTH - 2 * PAD);
  scratch.font = `500 20px ${FONT}`;
  const lines = o.lines.flatMap((l) => wrap(scratch, l, WIDTH - 2 * PAD));
  const band = 96, head = 28 + title.length * 46 + lines.length * 28 + 20;
  const canvas = document.createElement("canvas");
  canvas.width = WIDTH * 2; // sharp on a phone
  canvas.height = (band + head + map.height + PAD + 52) * 2;
  const c = canvas.getContext("2d")!;
  c.scale(2, 2);
  c.fillStyle = GROUND; c.fillRect(0, 0, WIDTH, canvas.height / 2);
  c.fillStyle = SIGN; c.fillRect(0, 0, WIDTH, band);
  logo(c, PAD, 66, 40);
  let y = band + 50;
  c.fillStyle = INK; c.font = `850 40px ${FONT}`;
  for (const t of title) { c.fillText(t, PAD, y); y += 46; }
  c.fillStyle = GREY; c.font = `500 20px ${FONT}`;
  y += 2;
  for (const l of lines) { c.fillText(l, PAD, y); y += 28; }
  c.drawImage(map, PAD, band + head, map.width, map.height);
  const foot = canvas.height / 2 - 22;
  c.fillStyle = INK; c.fillRect(0, foot - 30, WIDTH, 52);
  c.fillStyle = "#b3bab5"; c.font = `500 15px ${FONT}`;
  c.fillText(`SHIFT · aggregates of GRID match data, places from 3+ matches · ${new Date().toISOString().slice(0, 10)}`, PAD, foot);
  const blob = await new Promise<Blob | null>((done) => canvas.toBlob(done, "image/png"));
  if (!blob) return;
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = o.file;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

/** A button that saves the picture; `make` is called on click, when the map is on the page. */
export function saveButton(make: () => Snapshot | null, label = "Save as image", plain = false): HTMLElement {
  return h("button", {
    type: "button", class: plain ? "link save" : "save-image", "data-key": `save:${label}`, title: "Save this read as a picture for your team chat",
    onclick: () => {
      const shot = make();
      if (!shot) return;
      saveImage(shot).then(() => say("Picture saved"), () => say("The picture could not be made in this browser"));
    },
  }, s("svg", { viewBox: "0 0 20 20", width: 17, height: 17, class: "icon", "aria-hidden": "true" },
    s("path", { d: "M10 3v9M6 8.5l4 4 4-4M4 15.5h12" })), label);
}
