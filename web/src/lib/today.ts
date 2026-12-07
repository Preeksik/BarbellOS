/** Zakładka „Dziś” (07.12.2026): zdania z danych, które liczy serwer. Tylko wyświetlanie. */
import type { DiaryDay, HealthSteps, Targets, TrainingSession } from "./api";
import { dayLabel } from "./diary";
import { stepsText } from "./steps";
import { progress, progressText } from "./targets";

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
