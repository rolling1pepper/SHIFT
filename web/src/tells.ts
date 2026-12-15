/** Third screen: what a team's early utility says about the site where it will plant. */
import { calibrationChart } from "./chart";
import { gate, h } from "./dom";
import { iconKey, iconSvg } from "./icons";
import { drawMap } from "./map";
import type { Marker } from "./map";
import type { CommonCue, Index, League, MapInfo, Team, TellCue } from "./model";
import { percent, plural, title } from "./text";

export interface TellsOptions {
  index: Index;
  league: League;
  team: Team;
  map: string;
  info: MapInfo;
  zoom: number;
  showTip: (target: Element, lines: string[]) => void;
  hideTip: () => void;
}

const LIST_LENGTH = 12;
const COMMON_LENGTH = 6;
const FEW_PLANTS = 30;
const DIFFERENT = 0.1;

const zoneName = (o: TellsOptions, zone: number) => o.info.zones[zone]![0];
/** Zones named after a site give away little that a coach cannot see; mid and spawn zones do. */
const fromMiddle = (o: TellsOptions, c: CommonCue) => !/^[ABC] /.test(zoneName(o, c.zone));
const cueKey = (c: CommonCue) => `${c.ability}:${c.zone}`;

function bar(c: CommonCue) {
  return h("span", { class: "bar marked", "aria-hidden": "true" }, h("i", { style: `width:${percent(c.chance)}` }),
    h("b", { style: `left:${percent(c.usual)}` }));
}

function cueRow(o: TellsOptions, c: TellCue) {
  const ability = o.index.abilities[c.ability]!;
  const light = (on: boolean) => () => document.querySelector(`[data-marker="${c.zone}"]`)?.classList.toggle("lit", on);
  return h("li", { onpointerenter: light(true), onpointerleave: light(false) }, iconSvg(iconKey(ability.function)),
    h("span", {}, h("strong", {}, `${ability.label} from ${zoneName(o, c.zone)} → `, gate(c.site)),
      h("small", {}, `${title(ability.agent)}: planted on ${c.site} in ${c.k} of ${c.n} rounds, ${plural(c.matches, "match")}`),
      Math.abs(c.chance - c.others) >= DIFFERENT && h("small", { class: "good" }, `${c.chance > c.others ? "More" : "Less"} often than other teams after the same cue (${percent(c.others)})`),
      h("small", {}, c.early !== null && c.later_n > 0
        ? `Checked: promised ${percent(c.early)}, came true in ${c.later_k} of ${plural(c.later_n, "later round")}`
        : "Not tested yet with this team: too few later rounds")),
    h("span", { class: "number" }, h("strong", {}, `≈${percent(c.chance)}`), h("small", {}, `usually ${percent(c.usual)}`)),
    bar(c));
}

function commonRow(o: TellsOptions, c: CommonCue) {
  const ability = o.index.abilities[c.ability]!;
  return h("li", {}, iconSvg(iconKey(ability.function)),
    h("span", {}, h("strong", {}, `${ability.label} from ${zoneName(o, c.zone)} → `, gate(c.site)),
      h("small", {}, `${title(ability.agent)}: ${c.k} of ${c.n} rounds, all teams`)),
    h("span", { class: "number" }, h("strong", {}, percent(c.chance)), h("small", {}, `usually ${percent(c.usual)}`)), bar(c));
}

