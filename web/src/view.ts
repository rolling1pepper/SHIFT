/** Rules about the page state that need no DOM: how many filters narrow the view, and the ways out of an empty view. */
import { title } from "./text";

export type Screen = "home" | "map" | "predict" | "tells" | "operator";
export interface View {
  screen: Screen; scope: "all" | "map"; map: string; side: "att" | "def"; phase: string; player: string; patch: string; comp: string;
}
export type Way = [label: string, change: Partial<View>];

/** Filters set away from their defaults on this screen (the folded filter button on a phone says how many). */
export function filtersSet(v: View): number {
  return [v.screen !== "predict" && v.side !== "def", v.screen === "map" && v.phase !== "setup", Boolean(v.player),
    v.screen === "map" && Boolean(v.patch), v.screen === "map" && Boolean(v.comp)].filter(Boolean).length;
}

/** Ways out of "not enough evidence", most specific first, at most three: each undoes one choice that narrows the view. */
export function waysOut(v: View, bestMap: string | undefined): Way[] {
  const other = v.side === "def" ? "att" : "def";
  const ways: Way[] = [];
  if (v.player) ways.push([v.screen === "operator" ? "All holders" : "All players", { player: "" }]);
  if (v.patch || v.comp) ways.push(["All patches and compositions", { patch: "", comp: "" }]);
  if (v.screen === "map" && v.phase !== "any") ways.push(["The whole round", { phase: "any" }]);
  if (v.screen === "home" && v.scope === "map") ways.push(["All maps", { scope: "all" }]);
  else if (bestMap && bestMap !== v.map && v.screen !== "home") ways.push([`Try ${title(bestMap)}`, { map: bestMap, scope: "map" }]);
  if (v.screen === "map" || v.screen === "operator") ways.push([`Try ${other === "att" ? "attack" : "defense"}`, { side: other }]);
  return ways.slice(0, 3);
}
