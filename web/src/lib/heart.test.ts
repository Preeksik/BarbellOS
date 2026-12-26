import { describe, expect, it } from "vitest";
import type { HealthTypeSummary } from "./api";
import { clock, heartScale, heartSegments, heartStrokes, sampleText } from "./heart";

const p = (minute: number, bpm = 60) => ({ minute, bpm });

describe("tętno", () => {
  it("godzina z minut od północy", () => {
    expect([clock(0), clock(65), clock(1050)]).toEqual(["0:00", "1:05", "17:30"]);
  });

  const minutes = (parts: { minute: number }[][]) => parts.map((s) => s.map((x) => x.minute));

  it("wykres dzieli dopiero przerwa ponad 3 godziny, luka eksportu Zeppa nie", () => {
    expect(minutes(heartSegments([p(0), p(10), p(100), p(280), p(461), p(470)]))).toEqual([
      [0, 10, 100, 280],
      [461, 470],
    ]);
    expect(heartSegments([])).toEqual([]);
  });

  it("luka ponad 30 minut to osobna kreska między zmierzonymi punktami", () => {
    const { runs, gaps } = heartStrokes([p(0), p(10), p(40), p(71), p(160), p(170)]);
    expect(minutes(runs)).toEqual([[0, 10, 40], [71], [160, 170]]);
    expect(minutes(gaps)).toEqual([[40, 71], [71, 160]]);
    expect(heartStrokes([p(0), p(30)]).gaps).toEqual([]);
  });

  it("oś obejmuje wszystkie wartości, także stałe tętno", () => {
    expect(heartScale([p(0, 48), p(10, 121)])).toEqual({ lo: 40, hi: 140, step: 20 });
    expect(heartScale([p(0, 45), p(10, 170)])).toEqual({ lo: 40, hi: 200, step: 40 });
    expect(heartScale([p(0, 60)])).toEqual({ lo: 60, hi: 80, step: 20 });
  });
});

describe("ostatnia próbka w tabeli Apple Health", () => {
  const row = (last_value: number | null, unit: string | null, last_label: string | null = null) =>
    ({ last_value, unit, last_label }) as HealthTypeSummary;

  it("zaokrągla liczbę i skraca jednostkę", () => {
    expect(sampleText(row(78.30000305175781, "kg"))).toBe("78,3 kg");
    expect(sampleText(row(64.5, "count/min"))).toBe("64,5/min");
    expect(sampleText(row(96, "%"))).toBe("96%");
    expect(sampleText(row(512, "count"))).toBe("512");
    expect(sampleText(row(512, null))).toBe("512");
  });

  it("faza snu zamiast liczby", () => {
    expect(sampleText(row(null, null, "Głęboki"))).toBe("Głęboki");
    expect(sampleText(row(null, null))).toBe("–");
  });
});
