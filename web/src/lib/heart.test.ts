import { describe, expect, it } from "vitest";
import type { HealthTypeSummary, VitalsDay } from "./api";
import { clock, heartScale, heartSegments, lastHeartDay, sampleText } from "./heart";

const p = (minute: number, bpm = 60) => ({ minute, bpm });

describe("tętno", () => {
  it("godzina z minut od północy", () => {
    expect([clock(0), clock(65), clock(1050)]).toEqual(["0:00", "1:05", "17:30"]);
  });

  it("przerwa w pomiarze przerywa linię, krótki brak nie", () => {
    const parts = heartSegments([p(0), p(10), p(40), p(80), p(90)]);
    expect(parts.map((s) => s.map((x) => x.minute))).toEqual([[0, 10, 40], [80, 90]]);
    expect(heartSegments([])).toEqual([]);
  });

  it("oś obejmuje wszystkie wartości, także stałe tętno", () => {
    expect(heartScale([p(0, 48), p(10, 121)])).toEqual({ lo: 40, hi: 140, step: 20 });
    expect(heartScale([p(0, 45), p(10, 170)])).toEqual({ lo: 40, hi: 200, step: 40 });
    expect(heartScale([p(0, 60)])).toEqual({ lo: 60, hi: 80, step: 20 });
  });

  it("karta otwiera się na ostatnim dniu z pomiarem", () => {
    const day = (date: string, heart_avg: number | null) => ({ date, heart_avg }) as VitalsDay;
    expect(lastHeartDay([day("2026-12-24", 60), day("2026-12-25", 61), day("2026-12-26", null)])).toBe(
      "2026-12-25",
    );
    expect(lastHeartDay([day("2026-12-26", null)])).toBeNull();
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
