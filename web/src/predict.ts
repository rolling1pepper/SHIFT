/** Second screen: how predictable each defender is, what to expect from them, and how often such claims came true. */
import { h, s } from "./dom";
import { iconKey, iconSvg } from "./icons";
import type { Index, League, MapInfo, RepeatClaim, Team, UsualClaim } from "./model";
import { percent, plural, points, title } from "./text";

export interface PredictOptions {
  index: Index;
  league: League;
  team: Team;
  map: string;
  info: MapInfo;
  player: string; // "" = everyone
  onOpen: (claim: UsualClaim) => void;
}

const USUAL_LENGTH = 10;
const NO_HABIT = 0.25; // below this the most used setup is not something to expect

function status(c: RepeatClaim) {
  if (c.status === "untested") return h("span", { class: "badge" }, "Not tested yet: too few later rounds");
  const text = `${points(c.later!)} points in ${plural(c.later_rounds, "later round")}`;
  if (c.status === "no_claim") {
    return h("span", { class: "badge" }, `New: earlier matches showed no clear difference, then ${text}`);
  }
  return c.status === "held"
    ? h("span", { class: "badge good" }, `✓ Held: ${text}`)
    : h("span", { class: "badge bad" }, `✕ Not confirmed: ${text}`);
}

function scale(c: RepeatClaim) {
  const own = Math.min(Math.max(c.expected + c.index, 0), 1);
  const [from, to] = [Math.min(own, c.expected), Math.max(own, c.expected)];
  return h("span", { class: "scale", "aria-hidden": "true" },
    h("i", { class: "span", style: `left:${percent(from)};width:${percent(to - from)}` }),
    h("i", { class: "others", style: `left:${percent(c.expected)}` }), h("i", { class: "own", style: `left:${percent(own)}` }));
}

function repeatRow(o: PredictOptions, c: RepeatClaim) {
  const ability = o.index.abilities[c.ability]!;
  return h("li", {},
    iconSvg(iconKey(ability.function)),
    h("span", {}, h("strong", {}, `${o.team.players[c.player] ?? c.player}, ${ability.label}`),
      h("small", {}, `${title(ability.agent)}: same setup in ${c.repeats} of ${c.rounds} rounds, ${plural(c.matches, "match")}`)),
    scale(c),
    h("span", { class: "number" }, h("strong", {}, `${points(c.index)} points`),
      h("small", {}, `${percent(c.expected + c.index)}, others ${percent(c.expected)}`)),
    status(c));
}

function repeatCard(o: PredictOptions) {
  const { marked, index_held, index_tested, min_rounds, min_matches } = o.league;
  const claims = o.team.predictability.repeat.filter((c) => !o.player || c.player === o.player);
  const group = (heading: string, note: string, rows: RepeatClaim[]) =>
    rows.length > 0 && h("div", {}, h("h3", {}, heading), h("p", { class: "muted" }, note),
      h("ol", { class: "claims" }, ...rows.map((c) => repeatRow(o, c))));
  const up = claims.filter((c) => c.index >= marked).sort((a, b) => b.index - a.index);
  const down = claims.filter((c) => c.index <= -marked).sort((a, b) => a.index - b.index);
  const like = claims.length - up.length - down.length;
  return h("section", { class: "card" },
    h("h2", {}, "Who repeats the same setup"),
    h("p", { class: "muted" }, "How often a defender uses a placeable from exactly the same zones as in the round before, " +
      "compared with all other players on the same ability and map. All their matches in the data, with any team."),
    h("div", { class: "legend" }, h("span", {}, h("i", { class: "key own" }), "this player (careful estimate)"),
      h("span", {}, h("i", { class: "key others" }), "other players")),
    group("More predictable than others", "The setup from the last round comes back more often than with other players.", up),
    group("Harder to read than others", "The setup from the last round comes back less often than with other players.", down),
    !up.length && !down.length && h("p", { class: "empty" }, claims.length
      ? "Nobody here stands out from other players."
      : `Not enough evidence: no player with ${min_rounds} rounds in ${min_matches} matches on one placeable.`),
    like > 0 && h("p", { class: "muted" }, `About like others (less than ${Math.round(marked * 100)} points apart): ` +
      `${plural(like, "player-ability pair")}.`),
    h("p", { class: "note" }, `Track record in the whole data set: of ${index_tested} such differences found in a player's ` +
      `earlier matches, ${index_held} (${percent(index_held / index_tested)}) pointed the same way in later ones. Guessing would give 50%.`));
}

