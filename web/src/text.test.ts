import { describe, expect, it } from "vitest";
import { day, inTen, inTenNoun, percent, plural, points, title } from "./text";

describe("words for numbers", () => {
  it("writes a share as rounds out of ten", () => {
    expect(inTen(33, 47)).toBe("In 7 of 10");
    expect(inTen(26, 35)).toBe("In 7 of 10");
    expect(inTen(19, 19)).toBe("In every");
    expect(inTen(39, 40)).toBe("In nearly every"); // 97.5% rounds to ten, but one round went otherwise
    expect(inTen(1, 20)).toBe("In 1 of 10");
  });
  it("keeps the noun in step with the phrase", () => {
    expect(`${inTen(33, 47)} defense ${inTenNoun(33, 47, "round")}`).toBe("In 7 of 10 defense rounds");
    expect(`${inTen(19, 19)} defense ${inTenNoun(19, 19, "round")}`).toBe("In every defense round");
    expect(`${inTen(39, 40)} defense ${inTenNoun(39, 40, "round")}`).toBe("In nearly every defense round");
  });
  it("counts things in English", () => {
    expect(plural(1, "match")).toBe("1 match");
    expect(plural(9, "match")).toBe("9 matches");
    expect(plural(0, "round")).toBe("0 rounds");
  });
  it("rounds shares and points with a real minus sign", () => {
    expect(percent(0.676)).toBe("68%");
    expect(points(0.019)).toBe("+2");
    expect(points(-0.014)).toBe("−1");
    expect(points(0.004)).toBe("0");
  });
  it("writes dates without time zones and leaves out a year the pair shows", () => {
    expect(day("2026-07-13")).toBe("13 Jul 2026");
    expect(day("2026-07-13", "2026-09-02")).toBe("13 Jul");
    expect(day("2025-12-30", "2026-01-02")).toBe("30 Dec 2025");
  });
  it("capitalises names of maps and agents", () => {
    expect(title("lotus")).toBe("Lotus");
    expect(title("kay/o")).toBe("Kay/O");
  });
});
