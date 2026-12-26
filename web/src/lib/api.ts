/** Cienka warstwa nad fetch: ten sam adres co frontend, ciasteczko sesji, czytelne błędy. */

import { reportNetworkFailure } from "./connectivity";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

/** Żądanie nie dotarło do serwera (brak zasięgu, Wi-Fi bez internetu). */
export class NetworkError extends Error {}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  // Plik (np. zdjęcie etykiety) idzie w treści żądania bez opakowania; reszta jako JSON.
  const isFile = body instanceof Blob;
  const contentType = isFile ? body.type || "application/octet-stream" : "application/json";
  let response: Response;
  try {
    response = await fetch(path, {
      method,
      credentials: "same-origin",
      headers: body === undefined ? undefined : { "Content-Type": contentType },
      body: body === undefined ? undefined : isFile ? body : JSON.stringify(body),
    });
  } catch {
    reportNetworkFailure();
    throw new NetworkError("Brak połączenia z serwerem.");
  }
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const data = await response.json();
      if (typeof data?.detail === "string") detail = data.detail;
    } catch {
      /* odpowiedź bez JSON-a: zostaje tekst statusu */
    }
    throw new ApiError(response.status, detail);
  }
  return response.status === 204 ? (undefined as T) : ((await response.json()) as T);
}

export const api = {
  get: <T>(path: string) => request<T>("GET", path),
  post: <T>(path: string, body?: unknown) => request<T>("POST", path, body),
  put: <T>(path: string, body?: unknown) => request<T>("PUT", path, body),
  delete: (path: string) => request<void>("DELETE", path),
};

// ---------- typy odpowiedzi (docelowo generowane z /api/openapi.json) ----------

export type AccountTier = "free" | "pro";

/** Zalogowane konto (etap 8). */
export interface SessionUser {
  id: number;
  email: string;
  /** Imię i nazwisko; brak (także w kopii sprzed 26.12.2026): menu pokazuje e-mail. */
  name?: string | null;
  tier: AccountTier;
  is_admin: boolean;
  /** Czy konto ma własny token Skrótów (samego tokenu serwer nigdy nie zwraca ponownie). */
  has_ingest_token: boolean;
}

export interface Session {
  authenticated: boolean;
  auth_required: boolean;
  /** Brak u niezalogowanego (i w odpowiedzi serwera sprzed etapu 8). */
  user?: SessionUser | null;
}

/** Kod zaproszenia na liście administratora. */
export interface Invite {
  code: string;
  tier: AccountTier;
  note: string | null;
  created_at: string;
  expires_at: string | null;
  used_at: string | null;
  used_by_email: string | null;
}

export type MacroKey =
  | "kcal"
  | "protein_g"
  | "fat_g"
  | "sat_fat_g"
  | "carbs_g"
  | "sugars_g"
  | "fiber_g"
  | "salt_g";

/** Wartości na 100 g lub 100 ml. `null` to brak danych, nie zero. */
export type Per100 = Record<MacroKey, number | null>;

export interface Food {
  id: number;
  barcode: string | null;
  name: string;
  brand: string | null;
  serving_g: number | null;
  unit: "g" | "ml";
  origin: string;
  macro_source: string;
  source_updated_at: string | null;
  verified_at: string | null;
  per_100: Per100;
  micros: { nutrient_id: string; amount_per_100g: number; source: string }[];
  warnings: string[];
  cached: boolean;
  favorite: boolean;
  /** Rekord tabeli USDA, z którego są mikroskładniki (etap 6). */
  fdc_id: number | null;
  fdc_description: string | null;
}

export interface FoodUpdateBody {
  name: string;
  brand: string | null;
  serving_g: number | null;
  unit: "g" | "ml";
  per_100: Per100;
  /** Kofeina w mg na 100 g/ml (08.12.2026). Pominięta: bez zmian; null: usuwa. */
  caffeine_mg?: number | null;
}

/** Własny produkt dla kodu spoza źródeł. `origin`: wpisany ręcznie albo odczytany z etykiety. */
export interface FoodCreateBody extends FoodUpdateBody {
  origin: "user" | "ai_label";
}

/** Szkic ze zdjęcia etykiety. `null` w wartości oznacza „nie odczytano". */
export interface LabelDraft {
  name: string | null;
  brand: string | null;
  serving_g: number | null;
  unit: "g" | "ml" | null;
  per_100: Per100;
  warnings: string[];
}

