/**
 * Dziennik dnia po stronie telefonu: daty, posiłki i podgląd przed odpowiedzią serwera.
 *
 * Wartości odżywcze liczy serwer (`backend/app/core/diary.py`). Funkcje liczące tutaj
 * służą wyłącznie do podglądu: żeby wpis dodany bez sieci był od razu widoczny w sumie
 * dnia. Po wysłaniu zapisu ekran pokazuje to, co policzył serwer.
 */

import type {
  CaffeineDay,
  CaffeineDose,
  DiaryDay,
  DiaryEntry,
  Food,
  MacroKey,
  MacroTotals,
  MealSlot,
  Per100,
} from "./api";

export const MACRO_KEYS: MacroKey[] = [
  "kcal",
  "protein_g",
  "fat_g",
  "sat_fat_g",
  "carbs_g",
  "sugars_g",
  "fiber_g",
  "salt_g",
];

/** Napoje (08.12.2026): wpisy liczą się do dnia, a w Diecie są w kafelku „Płyny”. */
export const DRINKS: MealSlot = "drinks";

/** Kolejność jak na serwerze (`MEAL_SLOTS`). Ostatnie są Napoje, do wyboru przy przenoszeniu. */
export const MEAL_SLOTS: { id: MealSlot; label: string }[] = [
  { id: "breakfast", label: "Śniadanie" },
  { id: "second_breakfast", label: "II śniadanie" },
  { id: "lunch", label: "Obiad" },
  { id: "snack", label: "Podwieczorek" },
  { id: "dinner", label: "Kolacja" },
  { id: DRINKS, label: "Napoje" },
];

/**
 * Posiłki dnia w blokach do wyświetlenia (wygląd OLED, 07.12.2026): każdy posiłek z wpisami
 * osobno, a sąsiednie puste razem, w jednej grupie wierszy. Kolejność posiłków zostaje.
 * Napojów tu nie ma: mają własny kafelek pod posiłkami.
 */
export function slotBlocks(entries: DiaryEntry[]): { empty: boolean; slots: MealSlot[] }[] {
  const used = new Set(entries.map((e) => e.meal_slot));
  const blocks: { empty: boolean; slots: MealSlot[] }[] = [];
  for (const { id } of MEAL_SLOTS) {
    if (id === DRINKS) continue;
    const empty = !used.has(id);
    const last = blocks.at(-1);
    if (empty && last?.empty) last.slots.push(id);
    else blocks.push({ empty, slots: [id] });
  }
  return blocks;
}

/** Posiłek podpowiadany przy dodawaniu, według godziny na telefonie. */
export function defaultSlot(hour: number): MealSlot {
  if (hour < 10) return "breakfast";
  if (hour < 12) return "second_breakfast";
  if (hour < 16) return "lunch";
  if (hour < 18) return "snack";
  return "dinner";
}

// ---------- daty ----------

/**
 * Dzień według zegara telefonu. `toISOString()` podaje datę w UTC, więc wpis dodany
 * w Polsce po północy trafiłby do dnia poprzedniego.
 */
