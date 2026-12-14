/** Start page: the strongest reads on one opponent, each with its evidence and track record. */
import { h } from "./dom";
import { iconKey } from "./icons";
import { drawMap } from "./map";
import type { Marker } from "./map";
import { gridCells, share, spots, usualSpot } from "./model";
import type { Filters, Index, League, MapInfo, OneSide, Team } from "./model";
import { percent, plural, points, title } from "./text";

/** Where a card leads. The fields are the ones of the page state. */
export type Target = Partial<Filters> & { screen: "map" | "predict" | "tells" | "operator"; view?: "all" | "zones"; ability?: string };
export interface HomeOptions {
  index: Index;
  league: League;
  maps: Record<string, MapInfo>;
  team: Team;
  compact: boolean;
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
const LABELS: Record<Verdict, string> = { confirmed: "✓ Confirmed on later matches", failed: "✕ Not confirmed on later matches", mixed: "Unclear on later matches", untested: "Not tested yet" };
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
    return ability.agent === c.agent && ability.placement === "placeable" && s.matches >= 2;
  }).slice(0, MAX_MARKERS);
  const markers = found.map((s): Marker => {
    const ability = o.index.abilities[s.ability]!;
    const cells = gridCells(o.team, filters, s.ability, o.index.phases, o.index.bin_cm);
    const [name, x, y] = info.zones[s.zone]!;
    return {
      key: `${s.ability}:${s.zone}`, icon: iconKey(ability.function), share: share(s), at: usualSpot(cells, info.zones, s.zone) ?? info.labels[s.zone] ?? [x, y],
      lines: [`${ability.label}, ${name}`, `${s.rounds} of ${s.of.rounds} rounds (${percent(share(s))})`, ...(ability.position_note ? [ability.position_note] : [])],
      onPick: () => o.onOpen({ screen: "map", view: "zones", ...filters, ability: s.ability }),
    };
  });
  return drawMap({ info, label: `${title(c.map)}: gadgets of ${title(c.agent)} at the start of the round`, values: new Map(), grid: null, markers,
    binCm: o.index.bin_cm, compact: o.compact, selected: null, onSelect: () => {}, showTip: o.showTip, hideTip: o.hideTip });
}

function feature(o: HomeOptions, c: OneSide) {
  const v = sideVerdict(c), agent = title(c.agent), where = title(c.map), rest = otherSites(o, c);
  const players = c.players.map(([pid]) => o.team.players[pid] ?? pid);
  const always = c.by_match.filter(([k, n]) => k === n).length;
  const [there, elsewhere] = [o.league.one_side.payoff.there, o.league.one_side.payoff.elsewhere];
  const record = ([k, n]: [number, number]) => `${k} of ${n}`;
  return h("section", { class: "card feature" },
    h("div", { class: "feature-text" },
      h("p", { class: "kicker" }, `Strongest read on ${o.team.name}`),
      h("h2", {}, `On ${where}, ${agent}'s gadgets all start on the ${c.site} side`),
      h("div", { class: "hero" },
        h("div", {}, h("strong", {}, percent(c.k / c.n)), h("span", {}, `${c.k} of ${c.n} defense rounds, ${plural(c.matches, "match")}`)),
        h("div", { class: "quiet" }, h("strong", {}, percent(c.others)), h("span", {}, `other teams with ${agent} here`))),
      c.teams >= MIN_TEAMS && h("p", {}, c.above === 0
        ? `None of the ${c.teams} other teams with enough rounds does it more often.`
        : `${c.above} of ${c.teams} other teams with enough rounds do it more often.`),
      h("div", {}, h("p", { class: "muted" }, "Match by match, oldest first"),
        h("div", { class: "matches" }, ...c.by_match.map(([k, n]) => h("span", {},
          h("span", { class: "column", "aria-hidden": "true" }, h("i", { style: `height:${percent(k / n)}` })), h("small", {}, `${k}/${n}`))))),
      h("p", {}, badge(v, laterText(c)), c.early !== null && h("small", {}, `From the first matches we would have promised ${percent(c.early)}.`),
        h("small", {}, `Careful estimate for the next round: ${percent(c.chance)}.`)),
      h("div", { class: "advice" },
        h("p", {}, h("strong", {}, `Playing against them: `), `${list(rest)} ${rest.length > 1 ? "start" : "starts"} without ${agent}'s gadgets in most rounds. You can choose the site before the round begins.`),
        h("p", {}, h("strong", {}, `If this is your team: `), `the setup itself is a fair bet. Over all teams a one-sided start changes rounds won by ${points(there!.change)} points when the attack comes to it and ` +
          `${points(elsewhere!.change)} when it goes elsewhere. The danger is being known: then the opponent picks the side. Break the pattern${always ? `; it was unbroken in ${always} of ${plural(c.matches, "match")}` : ""}.`)),
      h("p", { class: "muted" }, `Their rounds won: ${record(c.won_there)} when the attack went to ${c.site}, ${record(c.won_elsewhere)} when it went elsewhere. Too few to prove anything. ` +
        `Played by ${list(players)}. Counted: rounds with at least two different gadgets in the buy phase or the first 5 s.`),
      h("p", {}, h("button", { type: "button", class: "link", "data-key": "feature",
        onclick: () => o.onOpen({ screen: "map", view: "all", map: c.map, side: "def", phase: "setup", player: "", patch: "", comp: "" }) }, "Open on the utility map"))),
    setupMap(o, c));
}

