/** Start page: the strongest reads on one opponent, each with its evidence and track record. */
import { gate, h } from "./dom";
import { term } from "./glossary";
import { saveButton } from "./snapshot";
import { iconKey } from "./icons";
import { drawMap } from "./map";
import type { Marker } from "./map";
import { gridCells, share, spots, usualSpot } from "./model";
import type { Filters, Index, League, MapInfo, OneSide, Team } from "./model";
import { inTen, inTenNoun, percent, plural, points, title } from "./text";

/** Where a card leads. The fields are the ones of the page state. */
export type Target = Partial<Filters> & { screen: "map" | "predict" | "tells" | "operator"; view?: "all" | "zones"; ability?: string; zone?: number };
export interface HomeOptions {
  index: Index;
  league: League;
  maps: Record<string, MapInfo>;
  team: Team;
  map: string; // "" = every map
  zoom: number;
  onOpen: (target: Target) => void;
  showTip: (target: Element, lines: string[]) => void;
  hideTip: () => void;
}

const MIN_TEAMS = 20; // a claim "more than other teams" needs that many to compare with
const MIN_LATER = 5;
const MIN_FEATURE_LIFT = 0.2; // an untested claim opens the page only when it is far from what others do
const PER_KIND = 2;
const MAX_MARKERS = 6;

type Verdict = "confirmed" | "failed" | "mixed" | "untested";
const LABELS: Record<Verdict, string> = { confirmed: "✓ Confirmed on later matches", failed: "✕ Not confirmed on later matches", mixed: "Unclear on later matches", untested: "Not yet confirmed on later matches" };
const RANK: Record<Verdict, number> = { confirmed: 0, mixed: 1, untested: 1, failed: 2 };

/** Confirmed = later rounds came closer to the promise than to what would be expected without the read. */
function verdict(c: { early: number | null; later_k: number; later_n: number }, baseline: number): Verdict {
  if (c.early === null || c.later_n < MIN_LATER) return "untested";
  const later = c.later_k / c.later_n;
  return later >= (c.early + baseline) / 2 ? "confirmed" : later > baseline ? "mixed" : "failed";
}
const badge = (v: Verdict, detail = "") =>
  h("span", { class: `badge ${v === "confirmed" ? "good" : v === "failed" ? "bad" : ""}` }, LABELS[v] + detail);
const laterText = (c: { early: number | null; later_k: number; later_n: number }) =>
  c.early === null || !c.later_n ? "" : c.later_n >= MIN_LATER ? `: ${c.later_k} of ${c.later_n} rounds`
    : `: only ${plural(c.later_n, "later round")}, it came true in ${c.later_k}`;
const list = (names: string[]) => names.length > 1 ? `${names.slice(0, -1).join(", ")} and ${names.at(-1)}` : names[0] ?? "";

const sideVerdict = (c: OneSide) => verdict(c, c.others);
const otherSites = (o: HomeOptions, c: OneSide) => Object.keys(o.maps[c.map]!.sites).filter((s) => s !== c.site).sort();

/** The setup behind a one-sided defense, drawn like on the utility map. */
function setupMap(o: HomeOptions, c: OneSide) {
  const filters: Filters = { map: c.map, side: "def", phase: "setup", player: "", patch: "", comp: "" };
  const info = o.maps[c.map]!;
  const found = spots(o.team, filters, o.index.abilities).filter((s) => {
    const ability = o.index.abilities[s.ability]!;
    return ability.agent === c.agent && ability.placement === "placeable";
  }).slice(0, MAX_MARKERS);
  const markers = found.map((s): Marker => {
    const ability = o.index.abilities[s.ability]!;
    const cells = gridCells(o.team, filters, s.ability, o.index.bin_cm);
    const [name, x, y] = info.zones[s.zone]!;
    return {
      key: `${s.ability}:${s.zone}`, icon: iconKey(ability.function), share: share(s), at: usualSpot(cells, info.zone_shapes[s.zone] ?? []) ?? info.labels[s.zone] ?? [x, y],
      lines: [`${ability.label}, ${name}`, `${s.rounds} of ${s.of.rounds} rounds (${percent(share(s))})`, ...(ability.position_note ? [ability.position_note] : [])],
      onPick: () => o.onOpen({ screen: "map", view: "zones", ...filters, ability: s.ability, zone: s.zone }),
    };
  });
  return markers.length > 0 && drawMap({ info, label: `${title(c.map)}: gadgets of ${title(c.agent)} at the start of the round`, values: new Map(), grid: null, markers,
    binCm: o.index.bin_cm, zoom: Math.max(o.zoom, 1.5), selected: null, onSelect: () => {}, showTip: o.showTip, hideTip: o.hideTip });
}

