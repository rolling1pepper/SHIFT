import { describe, expect, it } from "vitest";
import { filtersSet, waysOut } from "./view";
import type { View } from "./view";

const view = (change: Partial<View> = {}): View =>
  ({ screen: "map", scope: "map", map: "lotus", side: "def", phase: "setup", player: "", patch: "", comp: "", ...change });

describe("filters set", () => {
  it("counts only what narrows this screen", () => {
    expect(filtersSet(view())).toBe(0);
    expect(filtersSet(view({ side: "att", phase: "early", player: "p", patch: "9.1", comp: "a+b" }))).toBe(5);
    // Predictability covers defense only and has no phase, patch or composition.
    expect(filtersSet(view({ screen: "predict", side: "att", phase: "early", patch: "9.1" }))).toBe(0);
    expect(filtersSet(view({ screen: "operator", side: "att", player: "p", patch: "9.1" }))).toBe(2);
  });
});

describe("ways out of an empty view", () => {
  const labels = (v: View, best?: string) => waysOut(v, best).map(([label]) => label);

  it("undoes the most specific choice first, at most three", () => {
    const ways = waysOut(view({ player: "p", patch: "9.1", phase: "early" }), "haven");
    expect(ways).toEqual([["All players", { player: "" }], ["All patches and compositions", { patch: "", comp: "" }],
      ["The whole round", { phase: "any" }]]);
  });
  it("offers the most played map and the other side on the utility map", () => {
    expect(labels(view({ phase: "any" }), "haven")).toEqual(["Try Haven", "Try attack"]);
    expect(labels(view({ phase: "any", side: "att" }), "lotus")).toEqual(["Try defense"]); // already on the best map
  });
  it("calls the operator's players holders", () => {
    expect(labels(view({ screen: "operator", player: "p" }), "lotus")).toEqual(["All holders", "Try attack"]);
  });
  it("on the overview goes back to all maps, never to another single map", () => {
    expect(labels(view({ screen: "home", scope: "map" }), "haven")).toEqual(["All maps"]);
    expect(labels(view({ screen: "home", scope: "all" }), "haven")).toEqual([]);
  });
  it("has nothing to offer when nothing narrows the view", () => {
    expect(labels(view({ screen: "tells" }), "lotus")).toEqual([]);
  });
});
