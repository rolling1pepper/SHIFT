import "@fontsource-variable/overpass/index.css";
import "./style.css";
import { h } from "./dom";
import { iconKey, iconLabel, iconSvg } from "./icons";
import { drawMap, thumb } from "./map";
import { TERMS, glossary } from "./glossary";
import { saveButton } from "./snapshot";
import type { Term } from "./glossary";
import type { Marker, ZoneValue } from "./map";
import { MIN_MATCHES, SHARE_STEPS, agentSample, compKey, contextIndex, gridCells, share, shareStep, spots, usualSpot } from "./model";
import { pick } from "./pick";
import { predictScreen } from "./predict";
import { homeScreen } from "./home";
import { operatorScreen } from "./operator";
import { tellsScreen } from "./tells";
import { percent, plural, title } from "./text";
import { footer, header, listenForKeys, placeTabBar, recent, remember, trackPixel } from "./frame";
import type { Screen } from "./frame";
import type { Context, Filters, Index, League, MapInfo, Phase, Side, Spot, Team, TeamEntry } from "./model";

interface State extends Filters { screen: Screen; scope: "all" | "map"; time: string; team: string; ability: string; view: "all" | "zones" | "grid" }

const DEFAULT_TEAM = "3429"; // Cloud9 GC
const TIMES = ["10", "20", "30", "40"];
const LIST_LENGTH = 10;
const SIDES: [Side, string][] = [["def", "Defense"], ["att", "Attack"]];
const PHASES: { id: Phase | "any"; label: string; text: string }[] = [
  { id: "setup", label: "Setup", text: "in the setup: the buy phase or the first 5 s" },
  { id: "early", label: "5–20 s", text: "5–20 s into the round" },
  { id: "mid", label: "After 20 s", text: "after 20 s, before any plant" },
  { id: "post", label: "After plant", text: "after the plant" },
  { id: "any", label: "Whole round", text: "at any time in the round" },
];

const app = document.querySelector<HTMLElement>("#app")!;
const tip = h("div", { class: "tip", role: "status", hidden: true });
document.body.append(tip, glossary());
// One listener for every explained word on every screen.
const termAt = (e: Event) => (e.target as Element | null)?.closest?.<HTMLElement>("[data-term]");
for (const kind of ["pointerover", "focusin"]) addEventListener(kind, (e) => {
  const el = termAt(e);
  if (el) showTip(el, [TERMS[el.dataset.term as Term]]);
});
for (const kind of ["pointerout", "focusout"]) addEventListener(kind, (e) => { if (termAt(e)) hideTip(); });

let index: Index;
let maps: Record<string, MapInfo>;
let league: League;
let team: Team;
let lastRequest = 0;
let selectedZone: number | null = null;
let tableOpen = false;
const state: State = {
  screen: "home",
  scope: "all", // the overview starts with the strongest read over every map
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
  if (state.scope !== "map") state.scope = "all";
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
    remember(id);
    set({ team: id });
  } finally {
    if (request === lastRequest) app.classList.remove("loading");
  }
}

/** [value, text, note]: the note (such as the number of rounds) stands at the right of the list. */
function select(label: string, value: string, options: [string, string, string?][], onPick: (value: string) => void) {
  return pick(label, value, [{ choices: options.map(([v, text, note]) => ({ value: v, text, ...(note ? { note } : {}) })) }], onPick);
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
  const choice = (t: TeamEntry) => ({ value: t.id, text: t.name, note: plural(t.coverage.matches, "match") });
  // Opponents opened before come first, so going back and forth takes one click.
  const before = recent().filter((id) => id !== state.team).map((id) => teams.find((t) => t.id === id)).filter((t) => t !== undefined);
  return pick("Team", state.team, [...(before.length ? [{ label: "Recent", choices: before.map(choice) }] : []),
    ...SAMPLES.map(([label, fits]) => ({ label, choices: teams.filter((t) => fits(t.coverage.matches)).map(choice) }))],
  (id) => void openTeam(id).catch(fail));
}

// Attack tells is about attack only; the other screens start on defense.
const openScreen = (screen: Screen) => set({ screen, side: state.screen === "tells" ? "def" : state.side });