/** `drinks` to „Napoje” (08.12.2026): w Diecie kafelek „Płyny”, nie zwykły posiłek. */
export type MealSlot =
  | "breakfast"
  | "second_breakfast"
  | "lunch"
  | "snack"
  | "dinner"
  | "drinks";

/** Wpis dziennika. `values` to wartości dla tej porcji, zamrożone w chwili dodania. */
export interface DiaryEntry {
  id: string;
  date: string;
  meal_slot: MealSlot;
  food_id: number | null;
  food_name: string;
  amount: number;
  unit: "g" | "ml";
  values: Per100;
  /** `estimated` = szacunek AI (składnika nie było w bazie); inaczej źródło produktu. */
  macro_source?: string | null;
  source: string;
  ai_run_id?: number | null;
  /** Danie, do którego należy wpis (30.11.2026): w Diecie jedna pozycja. */
  dish_id?: string | null;
  dish_name?: string | null;
  created_at: string;
  /** Kofeina porcji w mg (08.12.2026); brak danych: null albo brak pola. */
  caffeine_mg?: number | null;
}

/** Kofeina poza dziennikiem, np. tabletka przed treningiem (08.12.2026). */
export interface CaffeineDose {
  id: string;
  date: string;
  /** Godzina wzięcia (ISO ze strefą). */
  taken_at: string;
  mg: number;
  name: string;
}

/** Kofeina dnia: suma wpisów z kofeiną i dawek. Granice z opinii EFSA (informacja). */
export interface CaffeineDay {
  total_mg: number;
  limit_mg: number;
  single_mg: number;
  last_at: string | null;
  over_single: boolean;
  doses: CaffeineDose[];
}

/** Cel płynów (`GET /api/diary/fluid-goal/{dzień}`); brak celu w tygodniu startowym. */
export interface FluidGoal {
  goal_ml: number | null;
  body_kg: number | null;
  note: string;
  /** Dodatek na trening tego dnia w ml (0: dzień bez treningu). */
  training_ml?: number;
}

export type MacroTotals = Record<MacroKey, number>;

/** Suplement na dany dzień (`GET /api/supplements/day/{dzień}`, 23.11.2026). */
export interface SupplementItem {
  id: string;
  name: string;
  dose: string | null;
  taken: boolean;
  /** Dni z rzędu do tego dnia (bez dziś, jeśli jeszcze nie wzięty). */
  streak: number;
  /** Ostatnie 7 dni, od najstarszego. */
  last7: boolean[];
  /** Skład jednej dawki w jednostkach słownika (mg albo µg). */
  micros: { nutrient_id: string; amount: number; label_amount?: number }[];
  /** Skład na porcję z etykiety i ile z niej bierzesz (30.11.2026). Brak: skład na dawkę. */
  serving_amount?: number | null;
  taken_amount?: number | null;
  amount_unit?: string | null;
  /** Składniki spoza słownika (kolagen); `amount` w dawce, którą bierzesz. */
  extras?: { name: string; amount: number; label_amount: number; unit: string }[];
  /** Jednorazowy: na liście tylko tego dnia. */
  only_on?: string | null;
}

export interface SupplementDay {
  date: string;
  supplements: SupplementItem[];
  taken_ids: string[];
  yesterday_ids: string[];
  /** Ostatnie jednorazowe, do ponownego dodania. */
  recent_once?: SupplementItem[];
}

/** Przepisana etykieta suplementu: szkic do formularza. */
export interface SupplementLabel {
  name: string | null;
  serving_amount: number | null;
  amount_unit: string | null;
  items: { nutrient_id: string | null; name: string; amount: number; unit: string }[];
}

/** Posiłek z ostatnich dwóch tygodni do skopiowania (`GET /api/diary/recent-meals/{dzień}`). */
export interface RecentMeal {
  date: string;
  meal_slot: MealSlot;
  kcal: number;
  entries: DiaryEntry[];
}

export interface DiaryDay {
  date: string;
  entries: DiaryEntry[];
  totals: MacroTotals;
  by_slot: Partial<Record<MealSlot, MacroTotals>>;
  /** Wypite płyny w ml (08.12.2026). Brak w kopii dnia sprzed tej wersji: wtedy bez napojów. */
  fluids_ml?: number;
  /** Kofeina dnia (08.12.2026). Brak w kopii dnia sprzed tej wersji. */
  caffeine?: CaffeineDay;
}

