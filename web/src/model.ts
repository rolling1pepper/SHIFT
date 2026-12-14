/** Types of the aggregate files and the arithmetic behind the utility map. No DOM here. */

export type Phase = "setup" | "early" | "mid" | "post";
export type Side = "att" | "def";

export interface Ability {
  agent: string;
  label: string;
  placement: "placeable" | "thrown" | "self";
  function: string | null;
  throw_origin: boolean;
  position_note: string | null;
}
export interface Coverage { matches: number; maps: number; rounds: number; first: string; last: string }
export interface TeamEntry { id: string; name: string; coverage: Coverage }
export interface Index {
  teams: TeamEntry[];
  abilities: Record<string, Ability>;
  phases: Phase[];
  bin_cm: number;
  coverage: Coverage;
}
export type Point = [number, number];
export interface MapInfo {
  zones: [string, number, number][];
  sites: Record<string, Point>;
  floor: Point[][]; // outlines of the floor and of the holes in it
  labels: (Point | null)[]; // where to write each zone's name
  site_areas: Record<string, Point[]>;
  floor_matches: number;
}
export interface Context {
  map: string; side: Side; patch: string; comp: string[]; rounds: number; matches: number;
  players: [string, string, number][];
}
type Row = (number | string)[];
export interface Team extends TeamEntry {
  players: Record<string, string>;
  utility: { contexts: Context[]; zone_fields: string[]; zones: Row[]; bin_fields: string[]; bins: Row[] };
  predictability: { repeat: RepeatClaim[]; usual: UsualClaim[] };
  tells: { cues: TellCue[]; sites: { map: string; plants: Record<string, number>; matches: number }[] };
  operator: TeamOperator;
  one_side: OneSide[];
}

/** Every gadget of one agent starts in the zones of one site. See pipeline/one_side.py. */
export interface OneSide extends Checked {
  map: string; agent: string; site: string; k: number; n: number; matches: number; others: number;
  teams: number; above: number; // other teams with enough rounds, and how many of them do it more often
  players: [string, number][]; by_match: [number, number][]; won_there: [number, number]; won_elsewhere: [number, number];
}

export type Possession = Record<"rounds" | "died" | "died_mate" | "died_enemy" | "died_lost" | "survived" | "next_same" | "next_mate" | "next_none", number>;
interface Checked { chance: number; early: number | null; later_k: number; later_n: number }
export interface TeamOperator {
  buys: (Checked & { map: string; side: Side; k: number; n: number; matches: number; others: number })[];
  holders: (Checked & { player: string; k: number; n: number; matches: number; last: string; agents: [string, number][] })[];
  /** cm further forward (+) or deeper (-) than other Operator players on defense */
  leans: { player: string; cm: number; samples: number; matches: number; early: number | null; later: number | null }[];
  spots: [string, Side, string, number, number, number, number][]; // map, side, player, second, zone (-1 = all), rounds, matches
  possession: Possession;
}
export interface Effect { side: Side; metric: string; without: number; change: number; low: number; high: number; groups: number }
interface TrackRecord { tested: number; promised: number; happened: number; calibration: Band[] }

/** An ability used early from a zone, and the site where the spike goes down after it. See pipeline/tells.py. */
export interface CommonCue { ability: string; zone: number; site: string; chance: number; usual: number; k: number; n: number }
export interface TellCue extends CommonCue {
  map: string; others: number; matches: number; early: number | null; later_k: number; later_n: number;
}

/** Shares are 0-1; `index` is the difference from other players. See pipeline/predictability.py. */
export interface RepeatClaim {
  player: string; ability: string; rounds: number; matches: number; repeats: number; expected: number; index: number;
  status: "held" | "not_held" | "no_claim" | "untested"; early: number | null; later: number | null; later_rounds: number;
}
export interface UsualClaim {
  player: string; ability: string; map: string; zones: number[]; k: number; n: number; matches: number; promised: number;
  early: number | null; later_k: number; later_n: number;
}
export interface Band { claims: number; rounds: number; promised: number; happened: number }
export interface League {
  marked: number; min_matches: number; min_rounds: number; index_held: number; index_tested: number;
  index_calibration: Band[]; usual_calibration: Band[];
  usual_promised: number; usual_happened: number; usual_raw: number; usual_tested: number;
  tells: {
    tested: number; promised: number; happened: number; usual: number; calibration: Band[];
    common: Record<string, CommonCue[]>; trust: Record<string, Record<string, { right: number; rounds: number }>>;
  };
  one_side: {
    tested: number; promised: number; happened: number; others: number;
    payoff: Record<string, { change: number; low: number; high: number; rounds: number }>;
  };
  operator: {
    full_buy: number; min_lean_cm: number; buys: TrackRecord; holders: TrackRecord; possession: Possession; effects: Effect[];
    lean: { tested: number; held: number };
    spots: [string, Side, number, number, number][]; // map, side, second, zone (-1 = all), rounds
  };
  adaptation: Record<string, { observed: number; random: number; low: number; high: number; rounds: number }>;
}

