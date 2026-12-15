/** The frame around every screen: the yellow sign, the tabs that stay on top, the board at the bottom and the keys. */
import { h, s } from "./dom";
import type { Index, Team } from "./model";
import { day, plural } from "./text";

export type Screen = "home" | "map" | "predict" | "tells" | "operator";
export const SCREENS: readonly [Screen, string, string][] = [
  ["home", "Overview", "The strongest reads"], ["map", "Utility map", "Where their gadgets go"],
  ["predict", "Predictability", "Who repeats a setup"], ["tells", "Attack tells", "Which site comes next"],
  ["operator", "Operator", "Who holds it and where"]];
const SOURCE = "https://github.com/rolling1pepper/SHIFT";
const RECENT_KEY = "shift.recent";
const RECENT_LENGTH = 4;

export interface FrameOptions {
  index: Index;
  team: Team;
  screen: Screen;
  map: string;
  opponent: HTMLElement; // the opponent drop-down
  mapPicker: HTMLElement; // the map drop-down
  maps: [string, number][]; // the team's maps and rounds on each, most played first
  allMaps: boolean; // the overview is over every map
  onScreen: (screen: Screen) => void;
}

const LINK_ICON = () => s("svg", { viewBox: "0 0 20 20", width: 17, height: 17, class: "icon", "aria-hidden": "true" },
  s("path", { d: "M8.5 11.5l3-3M7 9l-2.5 2.5a2.5 2.5 0 0 0 3.5 3.5L10.5 12.5M13 11l2.5-2.5a2.5 2.5 0 0 0-3.5-3.5L9.5 7.5" }));
const PRINT_ICON = () => s("svg", { viewBox: "0 0 20 20", width: 17, height: 17, class: "icon", "aria-hidden": "true" },
  s("path", { d: "M5.5 7.5V3h9v4.5M5.5 14H3V7.5h14V14h-2.5M5.5 11.5h9V17h-9z" }));
const word = (n: number, text: string) => plural(n, text).replace(/^\d+ /, "");
const span = (c: { first: string; last: string }) => c.first === c.last ? day(c.last) : `${day(c.first, c.last)} to ${day(c.last)}`;

/** Opponents opened before, newest first. Kept in this browser only. */
export function recent(): string[] {
  try {
    const ids: unknown = JSON.parse(localStorage.getItem(RECENT_KEY) ?? "[]");
    return Array.isArray(ids) ? ids.filter((id): id is string => typeof id === "string") : [];
  } catch {
    return [];
  }
}
export function remember(id: string) {
  try {
    localStorage.setItem(RECENT_KEY, JSON.stringify([id, ...recent().filter((r) => r !== id)].slice(0, RECENT_LENGTH + 1)));
  } catch { /* private mode: no list */ }
}

const toast = h("div", { class: "toast", role: "status", "aria-live": "polite", hidden: true });
let toastTimer = 0;
export function say(text: string) {
  if (!toast.isConnected) document.body.append(toast);
  toast.textContent = text;
  toast.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => { toast.hidden = true; }, 2200);
}

/** The address holds every choice on the page, so the link opens the same view. */
export async function copyLink() {
  try {
    await navigator.clipboard.writeText(location.href);
    say("Link to this view copied");
  } catch {
    prompt("Copy the link to this view:", location.href);
  }
}

const KEYS: [string, string][] = [["1 – 5", "Open a screen"], ["/", "Find a team"], ["M", "Choose a map"],
  ["L", "Copy the link to this view"], ["P", "Print this screen as a scouting card"], ["T", "Back to the top"], ["?", "Show these keys"], ["Esc", "Close a list or this board"]];
let keysDialog: HTMLDialogElement | null = null;
export function showKeys() {
  if (!keysDialog) {
    keysDialog = h("dialog", { class: "keys", "aria-labelledby": "keys-title" },
      h("div", { class: "keys-head" }, h("h2", { id: "keys-title" }, "Keys"),
        h("button", { type: "button", class: "close", "aria-label": "Close", onclick: () => keysDialog!.close() }, "×")),
      h("dl", {}, ...KEYS.flatMap(([key, text]) => [h("dt", {}, ...key.split(" ").map((k) => k === "–" ? " – " : h("kbd", {}, k))), h("dd", {}, text)])),
    ) as HTMLDialogElement;
    // A click on the dark backdrop is a click on the dialog itself.
    keysDialog.addEventListener("click", (e) => { if (e.target === keysDialog) keysDialog!.close(); });
    document.body.append(keysDialog);
  }
  if (!keysDialog.open) keysDialog.showModal();
}

