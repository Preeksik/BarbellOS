import { describe, expect, it } from "vitest";
import type { DiaryDay, HealthSteps, Targets, TrainingSession } from "./api";
import { foodToday, stepsYesterday, trainingToday } from "./today";

const TODAY = "2026-12-07";
const session = (date: string, status: TrainingSession["status"] = "none") =>
  ({ date, status, title: "Przysiad i ława", minutes: 75 }) as TrainingSession;

describe("trening w zakładce Dziś", () => {
  it("dzisiejsza sesja: czas, potem stan", () => {
    expect(trainingToday(session(TODAY), TODAY)).toEqual({
      title: "Dziś: Przysiad i ława",
      detail: "ok. 75 min",
    });
    expect(trainingToday(session(TODAY, "part"), TODAY)?.detail).toBe("w trakcie");
    expect(trainingToday(session(TODAY, "done"), TODAY)?.detail).toBe("zrobiona");
  });

  it("zaległa i przyszła sesja", () => {
    expect(trainingToday(session("2026-12-06"), TODAY)).toEqual({
      title: "Do zrobienia: Przysiad i ława",
      detail: "z planu na wczoraj",
    });
    expect(trainingToday(session("2026-12-08"), TODAY)).toEqual({
      title: "Dziś wolne",
      detail: "Najbliższy trening jutro: Przysiad i ława",
    });
    expect(trainingToday(undefined, TODAY)).toBeNull();
  });
});

describe("jedzenie w zakładce Dziś", () => {
  const day = { totals: { kcal: 1550.4, protein_g: 92 } } as DiaryDay;
  const targets = {
    goals: { kcal: 2800, protein_g: 160 },
    kinds: { kcal: "target", protein_g: "min" },
  } as unknown as Targets;

  it("ile zostało do kalorii i białka", () => {
    expect(foodToday(day, targets)).toEqual({
      title: `1550 kcal zjedzone z ${(2800).toLocaleString("pl-PL")}`,
      detail: `Zostało ${(1250).toLocaleString("pl-PL")} kcal, białko: zostało 68 g`,
    });
  });

  it("bez celu i bez dziennika", () => {
    expect(foodToday(day, undefined)?.detail).toContain("Bez celu kalorii");
    expect(foodToday(undefined, targets)).toBeNull();
  });
});

describe("kroki w zakładce Dziś", () => {
  const days = (yesterday: number | null) =>
    ({
      days: [
        { date: "2026-12-06", steps: yesterday },
        { date: TODAY, steps: 300 },
      ],
      average: 5655,
      average_days: 8,
      min_days: 7,
    }) as HealthSteps;

  it("wczoraj i średnia", () => {
    expect(stepsYesterday(days(5260))).toBe(
      `Wczoraj ${(5260).toLocaleString("pl-PL")} kroków (średnio ${(5655).toLocaleString("pl-PL")} kroków)`,
    );
    expect(stepsYesterday(days(null))).toBeNull();
  });
});
