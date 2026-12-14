import "@fontsource-variable/overpass/index.css";
import "./style.css";
import { h } from "./dom";
import { iconKey, iconLabel, iconSvg } from "./icons";
import { drawMap } from "./map";
import type { Marker, ZoneValue } from "./map";
import { MIN_MATCHES, SHARE_STEPS, agentSample, compKey, contextIndex, gridCells, share, shareStep, spots, usualSpot } from "./model";
import { predictScreen } from "./predict";
import { homeScreen } from "./home";
import { operatorScreen } from "./operator";
import { tellsScreen } from "./tells";
import { day, percent, plural, title } from "./text";
import type { Context, Filters, Index, League, MapInfo, Phase, Side, Spot, Team } from "./model";

interface State extends Filters { screen: "home" | "map" | "predict" | "tells" | "operator"; time: string; team: string; ability: string; view: "all" | "zones" | "grid" }

const DEFAULT_TEAM = "3429"; // Cloud9 GC
const TIMES = ["10", "20", "30", "40"];
const LIST_LENGTH = 10;
const SIDES: [Side, string][] = [["def", "Defense"], ["att", "Attack"]];
const PHASES: { id: Phase | "any"; label: string; text: string }[] = [
  { id: "setup", label: "Setup", text: "in the buy phase or the first 5 s" },
  { id: "early", label: "5–20 s", text: "5–20 s into the round" },
  { id: "mid", label: "After 20 s", text: "after 20 s, before any plant" },
  { id: "post", label: "After plant", text: "after the plant" },
  { id: "any", label: "Whole round", text: "at any time in the round" },
];

const app = document.querySelector<HTMLElement>("#app")!;
const tip = h("div", { class: "tip", role: "status", hidden: true });
document.body.append(tip);