// ---------- cele dzienne ----------

/** target: cel, min: co najmniej, max: najwyżej. */
export type GoalKind = "target" | "min" | "max";

export interface Targets {
  date: string;
  /** Od kiedy obowiązują; `null`, gdy celów jeszcze nie ustawiono. */
  date_from: string | null;
  /** `null` = bez celu. */
  goals: Per100;
  kinds: Record<MacroKey, GoalKind>;
}

// ---------- wyszukiwanie ----------

export interface OffHit {
  barcode: string;
  name: string;
  brand: string | null;
  kcal: number | null;
  unit: "g" | "ml";
  /** Duża sieć, z której jest produkt (od 12.12.2026; starsze wyniki w pamięci go nie mają). */
  store?: string | null;
}

/** Produkt podstawowy z tabel USDA w wyszukiwarce (polska nazwa nadana przez AI). */
export interface GenericHit {
  fdc_id: number;
  name: string;
  description: string;
  kcal: number; // na 100 g
  protein_g: number | null;
  fat_g: number | null;
  carbs_g: number | null;
}

export interface RecentFood {
  food: Food;
  last_amount: number;
  last_slot: MealSlot;
}

/** Napój do wyboru w kafelku Płyny (`GET /api/foods/drinks`): woda zawsze pierwsza. */
/** Źródło kofeiny w kafelku Kofeina (`GET /api/foods/caffeine-sources`, 09.12.2026). */
export interface CaffeineSource {
  food: Food;
  /** Ilość z ostatniego razu albo typowa porcja. */
  amount: number;
  /** Kofeina w tej ilości, mg. */
  caffeine_mg: number;
}

export interface DrinkOption {
  food: Food;
  /** Ilość z ostatniego razu; woda bez historii: brak. */
  last_amount: number | null;
}

// ---------- zapisane posiłki ----------

export interface MealItem {
  food_id: number;
  food_name: string;
  amount: number;
  unit: "g" | "ml";
  per_100: Per100;
}

export interface Meal {
  id: string;
  name: string;
  items: MealItem[];
  totals: MacroTotals;
  /** Danie: dodaje się jako jedna pozycja (30.11.2026). Brak pola: osobne produkty. */
  as_dish?: boolean;
  favorite?: boolean;
}

export interface HealthTypeSummary {
  type: string;
  count: number;
  last_starts_at: string | null;
  last_value: number | null;
  last_label: string | null;
  unit: string | null;
  source: string | null;
  last_received_at: string | null;
}

// ---------- profil ----------

export type Sex = "male" | "female";
export type Lifestyle = "sitting" | "mixed" | "standing" | "physical";
export type Goal = "lose" | "maintain" | "gain";

export interface Profile {
  sex: Sex;
  birth_date: string;
  height_cm: number;
  weight_kg: number;
  lifestyle: Lifestyle;
  steps_per_day: number;
  strength_sessions_week: number;
  /** Długość jednej sesji w minutach. */
  strength_minutes: number;
  cardio_minutes_week: number;
  goal: Goal;
  pace_kg_week: number;
  /** `null` = domyślne dla celu. */
  protein_g_per_kg: number | null;
  /** Masa ciała z trendu i kroki z Apple Zdrowie zamiast wpisanych (02.12.2026). */
  use_measurements?: boolean;
}

/** Wartości z pomiarów, których użył plan; `null` = za mało pomiarów, liczy się wpisana. */
export interface ProfileMeasured {
  weight_kg: number | null;
  steps_per_day: number | null;
  steps_days: number;
  /** Zapotrzebowanie z wagi i dziennika (02.12.2026); `null` = za mało danych. */
  tdee_kcal?: number | null;
  /** Ile z danych bierze plan: 0–1. */
  tdee_share?: number;
  /** Dni z wagą i pełne dni dziennika w ostatnich 28. */
  weight_days?: number;
  food_days?: number;
}

export interface HealthSteps {
  days: { date: string; steps: number | null }[];
  average: number | null;
  average_days: number;
  min_days: number;
}

/** Wskaźnik regeneracji na dziś rano (06.12.2026, `backend/app/core/recovery.py`). */
export type RecoveryState = "collecting" | "no_data" | "green" | "yellow" | "red";

