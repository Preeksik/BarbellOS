import { describe, expect, it } from "vitest";
import type { DiaryDay, HealthSteps, Targets, TrainingExercise, TrainingSession, WeightEntry } from "./api";
import {
  foodBars,
  foodToday,
  sessionLifts,
  stepsNumbers,
  stepsYesterday,
  trainingToday,
  trendSpark,
} from "./today";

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

describe("karty Dziś w wyglądzie OLED", () => {
  const ex = (over: Partial<TrainingExercise>) =>
    ({ name: "Przysiad", lift: "S", kind: "sets", tier: "main", sets: 3, reps: "2", rpe: "7.5", load: 142.5, ...over }) as TrainingExercise;

  it("boje sesji z seriami i ciężarem, akcesoria tylko liczbą", () => {
    const s = {
      exercises: [
        ex({ kind: "single", sets: 1, reps: "1", rpe: "8.5", load: 160 }),
        ex({}),
        ex({ name: "Wyciskanie leżąc (pauza)", lift: "B", sets: 4, reps: "3", load: null }),
        ex({ name: "Wiosłowanie", lift: null, tier: "acc", kind: "acc" }),
        ex({ name: "Wariant martwego", lift: "D", tier: "acc", kind: "acc" }),
      ],
    } as TrainingSession;
    const { rows, others } = sessionLifts(s);
    expect(rows.map((r) => [r.lift, r.sets, r.load])).toEqual([
      ["S", "1 × 1 @8,5", "160 kg"],
      ["S", "3 × 2 @7,5", "142,5 kg"],
      ["B", "4 × 3 @7,5", null],
    ]);
    expect(others).toBe(2);
    expect(sessionLifts(undefined)).toEqual({ rows: [], others: 0 });
  });

  it("jedzenie: zjedzone, cel i paski tylko dla B/W/T z celem", () => {
    const day = { totals: { kcal: 1639.6, protein_g: 117.2, carbs_g: 300, fat_g: 42.3 } } as DiaryDay;
    const targets = {
      goals: { kcal: 2450, protein_g: 165, carbs_g: 290, fat_g: null },
      kinds: { kcal: "target", protein_g: "min", carbs_g: "target", fat_g: "target" },
    } as unknown as Targets;
    const bars = foodBars(day, targets)!;
    expect(bars.eaten).toBe((1640).toLocaleString("pl-PL"));
    expect(bars.goal).toBe((2450).toLocaleString("pl-PL"));
    expect(bars.fill).toBeCloseTo(1639.6 / 2450);
    expect(bars.macros.map((m) => [m.key, m.value, m.state])).toEqual([
      ["protein_g", "117", "under"],
      ["carbs_g", "300", "over"],
    ]);
    expect(bars.macros[1].fill).toBe(1);
    expect(foodBars(day, undefined)).toMatchObject({ goal: null, fill: null, macros: [] });
    expect(foodBars(undefined, targets)).toBeNull();
  });

  it("kroki jako liczby", () => {
    const steps = { days: [{ date: "2026-12-06", steps: 11002 }, { date: TODAY, steps: 40 }], average: 8778 } as HealthSteps;
    expect(stepsNumbers(steps)).toEqual({
      yesterday: (11002).toLocaleString("pl-PL"),
      average: (8778).toLocaleString("pl-PL"),
    });
    expect(stepsNumbers({ ...steps, average: null })?.average).toBeNull();
    expect(stepsNumbers(undefined)).toBeNull();
  });

  it("trend wagi do małego wykresu: dni na osi x, trend 0–1", () => {
    const e = (date: string, trend: number | null) => ({ date, kg: 0, source: "health", trend }) as WeightEntry;
    const entries = [
      e("2026-11-01", 80), // za stary
      e("2026-11-24", 78.4),
      e("2026-11-30", 78),
      e("2026-12-03", 77.6),
      e("2026-12-05", null), // czeka na wysłanie
      e(TODAY, 77.8),
    ];
    expect(trendSpark(entries, TODAY)).toEqual([
      [0, 1],
      [6 / 13, 0.5],
      [9 / 13, 0],
      [1, expect.closeTo(0.25, 5)],
    ]);
    expect(trendSpark(entries.slice(0, 3), TODAY)).toBeNull();
    expect(trendSpark([e("2026-12-01", 77), e("2026-12-02", 77), e("2026-12-03", 77)], TODAY)?.[0][1]).toBe(0.5);
  });
});
