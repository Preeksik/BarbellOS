import { describe, expect, it } from "vitest";
import type { HealthSteps, Vitals, VitalsDay } from "./api";
import { barHeights, lastWith, openTile, pressTile, spo2Span, sparkLines, tileDays, waitText } from "./bento";

const NONE = { heart: null, steps: null, spo2: null, energy: null };
const day = (date: string, over: Partial<VitalsDay> = {}): VitalsDay => ({
  date,
  heart_avg: null,
  heart_high: null,
  spo2_avg: null,
  spo2_low: null,
  energy_kcal: null,
  ...over,
});

describe("kafelki Zdrowia", () => {
  it("kafelek bierze najnowszy dzień ze swoim pomiarem, każdy osobno", () => {
    const vitals: Vitals = {
      days: [
        day("2026-12-24", { heart_avg: 60, spo2_avg: 96 }),
        day("2026-12-25", { heart_avg: 61 }),
        day("2026-12-26"),
      ],
    };
    const steps = { days: [{ date: "2026-12-26", steps: 0 }] } as HealthSteps;
    const days = tileDays(vitals, steps);
    expect([days.heart?.date, days.steps?.date, days.spo2?.date, days.energy]).toEqual([
      "2026-12-25",
      "2026-12-26",
      "2026-12-24",
      null,
    ]);
    expect(tileDays(undefined, undefined)).toEqual(NONE);
    expect(lastWith([], () => true)).toBeNull();
  });

  it("na początku otwarty jest pierwszy kafelek z danymi, a bez danych żaden", () => {
    expect(openTile(undefined, { ...NONE, steps: {}, energy: {} })).toBe("steps");
    expect(openTile(undefined, NONE)).toBeNull();
    // Zwinięty zostaje zwinięty, a wybrany otwiera się także bez danych.
    expect(openTile(null, { ...NONE, heart: {} })).toBeNull();
    expect(openTile("spo2", NONE)).toBe("spo2");
  });

  it("stuknięcie podmienia panel, ponowne go zwija", () => {
    expect(pressTile("heart", "steps")).toBe("steps");
    expect(pressTile("steps", "steps")).toBeNull();
    expect(pressTile(null, "heart")).toBe("heart");
  });
});

describe("mini-wykresy", () => {
  it("słupki liczą się od zera, a brak danych nie jest zerem", () => {
    expect(barHeights([5000, null, 10000, 0])).toEqual([0.5, null, 1, 0]);
    expect(barHeights([null, null])).toEqual([null, null]);
    expect(barHeights([0])).toEqual([0]);
  });

  it("pasek saturacji: od najniższej do średniej na podziałce 80–100%", () => {
    expect(spo2Span(90, 95)).toEqual({ left: 50, width: 25 });
    expect(spo2Span(null, 95)).toEqual({ left: 75, width: 0 });
    expect(spo2Span(62, 100)).toEqual({ left: 0, width: 100 });
  });

  it("linia tętna mieści się w polu i przerywa się przy zdjętej opasce", () => {
    const p = (minute: number, bpm: number) => ({ minute, bpm });
    expect(sparkLines([p(0, 50), p(10, 60), p(720, 70), p(730, 100)])).toEqual([
      "0,27 0.7,22.2",
      "50,17.4 50.7,3",
    ]);
    // Krótka luka w danych (tu 90 minut) nie rozcina linii.
    expect(sparkLines([p(0, 50), p(10, 60), p(100, 60), p(110, 100)])).toHaveLength(1);
    expect(sparkLines([p(0, 60), p(10, 60)])).toEqual(["0,27 0.7,27"]);
    expect(sparkLines([])).toEqual([]);
  });

  it("brak kopii w telefonie mówi, na co czeka", () => {
    const q = { data: undefined, error: null, fetchStatus: "fetching" as const };
    expect(waitText({ ...q, data: [] })).toBeNull();
    expect(waitText(q)).toBe("Wczytywanie…");
    expect(waitText({ ...q, fetchStatus: "paused" })).toBe("Dane wczytają się po powrocie sieci.");
    expect(waitText({ ...q, error: new Error("Serwer nie odpowiada"), fetchStatus: "idle" })).toBe("Serwer nie odpowiada");
  });
});