export interface HealthRecovery {
  state: RecoveryState;
  headline: string;
  signals: {
    key: "sleep" | "hrv" | "resting_hr";
    name: string;
    today: string | null;
    usual: string | null;
    flagged: boolean;
  }[];
  collected: number;
  needed: number;
  /** Ostatnie 7 nocy, od najstarszej; data to poranek po nocy. */
  nights: { date: string; sleep_min: number | null; hrv_ms: number | null; resting_hr: number | null }[];
}

/** Tętno i dane z opaski (26.12.2026, `backend/app/core/vitals.py`). */
export interface HeartPoint {
  /** Minuty od północy. */
  minute: number;
  bpm: number;
}

export interface HeartDay {
  date: string;
  average: number | null;
  low: HeartPoint | null;
  high: HeartPoint | null;
  /** Średnie z 10 minut, tylko tam, gdzie był pomiar. */
  points: HeartPoint[];
  hours: HeartPoint[];
}

export interface VitalsDay {
  date: string;
  heart_avg: number | null;
  heart_high: number | null;
  spo2_avg: number | null;
  spo2_low: number | null;
  energy_kcal: number | null;
}

export interface Vitals {
  /** Ostatnie 7 dni, od najstarszego. */
  days: VitalsDay[];
}

/** Propozycja policzona na serwerze (`backend/app/core/profile.py`). */
export interface Plan {
  age: number;
  bmr: number;
  tdee: number;
  /** Z czego składa się zapotrzebowanie: przemiana, tryb życia, kroki… */
  parts: { key: string; label: string; kcal: number; detail: string }[];
  kcal: number;
  adjustment: number;
  pace_kg_week: number;
  protein_g_per_kg: number;
  goals: Per100;
  notes: string[];
  warnings: string[];
  /** Zapotrzebowanie ze wzoru; `tdee` może je łączyć z danymi z wagi i dziennika. */
  formula_tdee?: number;
}

export interface ProfileResponse {
  profile: Profile | null;
  plan: Plan | null;
  measured?: ProfileMeasured | null;
}

// ---------- AI w diecie (etap 2) ----------

export type Confidence = "low" | "medium" | "high";

export interface DraftItem {
  name: string;
  category: string;
  grams: number;
  grams_low: number;
  grams_high: number;
  confidence: Confidence;
  /** Produkt z bazy dobrany przez serwer; `null` = szacunek modelu. */
  match: Food | null;
  /** Inne produkty z bazy do wyboru. */
  candidates: Food[];
  /** Szacunek modelu na 100 g (kcal, B, T, W; reszta `null`). */
  estimate_per_100: Per100;
  /** Szacunek mikroskładników na 100 g ({id: ilość}). */
  estimate_micros: Record<string, number>;
  values: Per100;
}

export interface MealDraft {
  ai_run_id: number;
  source: "photo" | "text";
  items: DraftItem[];
  notes: string | null;
  warnings: string[];
}

export interface WeightEntry {
  date: string;
  kg: number;
  source: "manual" | "health" | "session";
  /** Średnia z 7 dni; null, gdy wpis jeszcze czeka na wysłanie. */
  trend: number | null;
}

export type StartState =
  | "past"
  | "no_weight"
  | "within"
  | "early"
  | "diet"
  | "fast"
  | "final"
  | "beyond";

export interface WeightStart {
  state: StartState;
  meet_name: string;
  meet_date: string;
  days: number;
  limit_kg: number;
  trend_kg: number | null;
  over_kg: number | null;
  pace_needed: number | null;
  max_pace: number | null;
  projected_kg: number | null;
  warnings_from: string;
  message: string;
  options: string[];
}

export interface Weight {
  entries: WeightEntry[];
  trend_kg: number | null;
  rate_week: number | null;
  start: WeightStart | null;
}

export type MeetField = "food" | "sodium" | "fluids" | "after";

export type MeetTemplateDay = { days_before: number; target_kg: number | null } & Record<
  MeetField,
  string
>;

export interface MeetPlanDay {
  date: string;
  days_before: number;
  target_kg: number | null;
  weight_kg: number | null;
  diff_kg: number | null;
  items: { field: MeetField; label: string; text: string; done: boolean }[];
}

export interface MeetWeek {
  meet_date: string | null;
  threshold_percent: number;
  fields: Record<MeetField, string>;
  template: MeetTemplateDay[];
  days: MeetPlanDay[];
}

