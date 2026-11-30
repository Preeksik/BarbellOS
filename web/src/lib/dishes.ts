/**
 * Dania w Diecie (30.11.2026): kilka wpisów pokazanych jako jedna pozycja.
 *
 * Wpisy zostają osobno (wartości, witaminy i historia liczą się jak dotąd), łączy je tylko
 * `dish_id` i nazwa. Każda zmiana dania to zwykłe zapisy wpisów, więc działa bez sieci.
 */

import type { DiaryEntry, MealSlot } from "./api";
import { withAmount } from "./diary";

export const MAX_AMOUNT = 5000; // ta sama granica co na serwerze

export interface Dish {
  id: string;
  name: string;
  entries: DiaryEntry[];
}

export type DiaryRow = { kind: "entry"; entry: DiaryEntry } | { kind: "dish"; dish: Dish };

/** Wiersze posiłku: danie stoi tam, gdzie jego pierwszy składnik. */
export function diaryRows(entries: DiaryEntry[]): DiaryRow[] {
  const rows: DiaryRow[] = [];
  const dishes = new Map<string, Dish>();
  for (const entry of entries) {
    if (!entry.dish_id) {
      rows.push({ kind: "entry", entry });
      continue;
    }
    const known = dishes.get(entry.dish_id);
    if (known) {
      known.entries.push(entry);
      continue;
    }
    const dish: Dish = { id: entry.dish_id, name: entry.dish_name ?? "Danie", entries: [entry] };
    dishes.set(dish.id, dish);
    rows.push({ kind: "dish", dish });
  }
  return rows;
}

/** Ilość całego dania. Gramy i mililitry sumują się razem (przybliżenie do pokazania). */
export function dishAmount(entries: DiaryEntry[]): number {
  return entries.reduce((sum, e) => sum + e.amount, 0);
}

export function dishUnit(entries: DiaryEntry[]): "g" | "ml" {
  return entries.every((e) => e.unit === "ml") ? "ml" : "g";
}

/** Całe danie przeskalowane do nowej ilości; null, gdy któryś składnik wypada z granic. */
export function scaleDish(entries: DiaryEntry[], total: number): DiaryEntry[] | null {
  const ratio = total / dishAmount(entries);
  const scaled = entries.map((e) => withAmount(e, Math.round(e.amount * ratio * 100) / 100));
  return scaled.every((e) => e.amount > 0 && e.amount <= MAX_AMOUNT) ? scaled : null;
}

export function joinDish(entries: DiaryEntry[], id: string, name: string): DiaryEntry[] {
  return entries.map((e) => ({ ...e, dish_id: id, dish_name: name }));
}

export function splitDish(entries: DiaryEntry[]): DiaryEntry[] {
  return entries.map((e) => ({ ...e, dish_id: null, dish_name: null }));
}

/** Wpis przeniesiony samodzielnie do innego posiłku przestaje być częścią dania. */
export function moveEntry(entry: DiaryEntry, slot: MealSlot): DiaryEntry {
  if (slot === entry.meal_slot) return entry;
  return { ...entry, meal_slot: slot, dish_id: null, dish_name: null };
}

/** Krótka nazwa z listy składników („Ryż biały, kurczak, sos…"). */
export function nameFrom(names: string[]): string {
  const joined = names.join(", ");
  return joined.length <= 60 ? joined : `${joined.slice(0, 59).trimEnd()}…`;
}
