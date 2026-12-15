/** The frame around every screen: the yellow sign, the tabs that stay on top, the board at the bottom and the keys. */
import { h, s } from "./dom";
import type { Index, Team } from "./model";
import { day, plural, title } from "./text";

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
  maps: [string, number][]; // the opponent's maps and rounds on each, most played first
  onMap: (map: string) => void;
  onScreen: (screen: Screen) => void;
  onTeam: (id: string) => void;
}

const MAP_CHIPS = 5;
const LINK_ICON = () => s("svg", { viewBox: "0 0 20 20", width: 17, height: 17, class: "icon", "aria-hidden": "true" },
  s("path", { d: "M8.5 11.5l3-3M7 9l-2.5 2.5a2.5 2.5 0 0 0 3.5 3.5L10.5 12.5M13 11l2.5-2.5a2.5 2.5 0 0 0-3.5-3.5L9.5 7.5" }));
const word = (n: number, text: string) => plural(n, text).replace(/^\d+ /, "");
const span = (c: { first: string; last: string }) => c.first === c.last ? day(c.last) : `${day(c.first, c.last)} to ${day(c.last)}`;

/** Opponents opened before, newest first. Kept in this browser only. */
function recent(): string[] {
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

const KEYS: [string, string][] = [["1 – 5", "Open a screen"], ["/", "Find an opponent"], ["M", "Choose a map"],
  ["L", "Copy the link to this view"], ["T", "Back to the top"], ["?", "Show these keys"], ["Esc", "Close a list or this board"]];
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

export function listenForKeys(onScreen: (screen: Screen) => void) {
  addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey || e.defaultPrevented) return;
    const target = e.target as HTMLElement;
    if (target.closest("input, textarea, select, [contenteditable], .pick-panel, dialog")) return;
    const screen = SCREENS[Number(e.key) - 1];
    if (screen) onScreen(screen[0]);
    else if (e.key === "/") openPick("Opponent");
    else if (e.key === "m" || e.key === "M") openPick("Map");
    else if (e.key === "l" || e.key === "L") void copyLink();
    else if (e.key === "t" || e.key === "T") scrollTo({ top: 0, behavior: "smooth" });
    else if (e.key === "?") showKeys();
    else return;
    e.preventDefault();
  });
}

/** One-click choices under a plate: the last opponents, the most played maps. */
function chips(label: string, items: [string, string, string, string?][], current: string, onPick: (value: string) => void) {
  return h("div", { class: "chips" }, h("span", {}, label),
    ...items.map(([value, text, key, note]) => h("button", {
      type: "button", "data-key": key, "aria-pressed": String(value === current), onclick: () => onPick(value),
      ...(note ? { title: `${note} rounds` } : {}),
    }, text, note ? h("small", {}, note) : false)));
}

export function header(o: FrameOptions): HTMLElement[] {
  const c = o.team.coverage;
  const others = recent().filter((id) => id !== o.team.id).map((id) => o.index.teams.find((t) => t.id === id))
    .filter((t) => t !== undefined).slice(0, RECENT_LENGTH);
  const fact = (value: string, label: string) => h("div", {}, h("dt", {}, label), h("dd", {}, value));
  const sign = h("header", { class: "sign" },
    h("a", { class: "logo", href: "#", "aria-label": "SHIFT, overview", onclick: (e) => { e.preventDefault(); o.onScreen("home"); } },
      h("h1", {}, "SHIFT")),
    h("div", { class: "plates" },
      h("div", { class: "plate" }, o.opponent,
        h("dl", { class: "facts" }, fact(String(c.matches), word(c.matches, "match")), fact(String(c.maps), word(c.maps, "map") + " played"),
          fact(c.rounds.toLocaleString("en"), word(c.rounds, "round")), fact(span(c), "")),
        others.length > 0 && chips("Recent", others.map((t) => [t.id, t.name, `recent:${t.id}`]), "", o.onTeam)),
      h("div", { class: "plate map-plate" }, o.mapPicker,
        o.maps.length > 1 && chips("Jump to", o.maps.filter(([m]) => m !== o.map || o.screen === "home").slice(0, MAP_CHIPS)
          .map(([m, n]) => [m, title(m), `map:${m}`, String(n)]), o.screen === "home" ? "" : o.map, o.onMap))),
    h("div", { class: "actions" },
      h("button", { type: "button", class: "action", "data-key": "copy", onclick: () => void copyLink(), title: "Copy the link to this view (L)" },
        LINK_ICON(), "Copy link"),
      h("button", { type: "button", class: "action", "data-key": "keys", onclick: showKeys, title: "Keys (?)" },
        h("kbd", { "aria-hidden": "true" }, "?"), "Keys")));
  const nav = h("nav", { "aria-label": "Screens" },
    h("a", { class: "crumb", href: "#", tabindex: -1, "aria-hidden": "true", onclick: (e) => { e.preventDefault(); scrollTo({ top: 0, behavior: "smooth" }); } },
      h("b", {}, "SHIFT"), h("span", {}, o.team.name), o.screen !== "home" && h("span", {}, title(o.map))),
    ...SCREENS.map(([id, text, about], i) => h("button", {
      type: "button", "data-key": `screen:${id}`, "aria-current": id === o.screen ? "page" : "false",
      "aria-keyshortcuts": String(i + 1), onclick: () => o.onScreen(id),
    }, h("span", {}, text, h("kbd", { "aria-hidden": "true" }, String(i + 1))), h("small", {}, about))));
  return [sign, nav];
}

