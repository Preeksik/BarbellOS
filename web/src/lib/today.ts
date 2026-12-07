/** Zakładka „Dziś” (07.12.2026): zdania z danych, które liczy serwer. Tylko wyświetlanie. */
import type {
  DiaryDay,
  HealthSteps,
  Lift,
  Targets,
  TrainingExercise,
  TrainingSession,
  WeightEntry,
} from "./api";
import { dayLabel, shiftDay } from "./diary";
import { stepsText } from "./steps";
import { type ProgressState, progress, progressText } from "./targets";
import { fmt, rpeText } from "./training";

export interface Line {
  title: string;
  detail: string | null;
}

/** Sesja, którą podpowiada serwer (jak po otwarciu Treningu), opisana względem dziś. */
export function trainingToday(session: TrainingSession | undefined, today: string): Line | null {
  if (!session) return null;
  if (session.date === today) {
    const state =
      session.status === "done" ? "zrobiona" : session.status === "part" ? "w trakcie" : null;
    const minutes = session.minutes ? `ok. ${session.minutes} min` : null;
    return { title: `Dziś: ${session.title}`, detail: state ?? minutes };
  }
  if (session.date < today) {
    return {
      title: `Do zrobienia: ${session.title}`,
      detail: `z planu na ${dayLabel(session.date, today).toLowerCase()}`,
    };
  }
  return {
    title: "Dziś wolne",
    detail: `Najbliższy trening ${dayLabel(session.date, today).toLowerCase()}: ${session.title}`,
  };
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

/** Kroki z wczoraj (pełny dzień) i średnia, której używa plan kalorii. */
export function stepsYesterday(steps: HealthSteps | undefined): string | null {
  if (!steps) return null;
  const yesterday = steps.days.at(-2)?.steps;
  if (yesterday == null) return null;
  const average = steps.average != null ? ` (średnio ${stepsText(steps.average)})` : "";
  return `Wczoraj ${stepsText(yesterday)}${average}`;
}

// ---------- Karty „Dziś” w wyglądzie OLED (07.12.2026): mini-wskaźniki zamiast przycisków ----------

export interface LiftRow {
  lift: Lift;
  name: string;
  sets: string;
  load: string | null;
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
  { key: "carbs_g", label: "Węglowodany" },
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

/** Kroki z wczoraj i średnia jako same liczby („11 002”). */
export function stepsNumbers(steps: HealthSteps | undefined) {
  const yesterday = steps?.days.at(-2)?.steps;
  if (yesterday == null) return null;
  return {
    yesterday: yesterday.toLocaleString("pl-PL"),
    average: steps!.average != null ? steps!.average.toLocaleString("pl-PL") : null,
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