/** A change in rounds won, said only as strongly as its 95% interval allows. */
function effect(e: { change: number; low: number; high: number }) {
  const range = `95% interval ${points(e.low)} to ${points(e.high)}`;
  return e.low > 0 || e.high < 0 ? `${points(e.change)} points of rounds (${range})` : `no clear change (${points(e.change)} points, ${range})`;
}

function feature(o: HomeOptions, c: OneSide) {
  const v = sideVerdict(c), agent = title(c.agent), where = title(c.map), rest = otherSites(o, c);
  const players = c.players.map(([pid]) => o.team.players[pid] ?? pid);
  const always = c.by_match.filter(([k, n]) => k === n).length;
  const [there, elsewhere] = [o.league.one_side.payoff.there, o.league.one_side.payoff.elsewhere];
  const record = ([k, n]: [number, number]) => `${k} of ${n}`;
  const map = setupMap(o, c);
  const lead = `${inTen(c.k, c.n)} defense ${inTenNoun(c.k, c.n, "round")} on ${where}, ${agent} starts everything on`;
  const name = o.team.name;
  const versus = (value: number, text: string, quiet = false) => h("div", { class: quiet ? "quiet" : "" }, h("b", {}, percent(value)),
    h("span", {}, text, h("span", { class: "bar", "aria-hidden": "true" }, h("i", { style: `width:${percent(value)}` }))));
  return h("section", { class: `feature${map ? "" : " narrow"}` },
    h("div", { class: "feature-text" },
      h("h2", {}, `${lead} `, gate(c.site)),
      h("div", { class: "versus" },
        versus(c.k / c.n, `${name}: ${c.k} of ${c.n} defense rounds`),
        versus(c.others, `Other teams with ${agent} here` + (c.teams < MIN_TEAMS ? "" : c.above === 0
          ? `. None of ${c.teams} does it more often` : `. ${c.above} of ${c.teams} do it more often`), true)),
      h("div", { class: "record" },
        h("div", { class: "matches" }, ...c.by_match.map(([k, n], i) => h("div", { class: "match" },
          h("div", { class: "ticks", "aria-hidden": "true" }, ...Array.from({ length: n }, (_, j) => h("i", { class: n - j <= k ? "hit" : "" }))),
          h("small", {}, h("strong", {}, `${k}/${n}`), i === 0 ? " first" : i === c.by_match.length - 1 ? " last" : "")))),
        h("p", {}, badge(v, laterText(c)), c.early !== null ? h("small", {}, `From the first matches we would have promised ${percent(c.early)}.`)
          : h("small", {}, "The earlier matches were not enough for a claim, so nothing was scored on the later ones."),
          h("small", {}, term("Careful estimate", "careful"), ` for the next round: ${percent(c.chance)}.`)))),
    map,
    h("div", { class: "advice" },
      h("p", {}, h("strong", {}, "Playing against them"), `${list(rest)} ${rest.length > 1 ? "start" : "starts"} without ${agent}'s gadgets in most rounds. You can choose the site before the round begins.`,
        h("span", { class: "link-row" }, h("button", { type: "button", class: "link", "data-key": "feature",
          onclick: () => o.onOpen({ screen: "map", view: "all", map: c.map, side: "def", phase: "setup", player: "", patch: "", comp: "" }) }, "Open on the utility map"),
        map && saveButton(() => ({
          svg: map as SVGSVGElement, file: `shift-${o.team.name}-${c.map}.png`.replace(/[^\w.-]+/g, "-").toLowerCase(),
          title: `${o.team.name}. ${lead} ${c.site}`,
          lines: [`${c.k} of ${c.n} defense rounds (${percent(c.k / c.n)}); other teams with ${agent} here: ${percent(c.others)}.`,
            `${LABELS[v]}${laterText(c)}. Careful estimate for the next round: ${percent(c.chance)}.`],
        }), "Save as image", true))),
      h("p", {}, h("strong", {}, "If this is your team"), `The setup itself is a fair bet. Over all teams, when the attack comes to a one-sided start, the defense wins ${effect(there!)}; ` +
        `when it goes elsewhere, ${effect(elsewhere!)}. The danger is being known: then the opponent picks the side. Break the pattern${always ? `; it was unbroken in ${always} of ${plural(c.matches, "match")}` : ""}.`),
      h("p", {}, h("strong", {}, "What it is based on"), `Each bar above is a round, each column a match. Counted: rounds with at least two different gadgets in the buy phase or the first 5 s. Played by ${list(players)}. ` +
        `Rounds won: ${record(c.won_there)} when the attack went to ${c.site}, ${record(c.won_elsewhere)} when it went elsewhere. Too few to prove anything.`)));
}

