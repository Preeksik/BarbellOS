/**
 * Kreator planu treningowego (etap 7, krok 2): domyślne odpowiedzi z Profilu, kroki
 * kwestionariusza i odpowiedzi w kształcie, jakiego oczekuje serwer. Plan liczy serwer
 * (`backend/app/core/plan_builder.py`); tu jest tylko formularz.
 */
import type {
  BuilderAnswers,
  BuilderEquipment,
  BuilderExperience,
  BuilderGoal,
  BuilderInjury,
  BuilderMinutes,
  BuilderPriority,
  BuilderSource,
  BuilderSport,
  BuilderWeeks,
  GeneralPlan,
  Profile,
} from "./api";
import { shiftDay } from "./diary";

export const WIZARD_STEPS = 4;
export const STEP_TITLES = ["Cel i staż", "Tydzień treningowy", "Sprzęt i ograniczenia", "Priorytet i start"];

type Option<T> = { id: T; label: string; hint?: string };

export const GOAL_OPTIONS: Option<BuilderGoal>[] = [
  { id: "hypertrophy", label: "Budowa mięśni", hint: "Sylwetka i objętość" },
  { id: "strength", label: "Siła", hint: "Cięższe, mniej powtórzeń" },
  { id: "fat_loss", label: "Redukcja", hint: "Utrzymać siłę przy deficycie" },
  { id: "general_fitness", label: "Forma ogólna", hint: "Zdrowie i sprawność" },
  { id: "sport_support", label: "Wsparcie sportu", hint: "Siła pod inną dyscyplinę" },
];
export const EXPERIENCE_OPTIONS: Option<BuilderExperience>[] = [
  { id: "beginner", label: "Początkujący", hint: "Do roku regularnie" },
  { id: "intermediate", label: "Średni", hint: "1–3 lata" },
  { id: "advanced", label: "Zaawansowany", hint: "Ponad 3 lata" },
];
export const DAYS_OPTIONS = [2, 3, 4, 5, 6] as const;
export const MINUTES_OPTIONS: BuilderMinutes[] = [30, 45, 60, 75, 90];
export const WEEKDAY_LABELS = ["Pn", "Wt", "Śr", "Cz", "Pt", "So", "Nd"];
export const SPORT_OPTIONS: Option<BuilderSport>[] = [
  { id: "none", label: "Brak" },
  { id: "endurance", label: "Wytrzymałość", hint: "Bieg, rower, pływanie" },
  { id: "combat", label: "Sporty walki" },
  { id: "team_sport", label: "Gra zespołowa" },
  { id: "other", label: "Inny" },
];
export const EQUIPMENT_OPTIONS: Option<BuilderEquipment>[] = [
  { id: "full_gym", label: "Pełna siłownia", hint: "Sztangi, maszyny, wyciągi" },
  { id: "home_barbell", label: "Domowa sztanga", hint: "Sztanga, stojaki, ławka, drążek" },
  { id: "dumbbells_only", label: "Hantle", hint: "Hantle i ławka" },
];
export const INJURY_OPTIONS: Option<BuilderInjury>[] = [
  { id: "knees", label: "Kolana" },
  { id: "low_back", label: "Dolny odcinek pleców" },
  { id: "shoulders", label: "Barki" },
  { id: "elbows_wrists", label: "Łokcie i nadgarstki" },
];
export const PRIORITY_OPTIONS: Option<BuilderPriority>[] = [
  { id: "balanced", label: "Równo", hint: "Całe ciało po równo" },
  { id: "upper", label: "Góra ciała" },
  { id: "lower", label: "Nogi i pośladki" },
  { id: "back", label: "Plecy" },
  { id: "chest_arms", label: "Klatka i ramiona" },
  { id: "sbd", label: "Trzy boje", hint: "Przysiad, wyciskanie, martwy" },
];
export const WEEKS_OPTIONS: BuilderWeeks[] = [4, 6, 8, 12];

const PROFILE_GOAL: Record<Profile["goal"], BuilderGoal> = {
  lose: "fat_loss",
  maintain: "general_fitness",
  gain: "hypertrophy",
};

/** Dziś, gdy to poniedziałek, inaczej najbliższy poniedziałek. */
export function nextMonday(today: string): string {
  const weekday = (new Date(`${today}T12:00:00`).getDay() + 6) % 7; // 0 = poniedziałek
  return weekday === 0 ? today : shiftDay(today, 7 - weekday);
}

/** Najbliższa długość sesji z listy (remis: krótsza). */
export function nearestMinutes(minutes: number): BuilderMinutes {
  return MINUTES_OPTIONS.reduce((best, m) => (Math.abs(m - minutes) < Math.abs(best - minutes) ? m : best));
}

const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value));

/**
 * Odpowiedzi na start: podpowiedzi z Profilu (cel, treningi siłowe w tygodniu, długość
 * sesji, cardio jako inny sport). Zmiany w kreatorze nie zmieniają Profilu.
 */