/** The map is chosen on the sign, for every screen. The overview can also take every map at once. */
const allMaps = () => state.screen === "home" && state.scope === "all";
const pickMap = (map: string) => set(map ? { map, scope: "map" } : { scope: "all" });
const mapPicker = () => pick("Map", allMaps() ? "" : state.map, [{ choices: [
  ...(state.screen === "home" ? [{ value: "", text: "All maps" }] : []),
  ...mapOptions().map(([map, n]) => ({ value: map, text: title(map), note: plural(n, "round"), icon: () => thumb(maps[map]!, 34) }))] }], pickMap);

const frame = () => ({ index, team, screen: state.screen, map: state.map, opponent: opponentPicker(), mapPicker: mapPicker(),
  maps: mapOptions(), allMaps: allMaps(), onScreen: openScreen });

/** The map keeps readable letters when the window makes it small. */
const zoom = () => innerWidth <= 560 ? 1.7 : innerWidth <= 1300 ? 1.45 : 1.2;

/** On a phone the filters fold into one button that says how many are set. */
let filtersOpen = false;
function bar(...fields: HTMLElement[]) {
  const set = [state.screen !== "predict" && state.side !== "def", state.screen === "map" && state.phase !== "setup",
    Boolean(state.player), state.screen === "map" && Boolean(state.patch), state.screen === "map" && Boolean(state.comp)].filter(Boolean).length;
  const box = h("div", { class: `filters${filtersOpen ? " open" : ""}` },
    h("button", { type: "button", class: "filters-toggle", "data-key": "filters", "aria-expanded": String(filtersOpen),
      onclick: () => { filtersOpen = !filtersOpen; box.classList.toggle("open", filtersOpen); toggle.setAttribute("aria-expanded", String(filtersOpen)); },
    }, "Filters", h("small", {}, set ? `${set} set` : "none set")), ...fields);
  const toggle = box.firstElementChild!;
  return box;
}

function filterBar() {
  const here = slices();
  const withRounds = (text: string, n: number): [string, string] => [text, plural(n, "round")];
  // Only slices with enough matches exist, so every choice offered here has data behind it.
  const patches = here.filter((c) => c.patch && compKey(c.comp) === state.comp).sort((a, b) => b.patch.localeCompare(a.patch, "en", { numeric: true }));
  const comps = here.filter((c) => c.comp.length && c.patch === state.patch).sort((a, b) => b.rounds - a.rounds);
  const players = tally((current()?.players ?? []).map(([pid, , n]): [string, number] => [pid, n]));
  const player = select("Player", state.player, [["", "All players"],
    ...players.map(([pid, n]): [string, string, string] => [pid, ...withRounds(playerName(pid), n)])], (player) => set({ player }));
  if (state.screen === "operator") {
    const played = new Set(players.map(([pid]) => pid));
    const holders = team.operator.holders.filter((p) => played.has(p.player)).sort((a, b) => b.k - a.k);
    return bar(segmented("Side", state.side, SIDES, (side) => set({ side: side as Side })),
      select("Holder", state.player, [["", "Everyone"], ...holders.map((p): [string, string, string] =>
        [p.player, playerName(p.player), plural(p.k, "Operator round")])], (pid) => set({ player: pid })));
  }
  if (state.screen === "tells") return null;
  if (state.screen === "predict") return bar(player);
  return bar(
    segmented("Side", state.side, SIDES, (side) => set({ side: side as Side })),
    segmented("When", state.phase, PHASES.map((p) => [p.id, p.label]), (phase) => set({ phase: phase as State["phase"] })),
    player,
    select("Patch", state.patch, [["", "All patches"],
      ...patches.map((c): [string, string, string] => [c.patch, ...withRounds(c.patch, c.rounds)])], (patch) => set({ patch })),
    select("Composition", state.comp, [["", "All compositions"],
      ...comps.map((c): [string, string, string] => [compKey(c.comp), ...withRounds(c.comp.map(title).join(", "), c.rounds)])],
    (comp) => set({ comp })));
}