function usualCard(o: PredictOptions) {
  const found = o.team.predictability.usual.filter((c) => c.map === o.map && (!o.player || c.player === o.player))
    .sort((a, b) => b.promised - a.promised);
  const all = found.filter((c) => c.promised >= NO_HABIT), rest = found.filter((c) => c.promised < NO_HABIT);
  return h("section", { class: "card" },
    h("h2", {}, `What to expect on ${title(o.map)}`),
    h("p", { class: "muted" }, "Each player's most used setup on defense, and the chance to see exactly it in a new round when they use the ability."),
    all.length ? h("ol", { class: "habits" }, ...all.slice(0, USUAL_LENGTH).map((c) => {
      const ability = o.index.abilities[c.ability]!;
      return h("li", {}, h("button", { type: "button", "data-key": `usual:${c.player}:${c.ability}`, onclick: () => o.onOpen(c) },
        iconSvg(iconKey(ability.function)),
        h("span", {}, h("strong", {}, `${ability.label}: ${c.zones.map((z) => o.info.zones[z]![0]).join(" + ")}`),
          h("small", {}, `${o.team.players[c.player] ?? c.player}: seen in ${c.k} of ${c.n} rounds, ${plural(c.matches, "match")}`),
          h("small", {}, c.early !== null
            ? `Checked: promised ${percent(c.early)}, came true in ${percent(c.later_k / c.later_n)} (${c.later_k} of ${c.later_n} later rounds)`
            : "Not tested yet: too few matches")),
        h("span", { class: "number" }, h("strong", {}, `≈${percent(c.promised)}`)),
        h("span", { class: "bar", "aria-hidden": "true" }, h("i", { style: `width:${percent(c.promised)}` }))));
    })) : h("p", { class: "empty" }, `Not enough evidence: no setup on this map was both seen in ${o.league.min_matches} matches and likely to come back.`),
    all.length > USUAL_LENGTH && h("p", { class: "muted" }, `${all.length - USUAL_LENGTH} less likely setups not shown.`),
    rest.length > 0 && h("p", { class: "muted" }, `No fixed setup (best guess under ${percent(NO_HABIT)}): ` +
      `${rest.map((c) => `${o.team.players[c.player] ?? c.player} ${o.index.abilities[c.ability]!.label}`).join(", ")}.`));
}

const QUESTIONS: [string, string, string][] = [
  ["won", "After a won round", "They keep the setup more often than chance."],
  ["lost", "After a lost round", "They still keep it slightly more often than chance. A loss does not make them change."],
  ["hit_lost", "After losing to a hit on that site", "No clear reaction to your hit."],
  ["hits_in_row", "After two or more hits in a row there", "They do not move away. They keep it slightly more often."],
  ["back_to_first", "After leaving the first setup of the half", "They drift on and come back to it less often than chance."],
];

function adaptationCard(league: League) {
  return h("section", { class: "card" },
    h("h2", {}, "How defenders adapt between rounds"),
    h("p", { class: "muted" }, "All teams together. Share of rounds with the same setup, against the same setups in random order. " +
      "We checked single players too: their reactions were not stable, so there is no personal version."),
    h("table", {}, h("thead", {}, h("tr", {}, ...["Situation", "Seen", "Chance", "Difference", "Rounds"].map((t) => h("th", {}, t)))),
      h("tbody", {}, ...QUESTIONS.map(([id, when, answer]) => {
        const a = league.adaptation[id]!;
        return h("tr", {}, h("td", {}, h("strong", {}, when), h("small", {}, answer)), h("td", {}, percent(a.observed)),
          h("td", {}, percent(a.random)),
          h("td", {}, points(a.observed - a.random), h("small", {}, `${points(a.low)} to ${points(a.high)}`)),
          h("td", {}, a.rounds.toLocaleString("en")));
      }))),
    h("p", { class: "muted" }, "Difference in percentage points with a 95% interval."));
}

function calibrationCard(league: League) {
  const size = 300, pad = 34;
  const at = (v: number) => pad + v * (size - 2 * pad);
  const bands = league.usual_calibration;
  const most = Math.max(...bands.map((b) => b.rounds));
  const ticks = [0, 0.25, 0.5, 0.75, 1];
  const chart = s("svg", { viewBox: `0 0 ${size} ${size}`, class: "calibration", role: "img",
    "aria-label": `Promised against happened: ${bands.map((b) => `${percent(b.promised)} promised, ${percent(b.happened)} happened`).join("; ")}` },
  ...ticks.flatMap((v) => [
    s("path", { class: "gridline", d: `M${at(0)} ${at(1 - v)}H${at(1)}` }),
    s("text", { x: at(v), y: size - 16, "text-anchor": "middle" }, percent(v)),
    s("text", { x: pad - 6, y: at(1 - v) + 4, "text-anchor": "end" }, percent(v))]),
  s("path", { class: "ideal", d: `M${at(0)} ${at(1)}L${at(1)} ${at(0)}` }),
  ...bands.map((b) => s("circle", { cx: at(b.promised), cy: at(1 - b.happened), r: 4 + 5 * Math.sqrt(b.rounds / most) },
    s("title", {}, `Promised ${percent(b.promised)}, happened ${percent(b.happened)}: ${plural(b.claims, "claim")}, ${plural(b.rounds, "round")}`))),
  s("text", { x: size / 2, y: size - 2, "text-anchor": "middle" }, "Promised"),
  s("text", { x: at(0), y: 14 }, "Happened"));
  return h("section", { class: "card" },
    h("h2", {}, "Promised and what happened"),
    h("p", { class: "muted" }, `We made ${league.usual_tested} “usual setup” claims from earlier matches and counted later ones. ` +
      "On the dashed line, promises come true exactly as often as we say."),
    chart,
    h("p", {}, `On average we promised ${percent(league.usual_promised)} and it happened in ${percent(league.usual_happened)} of rounds. ` +
      `A plain count would have promised ${percent(league.usual_raw)}.`));
}

export const predictScreen = (o: PredictOptions) =>
  h("main", { class: "predict" }, 
    h("div", { class: "stack" }, repeatCard(o), adaptationCard(o.league)),
    h("div", { class: "stack" }, usualCard(o), calibrationCard(o.league)));
