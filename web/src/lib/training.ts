/**
 * Formatowanie ekranu treningu (etap 4). Liczby (ciężary, e1RM, statusy) przychodzą
 * z serwera; tu jest tylko zamiana na tekst i zebranie wpisu z pól formularza.
 */

import type {
  Lift,
  ThirdHint,
  TrainingEntry,
  TrainingExercise,
  TrainingMode,
  TrainingPlanSummary,
  TrainingSession,
} from "./api";
import { INVALID, parseDecimal } from "./number";

const WEEKDAYS = ["Nd", "Pon", "Wt", "Śr", "Czw", "Pt", "Sob"];
const WEEKDAYS_FULL = ["niedziela", "poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota"];

/** Liczba po polsku: najwyżej dwa miejsca po przecinku, brak jako „–". */
export function fmt(value: number | null | undefined): string {
  if (value == null || !Number.isFinite(value)) return "–";
  return String(Math.round(value * 100) / 100).replace(".", ",");
}

/** RPE z planu bywa zakresem: „8.5-9" → „8,5–9". */
export function rpeText(rpe: string): string {
  return rpe.replace(/\./g, ",").replace("-", "–");
}

function parseIsoDay(iso: string): Date {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d);
}

/** „Pon 2.11" na przyciskach dni. */
export function shortDay(iso: string): string {
  const d = parseIsoDay(iso);
  return `${WEEKDAYS[d.getDay()]} ${d.getDate()}.${String(d.getMonth() + 1).padStart(2, "0")}`;
}

/** „2.11" */
export function dayMonth(iso: string): string {
  const d = parseIsoDay(iso);
  return `${d.getDate()}.${String(d.getMonth() + 1).padStart(2, "0")}`;
}

/** „poniedziałek 2.11.2026" w nagłówku sesji. */
export function longDay(iso: string): string {
  const d = parseIsoDay(iso);
  return `${WEEKDAYS_FULL[d.getDay()]} ${dayMonth(iso)}.${d.getFullYear()}`;
}

/** Kod dnia na przycisku: D1…D5 bez zmian, dni specjalne słowem. */
export function dayCodeLabel(code: string): string {
  return ({ TEST: "TEST", OPT: "opcja", AMP: "AMP" } as Record<string, string>)[code] ?? code;
}

function hintText(hint: string): string {
  const value = hint.replace(".", ",");
  return value.startsWith("+") ? `obciążenie ${value} kg` : `ok. ${value} kg`;
}

/** Zalecenie z planu, np. „4 × 4 · 78% TM · RPE 7" albo „3 × 10/str. · ok. 20 kg". */
export function prescription(ex: TrainingExercise): string {
  const rpe = ex.rpe ? rpeText(ex.rpe) : null;
  if (ex.kind === "single") return `1 × 1 · single do RPE ${rpe ?? "–"}`;
  if (ex.kind === "sets") {
    return `${ex.sets ?? "–"} × ${ex.reps ?? "–"} · ${fmt(ex.percent_tm)}% TM · RPE ${rpe ?? "–"}`;
  }
  if (ex.kind === "att") return `${ex.attempt ?? "–"}. podejście`;
  const parts = [`${ex.sets ?? "–"} × ${ex.reps ?? "–"}`];
  if (rpe) parts.push(`RPE ${rpe}`);
  if (ex.weight_hint) parts.push(hintText(ex.weight_hint));
  return parts.join(" · ");
}

export function tierLabel(tier: TrainingExercise["tier"]): string | null {
  return tier === "main" ? "bój" : tier === "var" ? "wariant" : null;
}

/** Podpowiedź w polu powtórzeń: liczba z planu (akcesoria: początek tekstu, np. „8-12"). */
export function repsPlaceholder(ex: TrainingExercise): string {
  if (ex.progression) return String(ex.progression.reps); // plan ogólny: cel z podpowiedzi
  if (ex.kind === "sets") return ex.reps ?? "";
  if (ex.kind === "acc") return (ex.reps ?? "").match(/^[0-9–-]+/)?.[0] ?? "";
  return "";
}

/** Podpowiedź w polu kg: ciężar z planu albo startowy ciężar akcesorium. */
export function kgPlaceholder(ex: TrainingExercise): string {
  if (ex.progression) return fmt(ex.progression.kg);
  if (ex.load != null) return fmt(ex.load);
  return ex.weight_hint ? ex.weight_hint.replace(".", ",") : "";
}

export interface EntryTexts {
  kg: string;
  reps: string;
  rpe: string;
}

export function entryTexts(entry: TrainingEntry): EntryTexts {
  const text = (v: number | null) => (v == null ? "" : fmt(v));
  return { kg: text(entry.kg), reps: text(entry.reps), rpe: text(entry.rpe) };
}

/**
 * Wpis z pól formularza. Błędna liczba albo wartość spoza zakresu daje `null`
 * (nic nie wysyłamy, pole pokazuje błąd), puste pole to brak wartości.
 */
export function entryFromTexts(texts: EntryTexts, base: TrainingEntry): TrainingEntry | null {
  const kg = parseDecimal(texts.kg);
  const reps = parseDecimal(texts.reps);
  const rpe = parseDecimal(texts.rpe);
  if (kg === INVALID || reps === INVALID || rpe === INVALID) return null;
  if ((kg ?? 0) > 1000 || (reps ?? 0) > 1000 || (rpe ?? 0) > 10) return null;
  return { ...base, kg, reps, rpe };
}