let index: Index;
let maps: Record<string, MapInfo>;
let league: League;
let team: Team;
let lastRequest = 0;
let selectedZone: number | null = null;
let tableOpen = false;
const state: State = {
  screen: "home",
  time: "20",
  team: DEFAULT_TEAM, map: "", side: "def", phase: "setup", player: "", patch: "", comp: "", ability: "", view: "all",
};

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${import.meta.env.BASE_URL}${path}`);
  if (!response.ok) throw new Error(`${path}: ${response.status}`);
  return response.json() as Promise<T>;
}

const playerName = (pid: string) => team.players[pid] ?? pid;
const names = (s: Spot) => s.players.map(playerName).join(", ");
const zoneName = (zone: number) => maps[state.map]!.zones[zone]![0];
const isPlaceable = (ability: string) => index.abilities[ability]!.placement === "placeable";
const phaseText = () => PHASES.find((p) => p.id === state.phase)!.text;
const slices = () => team.utility.contexts.filter((c) => c.map === state.map && c.side === state.side);
const whole = (c: Context) => !c.patch && !c.comp.length;
const current = (): Context | undefined => team.utility.contexts[contextIndex(team, state)];

/** Rounds per key, most played first. */
function tally(items: [string, number][]): [string, number][] {
  const rounds = new Map<string, number>();
  for (const [key, n] of items) rounds.set(key, (rounds.get(key) ?? 0) + n);
  return [...rounds].sort((a, b) => b[1] - a[1]);
}
const mapOptions = () => tally(team.utility.contexts.filter(whole).map((c) => [c.map, c.rounds]));

/** Replace choices the current team, map and side do not have. Runs on every render, so no filter can go stale. */
function repair() {
  if (!["home", "map", "predict", "tells", "operator"].includes(state.screen)) state.screen = "home";
  if (state.screen === "tells") Object.assign(state, { side: "att", player: "", patch: "", comp: "" });
  else if (state.screen === "operator") {
    Object.assign(state, { patch: "", comp: "" });
    if (!team.operator.holders.some((p) => p.player === state.player)) state.player = "";
  } else if (state.screen === "predict") Object.assign(state, { side: "def", patch: "", comp: "" }); // the index covers defense only, over all patches
  const played = mapOptions().map(([map]) => map);
  if (!played.includes(state.map)) state.map = played[0]!;
  if (!SIDES.some(([id]) => id === state.side)) state.side = "def";
  if (!PHASES.some((p) => p.id === state.phase)) state.phase = "setup";
  const here = slices();
  if (!here.some((c) => c.patch === state.patch)) state.patch = "";
  if (!here.some((c) => compKey(c.comp) === state.comp)) state.comp = "";
  if (!current()) state.comp = ""; // this patch and composition together have too few matches
  if (!TIMES.includes(state.time)) state.time = "20";
  if (!current()?.players.some(([pid]) => pid === state.player)) state.player = "";
  if (!["all", "zones", "grid"].includes(state.view)) state.view = "all";
  if (state.view === "grid" && gridOff()) state.view = "zones";
}

/** The fine grid is not split by patch or composition. */
const gridOff = () => Boolean(state.patch || state.comp);

function set(change: Partial<State>, zone: number | null = null) {
  Object.assign(state, change);
  selectedZone = zone;
  render();
}

async function openTeam(id: string) {
  const request = ++lastRequest;
  app.classList.add("loading");
  try {
    const next = await getJson<Team>(`teams/${id}.json`);
    if (request !== lastRequest) return; // a later choice won
    team = next;
    set({ team: id });
  } finally {
    if (request === lastRequest) app.classList.remove("loading");
  }
}

function dropdown(label: string, options: HTMLElement[], onPick: (value: string) => void) {
  return h("label", { class: "field" }, h("span", {}, label),
    h("select", { "data-key": label, onchange: (e) => onPick((e.target as HTMLSelectElement).value) }, ...options));
}

function select(label: string, value: string, options: [string, string][], onPick: (value: string) => void) {
  return dropdown(label, options.map(([id, text]) => h("option", { value: id, selected: id === value }, text)), onPick);
}

function segmented(label: string, value: string, options: [string, string][], onPick: (value: string) => void) {
  return h("div", { class: "field", role: "group", "aria-label": label }, h("span", {}, label),
    h("div", { class: "segmented" }, ...options.map(([id, text]) => h("button", {
      type: "button", "data-key": `${label}:${id}`, "aria-pressed": String(id === value),
      onclick: () => onPick(id),
    }, text))));
}

/** Teams by how much there is to say about them: a small sample is visible before the choice. */
const SAMPLES: [string, (matches: number) => boolean][] = [
  ["5 or more matches", (n) => n >= 5], ["3 or 4 matches", (n) => n === 3 || n === 4], ["1 or 2 matches: little to show", (n) => n < 3]];
function opponentPicker() {
  const teams = [...index.teams].sort((a, b) => a.name.localeCompare(b.name));
  return dropdown("Opponent", SAMPLES.map(([label, fits]) => h("optgroup", { label }, ...teams.filter((t) => fits(t.coverage.matches))
    .map((t) => h("option", { value: t.id, selected: t.id === state.team }, t.name)))), (id) => void openTeam(id).catch(fail));
}

const SCREENS = [["home", "Overview", "The strongest reads"], ["map", "Utility map", "Where their gadgets go"], ["predict", "Predictability", "Who repeats a setup"],
  ["tells", "Attack tells", "Which site comes next"], ["operator", "Operator", "Who holds it and where"]] as const;
const word = (n: number, text: string) => plural(n, text).replace(/^\d+ /, "");

function topBar() {
  const c = team.coverage;
  const fact = (value: string, label: string) => h("div", {}, h("dt", {}, label), h("dd", {}, value));
  return h("header", {},
    h("div", { class: "sign" }, h("h1", {}, "SHIFT"), opponentPicker(),
      h("dl", { class: "facts" }, fact(String(c.matches), word(c.matches, "match")), fact(String(c.maps), word(c.maps, "map")),
        fact(c.rounds.toLocaleString("en"), word(c.rounds, "round")), fact(c.first === c.last ? day(c.last) : `${day(c.first, c.last)} to ${day(c.last)}`, "played"))),
    h("nav", {}, ...SCREENS.map(([id, text, about]) => h("button", {
      type: "button", "data-key": `screen:${id}`, "aria-current": id === state.screen ? "page" : "false",
      // Attack tells is about attack only; the other screens start on defense.
      onclick: () => set({ screen: id, side: state.screen === "tells" ? "def" : state.side }),
    }, text, h("small", {}, about)))));
}

/** The map keeps readable letters when the window makes it small. */
const zoom = () => innerWidth <= 560 ? 1.7 : innerWidth <= 1300 ? 1.45 : 1.2;

function filterBar() {
  const here = slices();
  const withRounds = (text: string, n: number) => `${text} (${plural(n, "round")})`;
  // Only slices with enough matches exist, so every choice offered here has data behind it.
  const patches = here.filter((c) => c.patch && compKey(c.comp) === state.comp).sort((a, b) => b.patch.localeCompare(a.patch, "en", { numeric: true }));
  const comps = here.filter((c) => c.comp.length && c.patch === state.patch).sort((a, b) => b.rounds - a.rounds);
  const players = tally((current()?.players ?? []).map(([pid, , n]): [string, number] => [pid, n]));
  const map = select("Map", state.map, mapOptions().map(([map, n]) => [map, withRounds(title(map), n)]), (map) => set({ map }));
  const player = select("Player", state.player, [["", "All players"],
    ...players.map(([pid, n]): [string, string] => [pid, withRounds(playerName(pid), n)])], (player) => set({ player }));
  if (state.screen === "operator") {
    const played = new Set(players.map(([pid]) => pid));
    const holders = team.operator.holders.filter((p) => played.has(p.player)).sort((a, b) => b.k - a.k);
    return h("div", { class: "filters" }, map, segmented("Side", state.side, SIDES, (side) => set({ side: side as Side })),
      select("Holder", state.player, [["", "Everyone"], ...holders.map((p): [string, string] =>
        [p.player, `${playerName(p.player)} (${plural(p.k, "Operator round")})`])], (pid) => set({ player: pid })));
  }
  if (state.screen === "tells") return h("div", { class: "filters" }, map);
  if (state.screen === "predict") return h("div", { class: "filters" }, map, player);
  return h("div", { class: "filters" }, map,
    segmented("Side", state.side, SIDES, (side) => set({ side: side as Side })),
    segmented("When", state.phase, PHASES.map((p) => [p.id, p.label]), (phase) => set({ phase: phase as State["phase"] })),
    player,
    select("Patch", state.patch, [["", "All patches"],
      ...patches.map((c): [string, string] => [c.patch, withRounds(c.patch, c.rounds)])], (patch) => set({ patch })),
    select("Composition", state.comp, [["", "All compositions"],
      ...comps.map((c): [string, string] => [compKey(c.comp), withRounds(c.comp.map(title).join(", "), c.rounds)])],
    (comp) => set({ comp })));
}

const habitKey = (s: Spot) => `${s.ability}:${s.zone}`;
const openHabit = (s: Spot) => set({ ability: s.ability, view: state.view === "all" ? "zones" : state.view }, s.zone);
/** Placeable spots seen in enough matches. The list and the overview map show the same ones. */
const habits = (found: Spot[]) =>
  found.filter((s) => isPlaceable(s.ability)).slice(0, LIST_LENGTH);

function habit(s: Spot) {
  const ability = index.abilities[s.ability]!;
  const light = (on: boolean) => () =>
    app.querySelector(`[data-marker="${habitKey(s)}"]`)?.classList.toggle("lit", on);
  return h("li", {}, h("button", {
    type: "button", "data-key": `habit:${habitKey(s)}`,
    "aria-pressed": String(state.view !== "all" && s.ability === state.ability && s.zone === selectedZone),
    onclick: () => openHabit(s), onpointerenter: light(true), onpointerleave: light(false), onfocus: light(true), onblur: light(false),
  },
  iconSvg(iconKey(ability.function)),
  h("span", {}, h("strong", {}, `${ability.label}, ${zoneName(s.zone)}`), h("small", {}, `${title(ability.agent)}: ${names(s)}`)),
  h("span", { class: "number" }, h("strong", {}, percent(share(s))),
    h("small", {}, `${s.rounds} of ${s.of.rounds} rounds, ${plural(s.matches, "match")}`)),
  h("span", { class: "bar", "aria-hidden": "true" }, h("i", { style: `width:${percent(share(s))}` }))));
}

function habitList(found: Spot[]) {
  const solid = habits(found);
  return h("section", { class: "part" },
    h("h2", {}, "Most repeated placeables"),
    h("p", { class: "muted" }, `What they did ${phaseText()}. Past rounds, not a forecast.`),
    solid.length
      ? h("ol", { class: "habits" }, ...solid.map(habit))
      : h("p", { class: "empty" }, `Not enough evidence: no spot was used in ${MIN_MATCHES} or more matches with these filters.`),
    h("p", { class: "muted" }, `Spots seen in fewer than ${MIN_MATCHES} matches are left out everywhere.`));
}

/** The abilities of the agents played under the current filters. Picks a default when the current one is not among them. */
function abilityPicker(found: Spot[]) {
  const agents = tally((current()?.players ?? []).filter(([pid]) => !state.player || pid === state.player)
    .map(([, agent, n]): [string, number] => [agent, n]));
  const offered = Object.entries(index.abilities)
    .filter(([, a]) => a.placement !== "self" && agents.some(([agent]) => agent === a.agent));
  if (!offered.some(([id]) => id === state.ability)) {
    const used = found.filter((s) => offered.some(([id]) => id === s.ability));
    state.ability = (used.find((s) => isPlaceable(s.ability)) ?? used[0])?.ability ?? offered[0]?.[0] ?? "";
  }
  return dropdown("Ability", agents.map(([agent, n]) => h("optgroup", { label: `${title(agent)} (${plural(n, "round")})` },
    ...offered.filter(([, a]) => a.agent === agent).map(([id, a]) =>
      h("option", { value: id, selected: id === state.ability }, a.function ? `${a.label} (${a.function})` : a.label)))),
  (ability) => set({ ability, view: state.view === "all" ? "zones" : state.view }));
}

function legend() {
  const edges = [0, ...SHARE_STEPS, 1];
  return h("div", { class: "legend" }, h("span", {}, "Share of rounds"), ...edges.slice(1).map((to, i) =>
    h("span", {}, h("i", { class: `swatch step-${i + 1}` }), `${Math.round(edges[i]! * 100)}–${percent(to)}`)));
}

function spotTable(own: Spot[]) {
  return h("details", { open: tableOpen, ontoggle: (e) => { tableOpen = (e.target as HTMLDetailsElement).open; } },
    h("summary", { "data-key": "table" }, "Show as a table"),
    h("table", {},
      h("thead", {}, h("tr", {}, ...["Zone", "Share", "Rounds", "Matches", "Players"].map((t) => h("th", {}, t)))),
      h("tbody", {}, ...own.map((s) => h("tr", { class: s.zone === selectedZone ? "selected" : "" },
        h("td", {}, h("i", { class: `swatch step-${shareStep(share(s))}` }), zoneName(s.zone)),
        h("td", {}, percent(share(s))), h("td", {}, `${s.rounds} of ${s.of.rounds}`),
        h("td", {}, String(s.matches)), h("td", {}, names(s)))))));
}

function viewSwitch() {
  return h("div", { class: "field", role: "group", "aria-label": "Show" }, h("span", {}, "Show"),
    h("div", { class: "segmented" }, ...([["all", "All placeables"], ["zones", "One ability"], ["grid", "Fine grid"]] as const)
      .map(([id, text]) => h("button", {
        type: "button", "data-key": `Show:${id}`, "aria-pressed": String(id === state.view),
        disabled: id === "grid" && gridOff(), onclick: () => set({ view: id }),
      }, text))));
}

function mapCaption() {
  const { floor_matches } = maps[state.map]!;
  return `Floor plan traced from where players stood in ${plural(floor_matches, "match")}; dashed = where the spike gets planted. ` +
    "Zones are approximate; positions are where the player stood." +
    (floor_matches < 10 ? " Few matches on this map, so the plan is rough." : "") +
    (gridOff() ? " The fine grid is off while a patch or composition is chosen." : "");
}

/** The whole setup on one map: the same habits as in the list, as icons. */
function overviewCard(found: Spot[]) {
  const info = maps[state.map]!;
  const shown = habits(found);
  const rounds = current()?.rounds ?? 0;
  const markers = shown.map((s): Marker => {
    const ability = index.abilities[s.ability]!;
    const cells = gridOff() ? [] : gridCells(team, state, s.ability, index.bin_cm);
    const [, x, y] = info.zones[s.zone]!;
    return {
      key: habitKey(s), icon: iconKey(ability.function), share: share(s), onPick: () => openHabit(s),
      at: usualSpot(cells, info.zones, s.zone) ?? info.labels[s.zone] ?? [x, y],
      lines: [`${ability.label}, ${zoneName(s.zone)}`, `${s.rounds} of ${s.of.rounds} rounds (${percent(share(s))})`,
        `${title(ability.agent)}: ${names(s)}, ${plural(s.matches, "match")}`,
        ...(ability.position_note !== null ? [ability.position_note] : [])],
    };
  });
  const heading = `${title(state.map)}: what ${state.player ? playerName(state.player) : team.name} ` +
    `${state.side === "def" ? "places on defense" : "places on attack"}`;
  const icons = [...new Set(markers.map((m) => m.icon))];
  return h("section", { class: "part" },
    h("div", { class: "card-head" },
      h("div", {}, h("h2", {}, heading),
        h("p", { class: "muted" }, `Used ${phaseText()}. ${plural(rounds, "round")} with these filters.`)),
      h("div", { class: "map-controls" }, viewSwitch())),
    !shown.length && h("p", { class: "note warn" },
      `Not enough evidence: no placeable was used from the same zone in ${MIN_MATCHES} or more matches.`),
    drawMap({ info, label: heading, values: new Map(), grid: null, markers, binCm: index.bin_cm, zoom: zoom(), selected: null, onSelect: () => {}, showTip, hideTip }),
    shown.length > 0 && h("div", { class: "legend" }, ...icons.map((icon) => h("span", {}, iconSvg(icon, 16), iconLabel(icon))),
      h("span", {}, "Yellow fill and number = share of rounds with that agent. Click an icon for details.")),
    h("p", { class: "muted" }, mapCaption()));
}

function mapCard(found: Spot[]) {
  const picker = abilityPicker(found); // may change state.ability
  const ability = index.abilities[state.ability];
  if (!ability) return h("section", { class: "part" }, h("p", { class: "empty" }, "No rounds with these filters."));
  const own = found.filter((s) => s.ability === state.ability);
  const sample = agentSample(current(), ability.agent, state.player);
  const values = new Map<number, ZoneValue>(own.map((s) => [s.zone, {
    share: share(s),
    lines: [`${s.rounds} of ${s.of.rounds} rounds (${percent(share(s))})`, `${plural(s.matches, "match")}: ${names(s)}`],
  }]));
  const grid = state.view === "grid" ? gridCells(team, state, state.ability, index.bin_cm) : null;
  const heading = `${ability.label}: where ${state.player ? playerName(state.player) : team.name} used it`;
  return h("section", { class: "part" },
    h("div", { class: "card-head" },
      h("div", {}, h("h2", {}, heading),
        h("p", { class: "muted" }, `${title(ability.agent)} on ${title(state.map)}, ${phaseText()}. ` +
          `${plural(sample.rounds, "round")} in ${plural(sample.matches, "match")} with this agent.`)),
      h("div", { class: "map-controls" }, picker, viewSwitch())),
    sample.matches < MIN_MATCHES && h("p", { class: "note warn" },
      `Not enough evidence: only ${plural(sample.matches, "match")} with this agent here. Places need ${MIN_MATCHES}.`),
    ability.position_note !== null && h("p", { class: "note" }, ability.position_note),
    drawMap({
      info: maps[state.map]!, label: heading, values, grid, markers: null, binCm: index.bin_cm, zoom: zoom(), selected: selectedZone,
      onSelect: (zone) => set({}, zone === selectedZone ? null : zone), showTip, hideTip,
    }),
    grid ? h("p", { class: "muted" }, grid.length
      ? `Dot size = uses in a ${index.bin_cm / 100} m square, all patches and compositions.`
      : `Nothing to show: the fine grid needs an ability used in ${MIN_MATCHES} or more matches. Try Zones.`) : legend(),
    h("p", { class: "muted" }, mapCaption()),
    own.length > 0 && spotTable(own));
}

function showTip(target: Element, lines: string[]) {
  tip.replaceChildren(...lines.map((line, i) => h(i === 1 ? "strong" : "span", {}, line)));
  tip.hidden = false;
  const box = target.getBoundingClientRect();
  const left = Math.min(Math.max(8, box.left + box.width / 2 - tip.offsetWidth / 2), innerWidth - tip.offsetWidth - 8);
  const above = box.top - tip.offsetHeight - 8;
  tip.style.transform = `translate(${left}px, ${above > 8 ? above : box.bottom + 8}px)`;
}
function hideTip() { tip.hidden = true; }

const footer = () => h("footer", { class: "muted" },
  h("p", {}, "Match data: GRID and Riot Games, provided by Cloud9 for the Sky's The Limit 2026 hackathon. This page shows aggregate results only; " +
    "places and habits need at least 3 matches. Callout names: valorant-api.com. Typeface: Overpass, SIL Open Font License."),
  h("p", {}, "SHIFT is not endorsed by Riot Games, Cloud9, GRID or JetBrains. VALORANT is a trademark of Riot Games, Inc. ",
    h("a", { href: "https://github.com/rolling1pepper/SHIFT" }, "Source code and method")));

function render() {
  const focused = document.activeElement?.getAttribute("data-key");
  repair();
  const found = state.screen === "map" ? spots(team, state, index.abilities) : [];
  app.className = state.screen === "home" ? "on-home" : "";
  app.replaceChildren(
    topBar(),
    ...(state.screen === "home" ? [] : [filterBar()]),
    state.screen === "home" ? homeScreen({
      index, league, maps, team, zoom: zoom(), showTip, hideTip,
      onOpen: (target) => { set(target); scrollTo(0, 0); },
    }) : state.screen === "predict" ? predictScreen({
      index, league, team, map: state.map, info: maps[state.map]!, player: state.player,
      onOpen: (c) => set({ screen: "map", view: "zones", side: "def", phase: "setup", ability: c.ability, player: c.player }, c.zones[0]),
    }) : state.screen === "tells" ? tellsScreen({
      index, league, team, map: state.map, info: maps[state.map]!, zoom: zoom(), showTip, hideTip,
    }) : state.screen === "operator" ? operatorScreen({
      index, league, team, map: state.map, info: maps[state.map]!, side: state.side, player: state.player, time: state.time,
      timeControl: segmented("Second of the round", state.time, TIMES.map((t) => [t, t]), (time) => set({ time })),
      legend: legend(), zoom: zoom(), showTip, hideTip,
    }) : h("main", {}, state.view === "all" ? overviewCard(found) : mapCard(found), habitList(found)),
    footer());
  hideTip();
  const tab = app.querySelector<HTMLElement>('nav [aria-current="page"]')!; // on a phone the tabs scroll
  tab.parentElement!.scrollLeft = tab.offsetLeft - (innerWidth - tab.offsetWidth) / 2;
  if (focused) app.querySelector<HTMLElement>(`[data-key="${CSS.escape(focused)}"]`)?.focus({ preventScroll: true });
  history.replaceState(null, "", `#${new URLSearchParams(Object.entries(state).filter(([, v]) => v))}`);
}

function fail(error: unknown) {
  console.error(error);
  app.replaceChildren(h("header", { class: "sign" }, h("h1", {}, "SHIFT")),
    h("p", { class: "note warn" }, "The data could not be loaded. Check the connection and reload the page."));
}

function readAddress() {
  const params = new URLSearchParams(location.hash.slice(1));
  Object.assign(state, Object.fromEntries([...params].filter(([key]) => key in state)));
}
const openAddress = () => openTeam(index.teams.some((t) => t.id === state.team) ? state.team : DEFAULT_TEAM);

async function start() {
  readAddress();
  [index, maps, league] = await Promise.all([getJson<Index>("index.json"), getJson<Record<string, MapInfo>>("maps.json"),
    getJson<League>("league.json")]);
  await openAddress();
  // Our own address updates use replaceState, which does not fire this: only links and typed addresses do.
  addEventListener("hashchange", () => {
    readAddress();
    openAddress().then(() => scrollTo(0, 0), fail);
  });
}
start().catch(fail);
