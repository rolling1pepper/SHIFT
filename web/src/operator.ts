/** Fourth screen: the opponent's Operator. Computed in pipeline/sniper.py. */
import { calibrationChart } from "./chart";
import { h } from "./dom";
import { drawMap } from "./map";
import type { ZoneValue } from "./map";
import { shareStep } from "./model";
import type { Effect, Index, League, MapInfo, Possession, Side, Team } from "./model";
import { day, percent, plural, points, title } from "./text";

export interface OperatorOptions {
  index: Index;
  league: League;
  team: Team;
  map: string;
  info: MapInfo;
  side: Side;
  player: string; // "" = every holder
  time: string;
  timeControl: HTMLElement;
  legend: HTMLElement;
  zoom: number;
  showTip: (target: Element, lines: string[]) => void;
  hideTip: () => void;
}

const FEW_ROUNDS = 20;
const HOLDERS = 6;
const SIDES: Record<Side, string> = { def: "defense", att: "attack" };

const checked = (c: { early: number | null; later_k: number; later_n: number }) => h("small", {}, c.early !== null && c.later_n > 0
  ? `Checked: promised ${percent(c.early)}, came true in ${percent(c.later_k / c.later_n)} (${c.later_k} of ${plural(c.later_n, "later round")})`
  : "Not tested yet: too few matches");
const bar = (value: number, mark?: number) => h("span", { class: "bar marked", "aria-hidden": "true" },
  h("i", { style: `width:${percent(value)}` }), mark !== undefined && h("b", { style: `left:${percent(mark)}` }));

/** Share of the holder's rounds per zone at the chosen second. */
function mapCard(o: OperatorOptions) {
  const mine = o.team.operator.spots.filter(([m, side, p, t]) =>
    m === o.map && side === o.side && String(t) === o.time && p === o.player);
  const everybody = o.league.operator.spots.filter(([m, side, t]) => m === o.map && side === o.side && String(t) === o.time);
  const all = everybody.find(([, , , zone]) => zone === -1)?.[4] ?? 0;
  const usual = new Map(everybody.map(([, , , zone, k]) => [zone, all ? k / all : 0]));
  const rounds = new Map<number, number>();
  for (const [, , , , zone, k] of mine) rounds.set(zone, (rounds.get(zone) ?? 0) + k);
  const own = rounds.size > 1; // the total and at least one place
  if (!own) {
    rounds.clear();
    for (const [, , , zone, k] of everybody) rounds.set(zone, k);
  }
  const n = rounds.get(-1) ?? 0;
  rounds.delete(-1);
  const values = new Map([...rounds].map(([zone, k]): [number, ZoneValue] => [zone, {
    share: k / n, lines: [`${k} of ${n} rounds (${percent(k / n)})`, own ? `All teams: ${percent(usual.get(zone) ?? 0)}` : "All teams together"],
  }]));
  const who = o.player ? o.team.players[o.player] ?? o.player : o.team.name;
  const heading = `${title(o.map)}, ${SIDES[o.side]}: where ${own ? `${who} stands` : "teams stand"} with the Operator`;
  const sorted = [...rounds].sort((a, b) => b[1] - a[1]);
  return h("section", { class: "part" },
    h("div", { class: "card-head" },
      h("div", {}, h("h2", {}, heading), h("p", { class: "muted" },
        `${o.time} s after the buy phase, while the starting holder is alive: ${plural(n, "round")}.`)),
      h("div", { class: "map-controls" }, o.timeControl)),
    !own ? h("p", { class: "note warn no-evidence" }, `Not enough evidence for ${who}: no place was used in 3 or more matches. ` +
      (n ? "Shown: all teams together." : "All teams together have too few rounds here too."))
      : n < FEW_ROUNDS && h("p", { class: "note warn" }, `Only ${plural(n, "round")}: read it as a record, not a habit.`),
    drawMap({ info: o.info, label: heading, values, grid: null, markers: null, binCm: o.index.bin_cm, zoom: o.zoom,
      selected: null, onSelect: () => {}, showTip: o.showTip, hideTip: o.hideTip }),
    o.legend,
    h("p", { class: "muted" }, "Careful with “their spot”: in our tests a sniper's favourite place predicted later rounds barely better " +
      "than any other sniper's place (24% against 22%). Compare with all teams before you plan around it."),
    sorted.length > 0 && h("details", {}, h("summary", {}, "Show as a table"), h("table", {},
      h("thead", {}, h("tr", {}, ...["Zone", "Share", "Rounds", "All teams"].map((t) => h("th", {}, t)))),
      h("tbody", {}, ...sorted.map(([zone, k]) => h("tr", {},
        h("td", {}, h("i", { class: `swatch step-${shareStep(k / n)}` }), o.info.zones[zone]![0]),
        h("td", {}, percent(k / n)), h("td", {}, `${k} of ${n}`), h("td", {}, percent(usual.get(zone) ?? 0))))))));
}

