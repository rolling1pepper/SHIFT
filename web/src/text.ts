export const title = (text: string) => text.replace(/(^|[\s/-])\w/g, (c) => c.toUpperCase());
export const percent = (value: number) => `${Math.round(value * 100)}%`;
export const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : word === "match" ? "es" : "s"}`;
/** "+12" / "−4": percentage points with a real minus sign. */
export const points = (value: number) => {
  const n = Math.round(value * 100);
  return n > 0 ? `+${n}` : n < 0 ? `−${-n}` : "0";
};