export interface Filters {
  map: string;
  side: Side;
  phase: Phase | "any";
  player: string; // "" = every player
  patch: string; // "" = every patch
  comp: string; // agents joined by "+", "" = every composition
}

/** A habit is shown only when it was seen in at least this many matches. */
export const MIN_MATCHES = 3;
/** Pulls small samples down when habits are ranked. It never changes a number on screen. */
const RANK_PRIOR = 6;

export interface Sample { rounds: number; matches: number }
/** "In `rounds` of `of.rounds` rounds the ability was used from this zone." */
export interface Spot { ability: string; zone: number; rounds: number; matches: number; players: string[]; of: Sample }

export const compKey = (comp: string[]) => comp.join("+");
export const share = (s: Spot) => (s.of.rounds ? s.rounds / s.of.rounds : 0);
const rank = (s: Spot) => s.rounds / (s.of.rounds + RANK_PRIOR);

function column(fields: string[], name: string): number {
  const i = fields.indexOf(name);
  if (i < 0) throw new Error(`The data has no field "${name}". Run the pipeline export again.`);
  return i;
}

export function matchingContexts(team: Team, f: Filters): Set<number> {
  const out = new Set<number>();
  team.utility.contexts.forEach((c, i) => {
    if (c.map === f.map && c.side === f.side && (!f.patch || c.patch === f.patch) &&
        (!f.comp || compKey(c.comp) === f.comp)) out.add(i);
  });
  return out;
}

/** Rounds and matches in which the agent was played (by the chosen player, if any). */
export function agentSample(team: Team, contexts: Set<number>, agent: string, player: string): Sample {
  let rounds = 0, matches = 0;
  for (const i of contexts) {
    const c = team.utility.contexts[i]!;
    const played = c.players.filter(([pid, a]) => a === agent && (!player || pid === player));
    if (!played.length) continue;
    rounds += played.reduce((n, p) => n + p[2], 0);
    matches += c.matches;
  }
  return { rounds, matches };
}

/** Rounds per ability and zone. Contexts never share a round, and one ability has one owner, so rows can be added up. */
export function spots(team: Team, f: Filters, abilities: Record<string, Ability>): Spot[] {
  const contexts = matchingContexts(team, f);
  const at = (name: string) => column(team.utility.zone_fields, name);
  const suffix = f.phase === "any" ? "" : `_${f.phase}`;
  const ctx = at("context"), pid = at("player"), ab = at("ability"), zoneAt = at("zone");
  const k = at(`rounds${suffix}`), m = at(`matches${suffix}`);
  const samples = new Map<string, Sample>();
  const out = new Map<string, Spot>();
  for (const row of team.utility.zones) {
    const rounds = row[k] as number, matches = row[m] as number, zone = row[zoneAt] as number;
    const ability = row[ab] as string, player = row[pid] as string;
    if (!rounds || !contexts.has(row[ctx] as number) || (f.player && player !== f.player)) continue;
    const agent = abilities[ability]!.agent;
    let of = samples.get(agent);
    if (!of) samples.set(agent, (of = agentSample(team, contexts, agent, f.player)));
    const key = `${ability}|${zone}`;
    const spot = out.get(key);
    if (spot) {
      spot.rounds += rounds;
      spot.matches += matches;
      if (!spot.players.includes(player)) spot.players.push(player);
    } else {
      out.set(key, { ability, zone, rounds, matches, players: [player], of });
    }
  }
  return [...out.values()].sort((a, b) => rank(b) - rank(a) || b.rounds - a.rounds);
}

export interface Cell { x: number; y: number; casts: number }

