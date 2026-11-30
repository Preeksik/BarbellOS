import { describe, expect, it } from "vitest";
import { addedItems, draftEntries, initialState, itemFromFood } from "./aiDraft";
import type { DiaryEntry, Food, Meal, MealDraft, Per100, RecentMeal } from "./api";
import { diaryRows, dishAmount, joinDish, moveEntry, nameFrom, scaleDish, splitDish } from "./dishes";
import { copiedEntries, mealEntries, mealFromEntries } from "./meals";
import { MEALS_QUERY_KEY, foodByIdKey, mutationKeys, queryClient } from "./offline";

const NONE: Per100 = {
  kcal: null,
  protein_g: null,
  fat_g: null,
  sat_fat_g: null,
  carbs_g: null,
  sugars_g: null,
  fiber_g: null,
  salt_g: null,
};

function entry(id: string, amount: number, extra: Partial<DiaryEntry> = {}): DiaryEntry {
  return {
    id,
    date: "2026-11-30",
    meal_slot: "lunch",
    food_id: 1,
    food_name: id,
    amount,
    unit: "g",
    values: { ...NONE, kcal: amount },
    source: "text",
    created_at: "2026-11-30T12:00:00Z",
    ...extra,
  };
}

const food = (id: number, name: string, extra: Partial<Food> = {}): Food => ({
  id,
  barcode: null,
  name,
  brand: null,
  serving_g: null,
  unit: "g",
  origin: "user",
  macro_source: "user",
  source_updated_at: null,
  verified_at: null,
  per_100: { ...NONE, kcal: 165 },
  micros: [],
  warnings: [],
  cached: true,
  favorite: false,
  fdc_id: null,
  fdc_description: null,
  ...extra,
});

const DISH = { dish_id: "d1", dish_name: "Ryż z kurczakiem" };

describe("dania w Diecie", () => {
  it("wpisy dania to jeden wiersz w miejscu pierwszego składnika", () => {
    const rows = diaryRows([
      entry("banan", 100),
      entry("ryż", 200, DISH),
      entry("kawa", 250),
      entry("kurczak", 150, DISH),
    ]);
    expect(rows.map((r) => (r.kind === "entry" ? r.entry.id : r.dish.name))).toEqual([
      "banan",
      "Ryż z kurczakiem",
      "kawa",
    ]);
    const dish = rows[1].kind === "dish" ? rows[1].dish : null;
    expect(dish?.entries.map((e) => e.id)).toEqual(["ryż", "kurczak"]);
    expect(dishAmount(dish!.entries)).toBe(350);
  });

  it("zmiana porcji skaluje każdy składnik i jego wartości", () => {
    const half = scaleDish([entry("ryż", 200, DISH), entry("kurczak", 150, DISH)], 175)!;
    expect(half.map((e) => [e.amount, e.values.kcal])).toEqual([
      [100, 100],
      [75, 75],
    ]);
    expect(half[0].dish_id).toBe("d1");
    expect(scaleDish([entry("ryż", 4000)], 6000)).toBeNull();
    expect(scaleDish([entry("ryż", 100), entry("sól", 0.01)], 1)).toBeNull();
  });

  it("łączenie i rozdzielanie nie zmienia wartości", () => {
    const joined = joinDish([entry("ryż", 200)], "d2", "Obiad");
    expect([joined[0].dish_id, joined[0].dish_name]).toEqual(["d2", "Obiad"]);
    expect(splitDish(joined)).toEqual([entry("ryż", 200, { dish_id: null, dish_name: null })]);
  });

  it("składnik przeniesiony do innego posiłku wychodzi z dania", () => {
    const rice = entry("ryż", 200, DISH);
    expect(moveEntry(rice, "lunch")).toBe(rice);
    expect(moveEntry(rice, "dinner")).toMatchObject({ meal_slot: "dinner", dish_id: null });
  });

  it("nazwa ze składników jest krótka", () => {
    expect(nameFrom(["ryż", "kurczak"])).toBe("ryż, kurczak");
    expect(nameFrom(Array(30).fill("kurczak")).length).toBeLessThanOrEqual(60);
  });
});