interface Read { kind: string; where: string; text: string; site?: string; value: string; baseline: string; evidence: string; verdict: Verdict; later: string; strength: number; target: Target }

function reads(o: HomeOptions, featured: OneSide | undefined): Read[] {
  const { team, index, maps } = o;
  const name = (pid: string) => team.players[pid] ?? pid;
  const zone = (map: string, i: number) => maps[map]!.zones[i]![0];
  const label = (id: string) => index.abilities[id]!.label;
  const best = (found: Read[]) => found.sort((a, b) => RANK[a.verdict] - RANK[b.verdict] || b.strength - a.strength).slice(0, PER_KIND);

  const sides = team.one_side.filter((c) => c !== featured).map((c): Read => ({
    kind: "Defense", where: title(c.map), site: c.site, text: `${title(c.agent)} starts everything on ${c.site}`, value: `≈${percent(c.chance)}`, baseline: `other teams ${percent(c.others)}`,
    evidence: `${c.k} of ${c.n} rounds, ${plural(c.matches, "match")}`, verdict: sideVerdict(c), later: laterText(c), strength: c.chance - c.others,
    target: { screen: "map", view: "all", map: c.map, side: "def", phase: "setup", player: "", patch: "", comp: "" } }));
  const repeat = team.predictability.repeat.filter((c) => Math.abs(c.index) >= o.league.marked).map((c): Read => ({
    kind: "Habit", where: "All maps", text: `${name(c.player)} repeats the last ${label(c.ability)} setup ${c.index > 0 ? "more" : "less"} often than others`,
    value: `≈${percent(c.expected + c.index)}`, baseline: `others ${percent(c.expected)}`, evidence: `${c.repeats} of ${c.rounds} rounds, ${plural(c.matches, "match")}`,
    verdict: c.status === "held" ? "confirmed" : c.status === "not_held" ? "failed" : "untested",
    later: c.status === "held" || c.status === "not_held" ? `: ${points(c.later!)} points in ${c.later_rounds} rounds` : "",
    strength: Math.abs(c.index), target: { screen: "predict", player: c.player } }));
  const cues = team.tells.cues.map((c): Read => ({
    kind: "Attack", where: title(c.map), site: c.site, text: `Early ${label(c.ability)} from ${zone(c.map, c.zone)} means ${c.site}`, value: `≈${percent(c.chance)}`, baseline: `usually ${percent(c.usual)}`,
    evidence: `${c.k} of ${c.n} rounds, ${plural(c.matches, "match")}`, verdict: verdict(c, c.usual), later: laterText(c),
    strength: (c.chance - c.usual) * Math.min(1, c.n / 10), target: { screen: "tells", map: c.map } }));
  const holders = team.operator.holders.filter((c) => c.chance >= 0.5).map((c): Read => ({
    kind: "Operator", where: "All maps", text: `${name(c.player)} holds the Operator`, value: `≈${percent(c.chance)}`, baseline: "one of five is 20%",
    evidence: `${c.k} of ${c.n} rounds, ${plural(c.matches, "match")}`, verdict: verdict(c, 0.2), later: laterText(c),
    strength: c.chance, target: { screen: "operator", side: "def", player: "" } }));
  // With a map chosen, reads about other maps go; reads over all maps stay.
  const here = (r: Read) => !o.map || r.where === "All maps" || r.where === title(o.map);
  return [sides, cues, repeat, holders].map((found) => found.filter(here)).flatMap(best);
}