/** Marks the page while the yellow sign is scrolled away, so the tabs show where one is. */
let watched: HTMLElement | null = null;
const markStuck = () => {
  const sign = watched?.querySelector(".sign");
  watched?.classList.toggle("stuck", Boolean(sign) && sign!.getBoundingClientRect().bottom <= 0);
};
export function watchSign(app: HTMLElement) {
  if (!watched) addEventListener("scroll", markStuck, { passive: true });
  watched = app;
  markStuck();
}

export function footer(o: FrameOptions): HTMLElement {
  const at = SCREENS.findIndex(([id]) => id === o.screen);
  const [nextId, nextText, nextAbout] = SCREENS[(at + 1) % SCREENS.length]!;
  const all = o.index.coverage;
  const link = (href: string, text: string) => h("a", { href, target: "_blank", rel: "noopener" }, text);
  return h("footer", {},
    h("div", { class: "next" },
      h("button", { type: "button", class: "next-sign", "data-key": "next", onclick: () => { o.onScreen(nextId); scrollTo(0, 0); } },
        h("small", {}, at === SCREENS.length - 1 ? "Back to the start" : "Next"),
        h("strong", {}, nextText, h("span", { class: "arrow", "aria-hidden": "true" }, "→")), h("small", {}, nextAbout)),
      h("button", { type: "button", class: "top", "data-key": "top", onclick: () => scrollTo({ top: 0, behavior: "smooth" }) },
        h("span", { "aria-hidden": "true" }, "↑"), "Back to the top")),
    h("div", { class: "columns" },
      h("section", {}, h("h2", {}, "Screens"),
        h("ol", {}, ...SCREENS.map(([id, text], i) => h("li", {}, h("button", {
          type: "button", "aria-current": id === o.screen ? "page" : "false", onclick: () => { o.onScreen(id); scrollTo(0, 0); },
        }, h("kbd", {}, String(i + 1)), text))))),
      h("section", {}, h("h2", {}, "The data"),
        h("dl", { class: "facts" },
          h("div", {}, h("dt", {}, "matches"), h("dd", {}, all.matches.toLocaleString("en"))),
          h("div", {}, h("dt", {}, "teams"), h("dd", {}, String(o.index.teams.length))),
          h("div", {}, h("dt", {}, "rounds"), h("dd", {}, all.rounds.toLocaleString("en")))),
        h("p", {}, `Played ${span(all)}: VCT Americas, Masters and Game Changers. Match data by GRID and Riot Games, provided by ` +
          "Cloud9 for the Sky's The Limit 2026 hackathon.")),
      h("section", {}, h("h2", {}, "How to read it"),
        h("p", {}, "Every read is made from earlier matches and checked on later ones. Places and habits need at least 3 matches; " +
          "this page holds aggregate results only."),
        h("p", { class: "links" }, link(`${SOURCE}/blob/main/docs/METHOD.md`, "The method"), link(SOURCE, "Source code"), h("span", {}, "MIT licence"))),
      h("section", {}, h("h2", {}, "This view"),
        h("p", {}, "The address keeps the opponent, the map and every filter: send it and the other person sees the same."),
        h("div", { class: "buttons" },
          h("button", { type: "button", class: "action", onclick: () => void copyLink() }, LINK_ICON(), "Copy link"),
          h("button", { type: "button", class: "action", onclick: showKeys }, h("kbd", { "aria-hidden": "true" }, "?"), "Keys")))),
    h("p", { class: "legal" }, "Callout names: valorant-api.com. Typeface: Overpass, SIL Open Font License. SHIFT is not endorsed by " +
      "Riot Games, Cloud9, GRID or JetBrains. VALORANT is a trademark of Riot Games, Inc."));
}
