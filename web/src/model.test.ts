// Synthetic data only: no licensed data in the repository.
import { describe, expect, it } from "vitest";
import { agentSample, centroid, gridCells, matchingContexts, shareStep, spots, zoneShapes } from "./model";
import type { Ability, Context, Filters, Team } from "./model";

const ability = (agent: string): Ability =>
  ({ agent, label: agent, placement: "placeable", function: "trap", throw_origin: false, position_note: null });
const abilities = { trapwire: ability("cypher"), alarmbot: ability("killjoy") };
const context = (patch: string, agent: string, pid: string, rounds: number, matches: number): Context =>
  ({ map: "m", side: "def", patch, comp: [agent], rounds, matches, players: [[pid, agent, rounds]] });

const team: Team = {
  id: "T", name: "T", coverage: { matches: 4, maps: 4, rounds: 35, first: "", last: "" }, players: { p1: "One", p2: "Two" },
  utility: {
    contexts: [context("1", "cypher", "p1", 10, 1), context("2", "cypher", "p2", 20, 2), context("2", "killjoy", "p1", 5, 1)],
    zone_fields: ["context", "player", "ability", "zone", "rounds", "rounds_setup", "matches", "matches_setup"],
    zones: [[0, "p1", "trapwire", 3, 8, 6, 1, 1], [1, "p2", "trapwire", 3, 10, 0, 2, 0], [2, "p1", "alarmbot", 1, 4, 4, 1, 1]],
    bin_fields: ["map", "side", "player", "ability", "x", "y", "casts_setup", "casts_early"],
    bins: [["m", "def", "p1", "trapwire", 0, -1, 2, 1], ["m", "def", "p2", "trapwire", 0, -1, 4, 0]],
  },
};
const all: Filters = { map: "m", side: "def", phase: "any", player: "", patch: "", comp: "" };
const trapwire = (f: Partial<Filters>) => spots(team, { ...all, ...f }, abilities).find((s) => s.ability === "trapwire");

describe("spots", () => {
  it("adds up k, n and matches over contexts", () => {
    expect(trapwire({})).toMatchObject({ rounds: 18, matches: 3, of: { rounds: 30, matches: 3 }, players: ["p1", "p2"] });
  });
  it("counts only rounds with the agent in n", () => {
    expect(agentSample(team, matchingContexts(team, all), "killjoy", "")).toEqual({ rounds: 5, matches: 1 });
  });
  it("filters k and n by player, patch and composition", () => {
    expect(trapwire({ player: "p1" })).toMatchObject({ rounds: 8, of: { rounds: 10 } });
    expect(trapwire({ patch: "2" })).toMatchObject({ rounds: 10, of: { rounds: 20 } });
    expect(trapwire({ comp: "killjoy" })).toBeUndefined();
  });
  it("keeps the full n and counts matches of that phase when a phase is chosen", () => {
    expect(trapwire({ phase: "setup" })).toMatchObject({ rounds: 6, matches: 1, of: { rounds: 30 } });
  });
  it("ranks a small sample below a larger one with the same share", () => {
    expect(spots(team, { ...all, player: "p1" }, abilities).map((s) => s.ability)).toEqual(["trapwire", "alarmbot"]);
  });
});

it("grid cells add up players and chosen phases", () => {
  expect(gridCells(team, all, "trapwire", ["setup", "early"], 300)).toEqual([{ x: 150, y: -150, casts: 7 }]);
  expect(gridCells(team, { ...all, phase: "early" }, "trapwire", ["setup", "early"], 300)[0]!.casts).toBe(1);
});

it("zone shapes stop halfway between callouts", () => {
  const [left] = zoneShapes([[0, 0], [10, 0]], 8);
  expect(Math.max(...left!.map((p) => p[0]))).toBeCloseTo(5);
  expect(Math.min(...left!.map((p) => p[0]))).toBeCloseTo(-8);
});

it("centroid ignores how many corners lie on one edge", () => {
  const [x, y] = centroid([[0, 0], [1, 0], [2, 0], [4, 0], [4, 2], [0, 2]]);
  expect([x, y]).toEqual([expect.closeTo(2), expect.closeTo(1)]);
});

it("colour steps", () => {
  expect([0, 0.05, 0.1, 0.3, 0.5, 0.9].map(shareStep)).toEqual([0, 1, 2, 3, 4, 5]);
});