export type CoachScope = "day" | "week";
export type CoachArea = "diet" | "training" | "weight" | "health" | "link";
export type CoachKind = "info" | "good" | "warn";

export interface CoachFact {
  key: string;
  area: CoachArea;
  kind: CoachKind;
  text: string;
  /** Dane zdrowotne: do modelu tylko za zgodą. */
  health: boolean;
}

export interface CoachNote {
  headline: string;
  observations: { area: CoachArea; text: string }[];
  next_steps: string[];
  created_at: string;
  /** Fakty zmieniły się od czasu komentarza. */
  stale: boolean;
}

export interface Coach {
  scope: CoachScope;
  date: string;
  facts: CoachFact[];
  note: CoachNote | null;
  share_health: boolean;
}

/** Grupa limitu AI; `limit` równy 0 oznacza funkcję tylko w planie Pro. */
export interface AiLimit {
  key: "diet" | "coach" | "plan";
  label: string;
  used: number;
  limit: number;
  remaining: number;
}

export interface AiUsage {
  month: string;
  runs: number;
  cost_usd: number;
  unpriced_runs: number;
  by_task: {
    task: string;
    runs: number;
    failed: number;
    input_tokens: number;
    output_tokens: number;
    cost_usd: number;
  }[];
  tier: AccountTier;
  limits: AiLimit[];
}

// ---------- mikroskładniki i tydzień (etap 6) ----------

export interface Nutrient {
  id: string;
  name_pl: string;
  unit: string;
  /** `other`: kofeina (08.12.2026), nie liczy się do witamin i minerałów. */
  group: "vitamin" | "mineral" | "other";
  /** Referencyjne spożycie z etykiet UE (RWS); sód: górna granica. */
  rda: number | null;
}

export interface FdcCandidate {
  fdc_id: number;
  description: string;
  data_type: string;
  kcal: number | null;
  micros_count: number;
  score: number;
}

export interface FdcSearch {
  query: string;
  candidates: FdcCandidate[];
  suggested_id: number | null;
}

export interface MicroWeek {
  nutrient_id: string;
  name_pl: string;
  unit: string;
  group: "vitamin" | "mineral";
  rda: number | null;
  /** Średnio na dzień z jedzenia i suplementów. */
  avg_amount: number;
  /** W tym średnio na dzień z odhaczonych suplementów (24.11.2026). */
  supplement_amount: number;
  percent_rda: number | null;
  /** Część kalorii tygodnia z wpisów z danymi z tabel lub etykiet. */
  share_trusted: number;
  share_estimated: number;
  share_missing: number;
}

export interface Week {
  start: string;
  end: string;
  days: { date: string; entries: number; totals: MacroTotals }[];
  logged_days: number;
  average: MacroTotals | null;
  micros: MicroWeek[];
}

// ---------- trening (etap 4) ----------

/** Wpis jednego ćwiczenia sesji (jak w starym pliku planu: jeden na ćwiczenie). */
export interface TrainingEntry {
  kg: number | null;
  reps: number | null;
  rpe: number | null;
  done: boolean;
  ok: "y" | "n" | null;
}

export interface TrainingExercise {
  index: number;
  name: string;
  lift: "S" | "B" | "D" | null;
  kind: "sets" | "single" | "acc" | "att";
  tier: "main" | "var" | "acc";
  sets: number | null;
  reps: string | null;
  percent_tm: number | null;
  rpe: string | null;
  weight_hint: string | null;
  attempt: number | null;
  cue: string | null;
  load: number | null;
  plates: number[] | null;
  entry: TrainingEntry;
  e1rm: number | null;
  last: { kg: number; reps: number | null; rpe: number | null; date: string; gym: string } | null;
  /** Ostatnia zapisana analiza wideo przy tym ćwiczeniu (boje). Brak w starszej kopii. */
  video?: { id: string; summary: string; headline: string; analyzed_at: string } | null;
  /** Rozgrzewka pod ciężar z planu (pierwsze ćwiczenie boju w sesji). Brak w starszej kopii. */
  warmup?: TrainingWarmupStep[] | null;
  /** Partia mięśniowa z pliku planu (etap 7). Brak w starszej kopii i w planie bez partii. */
  muscle_group?: string | null;
  muscle_label?: string | null;
  /** Plan ogólny: podpowiedź na ten trening z ostatniego wyniku (podwójna progresja). */
  progression?: TrainingHint | null;
}

