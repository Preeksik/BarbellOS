/**
 * Zapisane posiłki po stronie telefonu (etap 1, krok 6).
 *
 * Dodanie zestawu do dnia to zwykłe wpisy dziennika, po jednym na produkt. Wartości we
 * wpisach są podglądem do czasu wysłania: serwer liczy je z produktu i zamraża.
 */

import type { DiaryEntry, Meal, MealSlot, RecentMeal } from "./api";
import { portionOf, scaleValues, sumValues } from "./diary";

/** Wpisy dziennika z zestawu. Każdy dostaje własny identyfikator (idempotentny zapis). */
export function mealEntries(
  meal: Meal,
  day: string,
  slot: MealSlot,
  now: Date,
  newId: () => string,
): DiaryEntry[] {
  const dish = meal.as_dish
    ? { dish_id: newId(), dish_name: meal.name }
    : { dish_id: null, dish_name: null };
  return meal.items.map((item, index) => ({
    ...dish,
    id: newId(),
    date: day,
    meal_slot: slot,
    food_id: item.food_id,
    food_name: item.food_name,
    amount: item.amount,
    unit: item.unit,
    values: portionOf(item.per_100, item.amount),
    source: "meal",
    // Kolejne milisekundy: wpisy zachowują w dzienniku kolejność z zestawu.
    created_at: new Date(now.getTime() + index).toISOString(),
  }));
}

/**
 * Kopia posiłku z innego dnia (22.11.2026): te same produkty, ilości i zamrożone wartości.
 * Każda kopia ma nowy identyfikator i wskazuje oryginał, z którego serwer bierze wartości.
 */
export function copiedEntries(
  meal: RecentMeal,
  day: string,
  slot: MealSlot,
  now: Date,
  newId: () => string,
): { entry: DiaryEntry; copyOf: string }[] {
  // Kopia dania to nowe danie: zmiana jednego dnia nie może ruszyć drugiego.
  const dishes = new Map<string, string>();
  const dishOf = (id: string) => {
    if (!dishes.has(id)) dishes.set(id, newId());
    return dishes.get(id)!;
  };
  return meal.entries.map((original, index) => ({
    copyOf: original.id,
    entry: {
      ...original,
      dish_id: original.dish_id ? dishOf(original.dish_id) : null,
      dish_name: original.dish_id ? original.dish_name : null,
      id: newId(),
      date: day,
      meal_slot: slot,
      source: "copy",
      ai_run_id: null,
      created_at: new Date(now.getTime() + index).toISOString(),
    },
  }));
}

/**
 * Posiłek do zapisania z wpisów. Podgląd składu tylko, gdy telefon zna wszystkie produkty;
 * inaczej pojawi się po odpowiedzi serwera (szacunek AI dostaje produkt dopiero tam).
 */
export function mealFromEntries(
  id: string,
  name: string,
  entries: DiaryEntry[],
  asDish: boolean,
): Meal {
  const known = entries.every((entry) => entry.food_id != null);
  return {
    id,
    name: name.trim(),
    as_dish: asDish,
    favorite: false,
    items: known
      ? entries.map((entry) => ({
          food_id: entry.food_id!,
          food_name: entry.food_name,
          amount: entry.amount,
          unit: entry.unit,
          per_100: scaleValues(entry.values, 100 / entry.amount),
        }))
      : [],
    totals: sumValues(entries),
  };
}