interface Read { kind: string; text: string; value: string; baseline: string; evidence: string; verdict: Verdict; later: string; strength: number; target: Target }

function reads(o: HomeOptions, featured: OneSide | undefined): Read[] {
  const { team, index, maps } = o;
  const name = (pid: string) => team.players[pid] ?? pid;
  const zone = (map: string, i: number) => maps[map]!.zones[i]![0];
  const label = (id: string) => index.abilities[id]!.label;
  const best = (found: Read[]) => found.sort((a, b) => RANK[a.verdict] - RANK[b.verdict] || b.strength - a.strength).slice(0, PER_KIND);

  const sides = team.one_side.filter((c) => c !== featured).map((c): Read => ({
    kind: "Defense", text: `${title(c.map)}: all of ${title(c.agent)}'s gadgets start on the ${c.site} side`, value: `≈${percent(c.chance)}`, baseline: `other teams ${percent(c.others)}`,
    evidence: `${c.k} of ${c.n} rounds, ${plural(c.matches, "match")}`, verdict: sideVerdict(c), later: laterText(c), strength: c.chance - c.others,
    target: { screen: "map", view: "all", map: c.map, side: "def", phase: "setup", player: "", patch: "", comp: "" } }));
  const repeat = team.predictability.repeat.filter((c) => Math.abs(c.index) >= o.league.marked).map((c): Read => ({
    kind: "Habit", text: `${name(c.player)} repeats the last ${label(c.ability)} setup ${c.index > 0 ? "more" : "less"} often than others`,
    value: `≈${percent(c.expected + c.index)}`, baseline: `others ${percent(c.expected)}`, evidence: `${c.repeats} of ${c.rounds} rounds, ${plural(c.matches, "match")}`,
    verdict: c.status === "held" ? "confirmed" : c.status === "not_held" ? "failed" : "untested",
    later: c.status === "held" || c.status === "not_held" ? `: ${points(c.later!)} points in ${c.later_rounds} rounds` : "",
    strength: Math.abs(c.index), target: { screen: "predict", player: c.player } }));
  const cues = team.tells.cues.map((c): Read => ({
    kind: "Attack", text: `${title(c.map)}: early ${label(c.ability)} from ${zone(c.map, c.zone)} means ${c.site}`, value: `≈${percent(c.chance)}`, baseline: `usually ${percent(c.usual)}`,
    evidence: `${c.k} of ${c.n} rounds, ${plural(c.matches, "match")}`, verdict: verdict(c, c.usual), later: laterText(c),
    strength: (c.chance - c.usual) * Math.min(1, c.n / 10), target: { screen: "tells", map: c.map } }));
  const holders = team.operator.holders.filter((c) => c.chance >= 0.5).map((c): Read => ({
    kind: "Operator", text: `${name(c.player)} holds the Operator`, value: `≈${percent(c.chance)}`, baseline: "one of five is 20%",
    evidence: `${c.k} of ${c.n} rounds, ${plural(c.matches, "match")}`, verdict: verdict(c, 0.2), later: laterText(c),
    strength: c.chance, target: { screen: "operator", side: "def", player: "" } }));
  return [sides, cues, repeat, holders].flatMap(best);
}