/** Opens a drop-down from a key: its button carries the label as `data-key`. */
const openPick = (label: string) => document.querySelector<HTMLButtonElement>(`.pick-button[data-key="${label}"]`)?.click();

/** One screen pixel in CSS pixels, for cuts that must fall between screen pixels. Zooming fires a resize. */
export function trackPixel() {
  const set = () => document.documentElement.style.setProperty("--px", `${1 / devicePixelRatio}px`);
  set();
  addEventListener("resize", set);
}

export function listenForKeys(onScreen: (screen: Screen) => void) {
  addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey || e.defaultPrevented) return;
    const target = e.target as HTMLElement;
    if (target.closest("input, textarea, select, [contenteditable], .pick-panel, dialog")) return;
    const screen = SCREENS[Number(e.key) - 1];
    if (screen) onScreen(screen[0]);
    else if (e.key === "/") openPick("Team");
    else if (e.key === "m" || e.key === "M") openPick("Map");
    else if (e.key === "l" || e.key === "L") void copyLink();
    else if (e.key === "p" || e.key === "P") print();
    else if (e.key === "t" || e.key === "T") scrollTo({ top: 0, behavior: "smooth" });
    else if (e.key === "?") showKeys();
    else return;
    e.preventDefault();
  });
}

export function header(o: FrameOptions): HTMLElement[] {
  const c = o.team.coverage;
  const rounds = o.maps.find(([m]) => m === o.map)?.[1] ?? 0;
  const line = (...parts: [string, string][]) => h("p", { class: "facts" },
    ...parts.map(([value, label]) => h("span", {}, h("b", {}, value), label ? ` ${label}` : "")));
  // The sign is ruled into the same five columns as the tabs below it.
  const sign = h("header", { class: "sign" },
    h("a", { class: "logo", href: "#", "aria-label": "SHIFT, overview", onclick: (e) => { e.preventDefault(); o.onScreen("home"); } },
      h("h1", {}, "SHIFT")),
    h("div", { class: "sign-plate team-plate" }, o.opponent,
      line([String(c.matches), word(c.matches, "match")], [String(c.maps), word(c.maps, "map")],
        [c.rounds.toLocaleString("en"), word(c.rounds, "round")], [span(c), ""])),
    h("div", { class: "sign-plate map-plate" }, o.mapPicker,
      o.screen === "home" && o.allMaps ? line([String(o.maps.length), `${word(o.maps.length, "map")} with enough rounds`])
        : line([rounds.toLocaleString("en"), `${word(rounds, "round")} here`])),
    h("div", { class: "sign-plate actions" },
      h("button", { type: "button", class: "action keys-button", "data-key": "copy", onclick: () => void copyLink(), title: "Copy the link to this view (L)", "aria-label": "Copy the link to this view" },
        LINK_ICON()),
      h("button", { type: "button", class: "action keys-button", "data-key": "print", onclick: () => print(), title: "Print this screen as a scouting card (P)", "aria-label": "Print" },
        PRINT_ICON()),
      h("button", { type: "button", class: "action keys-button", "data-key": "keys", onclick: showKeys, title: "Keys (?)", "aria-label": "Keys" },
        h("kbd", { "aria-hidden": "true" }, "?"))));
  const nav = h("nav", { "aria-label": "Screens" },
    ...SCREENS.map(([id, text, about], i) => h("button", {
      type: "button", "data-key": `screen:${id}`, "aria-current": id === o.screen ? "page" : "false",
      "aria-keyshortcuts": String(i + 1), onclick: () => o.onScreen(id),
    }, h("span", {}, text, h("kbd", { "aria-hidden": "true" }, String(i + 1))), h("small", {}, about))));
  return [sign, nav];
}