/** Podwójna progresja: dołóż ciężar, dobij powtórzenia, zostań albo zejdź z ciężaru. */
export interface TrainingHint {
  kind: "add" | "reps" | "hold" | "reduce";
  kg: number;
  reps: number;
  text: string;
}

/** Krok rozgrzewki: ciężar, powtórzenia i talerze na stronę (pusty = pusta sztanga). */
export interface TrainingWarmupStep {
  kg: number;
  reps: number;
  plates: number[];
}

export type SessionStatus = "none" | "part" | "done";

export interface TrainingSession {
  key: string;
  code: string;
  title: string;
  date: string;
  minutes: number | null;
  days_before_meet: number | null;
  holiday: string | null;
  note: string | null;
  status: SessionStatus;
  gym: string | null;
  bodyweight: number | null;
  log_note: string | null;
  exercises: TrainingExercise[];
  /** Arkusz podejść (test, zawody). Brak w starszej kopii z pamięci telefonu. */
  sheet?: TrainingSheet | null;
  /** Data z planu, gdy trening przełożono albo przesunął się za przełożonym (08.12.2026). */
  moved_from?: string | null;
  /** Przesunięty, bo przełożono wcześniejszy trening (nie Twoja decyzja). */
  pushed?: boolean;
}

export type Lift = "S" | "B" | "D";

export interface ThirdHint {
  kind: "failed" | "rules" | "need_rpe" | "limit" | "next";
  kg: number | null;
  rpe: number | null;
}

export interface TrainingSheet {
  context: "test" | "meet";
  lifts: {
    lift: Lift;
    max: number;
    from_singles: boolean;
    fallback_phase: number;
    first: number;
    second: number;
    third: [number, number];
    hint: ThirdHint;
  }[];
  best: Record<Lift, number | null>;
  total: number | null;
  gl: number | null;
  bodyweight: number;
}

export interface TrainingWeek {
  index: number;
  n: number;
  key: string;
  block_name: string;
  focus: string | null;
  start: string;
  end: string;
  repeat_of: number | null;
  phase: number;
  tm: Record<"S" | "B" | "D", number>;
  banner: { phase_name: string; suggestions: { lift: "S" | "B" | "D"; kg: number }[] } | null;
  sessions: TrainingSession[];
  gyms: string[];
  /** Różne siłownie: przycisk „Siłownia” w sesji. Brak pola (stara kopia) = jak dotąd. */
  track_gym?: boolean;
}

export interface TrainingWeekSummary {
  index: number;
  n: number;
  key: string;
  block_name: string;
  plate: number | null;
  label: string | null;
  start: string;
  end: string;
  repeat_of: number | null;
  done: number;
  total: number;
  holidays?: string[];
}

export type TrainingMode = "powerlifting" | "general";

export interface TrainingSeason {
  plan_name: string | null;
  /** Etap 7: aktywny plan i jego tryb. Brak w starszej kopii = plan trójbojowy. */
  plan_id?: number | null;
  mode?: TrainingMode;
  headline: string | null;
  countdowns: { days: number; label: string }[];
  position: { week: number; day: number; rest: boolean } | null;
  current_week: number | null;
  weeks: TrainingWeekSummary[];
  /** Opisy części sezonu z pliku planu (np. jesień do testu). */
  groups?: { title: string; text: string; last_week: number | null }[];
}

// Teksty z pliku planu: akapity, listy (z pogrubionym początkiem) i tabele.
export interface NoteBlock {
  type: "p" | "list" | "table";
  text: string | null;
  items: { lead: string | null; text: string }[];
  head: string[];
  rows: string[][];
}

export interface NoteSection {
  title: string | null;
  blocks: NoteBlock[];
}

export interface TrainingMaxes {
  goals_title: string;
  goals_intro: NoteBlock[];
  goals: { label: string; S: number; B: number; D: number; total: number; gl: number; baseline: boolean }[];
  goals_after: NoteSection[];
  tm_intro: NoteBlock[];
  phases: {
    phase: number;
    name: string;
    first_week: number;
    last_week: number;
    start: string;
    total: number;
    lifts: { lift: Lift; value: number; default: number; manual: boolean; suggestion: number | null }[];
  }[];
  points: {
    date: string;
    lift: Lift;
    kg: number;
    rpe: number;
    e1rm: number;
    e1rm_rounded: number;
    kind: "single" | "att";
  }[];
  start_date: string;
  test_date: string | null;
  meet_date: string;
  meet_name: string;
}