/**
 * Odhaczenie: serie bez wpisanego ciężaru dostają ciężar z planu (jak w starym pliku),
 * żeby zrobiona seria zgodnie z planem nie wymagała pisania.
 */
export function toggledDone(entry: TrainingEntry, ex: TrainingExercise): TrainingEntry {
  if (entry.done) return { ...entry, done: false };
  const kg = entry.kg == null && ex.kind === "sets" && ex.load != null ? ex.load : entry.kg;
  return { ...entry, done: true, kg };
}

/** Ocena podejścia: drugie stuknięcie tej samej oceny ją zdejmuje. */
export function toggledOk(entry: TrainingEntry, value: "y" | "n"): TrainingEntry {
  return { ...entry, ok: entry.ok === value ? null : value };
}

/** Tekst talerzy na stronę: „25+25+2,5 /str.", pusta sztanga albo nic. */
export function platesText(plates: number[] | null): string | null {
  if (plates == null) return null;
  if (plates.length === 0) return "pusta sztanga";
  return `${plates.map(fmt).join("+")} /str.`;
}

/**
 * Klasa stylu talerza (styles.css: kolor i wielkość jak talerz zawodniczy). Przecinek zostaje
 * w nazwie jako „_": bez niego 2,5 kg dostawało styl 25 kg (poprawka z 30.11.2026).
 */
export function plateClass(kg: number): string {
  return `p${String(kg).replace(".", "_")}`;
}

/**
 * Postęp tygodnia do paska w nagłówku sesji: `done` to liczba zrobionych sesji (stoi obok
 * paska), a `share` wypełnienie paska, w którym zaczęta sesja liczy się w połowie.
 */
export function weekProgress(sessions: Pick<TrainingSession, "status">[]): {
  done: number;
  total: number;
  share: number;
} {
  const total = sessions.length;
  const done = sessions.filter((s) => s.status === "done").length;
  const part = sessions.filter((s) => s.status === "part").length;
  return { done, total, share: total ? (done + part / 2) / total : 0 };
}

export const MODE_LABELS: Record<TrainingMode, string> = {
  powerlifting: "Trójbój",
  general: "Ogólny",
};

/** Opis planu na liście w przełączniku: tryb, długość i zrobione sesje. */
export function planSummaryText(plan: TrainingPlanSummary): string {
  const weeks = plan.weeks === 1 ? "1 tydzień" : `${plan.weeks} tyg.`;
  return `${MODE_LABELS[plan.mode]} · ${weeks} · ${plan.done}/${plan.sessions} sesji`;
}

/**
 * Indeks tygodnia do pokazania: wybrany albo podpowiedziany, ale zawsze w planie. Po zmianie
 * na krótszy plan wybór z poprzedniego (np. tydzień 9) wskazywałby tydzień, którego nie ma.
 */
export function safeWeekIndex(week: number | null | undefined, count: number): number {
  const last = Math.max(count - 1, 0);
  return Math.min(Math.max(week ?? 0, 0), last);
}

/** Wypełnienie paska objętości partii: zrobione serie z zaplanowanych, najwyżej pełny. */
export function volumeShare(done: number, planned: number): number {
  if (planned <= 0) return done > 0 ? 1 : 0;
  return Math.min(1, Math.max(0, done / planned));
}

/** „dzień" / „dni" */
export function daysWord(n: number): string {
  return n === 1 ? "dzień" : "dni";
}

export const LIFT_SHORT: Record<Lift, string> = { S: "Przysiad", B: "Ława", D: "Martwy" };

/**
 * Podpowiedź trzeciego podejścia jak w starym planie. `strong` to ciężar do pogrubienia
 * (tylko gdy jest gotowa propozycja).
 */
export function thirdHintText(hint: ThirdHint, lift: Lift): { text: string; strong?: string } {
  const bench = lift === "B";
  switch (hint.kind) {
    case "failed":
      return { text: "3. podejście: powtórz ciężar drugiego, jeśli błąd był techniczny." };
    case "need_rpe":
      return { text: "3. podejście: wpisz RPE drugiego, podpowiem ciężar." };
    case "limit":
      return {
        text: `3. podejście: ${fmt(hint.kg)} kg było na granicy. +2,5 kg tylko przy pewnej technice.`,
      };
    case "next":
      return {
        text: `3. podejście: ${fmt(hint.kg)} kg (drugie na RPE ${fmt(hint.rpe)}).`,
        strong: `${fmt(hint.kg)} kg`,
      };
    default:
      return {
        text: `3. podejście wybierasz po drugim: RPE ≤ 7,5 → +${bench ? 5 : 10} kg, RPE 8 → +${
          bench ? "5" : "7,5"
        } kg, RPE 9 → +2,5 kg.`,
      };
  }
}

/** Rozgrzewka: „20×8 · 62,5×5 · …". */
export function ladderText(steps: [number, number][]): string {
  return steps.map(([kg, reps]) => `${fmt(kg)}×${reps}`).join(" · ");
}

/** Przedział trzeciego podejścia: „172,5–177,5". */
export function rangeText([low, high]: [number, number]): string {
  return `${fmt(low)}–${fmt(high)}`;
}