/** The picture of the map on screen, with what was chosen written under the headline. */
function shot(heading: string, about: string) {
  const svg = app.querySelector<SVGSVGElement>("main svg.map");
  if (!svg) return null;
  const chosen = [team.name, title(state.map), state.side === "def" ? "Defense" : "Attack", PHASES.find((p) => p.id === state.phase)!.label,
    state.player ? playerName(state.player) : "", state.patch ? `Patch ${state.patch}` : ""].filter(Boolean).join(" · ");
  return { svg, title: heading, lines: [about, chosen], file: `shift-${team.name}-${state.map}-${state.side}.png`.replace(/[^\w.-]+/g, "-").toLowerCase() };
}

const habitKey = (s: Spot) => `${s.ability}:${s.zone}`;
/** After a sign or a habit is picked, the zone it stands for lights up for a moment, so the jump can be followed. */
let flashZone = false;
const openHabit = (s: Spot) => { flashZone = true; set({ ability: s.ability, view: state.view === "all" ? "zones" : state.view }, s.zone); };
function flash() {
  if (!flashZone) return;
  flashZone = false;
  const lit = app.querySelectorAll("main .zone.selected, main .borders .selected");
  if (!lit.length) return;
  lit.forEach((el) => el.classList.add("flash"));
  const box = lit[0]!.getBoundingClientRect();
  if (box.top < 70 || box.bottom > innerHeight) lit[0]!.scrollIntoView({ block: "center", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
}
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
      : h("p", { class: "empty no-evidence" }, `Not enough evidence: no spot was used in ${MIN_MATCHES} or more matches with these filters.`),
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
  return pick("Ability", state.ability, agents.map(([agent, n]) => ({ label: `${title(agent)}, ${plural(n, "round")}`,
    choices: offered.filter(([, a]) => a.agent === agent).map(([id, a]) => ({ value: id, text: a.label, ...(a.function ? { note: a.function } : {}) })) })),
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
      at: usualSpot(cells, info.zone_shapes[s.zone] ?? []) ?? info.labels[s.zone] ?? [x, y],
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
      h("div", { class: "map-controls" }, viewSwitch(), shown.length > 0 && saveButton(() => shot(heading, `Used ${phaseText()}. ${plural(rounds, "round")}.`)))),
    drawMap({ info, label: heading, values: new Map(), grid: null, markers, binCm: index.bin_cm, zoom: zoom(), selected: null, onSelect: () => {}, showTip, hideTip }),
    !shown.length && h("p", { class: "note warn no-evidence" },
      `Not enough evidence: no placeable was used from the same zone in ${MIN_MATCHES} or more matches.`),
    shown.length > 0 && h("div", { class: "legend" }, ...icons.map((icon) => h("span", {}, iconSvg(icon, 16), iconLabel(icon))),
      h("span", {}, "Yellow fill and number = share of rounds with that agent. Click an icon for details.")),
    h("p", { class: "muted" }, mapCaption()));
}

function mapCard(found: Spot[]) {
  const picker = abilityPicker(found); // may change state.ability
  const ability = index.abilities[state.ability];
  if (!ability) return h("section", { class: "part" }, h("p", { class: "empty no-evidence" }, "No rounds with these filters."));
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
      h("div", { class: "map-controls" }, viewSwitch(), picker, saveButton(() => shot(heading, `${title(ability.agent)} on ${title(state.map)}, ${phaseText()}.`)))),
    drawMap({
      info: maps[state.map]!, label: heading, values, grid, markers: null, binCm: index.bin_cm, zoom: zoom(), selected: selectedZone,
      onSelect: (zone) => set({}, zone === selectedZone ? null : zone), showTip, hideTip,
    }),
    // Notes go under the map, so switching views adds lines without moving the map.
    sample.matches < MIN_MATCHES && h("p", { class: "note warn no-evidence" },
      `Not enough evidence: only ${plural(sample.matches, "match")} with this agent here. Places need ${MIN_MATCHES}.`),
    ability.position_note !== null && h("p", { class: "note" }, ability.position_note),
    grid ? h("p", { class: "muted" }, grid.length
      ? `Dot size = uses in a ${index.bin_cm / 100} m square, all patches and compositions.`
      : `Nothing to show: the fine grid needs an ability used in ${MIN_MATCHES} or more matches. Try Zones.`) : legend(),
    h("p", { class: "muted" }, mapCaption()),
    own.length > 0 && spotTable(own));
}