export function tellsScreen(o: TellsOptions) {
  const name = o.team.name, where = title(o.map), league = o.league.tells;
  const cues = o.team.tells.cues.filter((c) => c.map === o.map).sort((a, b) => b.chance - a.chance || b.n - a.n);
  const shown = cues.slice(0, LIST_LENGTH);
  const split = o.team.tells.sites.find((s) => s.map === o.map);
  const plants = Object.entries(split?.plants ?? {});
  const total = plants.reduce((n, [, k]) => n + k, 0);
  const common = league.common[o.map] ?? [];
  const onMap: (CommonCue | TellCue)[] = shown.length ? shown : common.slice(0, LIST_LENGTH);

  // One marker per zone: the clearest cue there. The list has the rest.
  const best = new Map<number, CommonCue>();
  for (const c of onMap) if (!best.has(c.zone)) best.set(c.zone, c);
  const markers = [...best.values()].flatMap((c): Marker[] => {
    const at = o.info.labels[c.zone];
    const ability = o.index.abilities[c.ability]!;
    return at ? [{
      key: String(c.zone), icon: iconKey(ability.function), at, share: c.chance, text: `${c.site} ${percent(c.chance)}`,
      onPick: () => document.querySelector(`[data-cue="${cueKey(c)}"]`)?.scrollIntoView({ block: "center" }),
      lines: [`${ability.label} from ${zoneName(o, c.zone)}`, `then a plant on ${c.site}: ${percent(c.chance)}`,
        `Without the cue: ${percent(c.usual)}`, `${c.k} of ${c.n} rounds${shown.length ? "" : ", all teams"}`],
    }] : [];
  });
  const heading = shown.length ? `${where}: what ${name} gives away early` : `${where}: what early utility gives away`;

  const mapCard = h("section", { class: "part" },
    h("h2", {}, heading),
    h("p", { class: "muted" }, "Ability used in the first 20 s, at least 10 s before the plant, and the site where the spike goes down. " +
      "Only rounds with a plant are counted."),
    !shown.length && h("p", { class: "note warn no-evidence" }, `Not enough evidence for ${name} on this map. ` +
      (common.length ? "Shown: what it means with all teams together." : "All teams together have too few rounds here too.")),
    drawMap({ info: o.info, label: heading, values: new Map(), grid: null, markers, binCm: o.index.bin_cm, zoom: o.zoom,
      selected: null, onSelect: () => {}, showTip: o.showTip, hideTip: o.hideTip }),
    h("p", { class: "muted" }, "Letter and yellow fill = likely site and its chance. One icon per zone: the clearest cue there. Icons stand in the zone, not at the exact spot."));

  const siteCard = h("section", { class: "part" },
    h("h2", {}, "Where they usually plant"),
    total ? h("div", { class: "split" }, ...plants.map(([site, k]) => h("div", {}, h("strong", {}, gate(site), percent(k / total)),
      h("span", { class: "bar", "aria-hidden": "true" }, h("i", { style: `width:${percent(k / total)}` })), h("small", {}, `${k} of ${plural(total, "plant")}`))))
      : h("p", { class: "empty no-evidence" }, "Not enough evidence: fewer than 3 matches on this map."),
    total > 0 && total < FEW_PLANTS && h("p", { class: "note warn" }, `Only ${plural(total, "plant")} in ${plural(split!.matches, "match")}: a weak basis.`));

  const listCard = shown.length > 0 && h("section", { class: "part" },
    h("h2", {}, "Their clearest cues"),
    h("p", { class: "muted" }, "Chance of that site after this one cue, and their usual share (the yellow mark). " +
      "With few rounds the number leans on what other teams do after the same cue."),
    h("ol", { class: "cues" }, ...shown.map((c) => { const row = cueRow(o, c); row.setAttribute("data-cue", cueKey(c)); return row; })),
    cues.length > LIST_LENGTH && h("p", { class: "muted" }, `${cues.length - LIST_LENGTH} weaker cues not shown.`));

  const middle = common.filter((c) => fromMiddle(o, c)).slice(0, COMMON_LENGTH);
  const commonCard = h("section", { class: "part" },
    h("h2", {}, shown.length ? "Works against every team" : "Cues that work against every team"),
    h("p", { class: "muted" }, shown.length
      ? "Early utility from mid or spawn, where the next step is harder to guess. All teams together."
      : "All teams together."),
    h("ol", { class: "cues" }, ...(shown.length ? middle : common.slice(0, LIST_LENGTH)).map((c) => {
      const row = commonRow(o, c);
      if (!shown.length) row.setAttribute("data-cue", cueKey(c));
      return row;
    })),
    (shown.length ? middle : common).length === 0 && h("p", { class: "empty" }, "No cue here is clear enough."));

  const trust = Object.entries(league.trust[o.map] ?? {}).filter(([, t]) => t.rounds >= FEW_PLANTS);
  const trustCard = trust.length > 0 && h("section", { class: "part later" },
    h("h2", {}, "Can you trust the first utility?"),
    h("p", { class: "muted" }, `All early utility came from the zones of one site. How often the plant was really there on ${where}, all teams.`),
    h("div", { class: "split" }, ...trust.map(([site, t]) => h("div", {}, h("strong", {}, gate(site), percent(t.right / t.rounds)),
      h("span", { class: "bar", "aria-hidden": "true" }, h("i", { style: `width:${percent(t.right / t.rounds)}` })),
      h("small", {}, `${t.right} of ${t.rounds} rounds`)))),
    h("p", { class: "muted" }, "We also looked for teams that bluff more than others. That was not stable from match to match, so there is no bluff rating."));

  const proofCard = h("section", { class: "part later" },
    h("h2", {}, "Promised and what happened"),
    h("p", {}, `${league.tested.toLocaleString("en")} cues found in earlier matches promised the site in ${percent(league.promised)} of later rounds. ` +
      `It happened in ${percent(league.happened)}. Their usual split would have given ${percent(league.usual)}.`),
    calibrationChart(league.calibration),
    h("p", { class: "muted" }, "Most of this is the map, not the team: other teams' plants after the same cue predict almost as well. " +
      "So a team's few rounds are always weighed against what everybody does."));

  return h("main", { class: "predict" }, h("div", { class: "stack" }, mapCard, trustCard), h("div", { class: "stack" }, siteCard, listCard, commonCard, proofCard));
}
