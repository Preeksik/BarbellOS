import { describe, expect, it } from "vitest";
import type { MeetWeek, Weight } from "./api";
import { MEET_WEEK_KEY, WEIGHT_KEY, mutationKeys, queryClient } from "./offline";
import {
  lastWeighing,
  parseWeight,
  signedKg,
  weightScale,
  withCheck,
  withWeight,
  withoutWeight,
} from "./weight";

const weight: Weight = {
  entries: [
    { date: "2026-11-28", kg: 75.4, source: "manual", trend: 75.4 },
    { date: "2026-11-30", kg: 75.8, source: "health", trend: 75.6 },
  ],
  trend_kg: 75.6,
  rate_week: null,
  start: null,
};

const week: MeetWeek = {
  meet_date: "2027-05-15",
  threshold_percent: 2,
  fields: { food: "Jedzenie", sodium: "Sód", fluids: "Płyny", after: "Po ważeniu" },
  template: [],
  days: [
    {
      date: "2027-05-14",
      days_before: 1,
      target_kg: 74.2,
      weight_kg: null,
      diff_kg: null,
      items: [
        { field: "food", label: "Jedzenie", text: "Ryż", done: false },
        { field: "fluids", label: "Płyny", text: "Jak zwykle", done: false },
      ],
    },
  ],
};

describe("masa ciała", () => {
  it("podgląd wpisu zastępuje dzień i trzyma kolejność dat", () => {
    const next = withWeight(withWeight(weight, "2026-11-29", 75.1), "2026-11-30", 75.2);
    expect(next.entries.map((e) => [e.date, e.kg, e.source])).toEqual([
      ["2026-11-28", 75.4, "manual"],
      ["2026-11-29", 75.1, "manual"],
      ["2026-11-30", 75.2, "manual"],
    ]);
  });

  it("usunięcie dotyczy tylko wpisu ręcznego", () => {
    expect(withoutWeight(weight, "2026-11-28").entries).toHaveLength(1);
    expect(withoutWeight(weight, "2026-11-30").entries).toHaveLength(2);
  });

  it("odhaczenie zmienia jedną pozycję jednego dnia", () => {
    const items = withCheck(week, "2027-05-14", "fluids", true).days[0].items;
    expect(items.map((i) => i.done)).toEqual([false, true]);
    expect(withCheck(week, "2027-05-13", "fluids", true)).toEqual(week);
  });

  it("znak przy zmianie", () => {
    expect([signedKg(0.4), signedKg(-0.4), signedKg(0.001)]).toEqual(["+0,4", "−0,4", "0"]);
  });

  it("oś obejmuje pomiary, a limit tylko gdy jest blisko", () => {
    const near = weightScale([75.4, 75.8], 74);
    expect(near.lo).toBeLessThanOrEqual(74);
    expect(near.hi).toBeGreaterThan(75.8);
    expect(weightScale([85, 86], 74).lo).toBeGreaterThan(80);
    const one = weightScale([75], null);
    expect(one.hi).toBeGreaterThan(one.lo);
  });

  it("każdy zapis ma funkcję z rejestru i podgląd (kolejka offline)", async () => {
    for (const key of ["weightPut", "weightDelete", "meetWeekPut", "meetWeekCheck"] as const) {
      expect(queryClient.getMutationDefaults(mutationKeys[key]).mutationFn).toBeTypeOf("function");
    }
    queryClient.setQueryData(WEIGHT_KEY, weight);
    queryClient.setQueryData(MEET_WEEK_KEY, week);
    const put = queryClient.getMutationDefaults(mutationKeys.weightPut).onMutate as unknown as (
      v: { date: string; kg: number },
    ) => Promise<void>;
    await put({ date: "2026-12-01", kg: 75 });
    expect(queryClient.getQueryData<Weight>(WEIGHT_KEY)?.entries).toHaveLength(3);
    const check = queryClient.getMutationDefaults(mutationKeys.meetWeekCheck).onMutate as unknown as (
      v: { date: string; field: "food"; done: boolean },
    ) => Promise<void>;
    await check({ date: "2027-05-14", field: "food", done: true });
    expect(queryClient.getQueryData<MeetWeek>(MEET_WEEK_KEY)?.days[0].items[0].done).toBe(true);
    queryClient.clear();
  });
});

describe("ostatnie ważenie obok trendu", () => {
  const entry = (date: string, kg: number) => ({ date, kg, source: "health" as const, trend: null });

  it("mówi, kiedy było ostatnie ważenie", () => {
    const entries = [entry("2026-12-05", 77.7), entry("2026-12-07", 78.5), entry("2026-12-06", 78)];
    expect(lastWeighing(entries, "2026-12-07")).toBe("Ostatnie ważenie: dziś, 78,5 kg");
    expect(lastWeighing(entries, "2026-12-08")).toBe("Ostatnie ważenie: wczoraj, 78,5 kg");
    expect(lastWeighing(entries, "2026-12-12")).toBe("Ostatnie ważenie: 7.12, 78,5 kg");
  });

  it("bez ważeń nic nie pokazuje", () => {
    expect(lastWeighing([], "2026-12-07")).toBeNull();
  });
});

describe("waga z pola formularza", () => {
  it("przyjmuje przecinek i kropkę w granicach 30–250 kg", () => {
    expect(parseWeight("78,5")).toBe(78.5);
    expect(parseWeight(" 78.5 ")).toBe(78.5);
    expect(parseWeight("30")).toBe(30);
    expect(parseWeight("250")).toBe(250);
  });

  it("odrzuca puste, nieczytelne i spoza zakresu", () => {
    for (const text of ["", "abc", "7,85", "29,9", "250,1", "785"]) expect(parseWeight(text)).toBeNull();
  });
});