export interface AttemptPlan {
  rows: {
    lift: Lift;
    max: number;
    from_singles: boolean;
    fallback_phase: number;
    first: number;
    second: number;
    third: [number, number];
  }[];
  total_first: number;
  total_second: number;
  total_third: [number, number];
  ladders: { lift: Lift; steps: [number, number][]; opener: number }[];
}

export interface StartCard {
  name: string;
  date: string;
  week_index: number | null;
  intro: NoteBlock[];
  after_table: NoteBlock[];
  after_ladder: NoteSection[];
  attempts: AttemptPlan;
}

export interface TrainingStart {
  test: StartCard | null;
  meet: StartCard;
  meet_default: boolean;
  meet_range: [string, string] | null;
  adjustment: string;
  results: {
    label: string;
    S: number | null;
    B: number | null;
    D: number | null;
    total: number | null;
    gl: number | null;
    baseline: boolean;
    empty: boolean;
  }[];
  results_note: NoteBlock[];
}

/** Sprzęt na siłowni: od niego zależą talerze na stronę sztangi. */
export interface TrainingEquipment {
  plates_25: boolean;
  collars: boolean;
  /** Różne siłownie (ustawienie użytkownika, nie planu; 18.12.2026). */
  track_gym: boolean;
  has_plan: boolean;
  plan_name?: string | null;
}

export interface TrainingImportResult {
  plan_name: string;
  weeks: number;
  sessions: number;
  imported_sessions: number;
  skipped: string[];
  plan_id?: number | null;
  /** Nowy plan obok poprzednich (inna nazwa niż wgrane wcześniej). */
  created?: boolean;
}

// ---------- kreator planu (etap 7, krok 2) ----------

export type BuilderGoal = "hypertrophy" | "strength" | "fat_loss" | "general_fitness" | "sport_support";
export type BuilderExperience = "beginner" | "intermediate" | "advanced";
export type BuilderEquipment = "full_gym" | "home_barbell" | "dumbbells_only";
export type BuilderSport = "none" | "endurance" | "combat" | "team_sport" | "other";
export type BuilderInjury = "knees" | "low_back" | "shoulders" | "elbows_wrists";
export type BuilderPriority = "balanced" | "upper" | "lower" | "back" | "chest_arms" | "sbd";
export type BuilderMinutes = 30 | 45 | 60 | 75 | 90;
export type BuilderWeeks = 4 | 6 | 8 | 12;

/** Odpowiedzi kwestionariusza (`POST /api/training/builder/preset/preview`). */
export interface BuilderAnswers {
  goal: BuilderGoal;
  experience: BuilderExperience;
  days_per_week: number;
  /** Dni tygodnia 0–6 (0 = poniedziałek); puste = dobierze serwer. */
  preferred_weekdays: number[] | null;
  session_minutes: BuilderMinutes;
  equipment: BuilderEquipment;
  other_sport: BuilderSport;
  other_sport_sessions: number;
  other_sport_weekdays: number[] | null;
  injuries: BuilderInjury[];
  priority: BuilderPriority;
  weeks: BuilderWeeks;
  start_date: string;
  notes: string | null;
}

/** Ćwiczenie w pliku planu ogólnego (format z dokumentacji 5.8). */
export interface GeneralPlanExercise {
  name: string;
  sets: number;
  reps: string;
  rpe?: string;
  muscle_group?: string;
  tier?: string;
}

export interface GeneralPlan {
  meta: { name: string; mode: "general"; start_date: string; [key: string]: unknown };
  weeks: {
    id: string;
    block?: string;
    note?: string;
    days: { code: string; title: string; minutes: number; day_offset: number; exercises: GeneralPlanExercise[] }[];
  }[];
  [key: string]: unknown;
}

export interface BuilderPreview {
  plan: GeneralPlan;
  summary: {
    name: string;
    split_label: string;
    weeks: number;
    sessions_per_week: number;
    est_minutes: number;
    weekly_sets: { group: string; label: string; sets: number }[];
    adaptations: string[];
  };
  warnings: string[];
  /** Tylko plan z AI (krok 3): uzasadnienie modelu i numer wywołania w liczniku kosztów. */
  rationale?: string;
  ai_run_id?: number;
}

