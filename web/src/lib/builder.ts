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
  CatalogExercise,
  GeneralPlan,
  ManualPlanInput,
  PlanReview,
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
  const source = plan.meta.source;
  return source === "ai" || source === "manual" ? source : "preset";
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
export function notesHint(mode: BuilderMode, aiLocked = false): string {
  if (aiLocked) return "Gotowe plany nie czytają uwag. Uwzględnia je tylko plan z AI (Pro).";
  return mode === "ai"
    ? "AI weźmie te uwagi pod uwagę (np. ulubione ćwiczenia, plan dnia, ograniczenia)."
    : "Gotowe plany nie czytają uwag. Uwzględni je plan z AI.";
}

// ---------- plan własny (etap 7, krok 4) ----------
// Szkic planu trzyma tekst pól tak, jak je wpisano (serie jako tekst, żeby dało się
// wyczyścić pole). Zapis powtórzeń, RPE i czas sprawdza serwer (`compile_manual_plan`);
// tu są tylko braki, które blokują podgląd.

export const MANUAL_MAX_DAYS = 6;
export const MANUAL_MAX_EXERCISES = 12;
export const NOTES_MAX = 500;
export const DEFAULT_SETS = "3";
export const DEFAULT_REPS = "8-10";
export const DEFAULT_RPE = "8";

export interface DraftExercise {
  id: string;
  exercise_key: string | null; // null = własne ćwiczenie spoza katalogu
  name: string;
  muscle_group: string;
  muscle_label: string;
  sets: string;
  reps: string;
  rpe: string;
}

export interface DraftDay {
  id: string;
  title: string;
  weekday: number; // 0 = poniedziałek
  exercises: DraftExercise[];
}

export interface ManualDraft {
  name: string;
  weeks: BuilderWeeks;
  start_date: string;
  goal: BuilderGoal;
  experience: BuilderExperience;
  notes: string;
  days: DraftDay[];
}

let lastId = 0;
/** Stały identyfikator wiersza (klucz w React), niezależny od kolejności. */
function newId(prefix: string): string {
  lastId += 1;
  return `${prefix}${lastId}`;
}

function day(title: string, weekday: number): DraftDay {
  return { id: newId("d"), title, weekday, exercises: [] };
}

/** Pusty plan: dwa dni (Pn i Cz) do uzupełnienia, start w najbliższy poniedziałek. */
export function newManualDraft(today: string): ManualDraft {
  return {
    name: "",
    weeks: 8,
    start_date: nextMonday(today),
    goal: "hypertrophy",
    experience: "intermediate",
    notes: "",
    days: [day("Dzień 1", 0), day("Dzień 2", 3)],
  };
}

/** Wolny dzień tygodnia najdalej od zajętych (tydzień się powtarza, więc Nd sąsiaduje z Pn). */
export function freeWeekday(taken: readonly number[]): number | null {
  let best: number | null = null;
  let bestGap = -1;
  for (let wd = 0; wd < 7; wd += 1) {
    if (taken.includes(wd)) continue;
    const gap = taken.length === 0 ? 7 : Math.min(...taken.map((t) => Math.min(Math.abs(t - wd), 7 - Math.abs(t - wd))));
    if (gap > bestGap) {
      best = wd;
      bestGap = gap;
    }
  }
  return best;
}

export function addDay(draft: ManualDraft): ManualDraft {
  const weekday = freeWeekday(draft.days.map((d) => d.weekday));
  if (weekday === null || draft.days.length >= MANUAL_MAX_DAYS) return draft;
  return { ...draft, days: [...draft.days, day(`Dzień ${draft.days.length + 1}`, weekday)] };
}

export function removeDay(draft: ManualDraft, dayId: string): ManualDraft {
  if (draft.days.length <= 1) return draft;
  return { ...draft, days: draft.days.filter((d) => d.id !== dayId) };
}

export function updateDay(draft: ManualDraft, dayId: string, patch: Partial<Omit<DraftDay, "id">>): ManualDraft {
  return { ...draft, days: draft.days.map((d) => (d.id === dayId ? { ...d, ...patch } : d)) };
}

function withExercises(draft: ManualDraft, dayId: string, change: (list: DraftExercise[]) => DraftExercise[]): ManualDraft {
  return { ...draft, days: draft.days.map((d) => (d.id === dayId ? { ...d, exercises: change(d.exercises) } : d)) };
}

/** Dodaje ćwiczenie na koniec dnia; pomija drugie takie samo i ponad limit. */
export function addExercise(draft: ManualDraft, dayId: string, exercise: DraftExercise): ManualDraft {
  return withExercises(draft, dayId, (list) =>
    list.length >= MANUAL_MAX_EXERCISES || list.some((e) => sameExercise(e, exercise)) ? list : [...list, exercise],
  );
}

export function updateExercise(
  draft: ManualDraft,
  dayId: string,
  exerciseId: string,
  patch: Partial<Pick<DraftExercise, "sets" | "reps" | "rpe">>,
): ManualDraft {
  return withExercises(draft, dayId, (list) => list.map((e) => (e.id === exerciseId ? { ...e, ...patch } : e)));
}

export function removeExercise(draft: ManualDraft, dayId: string, exerciseId: string): ManualDraft {
  return withExercises(draft, dayId, (list) => list.filter((e) => e.id !== exerciseId));
}

/** Lista z elementem przesuniętym o `delta` (przyciski ↑ / ↓); poza zakresem bez zmian. */
export function moved<T>(list: readonly T[], index: number, delta: number): T[] {
  const target = index + delta;
  if (index < 0 || index >= list.length || target < 0 || target >= list.length) return [...list];
  const next = [...list];
  [next[index], next[target]] = [next[target], next[index]];
  return next;
}