const readCard = (o: HomeOptions, r: Read, i: number) => h("button", { type: "button", class: "card read", "data-key": `read:${i}`, onclick: () => o.onOpen(r.target) },
  h("span", { class: "kicker" }, r.kind), h("strong", {}, r.text),
  h("span", { class: "read-number" }, h("b", {}, r.value), ` ${r.baseline}`),
  h("small", {}, r.evidence), badge(r.verdict, r.later));

function proof(league: League) {
  const rows: [string, number, number, number, string][] = [
    ["All gadgets start on one side", league.one_side.tested, league.one_side.promised, league.one_side.happened, `other teams ${percent(league.one_side.others)}`],
    ["A player's usual setup comes back", league.usual_tested, league.usual_promised, league.usual_happened, ""],
    ["Early utility gives the site away", league.tells.tested, league.tells.promised, league.tells.happened, `usual share ${percent(league.tells.usual)}`],
    ["Who holds the Operator", league.operator.holders.tested, league.operator.holders.promised, league.operator.holders.happened, "one of five is 20%"],
  ];
  return h("section", { class: "card" },
    h("h2", {}, "Can you trust these numbers?"),
    h("p", { class: "muted" }, "We make each kind of claim from the earlier matches of all teams, then count what happened in the later ones. Kinds of reads that failed this test are not in the app."),
    h("table", {}, h("thead", {}, h("tr", {}, ...["Claim", "Tested", "Promised", "Happened", "Without the read"].map((t) => h("th", {}, t)))),
      h("tbody", {}, ...rows.map(([text, n, promised, happened, without]) => h("tr", {}, h("td", {}, text), h("td", {}, n.toLocaleString("en")),
        h("td", {}, percent(promised)), h("td", {}, h("strong", {}, percent(happened))), h("td", {}, without || "–"))))));
}

export function homeScreen(o: HomeOptions) {
  const order = (c: OneSide) => [RANK[sideVerdict(c)], c.teams >= MIN_TEAMS ? 0 : 1, c.others - c.chance] as const;
  const featured = o.team.one_side.filter((c) =>
    sideVerdict(c) === "confirmed" || (sideVerdict(c) === "untested" && c.chance - c.others >= MIN_FEATURE_LIFT)).sort((a, b) => {
    const [x, y] = [order(a), order(b)];
    return x[1] - y[1] || x[0] - y[0] || x[2] - y[2];
  })[0];
  const found = reads(o, featured);
  return h("main", { class: "home" },
    featured && feature(o, featured),
    h("section", {}, h("h2", {}, featured ? "More reads" : `Reads on ${o.team.name}`),
      found.length ? h("div", { class: "reads" }, ...found.map((r, i) => readCard(o, r, i)))
        : h("p", { class: "note warn" }, `Not enough evidence for ${o.team.name}: ${plural(o.team.coverage.matches, "match")} in the data. ` +
          "The utility map still shows what they did, and Attack tells shows what works against every team.")),
    proof(o.league));
}