/** The yellow bar under the current tab. It slides from where it was to the new tab instead of jumping. */
let lastBar: { left: number; width: number } | null = null;
export function placeTabBar(app: HTMLElement) {
  const nav = app.querySelector("nav"), tab = nav?.querySelector<HTMLElement>('[aria-current="page"]');
  if (!nav || !tab) return;
  const bar = h("span", { class: "tab-bar", "aria-hidden": "true" });
  nav.append(bar);
  const next = { left: tab.offsetLeft, width: tab.offsetWidth };
  const put = (at: { left: number; width: number }) => { bar.style.transform = `translateX(${at.left}px)`; bar.style.width = `${at.width}px`; };
  put(lastBar ?? next);
  if (lastBar && (lastBar.left !== next.left || lastBar.width !== next.width)) {
    void bar.offsetWidth; // start from the old place
    bar.classList.add("moving");
    put(next);
  }
  lastBar = next;
}

export function footer(o: FrameOptions): HTMLElement {
  const at = SCREENS.findIndex(([id]) => id === o.screen);
  const before = SCREENS[at - 1], after = SCREENS[at + 1];
  const go = (screen: Screen) => () => { o.onScreen(screen); scrollTo(0, 0); };
  const all = o.index.coverage;
  const link = (href: string, text: string) => h("a", { href, target: "_blank", rel: "noopener" }, text);
  return h("footer", {},
    // The screens before and after this one, and the way up. A tab's description stays in its tooltip.
    h("div", { class: "steps", role: "navigation", "aria-label": "Previous and next screen" },
      before && h("button", { type: "button", class: "step", "data-key": "previous", title: `Previous: ${before[2]}`, onclick: go(before[0]) },
        h("span", { class: "arrow", "aria-hidden": "true" }, "←"), before[1]),
      after && h("button", { type: "button", class: "step", "data-key": "next", title: `Next: ${after[2]}`, onclick: go(after[0]) },
        after[1], h("span", { class: "arrow", "aria-hidden": "true" }, "→")),
      h("button", { type: "button", class: "step top", "data-key": "top", onclick: () => scrollTo({ top: 0, behavior: "smooth" }) },
        h("span", { class: "arrow", "aria-hidden": "true" }, "↑"), "Top")),
    h("div", { class: "columns" },
      h("section", {}, h("h2", {}, "Screens"),
        h("ol", {}, ...SCREENS.map(([id, text], i) => h("li", {}, h("button", {
          type: "button", "aria-current": id === o.screen ? "page" : "false", onclick: () => { o.onScreen(id); scrollTo(0, 0); },
        }, h("kbd", {}, String(i + 1)), text))))),
      h("section", {}, h("h2", {}, "The data"),
        h("p", { class: "facts" }, ...([[all.matches.toLocaleString("en"), "matches"], [String(o.index.teams.length), "teams"],
          [all.rounds.toLocaleString("en"), "rounds"]] as const).map(([value, label]) => h("span", {}, h("b", {}, value), ` ${label}`))),
        h("p", {}, `Played ${span(all)}: VCT Americas, Masters and Game Changers. Match data by GRID and Riot Games, provided by ` +
          "Cloud9 for the Sky's The Limit 2026 hackathon.")),
      h("section", {}, h("h2", {}, "How to read it"),
        h("p", {}, "Every read is made from earlier matches and checked on later ones. Places and habits need at least 3 matches; " +
          "this page holds aggregate results only."),
        h("p", { class: "links" }, link(`${SOURCE}/blob/main/docs/METHOD.md`, "The method"), link(SOURCE, "Source code"), h("span", {}, "MIT licence"))),
      h("section", {}, h("h2", {}, "This view"),
        h("p", {}, "The address keeps the team, the map and every filter: send it and the other person sees the same."),
        h("div", { class: "buttons" },
          h("button", { type: "button", class: "action", onclick: () => void copyLink() }, LINK_ICON(), "Copy link"),
          h("button", { type: "button", class: "action", onclick: showKeys }, h("kbd", { "aria-hidden": "true" }, "?"), "Keys")))),
    h("p", { class: "legal" }, "Callout names: valorant-api.com. Typeface: Overpass, SIL Open Font License. SHIFT is not endorsed by " +
      "Riot Games, Cloud9, GRID or JetBrains. VALORANT is a trademark of Riot Games, Inc."));
}