/** Fine grid: casts per cell. The export has no patch or composition here, so those filters cannot apply. */
export function gridCells(team: Team, f: Filters, ability: string, phases: Phase[], binCm: number): Cell[] {
  const at = (name: string) => column(team.utility.bin_fields, name);
  const map = at("map"), side = at("side"), pid = at("player"), ab = at("ability"), x = at("x"), y = at("y");
  const counted = (f.phase === "any" ? phases : [f.phase]).map((p) => at(`casts_${p}`));
  const out = new Map<string, Cell>();
  for (const row of team.utility.bins) {
    if (row[map] !== f.map || row[side] !== f.side || row[ab] !== ability || (f.player && row[pid] !== f.player)) continue;
    const casts = counted.reduce((n, i) => n + (row[i] as number), 0);
    if (!casts) continue;
    const key = `${row[x]}|${row[y]}`;
    const cell = out.get(key);
    if (cell) cell.casts += casts;
    else out.set(key, { x: ((row[x] as number) + 0.5) * binCm, y: ((row[y] as number) + 0.5) * binCm, casts });
  }
  return [...out.values()];
}

/** Where in its zone a habit usually sits: the busiest grid cell there, or null when the grid cannot tell. */
export function usualSpot(cells: Cell[], zones: MapInfo["zones"], zone: number): Point | null {
  const nearest = (c: Cell) => zones.reduce((best, [, x, y], i) =>
    Math.hypot(x - c.x, y - c.y) < Math.hypot(zones[best]![1] - c.x, zones[best]![2] - c.y) ? i : best, 0);
  const top = cells.filter((c) => nearest(c) === zone).sort((a, b) => b.casts - a.casts)[0];
  return top ? [top.x, top.y] : null;
}

/** Push overlapping markers apart until every pair is `gap` away, keeping them inside the drawing. */
export function spread(points: Point[], gap: number, width: number, height: number): Point[] {
  const out = points.map(([x, y], i): Point => [x + i * 0.01, y + i * 0.013]); // break exact ties
  for (let round = 0; round < 200; round++) {
    let moved = false;
    for (let i = 0; i < out.length; i++) {
      for (let j = i + 1; j < out.length; j++) {
        const a = out[i]!, b = out[j]!;
        const dx = b[0] - a[0], dy = b[1] - a[1], d = Math.hypot(dx, dy);
        if (d >= gap - 0.5) continue;
        const push = (gap - d) / 2 / d;
        a[0] -= dx * push; a[1] -= dy * push;
        b[0] += dx * push; b[1] += dy * push;
        moved = true;
      }
    }
    for (const p of out) {
      p[0] = Math.min(Math.max(p[0], gap / 2), width - gap / 2);
      p[1] = Math.min(Math.max(p[1], gap / 2), height - gap / 2);
    }
    if (!moved) break;
  }
  return out;
}

/**
 * Zone shapes: the area closer to this callout than to any other (the rule the pipeline uses to
 * assign positions), cut off at `radius` around the callout.
 */
export function zoneShapes(points: Point[], radius: number): Point[][] {
  return points.map(([px, py], i) => {
    let shape: Point[] = Array.from({ length: 40 }, (_, k) => {
      const angle = (k / 40) * 2 * Math.PI;
      return [px + radius * Math.cos(angle), py + radius * Math.sin(angle)];
    });
    points.forEach(([qx, qy], j) => {
      if (i === j || (qx === px && qy === py)) return;
      const nx = qx - px, ny = qy - py;
      const limit = (qx * qx + qy * qy - px * px - py * py) / 2;
      const beyond = ([x, y]: Point) => x * nx + y * ny - limit; // <= 0: closer to this callout
      const next: Point[] = [];
      shape.forEach((a, k) => {
        const b = shape[(k + 1) % shape.length]!;
        const da = beyond(a), db = beyond(b);
        if (da <= 0) next.push(a);
        if (da <= 0 !== db <= 0) {
          const t = da / (da - db);
          next.push([a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])]);
        }
      });
      shape = next;
    });
    return shape;
  });
}

/** Colour step 0-5. The scale is fixed, so colours mean the same for every team and filter. */
export const SHARE_STEPS = [0.1, 0.25, 0.5, 0.75];
export function shareStep(value: number): number {
  return value <= 0 ? 0 : 1 + SHARE_STEPS.filter((s) => value >= s).length;
}