function buyCard(o: OperatorOptions) {
  const rows = (["def", "att"] as const).flatMap((side) => o.team.operator.buys.filter((b) => b.map === o.map && b.side === side));
  return h("section", { class: "part" },
    h("h2", {}, `How often they have it on ${title(o.map)}`),
    h("p", { class: "muted" }, `Chance of an Operator in a round where the team's gear is worth ${o.league.operator.full_buy.toLocaleString("en")} ` +
      "or more. Few rounds lean on other teams (the yellow mark)."),
    rows.length ? h("ol", { class: "cues" }, ...rows.map((b) => h("li", {},
      h("span", { class: "wide" }, h("strong", {}, title(SIDES[b.side])),
        h("small", {}, `${b.k} of ${plural(b.n, "such round")}, ${plural(b.matches, "match")}`), checked(b)),
      h("span", { class: "number" }, h("strong", {}, `≈${percent(b.chance)}`), h("small", {}, `others ${percent(b.others)}`)),
      bar(b.chance, b.others)))) : h("p", { class: "empty no-evidence" }, "Not enough evidence: fewer than 3 matches on this map."));
}

function holderCard(o: OperatorOptions) {
  const { holders, leans } = o.team.operator;
  const sorted = holders.filter((p) => !o.player || p.player === o.player).sort((a, b) => b.chance - a.chance);
  return h("section", { class: "part" },
    h("h2", {}, "Who holds it"),
    h("p", { class: "muted" }, "Chance that this player starts with the Operator when the team has one and the player is on the server. All maps, both sides."),
    sorted.length ? h("ol", { class: "cues" }, ...sorted.slice(0, HOLDERS).map((p) => {
      const lean = leans.find((l) => l.player === p.player);
      const stands = lean && Math.abs(lean.cm) >= o.league.operator.min_lean_cm;
      const kept = stands && lean.later !== null && Math.abs(lean.early!) >= o.league.operator.min_lean_cm
        ? lean.early! * lean.later > 0 ? ", held in later matches" : ", not confirmed in later matches" : ", not tested yet";
      return h("li", {},
        h("span", { class: "wide" }, h("strong", {}, o.team.players[p.player] ?? p.player),
          h("small", {}, `${p.k} of ${plural(p.n, "round")}, ${plural(p.matches, "match")}, last ${day(p.last)}. ` +
            p.agents.map(([agent, n]) => `${title(agent)} ${n}`).join(", ")),
          checked(p),
          !!stands && h("small", { class: "good" }, `On defense about ${(Math.abs(lean.cm) / 100).toFixed(1)} m ` +
            `${lean.cm > 0 ? "further forward" : "deeper"} than other Operator players${kept}`)),
        h("span", { class: "number" }, h("strong", {}, `≈${percent(p.chance)}`)), bar(p.chance));
    })) : h("p", { class: "empty" }, "Nobody had it in 3 or more matches."),
    sorted.length > HOLDERS && h("p", { class: "muted" }, `${plural(sorted.length - HOLDERS, "other player")} held it less often.`));
}

function possessionCard(o: OperatorOptions) {
  const own = o.team.operator.possession, all = o.league.operator.possession;
  const row = (text: string, key: keyof Possession, of: keyof Possession) => h("tr", {}, h("td", {}, text),
    h("td", {}, own[of] ? percent(own[key] / own[of]) : "–"), h("td", {}, `${own[key]} of ${own[of]}`), h("td", {}, percent(all[key] / all[of])));
  return h("section", { class: "part" },
    h("h2", {}, "Where the Operator goes next"),
    h("p", { class: "muted" }, "All maps, both sides."),
    h("table", {}, h("thead", {}, h("tr", {}, ...["", "They", "Rounds", "All teams"].map((t) => h("th", {}, t)))),
      h("tbody", {},
        row("The holder dies", "died", "rounds"),
        row("… and a teammate has it at the end", "died_mate", "died"),
        row("… and an enemy has it at the end", "died_enemy", "died"),
        row("… and nobody has it", "died_lost", "died"),
        row("It survives: same player next round", "next_same", "survived"),
        row("It survives: a teammate next round", "next_mate", "survived"))),
    own.rounds < FEW_ROUNDS && h("p", { class: "note warn" }, `Only ${plural(own.rounds, "round")} with an Operator: a weak basis.`));
}

