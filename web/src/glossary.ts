/** Words a coach may not know, explained in one line where they appear: dotted underline, shown on hover or focus. */
import { h } from "./dom";

export const TERMS = {
  careful: "Careful estimate: the count pulled toward what other teams do, so a few rounds cannot promise too much.",
  chance: "Chance: the careful estimate that it happens in the next round.",
  promised: "Promised: what SHIFT would have said using only the earlier matches.",
  happened: "Happened: how often it came true in the later matches, which the read had not seen.",
  without: "Without the read: what you would expect anyway, such as what other teams do.",
  track: "Track record: was the read right on later matches? Confirmed, unclear, not confirmed or not yet confirmed.",
  setup: "Setup: every gadget placed in the buy phase or the first 5 seconds of a round.",
} as const;
export type Term = keyof typeof TERMS;

/** The definitions once in the page, hidden, so screen readers can announce them with the word. */
export function glossary(): HTMLElement {
  return h("div", { hidden: true }, ...Object.entries(TERMS).map(([key, text]) => h("span", { id: `term-${key}` }, text)));
}

export const term = (text: string, key: Term) =>
  h("span", { class: "term", tabindex: 0, "data-term": key, "aria-describedby": `term-${key}` }, text);
