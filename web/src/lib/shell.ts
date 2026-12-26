/** Plakietki w nagłówku i menu (26.12.2026): tylko wyświetlanie danych policzonych na serwerze. */
import type { DiaryDay, HealthRecovery, HealthTypeSummary, RecoveryState, Targets, TrainingSeason } from "./api";
import { dayLabel, fromIsoDay, shiftDay, toIsoDay } from "./diary";
import { progress, progressText } from "./targets";
import { foodBars } from "./today";

export interface Pill {
  text: string;
  /** Klasa koloru kropki, gdy stan ma kolor. */
  tone?: string;
}

// W menu jest mało miejsca, więc stan ma krótsze słowo niż na karcie („Lżejszy dzień”).
const RECOVERY: Record<RecoveryState, Pill> = {
  green: { text: "W normie", tone: "tone-ok" },
  yellow: { text: "Uwaga", tone: "tone-warn" },
  red: { text: "Odpocznij", tone: "tone-error" },
  no_data: { text: "Brak pomiarów" },
  collecting: { text: "Zbieram dane" },
};

/** Data na „Dziś”: „sob., 26 grudnia”. */
export function datePill(today: string): Pill {
  const text = fromIsoDay(today).toLocaleDateString("pl-PL", { weekday: "short", day: "numeric", month: "long" });
  return { text };
}

export function recoveryPill(data: HealthRecovery | undefined): Pill | null {
  if (!data) return null;
  // Konto bez opaski: nie ma czego zbierać.
  if (data.state === "collecting" && data.collected === 0) return null;
  return RECOVERY[data.state];
}

/** „Tydz. 3”: bieżący tydzień planu, a między tygodniami ten, który podpowiada serwer. */
export function weekPill(season: TrainingSeason | undefined): Pill | null {
  if (!season?.plan_name) return null;
  const index = season.current_week ?? season.position?.week;
  const week = season.weeks.find((w) => w.index === index);
  return week ? { text: `Tydz. ${week.n}` } : null;
}

/** „1 240 / 2 230 kcal”, bez celu „1 240 kcal”. */
export function eatenPill(day: DiaryDay | undefined, targets: Targets | undefined): Pill | null {
  const bars = foodBars(day, targets);
  if (!bars) return null;
  return { text: bars.goal ? `${bars.eaten} / ${bars.goal} kcal` : `${bars.eaten} kcal` };
}

/** Nagłówek Diety: „zostało 990 kcal”, a bez celu zjedzone kalorie. */
export function leftPill(day: DiaryDay | undefined, targets: Targets | undefined): Pill | null {
  const goal = targets?.goals.kcal;
  if (!day || goal == null) return eatenPill(day, targets);
  const { kinds } = targets!;
  return { text: progressText(progress(day.totals.kcal, goal, kinds.kcal), kinds.kcal, "kcal") };
}

function lastSync(rows: HealthTypeSummary[]): Date | null {
  const times = rows.flatMap((r) => (r.last_received_at ? [new Date(r.last_received_at).getTime()] : []));
  return times.length === 0 ? null : new Date(Math.max(...times));
}

/** Plan w menu: nazwa, która sama zaczyna się od „Plan”, nie powtarza tego słowa. */
export function planLine(name: string): string {
  return /^plan(\s|$)/i.test(name) ? name : `Plan: ${name}`;
}

/** Kiedy skrót ostatnio coś wysłał: „dziś o 8:12”. */
export function syncText(rows: HealthTypeSummary[] | undefined, today: string): string {
  if (!rows) return "Stan nieznany";
  const last = lastSync(rows);
  if (!last) return "Jeszcze bez danych";
  const clock = last.toLocaleTimeString("pl-PL", { hour: "numeric", minute: "2-digit" });
  return `Dane: ${dayLabel(toIsoDay(last), today).toLowerCase()} o ${clock}`;
}

/** Kropka przy synchronizacji: skrót działa co rano, więc żółta jest dopiero od przedwczoraj. */
export function syncTone(rows: HealthTypeSummary[] | undefined, today: string): string | undefined {
  const last = rows && lastSync(rows);
  if (!last) return undefined;
  return toIsoDay(last) >= shiftDay(today, -1) ? "tone-ok" : "tone-warn";
}
