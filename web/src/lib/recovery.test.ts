import { describe, expect, it } from "vitest";
import { STATE_LABELS, sleepText, valueText } from "./recovery";

describe("regeneracja na ekranie", () => {
  it("zapisuje sen w godzinach i minutach", () => {
    expect(sleepText(425)).toBe("7 h 05 min");
    expect(sleepText(59.6)).toBe("1 h 00 min");
    expect(sleepText(null)).toBe("–");
  });

  it("zaokrągla HRV i tętno, brak zostaje brakiem", () => {
    expect(valueText(61.4, " ms")).toBe("61 ms");
    expect(valueText(null, "/min")).toBe("–");
    expect(valueText(0, "/min")).toBe("0/min");
  });

  it("ma nazwę dla każdego stanu", () => {
    expect(Object.keys(STATE_LABELS).sort()).toEqual(
      ["collecting", "green", "no_data", "red", "yellow"].sort(),
    );
  });
});
