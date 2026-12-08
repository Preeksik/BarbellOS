import { describe, expect, it } from "vitest";
import type { DiaryDay, DiaryEntry } from "./api";
import { atTime, since, timeline } from "./caffeine";
import { emptyDay, withAmount, withDose, withEntry, withoutDose } from "./diary";

const DAY = "2026-12-08";

function drink(overrides: Partial<DiaryEntry> = {}): DiaryEntry {
  return {
    id: "m",
    date: DAY,
    meal_slot: "drinks",
    food_id: 3,
    food_name: "Napój energetyczny",
    amount: 500,
    unit: "ml",
    values: { kcal: 235, protein_g: 0, fat_g: 0, sat_fat_g: 0, carbs_g: 55, sugars_g: 55, fiber_g: 0, salt_g: 0.9 },
    caffeine_mg: 160,
    source: "manual",
    created_at: new Date(2026, 11, 8, 9, 0).toISOString(),
    ...overrides,
  };
}

const tablet = (id: string, mg: number, hour: number) => ({
  id,
  date: DAY,
  taken_at: new Date(2026, 11, 8, hour, 30).toISOString(),
  mg,
  name: "Tabletka z kofeiną",
});

describe("kofeina w podglądzie dnia (08.12.2026)", () => {
  it("sumuje napoje z kofeiną i tabletki, ostatnia to najpóźniejsza godzina", () => {
    let day: DiaryDay = withEntry(emptyDay(DAY), drink());
    day = withDose(day, tablet("t1", 200, 17));
    expect(day.caffeine?.total_mg).toBe(360);
    expect(day.caffeine?.last_at).toBe(tablet("t1", 200, 17).taken_at);
    expect(day.caffeine?.over_single).toBe(false);
    expect(day.caffeine?.limit_mg).toBe(400);

    day = withDose(day, tablet("t1", 250, 17)); // ta sama dawka zmieniona, nie druga
    expect(day.caffeine?.doses).toHaveLength(1);
    expect(day.caffeine?.over_single).toBe(true);
    expect(withoutDose(day, "t1").caffeine?.total_mg).toBe(160);
  });

  it("wpis bez danych o kofeinie się nie liczy, zmiana ilości skaluje kofeinę", () => {
    let day = withEntry(emptyDay(DAY), drink({ id: "w", caffeine_mg: null }));
    expect(day.caffeine?.total_mg).toBe(0);
    expect(day.caffeine?.last_at).toBeNull();
    day = withEntry(day, withAmount(drink(), 250));
    expect(day.caffeine?.total_mg).toBe(80);
  });

  it("dawki zostają po zmianie wpisu, a wpis dopisany innego dnia nie ma godziny", () => {
    let day = withDose(emptyDay(DAY), tablet("t1", 200, 7));
    const late = drink({ created_at: new Date(2026, 11, 9, 8, 0).toISOString() });
    day = withEntry(day, late);
    expect(day.caffeine?.doses.map((d) => d.id)).toEqual(["t1"]);
    expect(day.caffeine?.last_at).toBe(tablet("t1", 200, 7).taken_at);
    const items = timeline(DAY, day);
    expect(items.map((i) => [i.name, i.time != null, i.mg])).toEqual([
      ["Napój energetyczny", false, 160],
      ["Tabletka z kofeiną", true, 200],
    ]);
  });
});

describe("godziny", () => {
  it("składa dzień i godzinę z telefonu w chwilę ze strefą", () => {
    expect(atTime(DAY, "17:30")).toBe(new Date(2026, 11, 8, 17, 30).toISOString());
    expect(atTime(DAY, "7:05")).toBe(new Date(2026, 11, 8, 7, 5).toISOString());
    expect(atTime(DAY, "")).toBeNull();
    expect(atTime(DAY, "25:00")).toBeNull();
  });

  it("mówi, ile minęło", () => {
    const now = Date.parse("2026-12-08T18:00:00Z");
    expect(since("2026-12-08T17:59:40Z", now)).toBe("przed chwilą");
    expect(since("2026-12-08T17:45:00Z", now)).toBe("15 min temu");
    expect(since("2026-12-08T15:50:00Z", now)).toBe("2 h 10 min temu");
    expect(since("2026-12-08T16:00:00Z", now)).toBe("2 h temu");
    expect(since("2026-12-08T18:30:00Z", now)).toBe("za 30 min");
  });
});