export function toIsoDay(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

export function fromIsoDay(iso: string): Date {
  const [year, month, day] = iso.split("-").map(Number);
  return new Date(year, month - 1, day);
}

export function shiftDay(iso: string, days: number): string {
  const date = fromIsoDay(iso);
  date.setDate(date.getDate() + days);
  return toIsoDay(date);
}

/** „Dziś", „Wczoraj", „Jutro" albo np. „pon., 16 lis". */
export function dayLabel(iso: string, today: string): string {
  if (iso === today) return "Dziś";
  if (iso === shiftDay(today, -1)) return "Wczoraj";
  if (iso === shiftDay(today, 1)) return "Jutro";
  return fromIsoDay(iso).toLocaleDateString("pl-PL", {
    weekday: "short",
    day: "numeric",
    month: "short",
  });
}

// ---------- podgląd wartości ----------

/** Wartości dla porcji. Brak danych zostaje brakiem. */
export function portionOf(per100: Per100, amount: number): Per100 {
  return scaleValues(per100, amount / 100);
}

export function scaleValues(values: Per100, ratio: number): Per100 {
  const out = {} as Per100;
  for (const key of MACRO_KEYS) {
    const value = values[key];
    out[key] = value == null ? null : value * ratio;
  }
  return out;
}

/** Suma wpisów. Brak danych liczy się jak zero, tak samo jak na serwerze. */
export function sumValues(entries: { values: Per100 }[]): MacroTotals {
  const totals = {} as MacroTotals;
  for (const key of MACRO_KEYS) {
    totals[key] = entries.reduce((sum, entry) => sum + (entry.values[key] ?? 0), 0);
  }
  return totals;
}

function slotIndex(slot: MealSlot): number {
  return MEAL_SLOTS.findIndex((s) => s.id === slot);
}

// Granice z opinii EFSA podaje serwer; te są tylko dla podglądu dnia, którego nie ma w pamięci.
const PREVIEW_CAFFEINE_LIMITS = { limit_mg: 400, single_mg: 200 };

/**
 * Kofeina dnia w podglądzie (jak `core/caffeine.py`, `caffeine_day`): wpisy z kofeiną
 * i dawki. Godzina wpisu liczy się tylko, gdy dodano go tego samego dnia.
 */
function caffeinePreview(
  date: string,
  entries: DiaryEntry[],
  doses: CaffeineDose[],
  limits: { limit_mg: number; single_mg: number },
): CaffeineDay {
  let total = 0;
  let over = false;
  const times: string[] = [];
  for (const entry of entries) {
    const mg = entry.caffeine_mg;
    if (!mg) continue;
    total += mg;
    over ||= mg > limits.single_mg;
    if (toIsoDay(new Date(entry.created_at)) === date) times.push(entry.created_at);
  }
  for (const dose of doses) {
    total += dose.mg;
    over ||= dose.mg > limits.single_mg;
    times.push(dose.taken_at);
  }
  const last = times.reduce<string | null>(
    (latest, t) => (latest == null || Date.parse(t) > Date.parse(latest) ? t : latest),
    null,
  );
  const sorted = [...doses].sort((a, b) => Date.parse(a.taken_at) - Date.parse(b.taken_at));
  return { ...limits, total_mg: total, last_at: last, over_single: over, doses: sorted };
}

/** Kofeina porcji produktu w mg (podgląd wpisu przed odpowiedzią serwera); brak danych: null. */
export function caffeineOf(food: Pick<Food, "micros">, amount: number): number | null {
  const micro = food.micros.find((m) => m.nutrient_id === "caffeine");
  return micro ? (micro.amount_per_100g * amount) / 100 : null;
}

function buildDay(
  date: string,
  entries: DiaryEntry[],
  previous?: CaffeineDay,
  doses: CaffeineDose[] = previous?.doses ?? [],
): DiaryDay {
  const sorted = [...entries].sort(
    (a, b) =>
      slotIndex(a.meal_slot) - slotIndex(b.meal_slot) || a.created_at.localeCompare(b.created_at),
  );
  const by_slot: DiaryDay["by_slot"] = {};
  for (const { id } of MEAL_SLOTS) {
    const inSlot = sorted.filter((entry) => entry.meal_slot === id);
    if (inSlot.length > 0) by_slot[id] = sumValues(inSlot);
  }
  const fluids_ml = sorted
    .filter((entry) => entry.meal_slot === DRINKS)
    .reduce((sum, entry) => sum + entry.amount, 0);
  const limits = previous
    ? { limit_mg: previous.limit_mg, single_mg: previous.single_mg }
    : PREVIEW_CAFFEINE_LIMITS;
  const caffeine = caffeinePreview(date, sorted, doses, limits);
  return { date, entries: sorted, totals: sumValues(sorted), by_slot, fluids_ml, caffeine };
}

/**
 * Napoje dnia zebrane po nazwie, w kolejności pierwszego wypicia (kafelek Płyny): woda
 * wypita osiem razy to jeden wiersz, a pojedyncze wpisy widać po rozwinięciu.
 */
export function drinkGroups(
  entries: DiaryEntry[],
): { name: string; amount: number; unit: "g" | "ml"; entries: DiaryEntry[] }[] {
  const groups = new Map<string, DiaryEntry[]>();
  for (const entry of entries) {
    if (entry.meal_slot !== DRINKS) continue;
    const key = entry.food_id != null ? `food-${entry.food_id}` : `name-${entry.food_name}`;
    groups.set(key, [...(groups.get(key) ?? []), entry]);
  }
  return [...groups.values()].map((group) => ({
    name: group[0].food_name,
    amount: group.reduce((sum, entry) => sum + entry.amount, 0),
    unit: group.every((entry) => entry.unit === "ml") ? "ml" : "g",
    entries: group,
  }));
}

/** Płyny czytelnie: do litra w ml („750 ml”), od litra w litrach („1,75 l”). */
export function formatFluids(ml: number): string {
  if (ml < 1000) return `${Math.round(ml).toLocaleString("pl-PL")} ml`;
  return `${(ml / 1000).toLocaleString("pl-PL", { maximumFractionDigits: 2 })} l`;
}

export function emptyDay(date: string): DiaryDay {
  return buildDay(date, []);
}

/** Dzień z dodanym albo podmienionym wpisem (ten sam `id` oznacza zmianę). */
export function withEntry(day: DiaryDay, entry: DiaryEntry): DiaryDay {
  return buildDay(
    day.date,
    [...day.entries.filter((e) => e.id !== entry.id), entry],
    day.caffeine,
  );
}

export function withoutEntry(day: DiaryDay, entryId: string): DiaryDay {
  return buildDay(
    day.date,
    day.entries.filter((e) => e.id !== entryId),
    day.caffeine,
  );
}

/** Dzień z dodaną albo zmienioną dawką kofeiny (tabletka, 08.12.2026). */
export function withDose(day: DiaryDay, dose: CaffeineDose): DiaryDay {
  const doses = [...(day.caffeine?.doses ?? []).filter((d) => d.id !== dose.id), dose];
  return buildDay(day.date, day.entries, day.caffeine, doses);
}

export function withoutDose(day: DiaryDay, doseId: string): DiaryDay {
  const doses = (day.caffeine?.doses ?? []).filter((d) => d.id !== doseId);
  return buildDay(day.date, day.entries, day.caffeine, doses);
}

/** Wpis po zmianie ilości: zamrożone wartości są skalowane, jak na serwerze. */
export function withAmount(entry: DiaryEntry, amount: number): DiaryEntry {
  const ratio = amount / entry.amount;
  const caffeine = entry.caffeine_mg == null ? entry.caffeine_mg : entry.caffeine_mg * ratio;
  return { ...entry, amount, values: scaleValues(entry.values, ratio), caffeine_mg: caffeine };
}

/**
 * Ile wpisów nie ma danej wartości (brak danych, nie zero). Suma dnia liczy brak jak zero,
 * więc ekran musi pokazać, że „0 g soli" to w rzeczywistości „nie wiadomo".
 */
export function missingCounts(entries: { values: Per100 }[]): Record<MacroKey, number> {
  const counts = {} as Record<MacroKey, number>;
  for (const key of MACRO_KEYS) {
    counts[key] = entries.filter((entry) => entry.values[key] == null).length;
  }
  return counts;
}