export function defaultAnswers(
  today: string,
  profile: Profile | null,
): { answers: BuilderAnswers; fromProfile: boolean } {
  const answers: BuilderAnswers = {
    goal: "hypertrophy",
    experience: "intermediate",
    days_per_week: 3,
    preferred_weekdays: null,
    session_minutes: 60,
    equipment: "full_gym",
    other_sport: "none",
    other_sport_sessions: 0,
    other_sport_weekdays: null,
    injuries: [],
    priority: "balanced",
    weeks: 8,
    start_date: nextMonday(today),
    notes: null,
  };
  if (!profile) return { answers, fromProfile: false };
  answers.goal = PROFILE_GOAL[profile.goal];
  if (profile.strength_sessions_week > 0) answers.days_per_week = clamp(profile.strength_sessions_week, 2, 6);
  if (profile.strength_minutes > 0) answers.session_minutes = nearestMinutes(profile.strength_minutes);
  if (profile.cardio_minutes_week > 0) {
    answers.other_sport = "endurance";
    answers.other_sport_sessions = clamp(Math.round(profile.cardio_minutes_week / 45), 1, 7);
  }
  return { answers, fromProfile: true };
}

/** Dodaje albo usuwa wartość z listy (wielokrotny wybór), lista zostaje posortowana. */
export function toggled<T extends string | number>(list: readonly T[], value: T): T[] {
  const next = list.includes(value) ? list.filter((v) => v !== value) : [...list, value];
  return [...next].sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));
}

/** Odpowiedzi do wysłania: bez pustych list, bez dni sportu przy „Brak”, uwagi przycięte. */
export function toPayload(a: BuilderAnswers): BuilderAnswers {
  const noSport = a.other_sport === "none";
  const days = (list: number[] | null) => (list && list.length > 0 ? [...new Set(list)].sort((x, y) => x - y) : null);
  const notes = a.notes?.trim() ?? "";
  return {
    ...a,
    preferred_weekdays: days(a.preferred_weekdays),
    other_sport_sessions: noSport ? 0 : a.other_sport_sessions,
    other_sport_weekdays: noSport ? null : days(a.other_sport_weekdays),
    notes: notes || null,
  };
}

/** Co blokuje przejście dalej w danym kroku (1–4); `null` = można iść dalej. */
export function stepError(step: number, a: BuilderAnswers): string | null {
  if (step === 2) {
    const chosen = a.preferred_weekdays?.length ?? 0;
    if (chosen > 0 && chosen !== a.days_per_week) {
      return `Zaznacz ${a.days_per_week} dni tygodnia albo żadnego (wtedy dobierzemy je sami).`;
    }
    if (a.other_sport !== "none" && a.other_sport_sessions < 1) return "Podaj, ile razy w tygodniu trenujesz inny sport.";
  }
  if (step === 4 && !/^\d{4}-\d{2}-\d{2}$/.test(a.start_date)) return "Wybierz datę startu.";
  return null;
}

/** Następny albo poprzedni krok, zawsze w zakresie 1–4. */
export function moveStep(step: number, delta: number): number {
  return clamp(step + delta, 1, WIZARD_STEPS);
}

/** Skrót dnia tygodnia dla dnia planu: data startu przesunięta o `day_offset`. */
export function weekdayLabel(start: string, offset: number): string {
  const day = shiftDay(start, offset);
  return WEEKDAY_LABELS[(new Date(`${day}T12:00:00`).getDay() + 6) % 7];
}

/** Szerokość paska serii w podglądzie: udział w największej partii, co najmniej widoczny. */
export function setsShare(sets: number, max: number): number {
  if (max <= 0 || sets <= 0) return 0;
  return Math.max(0.04, Math.min(1, sets / max));
}

// ---------- plan z AI (etap 7, krok 3) ----------

export type BuilderMode = "preset" | "ai";
export const FEEDBACK_MAX = 500;

/** Odpowiedzi do `POST /api/training/builder/ai/preview`, z prośbą o poprawkę albo bez. */
export function aiPayload(a: BuilderAnswers, feedback?: string | null, previousPlan?: GeneralPlan | null) {
  const text = feedback?.trim().slice(0, FEEDBACK_MAX) || null;
  return { ...toPayload(a), feedback: text, previous_plan: text ? (previousPlan ?? null) : null };
}

/** Źródło do zapisu bierze się z planu z podglądu, nie z wybranej metody: po przejściu
 * na gotowy plan („Ułóż z gotowych zamiast AI”) zapis nie może udawać planu z AI. */
export function previewSource(plan: GeneralPlan): BuilderSource {
  return plan.meta.source === "ai" ? "ai" : "preset";
}

/** Prośba o poprawkę ma sens od kilku znaków. */
export function canRefine(feedback: string): boolean {
  const length = feedback.trim().length;
  return length >= 3 && length <= FEEDBACK_MAX;
}

/** Tekst głównego przycisku ostatniego kroku. */
export function submitLabel(mode: BuilderMode, busy: boolean): string {
  if (mode === "ai") return busy ? "AI układa plan…" : "Ułóż plan z AI";
  return busy ? "Układam plan…" : "Pokaż plan";
}

/** Podpowiedź pod polem uwag: gotowe plany ich nie czytają, AI tak. */
export function notesHint(mode: BuilderMode): string {
  return mode === "ai"
    ? "AI weźmie te uwagi pod uwagę (np. ulubione ćwiczenia, plan dnia, ograniczenia)."
    : "Gotowe plany nie czytają uwag. Uwzględni je plan z AI.";
}
