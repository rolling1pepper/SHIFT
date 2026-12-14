export const title = (text: string) => text.replace(/(^|[\s/-])\w/g, (c) => c.toUpperCase());
/** "2026-07-13" as "13 Jul 2026", without time zones. The year is left out when the date it is paired with shows it. */
export const day = (iso: string, pair = "") => {
  const [y, m, d] = iso.split("-").map(Number);
  return `${d} ${"Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ")[m! - 1]}${pair.startsWith(`${y}-`) ? "" : ` ${y}`}`;
};
export const percent = (value: number) => `${Math.round(value * 100)}%`;
export const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : word === "match" ? "es" : "s"}`;
/** "+12" / "−4": percentage points with a real minus sign. */
export const points = (value: number) => {
  const n = Math.round(value * 100);
  return n > 0 ? `+${n}` : n < 0 ? `−${-n}` : "0";
};