/** Skąd plan z kreatora: gotowy schemat, szkic z AI sprawdzony przez serwer albo plan własny. */
export type BuilderSource = "preset" | "ai" | "manual";

/** Ćwiczenie z katalogu do planu własnego (`GET /api/training/builder/catalog`). */
export interface CatalogExercise {
  key: string;
  name: string;
  muscle_group: string;
  muscle_label: string;
  pattern: string;
  equipment: BuilderEquipment;
  increment_kg: number;
  is_compound: boolean;
  cue: string;
}

export interface BuilderCatalog {
  exercises: CatalogExercise[];
  groups: { id: string; label: string }[];
}

/** Ćwiczenie planu własnego wysyłane do `/manual/preview`: z katalogu albo własne. */
export interface ManualExerciseInput {
  exercise_key: string | null;
  name: string | null;
  muscle_group: string | null;
  sets: number;
  reps: string;
  rpe: string | null;
}

export interface ManualPlanInput {
  name: string;
  weeks: BuilderWeeks;
  start_date: string;
  goal: BuilderGoal;
  experience: BuilderExperience;
  days: { title: string; weekday: number; exercises: ManualExerciseInput[] }[];
}

/** Ocena planu własnego przez AI: komentarz do liczb policzonych przez serwer. */
export interface PlanReview {
  verdict: "solid" | "needs_tweaks" | "risky";
  headline: string;
  strengths: string[];
  suggestions: string[];
  ai_run_id: number;
}

export interface BuilderCommitResult {
  plan_id: number;
  plan_name: string;
  weeks: number;
  sessions: number;
}

/** Plan na liście w przełączniku (etap 7). */
export interface TrainingPlanSummary {
  id: number;
  name: string;
  mode: TrainingMode;
  source: "import" | "preset" | "ai" | "manual";
  is_active: boolean;
  created_at: string;
  weeks: number;
  sessions: number;
  done: number;
  start: string | null;
  end: string | null;
}

/** Postęp w planie: serie na partię w tygodniach i rekordy ćwiczeń (etap 7). */
export interface TrainingProgress {
  current_week: number | null;
  weeks: {
    index: number;
    n: number;
    key: string;
    start: string;
    end: string;
    groups: { group: string; label: string; done: number; planned: number }[];
  }[];
  records: {
    name: string;
    group: string | null;
    label: string | null;
    kg: number;
    reps: number | null;
    date: string;
  }[];
}

/** Technika z wideo (próba, dokumentacja 5.7). Wynik zapisuje się przy ćwiczeniu w sesji. */
export type TechniqueLift = "squat" | "bench" | "deadlift";
export type TechniqueRep = {
  n: number;
  /** Przysiad i ława: dół powtórzenia; martwy: chwila oderwania od podłogi. */
  bottom_s: number;
  pause_s: number;
  depth: number | null;
  /** Przysiad: deep | borderline | high; martwy: locked | borderline | soft. */
  verdict: "deep" | "borderline" | "high" | "locked" | "soft" | null;
  text: string;
  detail: string; // bez numeru i oceny: „biodro …, pauza 0,2 s”
  // Od 09.12.2026 (brak w odpowiedziach starszego serwera).
  start_s?: number;
  end_s?: number;
  drift?: number | null;
  drift_dir?: "forward" | "back" | null;
  hip_start?: number | null;
  back_deg?: number | null;
  hips_first?: boolean | null;
  hip_deg?: number | null;
  knee_deg?: number | null;
};
export type TechniqueAnalysis = {
  lift: TechniqueLift;
  side: string | null;
  frames_total: number;
  frames_used: number;
  reps: TechniqueRep[];
  chart: [number, number][]; // (sekunda, wysokość 0 = dół, 1 = góra)
  pauses: [number, number][];
  warnings: string[];
  summary: string;
  /** Ścieżka sztangi (środek nadgarstków): [s, x, y], x i y od 0 do 1 jak w kadrze. */
  bar_path?: [number, number, number][];
};

/** Zapisana analiza przy ćwiczeniu (`GET /api/technique/results`, 09.12.2026). */
export type TechniqueResult = {
  id: string;
  lift: TechniqueLift;
  session_key: string;
  ex_index: number;
  exercise: string;
  session_code: string;
  session_date: string;
  analyzed_at: string;
  summary: string;
  headline: string;
  change: string | null;
  reps: TechniqueRep[];
  thumb: string | null;
  thumb_n: number | null;
};