/** Ways out of "not enough evidence": each button changes one choice that is narrowing the view. At most three. */
function fixes(): HTMLElement | null {
  const other = state.side === "def" ? "att" : "def";
  const best = mapOptions()[0]?.[0];
  const ways: [string, Partial<State>][] = [
    ...(state.player ? [[state.screen === "operator" ? "All holders" : "All players", { player: "" }] as [string, Partial<State>]] : []),
    ...(state.patch || state.comp ? [["All patches and compositions", { patch: "", comp: "" }] as [string, Partial<State>]] : []),
    ...(state.screen === "map" && state.phase !== "any" ? [["The whole round", { phase: "any" }] as [string, Partial<State>]] : []),
    ...(state.screen === "home" && state.scope === "map" ? [["All maps", { scope: "all" }] as [string, Partial<State>]] : []),
    ...(best && best !== state.map ? [[`Try ${title(best)}`, { map: best, scope: "map" }] as [string, Partial<State>]] : []),
    ...(["map", "operator"].includes(state.screen) ? [[`Try ${other === "att" ? "attack" : "defense"}`, { side: other }] as [string, Partial<State>]] : []),
  ];
  return ways.length ? h("span", { class: "fixes" }, ...ways.slice(0, 3).map(([text, change]) =>
    h("button", { type: "button", class: "fix", onclick: () => set(change) }, text))) : null;
}

function showTip(target: Element, lines: string[]) {
  tip.replaceChildren(...lines.map((line, i) => h(i === 1 ? "strong" : "span", {}, line)));
  tip.hidden = false;
  const box = target.getBoundingClientRect();
  const left = Math.min(Math.max(8, box.left + box.width / 2 - tip.offsetWidth / 2), innerWidth - tip.offsetWidth - 8);
  const above = box.top - tip.offsetHeight - 12, below = above <= 8;
  tip.classList.toggle("below", below);
  // The pointer stands over the middle of the thing pointed at, wherever the box itself had to move.
  tip.style.setProperty("--arrow", `${Math.min(Math.max(14, box.left + box.width / 2 - left), tip.offsetWidth - 14)}px`);
  tip.style.transform = `translate(${left}px, ${below ? box.bottom + 12 : above}px)`;
}
function hideTip() { tip.hidden = true; }

/** What is on screen: a change of it animates, a click on a row or a zone does not. */
let lastView = "", lastPage = "";
function render() {
  const focused = document.activeElement?.getAttribute("data-key");
  repair();
  const found = state.screen === "map" ? spots(team, state, index.abilities) : [];
  const { screen, scope, map, side, phase, player, patch, comp, view, ability, time } = state;
  const page = `${team.id}|${screen}`, shown = JSON.stringify([page, scope, map, side, phase, player, patch, comp, view, ability, time]);
  app.className = [state.screen === "home" ? "on-home" : "", shown !== lastView ? "fresh" : "", page !== lastPage ? "enter" : ""].filter(Boolean).join(" ");
  [lastView, lastPage] = [shown, page];
  const filters = state.screen === "home" ? null : filterBar();
  app.replaceChildren(
    ...header(frame()),
    ...(filters ? [filters] : []),
    state.screen === "home" ? homeScreen({
      index, league, maps, team, map: allMaps() ? "" : state.map, zoom: zoom(), showTip, hideTip,
      onOpen: ({ zone, ...target }) => {
        scrollTo(0, 0);
        flashZone = zone !== undefined;
        set(target, zone ?? null);
      },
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
    footer(frame()));
  for (const note of app.querySelectorAll(".no-evidence")) {
    const ways = fixes();
    if (ways) note.append(ways);
  }
  hideTip();
  placeTabBar(app);
  flash();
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
  listenForKeys((screen) => { openScreen(screen); scrollTo(0, 0); });
  trackPixel();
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
