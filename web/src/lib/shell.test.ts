import { describe, expect, it } from "vitest";
import type { DiaryDay, HealthRecovery, HealthTypeSummary, Targets, TrainingSeason } from "./api";
import { datePill, eatenPill, leftPill, planLine, recoveryPill, syncText, syncTone, weekPill } from "./shell";

const diary = (kcal: number) => ({ totals: { kcal, protein_g: 0, carbs_g: 0, fat_g: 0 } }) as DiaryDay;
const targets = (kcal: number | null) =>
  ({ goals: { kcal }, kinds: { kcal: "target" } }) as unknown as Targets;
const recovery = (state: HealthRecovery["state"], collected = 20) =>
  ({ state, collected }) as HealthRecovery;
const plain = (text: string | undefined) => text?.replace(/\s/g, " ");

describe("plakietki menu i nagłówka", () => {
  it("plan w menu nie powtarza słowa „Plan”", () => {
    expect(planLine("Plan AMP 2027")).toBe("Plan AMP 2027");
    expect(planLine("Blok siłowy")).toBe("Plan: Blok siłowy");
    expect(planLine("Planowany blok")).toBe("Plan: Planowany blok");
  });

  it("„Dziś” ma datę zamiast drugiego tytułu", () => {
    expect(datePill("2026-12-26").text).toBe("sob., 26 grudnia");
  });

  it("stan regeneracji ma słowo i kolor, a konto bez opaski nic nie pokazuje", () => {
    expect(recoveryPill(recovery("green"))).toEqual({ text: "W normie", tone: "tone-ok" });
    expect(recoveryPill(recovery("yellow"))?.text).toBe("Uwaga");
    expect(recoveryPill(recovery("red"))?.text).toBe("Odpocznij");
    expect(recoveryPill(recovery("collecting", 3))).toEqual({ text: "Zbieram dane" });
    expect(recoveryPill(recovery("collecting", 0))).toBeNull();
    expect(recoveryPill(undefined)).toBeNull();
  });

  it("tydzień planu: bieżący, a bez niego podpowiadany przez serwer", () => {
    const season = (current_week: number | null, plan_name: string | null = "Plan") =>
      ({
        plan_name,
        current_week,
        position: { week: 1, day: 0, rest: false },
        weeks: [
          { index: 0, n: 1 },
          { index: 1, n: 2 },
          { index: 2, n: 3 },
        ],
      }) as TrainingSeason;
    expect(weekPill(season(2))?.text).toBe("Tydz. 3");
    expect(weekPill(season(null))?.text).toBe("Tydz. 2");
    expect(weekPill(season(2, null))).toBeNull();
    expect(weekPill(undefined)).toBeNull();
  });

  it("kalorie: zjedzone z celem w menu, pozostałe w nagłówku", () => {
    expect(plain(eatenPill(diary(640), targets(990))?.text)).toBe("640 / 990 kcal");
    expect(eatenPill(diary(640), targets(null))?.text).toBe("640 kcal");
    expect(eatenPill(undefined, targets(990))).toBeNull();
    expect(leftPill(diary(640), targets(990))?.text).toBe("zostało 350 kcal");
    expect(leftPill(diary(1000), targets(990))?.text).toBe("+10 kcal ponad cel");
    expect(leftPill(diary(640), undefined)?.text).toBe("640 kcal");
  });

  it("synchronizacja: najnowsza z wysyłek, bez danych wprost", () => {
    const row = (last_received_at: string | null) => ({ last_received_at }) as HealthTypeSummary;
    const at = (day: number, hour: number) => new Date(2026, 11, day, hour, 5).toISOString();
    expect(syncText([row(at(25, 9)), row(at(26, 8)), row(null)], "2026-12-26")).toBe("Dane: dziś o 8:05");
    expect(syncText([row(at(25, 9))], "2026-12-26")).toBe("Dane: wczoraj o 9:05");
    expect(syncText([], "2026-12-26")).toBe("Jeszcze bez danych");
    expect(syncText(undefined, "2026-12-26")).toBe("Stan nieznany");
    // Kropka: rano przed ważeniem ostatnie dane są wczorajsze i to jest w porządku.
    expect(syncTone([row(at(25, 9))], "2026-12-26")).toBe("tone-ok");
    expect(syncTone([row(at(24, 9)), row(null)], "2026-12-26")).toBe("tone-warn");
    expect(syncTone([], "2026-12-26")).toBeUndefined();
    expect(syncTone(undefined, "2026-12-26")).toBeUndefined();
  });
});
