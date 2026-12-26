/** Zakładka „Dziś” (07.12.2026): zdania z danych, które liczy serwer. Tylko wyświetlanie. */
import type {
  DiaryDay,
  Lift,
  Targets,
  TrainingExercise,
  TrainingSession,
  WeightEntry,
} from "./api";
import { dayLabel, shiftDay } from "./diary";
import { type ProgressState, progress, progressText } from "./targets";
import { fmt, rpeText } from "./training";

export interface Line {
  title: string;
  detail: string | null;
}

export interface TrainingLine extends Line {
  /** Nagłówek karty: czy to dzisiejszy trening, zaległy, czy dopiero następny. */
  heading: string;
}

/** Sesja, którą podpowiada serwer (jak po otwarciu Treningu), opisana względem dziś. */
export function trainingToday(session: TrainingSession | undefined, today: string): TrainingLine | null {
  if (!session) return null;
  const { title } = session;
  const day = dayLabel(session.date, today).toLowerCase();
  if (session.date === today) {
    const state =
      session.status === "done" ? "Zrobiony" : session.status === "part" ? "W trakcie" : null;
    const minutes = session.minutes ? `ok. ${session.minutes} min` : null;
    return { heading: "Dzisiejszy trening", title, detail: state ?? minutes };
  }
  if (session.date < today) return { heading: "Trening do zrobienia", title, detail: `Z planu na ${day}` };
  return { heading: "Dziś wolne", title, detail: `Najbliższy trening ${day}` };
}

/** Ile zjedzone i ile zostało do celów kalorii i białka. */
export function foodToday(day: DiaryDay | undefined, targets: Targets | undefined): Line | null {
  if (!day) return null;
  const eaten = `${Math.round(day.totals.kcal).toLocaleString("pl-PL")} kcal zjedzone`;
  const goal = targets?.goals.kcal;
  if (goal == null) return { title: eaten, detail: "Bez celu kalorii: ustawisz go w Profilu." };
  const { kinds, goals } = targets!;
  const parts = [progressText(progress(day.totals.kcal, goal, kinds.kcal), kinds.kcal, "kcal")];
  if (goals.protein_g != null) {
    const p = progress(day.totals.protein_g, goals.protein_g, kinds.protein_g);
    parts.push(`białko: ${progressText(p, kinds.protein_g, "g")}`);
  }
  const text = parts.join(", ");
  return {
    title: `${eaten} z ${Math.round(goal).toLocaleString("pl-PL")}`,
    detail: text[0].toUpperCase() + text.slice(1),
  };
}

// ---------- Karty „Dziś” w wyglądzie OLED (07.12.2026): mini-wskaźniki zamiast przycisków ----------

export interface LiftRow {
  lift: Lift;
  name: string;
  sets: string;
  load: string | null;
  /** Talerze na stronę, policzone przez serwer. */
  plates: number[] | null;
}

/** Boje sesji (przysiad, ława, martwy i warianty) z seriami i ciężarem z planu; reszta tylko liczbą. */
export function sessionLifts(session: TrainingSession | undefined): { rows: LiftRow[]; others: number } {
  if (!session) return { rows: [], others: 0 };
  const rows = session.exercises
    .filter((ex) => ex.lift != null && ex.tier !== "acc")
    .map((ex) => ({
      lift: ex.lift!,
      name: ex.name,
      sets: shortSets(ex),
      load: ex.load != null ? `${fmt(ex.load)} kg` : null,
      plates: ex.plates ?? null,
    }));
  return { rows, others: session.exercises.length - rows.length };
}

/** „3 × 2 @7,5”, „1 × 1 @8,5”, „2. podejście”. */
function shortSets(ex: TrainingExercise): string {
  if (ex.kind === "att") return `${ex.attempt ?? "–"}. podejście`;
  const base = ex.kind === "single" ? "1 × 1" : `${ex.sets ?? "–"} × ${ex.reps ?? "–"}`;
  return ex.rpe ? `${base} @${rpeText(ex.rpe)}` : base;
}

export interface FoodBar {
  key: "protein_g" | "carbs_g" | "fat_g";
  label: string;
  value: string;
  goal: string;
  fill: number;
  state: ProgressState;
}

const BAR_ROWS: { key: FoodBar["key"]; label: string }[] = [
  { key: "protein_g", label: "Białko" },
  { key: "carbs_g", label: "Węgle" },
  { key: "fat_g", label: "Tłuszcz" },
];

const whole = (value: number) => Math.round(value).toLocaleString("pl-PL");

/** Liczby do karty jedzenia: zjedzone kcal, cel, wypełnienie paska i B/W/T, które mają cel. */
export function foodBars(day: DiaryDay | undefined, targets: Targets | undefined) {
  if (!day) return null;
  const goals = targets?.goals;
  const kcalGoal = goals?.kcal ?? null;
  const macros: FoodBar[] = [];
  for (const { key, label } of BAR_ROWS) {
    const goal = goals?.[key];
    if (goal == null) continue;
    const p = progress(day.totals[key], goal, targets!.kinds[key]);
    macros.push({ key, label, value: whole(day.totals[key]), goal: whole(goal), fill: p.fill, state: p.state });
  }
  return {
    eaten: whole(day.totals.kcal),
    goal: kcalGoal != null ? whole(kcalGoal) : null,
    fill: kcalGoal != null ? progress(day.totals.kcal, kcalGoal, targets!.kinds.kcal).fill : null,
    macros,
  };
}

const dayNumber = (iso: string) => {
  const [y, m, d] = iso.split("-").map(Number);
  return Date.UTC(y, m - 1, d) / 86_400_000;
};

/**
 * Trend masy ciała z ostatnich dni jako punkty od 0 do 1 do małego wykresu: x to dzień,
 * y to trend (1 = najwyżej). Mniej niż trzy punkty: brak wykresu.
 */
export function trendSpark(entries: WeightEntry[], today: string, days = 14): [number, number][] | null {
  const from = shiftDay(today, -(days - 1));
  const points = entries
    .filter((e) => e.trend != null && e.date >= from && e.date <= today)
    .sort((a, b) => a.date.localeCompare(b.date));
  if (points.length < 3) return null;
  const trends = points.map((e) => e.trend!);
  const low = Math.min(...trends);
  const high = Math.max(...trends);
  const start = dayNumber(from);
  return points.map((e) => [
    (dayNumber(e.date) - start) / (days - 1),
    high > low ? (e.trend! - low) / (high - low) : 0.5,
  ]);
}