describe("zapisane dania", () => {
  const meal: Meal = {
    id: "m1",
    name: "Ryż z kurczakiem",
    items: [
      { food_id: 1, food_name: "ryż", amount: 200, unit: "g", per_100: { ...NONE, kcal: 130 } },
      { food_id: 2, food_name: "kurczak", amount: 150, unit: "g", per_100: { ...NONE, kcal: 165 } },
    ],
    totals: { ...NONE, kcal: 507 } as Meal["totals"],
  };
  let n = 0;
  const newId = () => `id${++n}`;

  it("danie dodaje się jako jedna pozycja, zestaw jako osobne", () => {
    const dish = mealEntries({ ...meal, as_dish: true }, "2026-12-01", "lunch", new Date(), newId);
    expect(dish[0].dish_id).toBeTruthy();
    expect(dish[0].dish_id).toBe(dish[1].dish_id);
    expect(dish[0].dish_name).toBe("Ryż z kurczakiem");
    expect(new Set(dish.map((e) => e.id)).size).toBe(2);
    const set = mealEntries(meal, "2026-12-01", "lunch", new Date(), newId);
    expect(set.every((e) => e.dish_id == null)).toBe(true);
  });

  it("kopia posiłku dostaje nowe danie, ale jedno na wszystkie składniki", () => {
    const recent: RecentMeal = {
      date: "2026-11-30",
      meal_slot: "lunch",
      kcal: 350,
      entries: [entry("ryż", 200, DISH), entry("banan", 100), entry("kurczak", 150, DISH)],
    };
    const copies = copiedEntries(recent, "2026-12-01", "lunch", new Date(), newId).map((c) => c.entry);
    expect(copies[0].dish_id).not.toBe("d1");
    expect(copies[0].dish_id).toBe(copies[2].dish_id);
    expect(copies[1].dish_id).toBeNull();
    expect(copies[0].dish_name).toBe("Ryż z kurczakiem");
  });

  it("podgląd na liście tylko, gdy telefon zna wszystkie produkty", () => {
    const known = mealFromEntries("m2", " Danie ", [entry("ryż", 200)], true);
    expect(known).toMatchObject({ id: "m2", name: "Danie", as_dish: true });
    expect(known.items[0].per_100.kcal).toBe(100);
    expect(mealFromEntries("m3", "X", [entry("a", 10, { food_id: null })], true).items).toEqual([]);
  });

  it("gwiazdka dania i produktu zmienia się od razu, także na listach", async () => {
    queryClient.setQueryData(MEALS_QUERY_KEY, [meal]);
    const star = queryClient.getMutationDefaults(mutationKeys.mealFavorite);
    expect(star.mutationFn).toBeTypeOf("function");
    await (star.onMutate as unknown as (v: object) => unknown)({ id: "m1", favorite: true });
    expect(queryClient.getQueryData<Meal[]>(MEALS_QUERY_KEY)?.[0].favorite).toBe(true);

    const apple = food(9, "Jabłko");
    queryClient.setQueryData(["favorites"], []);
    queryClient.setQueryData(["recent"], [{ food: apple, last_amount: 100 }]);
    queryClient.setQueryData(["search", "jab"], { foods: [apple] });
    queryClient.setQueryData(foodByIdKey(9), apple);
    const like = queryClient.getMutationDefaults(mutationKeys.foodFavorite)
      .onMutate as unknown as (v: object) => unknown;
    await like({ id: 9, barcode: null, favorite: true, food: apple });
    expect(queryClient.getQueryData<Food[]>(["favorites"])?.map((f) => f.id)).toEqual([9]);
    expect(queryClient.getQueryData<{ food: Food }[]>(["recent"])?.[0].food.favorite).toBe(true);
    expect(queryClient.getQueryData<{ foods: Food[] }>(["search", "jab"])?.foods[0].favorite).toBe(true);
    await like({ id: 9, barcode: null, favorite: false, food: apple });
    expect(queryClient.getQueryData<Food[]>(["favorites"])).toEqual([]);
    queryClient.clear();
  });
});

describe("brakujący składnik w szkicu AI", () => {
  const draft: MealDraft = {
    ai_run_id: 7,
    source: "photo",
    items: [
      {
        name: "ryż",
        category: "grains",
        grams: 200,
        grams_low: 150,
        grams_high: 250,
        confidence: "high",
        match: null,
        candidates: [],
        estimate_per_100: { ...NONE, kcal: 130 },
        estimate_micros: {},
        values: NONE,
      },
    ],
    notes: null,
    warnings: [],
  };

  it("produkt z bazy dochodzi do szkicu i zapisuje się jako zwykły wpis", () => {
    const chicken = itemFromFood(food(5, "Kurczak", { serving_g: 120 }));
    expect(chicken.grams).toBe(120);
    const full = { ...draft, items: [...draft.items, chicken] };
    const dish = { id: "d9", name: "Ryż z kurczakiem" };
    const inputs = draftEntries(
      full,
      initialState(full),
      "2026-11-30",
      "lunch",
      new Date(),
      () => crypto.randomUUID(),
      dish,
    );
    expect(inputs).toHaveLength(2);
    expect(inputs[0].estimate?.name).toBe("ryż");
    expect(inputs[1].estimate).toBeUndefined();
    expect(inputs[1].entry).toMatchObject({ food_id: 5, source: "search", ai_run_id: null, amount: 120 });
    expect(inputs.map((i) => [i.entry.dish_id, i.entry.dish_name])).toEqual([
      ["d9", "Ryż z kurczakiem"],
      ["d9", "Ryż z kurczakiem"],
    ]);
  });

  it("składnik oszacowany osobno pamięta swoje wywołanie AI", () => {
    const second: MealDraft = { ...draft, ai_run_id: 8, source: "text" };
    const full = { ...draft, items: [...draft.items, ...addedItems(second)] };
    const inputs = draftEntries(full, initialState(full), "2026-11-30", "lunch", new Date(), () => "x");
    expect(inputs.map((i) => [i.entry.ai_run_id, i.entry.source])).toEqual([
      [7, "photo"],
      [8, "text"],
    ]);
    expect(inputs[0].entry.dish_id ?? null).toBeNull();
  });
});