export function moveExercise(draft: ManualDraft, dayId: string, index: number, delta: number): ManualDraft {
  return withExercises(draft, dayId, (list) => moved(list, index, delta));
}

/** Ćwiczenie z katalogu z domyślną dawką: 3 serie, 8-10 powtórzeń, RPE 8. */
export function fromCatalog(exercise: CatalogExercise): DraftExercise {
  return {
    id: newId("e"),
    exercise_key: exercise.key,
    name: exercise.name,
    muscle_group: exercise.muscle_group,
    muscle_label: exercise.muscle_label,
    sets: DEFAULT_SETS,
    reps: DEFAULT_REPS,
    rpe: DEFAULT_RPE,
  };
}

/** Własne ćwiczenie spoza katalogu: nazwa i partia (krok ciężaru 2,5 kg nada serwer). */
export function customExercise(name: string, group: { id: string; label: string }): DraftExercise {
  return {
    id: newId("e"),
    exercise_key: null,
    name: name.trim().replace(/\s+/g, " "),
    muscle_group: group.id,
    muscle_label: group.label,
    sets: DEFAULT_SETS,
    reps: DEFAULT_REPS,
    rpe: DEFAULT_RPE,
  };
}

/** To samo ćwiczenie: ten sam klucz katalogu, a gdy choć jedno jest własne, ta sama nazwa
 * (własna nazwa równa nazwie z katalogu to dla serwera ćwiczenie z katalogu). */
export function sameExercise(a: Pick<DraftExercise, "exercise_key" | "name">, b: Pick<DraftExercise, "exercise_key" | "name">): boolean {
  if (a.exercise_key && b.exercise_key) return a.exercise_key === b.exercise_key;
  return foldText(a.name) === foldText(b.name);
}

/** Tekst do porównań: małe litery, bez polskich znaków i nadmiarowych spacji („Łydki” = „lydki”). */
export function foldText(text: string): string {
  return text
    .toLowerCase()
    .replace(/ł/g, "l")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

/** Ćwiczenia katalogu pasujące do wpisanych słów (w dowolnej kolejności) i wybranej partii. */
export function filterCatalog(exercises: readonly CatalogExercise[], query: string, group: string | null): CatalogExercise[] {
  const words = foldText(query).split(" ").filter(Boolean);
  return exercises.filter((e) => {
    if (group && e.muscle_group !== group) return false;
    const haystack = foldText(`${e.name} ${e.muscle_label}`);
    return words.every((w) => haystack.includes(w));
  });
}

/** Partie do pigułek filtru: tylko te, które mają ćwiczenia w katalogu, w kolejności z serwera. */
export function filterGroups(catalog: { exercises: readonly CatalogExercise[]; groups: { id: string; label: string }[] }) {
  const used = new Set(catalog.exercises.map((e) => e.muscle_group));
  return catalog.groups.filter((g) => used.has(g.id));
}

const dayName = (d: DraftDay, index: number) => d.title.trim() || `Dzień ${index + 1}`;

/** Co blokuje podgląd planu własnego; `null` = można wysłać (resztę sprawdzi serwer). */
export function manualError(draft: ManualDraft): string | null {
  if (draft.days.length === 0) return "Dodaj co najmniej jeden dzień treningowy.";
  const weekdays = draft.days.map((d) => d.weekday);
  if (new Set(weekdays).size !== weekdays.length) return "Dwa dni treningowe mają ten sam dzień tygodnia.";
  if (!/^\d{4}-\d{2}-\d{2}$/.test(draft.start_date)) return "Wybierz datę startu.";
  for (const [index, d] of draft.days.entries()) {
    if (d.exercises.length === 0) return `„${dayName(d, index)}” nie ma ćwiczeń.`;
    for (const e of d.exercises) {
      const sets = Number(e.sets);
      if (!/^\d+$/.test(e.sets.trim()) || sets < 1 || sets > 10) return `„${e.name}”: liczba serii od 1 do 10.`;
      if (!e.reps.trim()) return `„${e.name}”: wpisz powtórzenia, np. 8-10.`;
    }
  }
  return null;
}

/** Plan własny do `POST /api/training/builder/manual/preview`. */
export function manualPayload(draft: ManualDraft): ManualPlanInput {
  return {
    name: draft.name.trim(),
    weeks: draft.weeks,
    start_date: draft.start_date,
    goal: draft.goal,
    experience: draft.experience,
    days: draft.days.map((d, index) => ({
      title: dayName(d, index),
      weekday: d.weekday,
      exercises: d.exercises.map((e) => ({
        exercise_key: e.exercise_key,
        name: e.exercise_key ? null : e.name,
        muscle_group: e.exercise_key ? null : e.muscle_group,
        sets: Number(e.sets),
        reps: e.reps.trim(),
        rpe: e.rpe.trim() || null,
      })),
    })),
  };
}

/** Prośba o ocenę AI: plan z podglądu (serwer i tak liczy go od nowa), cel, staż i uwagi. */
export function reviewPayload(plan: GeneralPlan, draft: Pick<ManualDraft, "goal" | "experience" | "notes">) {
  return {
    plan,
    goal: draft.goal,
    experience: draft.experience,
    notes: draft.notes.trim().slice(0, NOTES_MAX) || null,
  };
}

export const VERDICTS: Record<PlanReview["verdict"], { label: string; tone: "ok" | "warn" | "risk" }> = {
  solid: { label: "Solidny plan", tone: "ok" },
  needs_tweaks: { label: "Warto dopracować", tone: "warn" },
  risky: { label: "Ryzykowny układ", tone: "risk" },
};
