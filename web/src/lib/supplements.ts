/**
 * Suplementacja po stronie telefonu (23.11.2026): tylko podgląd zmian czekających w kolejce
 * offline. Stan po zapisie (seria dni, tydzień) liczy serwer (`backend/app/core/supplements.py`).
 */

import type { SupplementDay, SupplementItem, SupplementLabel } from "./api";
import { formatDecimal } from "./number";

/** Lista wziętych po stuknięciu w suplement: dodaje albo usuwa, w kolejności listy. */
export function toggled(day: SupplementDay, id: string): string[] {
  const taken = new Set(day.taken_ids);
  if (taken.has(id)) taken.delete(id);
  else taken.add(id);
  return day.supplements.map((s) => s.id).filter((sid) => taken.has(sid));
}

/** Podgląd „To co wczoraj": dzisiejsze plus wczorajsze, niczego nie odznacza. */
export function likeYesterday(day: SupplementDay): string[] {
  const chosen = new Set([...day.taken_ids, ...day.yesterday_ids]);
  return day.supplements.map((s) => s.id).filter((sid) => chosen.has(sid));
}

/** Ile suplementów doda „To co wczoraj". */
export function yesterdayGain(day: SupplementDay): number {
  const taken = new Set(day.taken_ids);
  return day.yesterday_ids.filter((id) => !taken.has(id)).length;
}

/** Dzień z nowym stanem odhaczeń (do podglądu, zanim odpowie serwer). */
export function withTaken(day: SupplementDay, takenIds: string[]): SupplementDay {
  const taken = new Set(takenIds);
  return {
    ...day,
    taken_ids: day.supplements.map((s) => s.id).filter((id) => taken.has(id)),
    supplements: day.supplements.map((s) => ({ ...s, taken: taken.has(s.id) })),
  };
}

// ---------- formularz (30.11.2026) ----------

/** Wybór „Inny składnik": spoza słownika witamin i minerałów. */
export const OTHER = "other";
export const AMOUNT_UNITS = ["g", "ml", "kaps.", "tabl.", "miarki"];
export const EXTRA_UNITS = ["mg", "g", "µg", "IU", "ml", "mld CFU"];

/** Jednostki do wyboru: mg i µg, a dla witaminy D także IU (przelicza serwer: 40 IU = 1 µg). */
export function unitsFor(nutrientId: string): string[] {
  if (nutrientId === OTHER) return EXTRA_UNITS;
  return nutrientId === "vit_d" ? ["IU", "µg", "mg"] : ["mg", "µg"];
}

export interface SupplementRow {
  nutrient_id: string; // id ze słownika albo OTHER
  name: string; // tylko dla OTHER
  amount: string;
  unit: string;
}

/** Wiersze formularza z zapisanego suplementu: ilości jak na etykiecie. */
export function rowsFromItem(
  item: SupplementItem,
  nutrients: { id: string; unit: string }[],
): SupplementRow[] {
  return [
    ...item.micros.map((m) => ({
      nutrient_id: m.nutrient_id,
      name: "",
      amount: formatDecimal(m.label_amount ?? m.amount),
      unit: nutrients.find((n) => n.id === m.nutrient_id)?.unit ?? "mg",
    })),
    ...(item.extras ?? []).map((e) => ({
      nutrient_id: OTHER,
      name: e.name,
      amount: formatDecimal(e.label_amount),
      unit: e.unit,
    })),
  ];
}

export function rowsFromLabel(label: SupplementLabel): SupplementRow[] {
  return label.items.map((i) => ({
    nutrient_id: i.nutrient_id ?? OTHER,
    name: i.nutrient_id ? "" : i.name,
    amount: formatDecimal(i.amount),
    unit: i.unit,
  }));
}

/** Wiersze formularza do zapisu: witaminy ze słownika osobno, reszta jako składniki dodatkowe. */
export function splitRows(rows: SupplementRow[], amounts: number[]) {
  const micros: { nutrient_id: string; amount: number; unit: string }[] = [];
  const extras: { name: string; amount: number; unit: string }[] = [];
  rows.forEach((row, i) => {
    const { unit } = row;
    if (row.nutrient_id === OTHER) extras.push({ name: row.name.trim(), amount: amounts[i], unit });
    else micros.push({ nutrient_id: row.nutrient_id, amount: amounts[i], unit });
  });
  return { micros, extras };
}

/** Skład na liście: pierwsze pozycje i ile jest dalej (pełny jest w „Zmień"). */
export function shortMix(parts: string[], max = 3): string {
  const rest = parts.length - max;
  return rest > 1 ? `${parts.slice(0, max).join(", ")} +${rest}` : parts.join(", ");
}

/** Jednorazowy z poprzedniego dnia dodany jeszcze raz: nowy suplement z tym samym składem. */
export function againOn(
  item: SupplementItem,
  day: string,
  id: string,
  nutrients: { id: string; unit: string }[],
) {
  return {
    id,
    name: item.name,
    dose: item.dose,
    micros: item.micros.map((m) => ({
      nutrient_id: m.nutrient_id,
      amount: m.label_amount ?? m.amount,
      unit: nutrients.find((n) => n.id === m.nutrient_id)?.unit ?? "mg",
    })),
    extras: (item.extras ?? []).map((e) => ({ name: e.name, amount: e.label_amount, unit: e.unit })),
    serving_amount: item.serving_amount ?? null,
    taken_amount: item.taken_amount ?? null,
    amount_unit: item.amount_unit ?? null,
    only_on: day,
  };
}

/** Podgląd zapisu suplementu w jednym z zapamiętanych dni. Skład przeliczy serwer. */
export function withSupplement(
  day: SupplementDay,
  input: { id: string; name: string; dose: string | null; only_on?: string | null },
): SupplementDay {
  const { id, name, dose, only_on } = input;
  if (day.supplements.some((s) => s.id === id)) {
    if (only_on && only_on !== day.date) {
      return {
        ...day,
        supplements: day.supplements.filter((s) => s.id !== id),
        taken_ids: day.taken_ids.filter((sid) => sid !== id),
      };
    }
    return {
      ...day,
      supplements: day.supplements.map((s) => (s.id === id ? { ...s, name, dose, only_on } : s)),
    };
  }
  // Jednorazowy jest tylko na swoim dniu i od razu odhaczony.
  if (only_on && only_on !== day.date) return day;
  const taken = Boolean(only_on);
  return {
    ...day,
    supplements: [
      ...day.supplements,
      { id, name, dose, taken, streak: 0, last7: Array(7).fill(false), micros: [], only_on },
    ],
    taken_ids: taken ? [...day.taken_ids, id] : day.taken_ids,
  };
}
