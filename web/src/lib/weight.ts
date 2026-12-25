/** Masa ciała i tydzień startowy: wyświetlanie i podgląd zmian czekających w kolejce. */
import type { MeetField, MeetWeek, Weight, WeightEntry } from "./api";
import { shiftDay } from "./diary";
import { INVALID, parseDecimal } from "./number";
import { dayMonth } from "./training";

export const SOURCE_LABELS: Record<WeightEntry["source"], string> = {
  manual: "wpisana",
  health: "Apple Zdrowie",
  session: "z treningu",
};

// Te same granice sprawdza serwer (`WEIGHT_RANGE` w `core/meet_weight.py`).
const MIN_KG = 30;
const MAX_KG = 250;
export const WEIGHT_RANGE_TEXT = `Podaj wagę od ${MIN_KG} do ${MAX_KG} kg, np. 78,5.`;

/** Waga z pola formularza; null, gdy pole jest puste, nieczytelne albo poza zakresem. */
export function parseWeight(text: string): number | null {
  const value = parseDecimal(text);
  return value === INVALID || value == null || value < MIN_KG || value > MAX_KG ? null : value;
}

/** Podgląd wpisu przed wysłaniem. Trend policzy serwer. */
export function withWeight(data: Weight, date: string, kg: number): Weight {
  const entry: WeightEntry = { date, kg, source: "manual", trend: null };
  const entries = [...data.entries.filter((e) => e.date !== date), entry];
  return { ...data, entries: entries.sort((a, b) => a.date.localeCompare(b.date)) };
}

export function withoutWeight(data: Weight, date: string): Weight {
  return { ...data, entries: data.entries.filter((e) => e.date !== date || e.source !== "manual") };
}

export function withCheck(data: MeetWeek, date: string, field: MeetField, done: boolean): MeetWeek {
  return {
    ...data,
    days: data.days.map((d) =>
      d.date !== date
        ? d
        : { ...d, items: d.items.map((i) => (i.field === field ? { ...i, done } : i)) },
    ),
  };
}

/** Ostatnie ważenie obok trendu, żeby duża liczba nie udawała dzisiejszej wagi. */
export function lastWeighing(entries: WeightEntry[], today: string): string | null {
  if (entries.length === 0) return null;
  const last = entries.reduce((a, b) => (b.date > a.date ? b : a));
  const when =
    last.date === today ? "dziś" : last.date === shiftDay(today, -1) ? "wczoraj" : dayMonth(last.date);
  return `Ostatnie ważenie: ${when}, ${kg(last.kg)} kg`;
}

export function kg(value: number, digits = 1): string {
  return value.toLocaleString("pl-PL", { maximumFractionDigits: digits, useGrouping: false });
}

/** Ze znakiem: „+0,4”, „−0,4”, „0”. */
export function signedKg(value: number, digits = 2): string {
  const text = kg(Math.abs(value), digits);
  if (text === "0") return text;
  return `${value > 0 ? "+" : "−"}${text}`;
}

export interface Scale {
  lo: number;
  hi: number;
  step: number;
}

/** Oś kg obejmuje pomiary i (gdy jest blisko) limit, z równymi podziałkami. */
export function weightScale(values: number[], limit: number | null): Scale {
  const all = [...values];
  const top = Math.max(...values);
  const bottom = Math.min(...values);
  // Odległy limit spłaszczyłby wykres do kreski: wtedy zostaje tylko w opisie.
  if (limit != null && limit > bottom - 5 && limit < top + 5) all.push(limit);
  const span = Math.max(...all) - Math.min(...all);
  const step = span > 8 ? 4 : span > 4 ? 2 : 1;
  const lo = Math.floor((Math.min(...all) - 0.2) / step) * step;
  const hi = Math.max(Math.ceil((Math.max(...all) + 0.2) / step) * step, lo + step);
  return { lo, hi, step };
}
