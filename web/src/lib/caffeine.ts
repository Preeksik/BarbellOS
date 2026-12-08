/**
 * Kofeina po stronie telefonu (08.12.2026): godziny i lista dnia do wyświetlenia.
 * Sumę, godzinę ostatniej kofeiny i granice liczy serwer (`backend/app/core/caffeine.py`).
 */

import type { CaffeineDose, DiaryDay } from "./api";
import { toIsoDay } from "./diary";

export interface CaffeineItem {
  key: string;
  name: string;
  time: string | null;
  mg: number;
  sort: number;
  dose?: CaffeineDose;
}

/** Wpisy z kofeiną i tabletki dnia od najwcześniejszego. Wpis dopisany innego dnia: bez godziny. */
export function timeline(day: string, data: DiaryDay): CaffeineItem[] {
  const fromEntries: CaffeineItem[] = data.entries
    .filter((e) => (e.caffeine_mg ?? 0) > 0)
    .map((e) => {
      const sameDay = toIsoDay(new Date(e.created_at)) === day;
      return {
        key: e.id,
        name: e.food_name,
        time: sameDay ? clock(e.created_at) : null,
        mg: e.caffeine_mg ?? 0,
        sort: sameDay ? Date.parse(e.created_at) : 0,
      };
    });
  const fromDoses: CaffeineItem[] = (data.caffeine?.doses ?? []).map((d) => ({
    key: d.id,
    name: d.name,
    time: clock(d.taken_at),
    mg: d.mg,
    sort: Date.parse(d.taken_at),
    dose: d,
  }));
  return [...fromEntries, ...fromDoses].sort((a, b) => a.sort - b.sort);
}

/** Godzina na zegarze telefonu, np. „17:30”. */
export function clock(iso: string): string {
  return new Date(iso).toLocaleTimeString("pl-PL", { hour: "2-digit", minute: "2-digit" });
}

/** Dzień i godzina „GG:MM” z telefonu jako chwila ze strefą (ISO w UTC); zły zapis: null. */
export function atTime(day: string, time: string): string | null {
  const match = /^(\d{1,2}):(\d{2})$/.exec(time);
  if (!match || Number(match[1]) > 23 || Number(match[2]) > 59) return null;
  const [year, month, date] = day.split("-").map(Number);
  const at = new Date(year, month - 1, date, Number(match[1]), Number(match[2]));
  return Number.isNaN(at.getTime()) ? null : at.toISOString();
}

/** „2 h 10 min temu”, „15 min temu”, „przed chwilą”. Godzina z przyszłości: „za …”. */
export function since(iso: string, now = Date.now()): string {
  const minutes = Math.round((now - Date.parse(iso)) / 60_000);
  const abs = Math.abs(minutes);
  if (abs < 1) return "przed chwilą";
  const rest = abs % 60;
  const text = abs < 60 ? `${abs} min` : `${Math.floor(abs / 60)} h${rest ? ` ${rest} min` : ""}`;
  return minutes >= 0 ? `${text} temu` : `za ${text}`;
}