/** A line of the departures board. */
const boardRow = (o: HomeOptions, r: Read, i: number) => h("button", { type: "button", class: "row", "data-key": `read:${i}`, onclick: () => o.onOpen(r.target) },
  h("span", {}, r.kind), h("span", {}, r.where), h("strong", {}, r.text), h("span", {}, r.site !== undefined && gate(r.site)),
  h("b", {}, r.value), h("span", {}, r.baseline, h("small", {}, r.evidence)), badge(r.verdict, r.later), h("span", { class: "go", "aria-hidden": "true" }, "→"));

function board(o: HomeOptions, featured: OneSide | undefined) {
  const found = reads(o, featured);
  const on = o.map ? ` on ${title(o.map)}` : "";
  return h("section", { class: "board" }, h("h2", {}, `${featured ? "More reads" : "Reads"} on ${o.team.name}${on}`),
    ...(found.length ? [h("div", { class: "row head" }, ...["Type", "Map", "What to expect", "Site", term("Chance", "chance"), "Compare", term("Track record", "track"), ""].map((t) => h("span", {}, t))),
      ...found.map((r, i) => boardRow(o, r, i))]
      : [h("p", { class: "note warn no-evidence" }, o.map ? `Not enough evidence for ${o.team.name}${on}. Choose All maps for the strongest reads.`
        : `Not enough evidence for ${o.team.name}: ${plural(o.team.coverage.matches, "match")} in the data. Attack tells shows what works against every team.`)]));
}

function proof(league: League) {
  const { one_side, tells, operator } = league;
  const rows: [string, number, number, number, number | null, string][] = [
    ["All gadgets start on one side", one_side.tested, one_side.promised, one_side.happened, one_side.others, "other teams"],
    ["The one read a team leads with", one_side.headlines.tested, one_side.headlines.promised, one_side.headlines.happened, one_side.headlines.others, "other teams"],
    ["A player's usual setup comes back", league.usual_tested, league.usual_promised, league.usual_happened, null, ""],
    ["Early utility gives the site away", tells.tested, tells.promised, tells.happened, tells.usual, "usual share"],
    ["Who holds the Operator", operator.holders.tested, operator.holders.promised, operator.holders.happened, 0.2, "one of five"],
  ];
  const at = (kind: string, v: number) => h("i", { class: kind, style: `left:${percent(v)}` });
  return h("section", { class: "proof" },
    h("h2", {}, "Can you trust these numbers?"),
    h("p", { class: "muted" }, "We make each kind of claim from the earlier matches of all teams, then count what happened in the later ones. Kinds of reads that failed this test are not in the app."),
    h("div", { class: "legend" }, h("span", {}, h("i", { class: "key own" }), "happened"), h("span", {}, h("i", { class: "key promised" }), "promised"),
      h("span", {}, h("i", { class: "key others" }), "without the read")),
    h("table", {}, h("thead", {}, h("tr", {}, ...["Claim", "Tested", "From 0 to 100%", term("Promised", "promised"), term("Happened", "happened"), term("Without the read", "without")].map((t) => h("th", {}, t)))),
      h("tbody", {}, ...rows.map(([text, n, promised, happened, without, note]) => h("tr", {}, h("td", {}, h("strong", {}, text)), h("td", { "data-l": "Claims tested" }, n.toLocaleString("en")),
        h("td", {}, h("div", { class: "scale", "aria-hidden": "true" }, without !== null && h("i", { class: "span", style: `left:${percent(without)};width:${percent(happened - without)}` }),
          without !== null && at("others", without), at("promised", promised), at("own", happened))),
        h("td", { "data-l": "Promised" }, percent(promised)), h("td", { "data-l": "Happened" }, h("strong", {}, percent(happened))),
        h("td", { "data-l": "Without" }, without === null ? "–" : percent(without), h("small", {}, note)))))));
}

export function homeScreen(o: HomeOptions) {
  const order = (c: OneSide) => [RANK[sideVerdict(c)], c.teams >= MIN_TEAMS ? 0 : 1, c.others - c.chance] as const;
  const featured = o.team.one_side.filter((c) => (!o.map || c.map === o.map) && (
    sideVerdict(c) === "confirmed" || (sideVerdict(c) === "untested" && c.chance - c.others >= MIN_FEATURE_LIFT))).sort((a, b) => {
    const [x, y] = [order(a), order(b)];
    return x[1] - y[1] || x[0] - y[0] || x[2] - y[2];
  })[0];
  return h("main", { class: "home" }, featured && feature(o, featured), board(o, featured), proof(o.league));
}