const EFFECTS: Record<string, { text: string; seconds?: boolean; count?: boolean }> = {
  "def:first_contact": { text: "Defense: first kill of the round", seconds: true },
  "def:opening": { text: "Defense: opening duel won" },
  "def:won": { text: "Defense: round won" },
  "att:plant": { text: "Attack: spike planted", seconds: true },
  "att:opening": { text: "Attack: opening duel won" },
  "att:stack": { text: "Attack: players near one site at 30 s", count: true },
  "att:won": { text: "Attack: round won" },
};

function effectCard(league: League) {
  const known = league.operator.effects.filter((e) => EFFECTS[`${e.side}:${e.metric}`]);
  const name = (e: Effect) => EFFECTS[`${e.side}:${e.metric}`]!;
  // An interval that touches zero after rounding is no effect.
  const isClear = (e: Effect) => {
    const unit = name(e).seconds || name(e).count ? 10 : 100;
    return Math.round(e.low * unit) * Math.round(e.high * unit) > 0;
  };
  const clear = known.filter(isClear), unclear = known.filter((e) => !isClear(e));
  const signed = (v: number, e: Effect) => name(e).seconds || name(e).count
    ? `${v > 0 ? "+" : "−"}${Math.abs(v).toFixed(1)}${name(e).seconds ? " s" : ""}` : `${points(v)} points`;
  const plain = (v: number, e: Effect) => name(e).seconds ? `${v.toFixed(0)} s` : name(e).count ? v.toFixed(1) : percent(v);
  return h("section", { class: "part later" },
    h("h2", {}, "What an Operator changes in the round"),
    h("p", { class: "muted" }, "All teams. Full buys of the same team on the same map and side, with and without an Operator."),
    h("table", {}, h("thead", {}, h("tr", {}, ...["", "Without", "Change", "95% interval", "Groups"].map((t) => h("th", {}, t)))),
      h("tbody", {}, ...clear.map((e) => h("tr", {}, h("td", {}, name(e).text), h("td", {}, plain(e.without, e)),
        h("td", {}, h("strong", {}, signed(e.change, e))), h("td", {}, `${signed(e.low, e)} to ${signed(e.high, e)}`), h("td", {}, String(e.groups)))))),
    unclear.length > 0 && h("p", { class: "muted" }, `No clear change: ${unclear.map((e) => name(e).text.toLowerCase().replace(":", ",")).join("; ")}.`),
    h("p", { class: "muted" }, "These are averages over teams. Differences between single teams mostly did not repeat on later matches, so we do not show them."));
}

function proofCard(league: League) {
  const { buys, holders, lean } = league.operator;
  return h("section", { class: "part later" },
    h("h2", {}, "Promised and what happened"),
    h("p", {}, `Who holds it: ${holders.tested} claims promised ${percent(holders.promised)}, it happened in ${percent(holders.happened)} of later rounds. ` +
      `How often they have it: ${buys.tested} claims, promised ${percent(buys.promised)}, happened ${percent(buys.happened)}.`),
    h("p", { class: "muted" }, "Chart: who holds it."),
    calibrationChart(holders.calibration),
    h("p", { class: "muted" }, `Standing further forward or deeper: ${lean.held} of ${lean.tested} differences of a metre or more pointed the same way later. ` +
      "Tested and left out, because they did not repeat: staying in place after a kill, dying after a flash, distance of deaths, kills per Operator round."));
}

export const operatorScreen = (o: OperatorOptions) => h("main", { class: "predict" },
  h("div", { class: "stack" }, mapCard(o), effectCard(o.league)),
  h("div", { class: "stack" }, buyCard(o), holderCard(o), possessionCard(o), proofCard(o.league)));
