/**
 * Trwała kolejka zapisów offline (dokumentacja 3.6, wymóg twardy z AGENTS.md).
 *
 * 1. Stan TanStack Query jest utrwalany w IndexedDB, więc wstrzymane zapisy przeżywają
 *    ubicie aplikacji przez iOS.
 * 2. Każdy zapis, który może trafić do kolejki, ma `mutationKey` i funkcję zarejestrowaną
 *    tutaj przez `setMutationDefaults`. Po restarcie aplikacji nie istnieje już komponent,
 *    który zapis wywołał, więc funkcja musi być znana globalnie.
 * 3. Po odtworzeniu stanu wywoływane jest `resumeAfterRestore`.
 * 4. Endpointy zapisu są idempotentne (PUT z identyfikatorem nadanym na telefonie).
 */

import {
  type Mutation,
  type Query,
  QueryClient,
  defaultShouldDehydrateQuery,
} from "@tanstack/react-query";
import type { PersistedClient, Persister } from "@tanstack/react-query-persist-client";
import { del, get, set } from "idb-keyval";
import {
  ApiError,
  type CaffeineDose,
  type Coach,
  type CoachScope,
  type DiaryDay,
  type DiaryEntry,
  type Food,
  type FoodCreateBody,
  type FoodUpdateBody,
  type Meal,
  type MeetField,
  type MeetTemplateDay,
  type MeetWeek,
  NetworkError,
  type Per100,
  type Profile,
  type ProfileResponse,
  type RecentFood,
  type SupplementDay,
  type Targets,
  type TechniqueLift,
  type TechniqueRep,
  type TechniqueResult,
  type TrainingEntry,
  type TrainingEquipment,
  type TrainingWeek,
  type Weight,
  api,
} from "./api";
import { emptyDay, withDose, withEntry, withoutDose, withoutEntry } from "./diary";
import { likeYesterday, withSupplement, withTaken } from "./supplements";
import { withCheck, withWeight, withoutWeight } from "./weight";

const IDB_KEY = "barbellos-query-client";
// Zwiększ po zmianie kształtu odpowiedzi API: stara kopia w telefonie zostanie odrzucona
// (razem z kolejką niewysłanych zapisów, więc nie zmieniaj bez potrzeby).
// 3: produkt ma pole `favorite` (etap 1, krok 5).
// 4: profil ma tryb życia, kroki i treningi zamiast jednej „aktywności”.
// 5: wpis dziennika ma źródło wartości i powiązanie z wywołaniem AI (etap 2).
// 6: produkt ma dopasowanie do tabeli USDA (etap 6).
// 7: składniki suplementów w tygodniu (24.11.2026).
// 8: licznik AI ma plan i limity, a sesja informację o tokenie Skrótów (etap 8, krok 4).
const CACHE_VERSION = "8";
// Bez podbicia: `name` konta (26.12.2026) jest opcjonalne, a brak znaczy to samo co `null`.
// Bez podbicia: `fluids_ml` dnia (08.12.2026) jest opcjonalne, a dzień z pamięci sprzed tej
// wersji nie ma napojów, więc brak pola znaczy 0 ml. Tak samo `caffeine` dnia i `caffeine_mg`
// wpisu (08.12.2026): kopia bez nich pokazuje kafelek Kofeina pusty do pierwszego odświeżenia.
// Też `video` ćwiczenia i nowe pola analizy wideo (09.12.2026): brak = brak zapisanej analizy.
// I `warmup` ćwiczenia (09.12.2026): brak = przycisk „Rozgrzewka” pojawi się po odświeżeniu.
const DAY_MS = 1000 * 60 * 60 * 24;
const THIRTY_DAYS_MS = 30 * DAY_MS;
// Czas trzymania nieużywanych danych w pamięci. Przeglądarka liczy opóźnienia na 32 bitach:
// powyżej ok. 24,8 dnia licznik się przepełnia i uruchamia natychmiast. Przy 30 dniach
// zeskanowany produkt znikał z pamięci zaraz po zamknięciu karty i bez sieci nie dało się
// go otworzyć ponownie.
export const GC_TIME_MS = 20 * DAY_MS;

export const persister: Persister = {
  persistClient: (client: PersistedClient) => set(IDB_KEY, client),
  restoreClient: () => get<PersistedClient>(IDB_KEY),
  removeClient: () => del(IDB_KEY),
};

function retryPolicy(failureCount: number, error: unknown): boolean {
  if (error instanceof NetworkError) return true; // czeka w kolejce do powrotu połączenia
  if (error instanceof ApiError && error.status >= 500) return failureCount < 5; // np. zimny start
  if (error instanceof ApiError && error.status === 401) {
    // Sesja wygasła, gdy zapis czekał w kolejce. Nie wolno go zgubić: ekran logowania
    // pojawia się po odświeżeniu „me", a zapis ponawia się do skutku po zalogowaniu.
    void queryClient.invalidateQueries({ queryKey: ["me"] });
    return true;
  }
  return false; // błąd 4xx nie naprawi się sam
}

/**
 * Opcje akcji wymagających sieci (podgląd i zapis planu, plan z AI, import, zmiana planu).
 * Nie idą przez kolejkę, więc nie dziedziczą `retryPolicy`: ponawianie `NetworkError` bez
 * końca zawieszało ekran bez zasięgu, a pięć ponowień `5xx` to ok. 22 s czekania i przy
 * błędzie modelu do sześciu płatnych wywołań AI. Błąd od razu trafia na ekran.
 */
export const ONLINE_MUTATION = { networkMode: "always", retry: false } as const;

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: { gcTime: GC_TIME_MS, staleTime: 30_000, retry: 1 },
    mutations: { retry: retryPolicy, gcTime: GC_TIME_MS },
  },
});

export const persistOptions = {
  persister,
  // Domyślne 24 h skasowałoby kolejkę po dniu bez otwierania aplikacji.
  maxAge: THIRTY_DAYS_MS,
  buster: CACHE_VERSION,
  dehydrateOptions: {
    // Domyślnie utrwalane są tylko zapisy już wstrzymane. Utrwalamy każdy niedokończony,
    // żeby nie zgubić zapisu, który był w trakcie wysyłki w chwili zamknięcia aplikacji.
    shouldDehydrateMutation: (mutation: Mutation) => mutation.state.status === "pending",
    // Dane nieodświeżane od 30 dni nie wracają do pamięci telefonu, żeby kopia nie rosła
    // bez końca (każdy zeskanowany produkt i każdy oglądany dzień to osobny wpis).
    // Sesja („me”) zostaje także po nieudanym odświeżeniu (np. 502 przy zimnym starcie): bez
    // niej następny start offline nie wiedziałby, że ktoś jest zalogowany, i nie pokazał danych.
    shouldDehydrateQuery: (query: Query) =>
      (defaultShouldDehydrateQuery(query) ||
        (query.queryKey[0] === SESSION_KEY[0] && query.state.data !== undefined)) &&
      Date.now() - query.state.dataUpdatedAt < THIRTY_DAYS_MS,
  },
};

/** Wznawia zapisy odtworzone z IndexedDB: wstrzymane oraz przerwane w trakcie wysyłki. */
export async function resumeAfterRestore(): Promise<void> {
  const interrupted = queryClient
    .getMutationCache()
    .getAll()
    .filter((m) => m.state.status === "pending" && !m.state.isPaused);
  await Promise.all(interrupted.map((m) => m.continue().catch(() => undefined)));
  await queryClient.resumePausedMutations();
}

// ---------- rejestr zapisów, które mogą trafić do kolejki ----------

export const mutationKeys = {
  foodUpdate: ["food", "update"] as const,
  foodVerify: ["food", "verify"] as const,
  foodCreate: ["food", "create"] as const,
  foodCustom: ["food", "custom"] as const,
  foodFavorite: ["food", "favorite"] as const,
  diaryPut: ["diary", "put"] as const,
  diaryDelete: ["diary", "delete"] as const,
  // Tabletki z kofeiną (08.12.2026): w kolejce dziennika, bo zmieniają dzień w Diecie.
  caffeinePut: ["diary", "caffeine", "put"] as const,
  caffeineDelete: ["diary", "caffeine", "delete"] as const,
  techniquePut: ["technique", "put"] as const,
  techniqueDelete: ["technique", "delete"] as const,
  targetsPut: ["targets", "put"] as const,
  mealPut: ["meals", "put"] as const,
  mealDelete: ["meals", "delete"] as const,
  mealFavorite: ["meals", "favorite"] as const,
  profilePut: ["profile", "put"] as const,
  supplementPut: ["supplements", "put"] as const,
  supplementDelete: ["supplements", "delete"] as const,
  supplementDay: ["supplements", "day"] as const,
  supplementYesterday: ["supplements", "yesterday"] as const,
  trainingEntry: ["training", "entry"] as const,
  trainingSession: ["training", "session"] as const,
  trainingEquipment: ["training", "equipment"] as const,
  trainingTm: ["training", "tm"] as const,
  trainingMove: ["training", "move"] as const,
  coachSettings: ["coach", "settings"] as const,
  weightPut: ["weight", "put"] as const,
  weightDelete: ["weight", "delete"] as const,
  meetWeekPut: ["meet-week", "put"] as const,
  meetWeekCheck: ["meet-week", "check"] as const,
};

// ---------- produkty ----------

/** Produkt otwarty po kodzie kreskowym (skan, wynik z Open Food Facts). */
export const foodQueryKey = (barcode: string) => ["food", barcode] as const;
/** Produkt otwarty z listy (wyszukiwarka, ostatnie, ulubione), także bez kodu. */
export const foodByIdKey = (id: number) => ["food", "id", id] as const;

/** Listy produktów, które trzeba odświeżyć po zmianie produktu. */
const FOOD_LISTS = [
  ["search"],
  ["recent"],
  ["favorites"],
  ["meals"],
  ["drinks"],
  ["caffeine-sources"],
] as const;

function refreshFoodLists(): void {
  for (const queryKey of FOOD_LISTS) void queryClient.invalidateQueries({ queryKey });
}

/** Zmienia produkt we wszystkich miejscach pamięci, gdzie jest trzymany. */
function updateFood(id: number, barcode: string | null, change: (food: Food) => Food): void {
  const apply = (old: Food | undefined) => old && change(old);
  queryClient.setQueryData<Food>(foodByIdKey(id), apply);
  if (barcode) queryClient.setQueryData<Food>(foodQueryKey(barcode), apply);
}

/** Zapisuje produkt z serwera we wszystkich miejscach pamięci (np. po dopasowaniu USDA). */
export function storeFood(food: Food): void {
  queryClient.setQueryData(foodByIdKey(food.id), food);
  if (food.barcode) queryClient.setQueryData(foodQueryKey(food.barcode), food);
}

export interface FoodUpdateInput {
  id: number;
  barcode: string | null;
  body: FoodUpdateBody;
}

export interface FoodVerifyInput {
  id: number;
  barcode: string | null;
}

queryClient.setMutationDefaults(mutationKeys.foodUpdate, {
  mutationFn: ({ id, body }: FoodUpdateInput) => api.put<Food>(`/api/foods/${id}`, body),
  // Poprawione wartości widać od razu, także bez sieci. Serwer potwierdza je po wysłaniu.
  onMutate: ({ id, barcode, body }: FoodUpdateInput) => {
    updateFood(id, barcode, (old) => ({
      ...old,
      ...body,
      macro_source: "user",
      verified_at: new Date().toISOString(),
      warnings: [],
    }));
  },
  onSuccess: (food: Food) => {
    storeFood(food);
    refreshFoodLists();
  },
  // Serwer odrzucił zapis: wracamy do tego, co naprawdę jest w bazie.
  onError: (_error: Error, { id, barcode }: FoodUpdateInput) => {
    void queryClient.invalidateQueries({ queryKey: foodByIdKey(id) });
    if (barcode) void queryClient.invalidateQueries({ queryKey: foodQueryKey(barcode) });
  },
});

queryClient.setMutationDefaults(mutationKeys.foodVerify, {
  mutationFn: ({ id }: FoodVerifyInput) => api.post<Food>(`/api/foods/${id}/verify`),
  onSuccess: storeFood,
});

export interface FoodCreateInput {
  barcode: string;
  body: FoodCreateBody;
}

// Własny produkt dla kodu, którego nie ma w źródłach. PUT z kodem kreskowym jako kluczem,
// więc zapis ponowiony z kolejki nie tworzy duplikatu. Bez podglądu: produkt dostaje
// identyfikator dopiero na serwerze, a bez niego nie da się go dodać do dnia.
queryClient.setMutationDefaults(mutationKeys.foodCreate, {
  mutationFn: ({ barcode, body }: FoodCreateInput) =>
    api.put<Food>(`/api/foods/barcode/${barcode}`, body),
  onSuccess: (food: Food) => {
    storeFood(food);
    refreshFoodLists();
  },
});

export interface FoodCustomInput {
  /** Identyfikator nadany na telefonie: powtórka z kolejki nie tworzy drugiego produktu. */
  clientId: string;
  body: FoodCreateBody;
}

// Produkt bez kodu kreskowego. Jak wyżej: bez podglądu, bo identyfikator nadaje serwer.
queryClient.setMutationDefaults(mutationKeys.foodCustom, {
  mutationFn: ({ clientId, body }: FoodCustomInput) =>
    api.put<Food>(`/api/foods/custom/${clientId}`, body),
  onSuccess: (food: Food) => {
    storeFood(food);
    refreshFoodLists();
  },
});

export interface FoodFavoriteInput {
  id: number;
  barcode: string | null;
  favorite: boolean;
  /** Produkt z listy: bez sieci od razu pojawia się w ulubionych. */
  food?: Food;
}

/** Gwiazdka na wszystkich listach w pamięci telefonu. */
function previewFavorite({ id, favorite, food }: FoodFavoriteInput): void {
  const mark = (f: Food) => (f.id === id ? { ...f, favorite } : f);
  queryClient.setQueryData<Food[]>(["favorites"], (old) => {
    if (!old) return old;
    const rest = old.filter((f) => f.id !== id);
    return favorite && food ? [{ ...food, favorite: true }, ...rest] : favorite ? old : rest;
  });
  queryClient.setQueryData<RecentFood[]>(["recent"], (old) =>
    old?.map((r) => ({ ...r, food: mark(r.food) })),
  );
  queryClient.setQueriesData<{ foods: Food[] }>({ queryKey: ["search"] }, (old) =>
    old?.foods ? { ...old, foods: old.foods.map(mark) } : old,
  );
}

queryClient.setMutationDefaults(mutationKeys.foodFavorite, {
  mutationFn: ({ id, favorite }: FoodFavoriteInput) =>
    api.put<Food>(`/api/foods/${id}/favorite`, { favorite }),
  // Gwiazdka zmienia się od razu, także bez sieci.
  onMutate: (input: FoodFavoriteInput) => {
    updateFood(input.id, input.barcode, (old) => ({ ...old, favorite: input.favorite }));
    previewFavorite(input);
  },
  onSuccess: storeFood,
  onSettled: () => {
    for (const queryKey of [["favorites"], ["recent"], ["search"]]) {
      void queryClient.invalidateQueries({ queryKey });
    }
  },
});

// ---------- cele dzienne ----------

export const targetsQueryKey = (day: string) => ["targets", day] as const;

export interface TargetsPutInput {
  dateFrom: string;
  goals: Per100;
}

queryClient.setMutationDefaults(mutationKeys.targetsPut, {
  mutationFn: ({ dateFrom, goals }: TargetsPutInput) =>
    api.put<Targets>(`/api/targets/${dateFrom}`, { goals }),
  // Nowe cele widać od razu we wszystkich dniach od `dateFrom`, także bez sieci.
  onMutate: ({ dateFrom, goals }: TargetsPutInput) => {
    for (const [queryKey, old] of queryClient.getQueriesData<Targets>({ queryKey: ["targets"] })) {
      if (old && old.date >= dateFrom) {
        queryClient.setQueryData<Targets>(queryKey, { ...old, date_from: dateFrom, goals });
      }
    }
  },
  onSettled: () => queryClient.invalidateQueries({ queryKey: ["targets"] }),
});

// ---------- zapisane posiłki ----------

export const MEALS_QUERY_KEY = ["meals"] as const;

/** Pełny zestaw: serwer dostaje nazwę i skład, telefon trzyma resztę do podglądu. */
// Zapisy dziennika idą jeden po drugim, w kolejności wykonania. Bez tego usunięcie
// wpisu mogłoby dotrzeć do serwera przed jego dodaniem. Zapis posiłku z wpisów też tu
// jest: musi dotrzeć po wpisach, z których bierze produkty.
const DIARY_SCOPE = { id: "diary" };

export interface MealPutInput {
  /** Podgląd na liście do czasu odpowiedzi serwera (puste `items`: bez podglądu). */
  meal: Meal;
  /**
   * Wpisy dziennika, z których serwer bierze produkty i ilości (22.11.2026). Telefon nie zna
   * numeru produktu, który serwer zakłada dla szacunku AI, więc posiłek wskazuje wpisy.
   */
  entryIds?: string[];
}

export interface MealDeleteInput {
  id: string;
}

queryClient.setMutationDefaults(mutationKeys.mealPut, {
  scope: DIARY_SCOPE,
  mutationFn: ({ meal, entryIds }: MealPutInput) =>
    api.put<void>(
      `/api/meals/${meal.id}`,
      entryIds
        ? { name: meal.name, as_dish: meal.as_dish, entry_ids: entryIds }
        : { name: meal.name, as_dish: meal.as_dish, items: meal.items.map(({ food_id, amount }) => ({ food_id, amount })) },
    ),
  onMutate: ({ meal }: MealPutInput) => {
    if (meal.items.length === 0) return;
    queryClient.setQueryData<Meal[]>(MEALS_QUERY_KEY, (old = []) =>
      [...old.filter((m) => m.id !== meal.id), meal].sort((a, b) => a.name.localeCompare(b.name)),
    );
  },
  onSettled: () => queryClient.invalidateQueries({ queryKey: MEALS_QUERY_KEY }),
});

export interface MealFavoriteInput {
  id: string;
  favorite: boolean;
}

queryClient.setMutationDefaults(mutationKeys.mealFavorite, {
  // Ta sama kolejka co zapis posiłku: gwiazdka nie może dotrzeć przed posiłkiem.
  scope: DIARY_SCOPE,
  mutationFn: ({ id, favorite }: MealFavoriteInput) =>
    api.put<void>(`/api/meals/${id}/favorite`, { favorite }),
  onMutate: ({ id, favorite }: MealFavoriteInput) =>
    queryClient.setQueryData<Meal[]>(MEALS_QUERY_KEY, (old = []) =>
      old.map((m) => (m.id === id ? { ...m, favorite } : m)),
    ),
  onSettled: () => queryClient.invalidateQueries({ queryKey: MEALS_QUERY_KEY }),
});

queryClient.setMutationDefaults(mutationKeys.mealDelete, {
  mutationFn: ({ id }: MealDeleteInput) => api.delete(`/api/meals/${id}`),
  onMutate: ({ id }: MealDeleteInput) =>
    queryClient.setQueryData<Meal[]>(MEALS_QUERY_KEY, (old = []) => old.filter((m) => m.id !== id)),
  onSettled: () => queryClient.invalidateQueries({ queryKey: MEALS_QUERY_KEY }),
});

// ---------- suplementacja (23.11.2026) ----------

export const supplementsQueryKey = (day: string) => ["supplements", day] as const;
const SUPPLEMENT_MUTATIONS = ["supplements"] as const;
// Jedna kolejka: odhaczenie nowego suplementu musi dotrzeć po jego dodaniu.
const SUPPLEMENTS_SCOPE = { id: "supplements" };

export interface SupplementPutInput {
  id: string;
  name: string;
  dose: string | null;
  /** Skład dawki w jednostkach z opakowania; przelicza serwer (np. 2000 IU witaminy D). */
  micros: { nutrient_id: string; amount: number; unit: string }[];
  /** Skład na porcję z etykiety i ile z niej bierzesz (30.11.2026). */
  serving_amount?: number | null;
  taken_amount?: number | null;
  amount_unit?: string | null;
  extras?: { name: string; amount: number; unit: string }[];
  /** Tylko ten dzień; null: na stałe. */
  only_on?: string | null;
}

export interface SupplementDeleteInput {
  id: string;
}

export interface SupplementDayInput {
  date: string;
  takenIds: string[];
}

export interface SupplementYesterdayInput {
  date: string;
}

/** Zmiana wszystkich zapamiętanych dni (lista suplementów jest wspólna). */
function previewSupplementDays(change: (day: SupplementDay) => SupplementDay): void {
  queryClient.setQueriesData<SupplementDay>({ queryKey: ["supplements"] }, (old) =>
    old ? change(old) : old,
  );
}

function previewSupplementDay(date: string, change: (day: SupplementDay) => SupplementDay): void {
  queryClient.setQueryData<SupplementDay>(supplementsQueryKey(date), (old) =>
    old ? change(old) : old,
  );
}

/** Serię dni i tydzień liczy serwer: pobieramy je po ostatnim zapisie z kolejki. */
function refreshSupplementsAfterLastWrite(): void {
  if (queryClient.isMutating({ mutationKey: SUPPLEMENT_MUTATIONS }) <= 1) {
    void queryClient.invalidateQueries({ queryKey: ["supplements"] });
  }
}

queryClient.setMutationDefaults(mutationKeys.supplementPut, {
  scope: SUPPLEMENTS_SCOPE,
  // Pola spoza starej wersji pominięte w zapisie z kolejki nie zmieniają nic na serwerze.
  mutationFn: ({ id, ...body }: SupplementPutInput) => api.put<void>(`/api/supplements/${id}`, body),
  onMutate: (input: SupplementPutInput) =>
    previewSupplementDays((day) => withSupplement(day, input)),
  onSettled: refreshSupplementsAfterLastWrite,
});

queryClient.setMutationDefaults(mutationKeys.supplementDelete, {
  scope: SUPPLEMENTS_SCOPE,
  mutationFn: ({ id }: SupplementDeleteInput) => api.delete(`/api/supplements/${id}`),
  onMutate: ({ id }: SupplementDeleteInput) =>
    previewSupplementDays((day) => ({
      ...day,
      supplements: day.supplements.filter((s) => s.id !== id),
      taken_ids: day.taken_ids.filter((sid) => sid !== id),
      yesterday_ids: day.yesterday_ids.filter((sid) => sid !== id),
    })),
  onSettled: refreshSupplementsAfterLastWrite,
});

queryClient.setMutationDefaults(mutationKeys.supplementDay, {
  scope: SUPPLEMENTS_SCOPE,
  mutationFn: ({ date, takenIds }: SupplementDayInput) =>
    api.put<void>(`/api/supplements/day/${date}`, { taken_ids: takenIds }),
  onMutate: ({ date, takenIds }: SupplementDayInput) =>
    previewSupplementDay(date, (day) => withTaken(day, takenIds)),
  onSettled: refreshSupplementsAfterLastWrite,
});

queryClient.setMutationDefaults(mutationKeys.supplementYesterday, {
  scope: SUPPLEMENTS_SCOPE,
  mutationFn: ({ date }: SupplementYesterdayInput) =>
    api.post<void>(`/api/supplements/day/${date}/as-yesterday`),
  onMutate: ({ date }: SupplementYesterdayInput) =>
    previewSupplementDay(date, (day) => withTaken(day, likeYesterday(day))),
  onSettled: refreshSupplementsAfterLastWrite,
});

// ---------- trening (etap 4) ----------

export const trainingSeasonKey = (today: string) => ["training", "season", today] as const;
export const trainingWeekKey = (index: number) => ["training", "week", index] as const;
// Etap 7: lista planów i postęp aktywnego planu. Przełączenie i archiwum wymagają sieci
// (jak import planu), więc nie mają zapisów w kolejce offline.
export const TRAINING_PLANS_KEY = ["training", "plans"] as const;
export const trainingProgressKey = (today: string) => ["training", "progress", today] as const;
const TRAINING_MUTATIONS = ["training"] as const;
// Jedna kolejka: wpisy jednej sesji docierają w kolejności wpisywania.
const TRAINING_SCOPE = { id: "training" };

export interface TrainingEntryInput {
  /** Indeks tygodnia w sezonie: który widok podglądać do czasu wysłania. */
  week: number;
  session: string;
  index: number;
  entry: TrainingEntry;
}

export interface TrainingSessionInput {
  week: number;
  session: string;
  gym: string | null;
  bodyweight: number | null;
  note: string | null;
}

/** Wpis widać od razu, także bez sieci; status, e1RM i „ostatnio" liczy serwer. */
function previewTrainingWeek(
  week: number,
  session: string,
  change: (s: TrainingWeek["sessions"][number]) => TrainingWeek["sessions"][number],
): void {
  queryClient.setQueryData<TrainingWeek>(trainingWeekKey(week), (old) =>
    old
      ? { ...old, sessions: old.sessions.map((s) => (s.key === session ? change(s) : s)) }
      : old,
  );
}

function refreshTrainingAfterLastWrite(): void {
  if (queryClient.isMutating({ mutationKey: TRAINING_MUTATIONS }) <= 1) {
    void queryClient.invalidateQueries({ queryKey: ["training"] });
    // Cel płynów zależy od treningu dnia: przełożenie i zapis sesji zmieniają dzień treningowy.
    void queryClient.invalidateQueries({ queryKey: ["fluid-goal"] });
  }
}

queryClient.setMutationDefaults(mutationKeys.trainingEntry, {
  scope: TRAINING_SCOPE,
  mutationFn: ({ session, index, entry }: TrainingEntryInput) =>
    api.put<void>(`/api/training/sessions/${session}/entries/${index}`, entry),
  onMutate: ({ week, session, index, entry }: TrainingEntryInput) =>
    previewTrainingWeek(week, session, (s) => ({
      ...s,
      exercises: s.exercises.map((e) => (e.index === index ? { ...e, entry } : e)),
    })),
  onSettled: refreshTrainingAfterLastWrite,
});

queryClient.setMutationDefaults(mutationKeys.trainingSession, {
  scope: TRAINING_SCOPE,
  mutationFn: ({ session, gym, bodyweight, note }: TrainingSessionInput) =>
    api.put<void>(`/api/training/sessions/${session}`, { gym, bodyweight, note }),
  onMutate: ({ week, session, gym, bodyweight, note }: TrainingSessionInput) =>
    previewTrainingWeek(week, session, (s) => ({ ...s, gym, bodyweight, log_note: note })),
  onSettled: refreshTrainingAfterLastWrite,
});

export interface TrainingMoveInput {
  week: number;
  session: string;
  /** Nowy dzień; data z planu cofa przełożenie. */
  date: string;
  /** Data z planu: podgląd wie, czy to przełożenie, czy powrót. */
  planned: string;
}

// Przełożenie treningu (08.12.2026): PUT z kluczem sesji, więc powtórka z kolejki niczego nie
// psuje. Podgląd zmienia tylko datę tej sesji; przesunięcie kolejnych liczy serwer.
queryClient.setMutationDefaults(mutationKeys.trainingMove, {
  scope: TRAINING_SCOPE,
  mutationFn: ({ session, date }: TrainingMoveInput) =>
    api.put<void>(`/api/training/sessions/${session}/date`, { date }),
  onMutate: ({ week, session, date, planned }: TrainingMoveInput) =>
    previewTrainingWeek(week, session, (s) => ({
      ...s,
      date,
      moved_from: date === planned ? null : planned,
      pushed: false,
    })),
  onSettled: refreshTrainingAfterLastWrite,
});

// ---------- zapisane analizy wideo (09.12.2026) ----------

/** Historia analiz (`GET /api/technique/results`). */
export const TECHNIQUE_RESULTS_KEY = ["technique", "results"] as const;
const TECHNIQUE_SCOPE = { id: "technique" };

/** Wynik analizy z miniaturami, przy ćwiczeniu sesji. Liczby są z serwera (`/analyze`). */
export interface TechniquePutInput {
  id: string;
  session_key: string;
  ex_index: number;
  lift: TechniqueLift;
  analyzed_at: string;
  summary: string;
  reps: TechniqueRep[];
  thumbs: Record<number, string>;
  frames_total: number;
  frames_used: number;
}

function refreshTechnique(): void {
  void queryClient.invalidateQueries({ queryKey: ["technique"] });
  // Karta ćwiczenia pokazuje ostatnią zapisaną analizę.
  void queryClient.invalidateQueries({ queryKey: ["training"] });
}

// PUT z UUID z telefonu: powtórka z kolejki niczego nie psuje. Miniatury (kilka kB) czekają
// w kolejce razem z liczbami, gdy zasięg zniknie zaraz po analizie.
queryClient.setMutationDefaults(mutationKeys.techniquePut, {
  scope: TECHNIQUE_SCOPE,
  mutationFn: ({ id, ...body }: TechniquePutInput) =>
    api.put<void>(`/api/technique/results/${id}`, body),
  onSettled: refreshTechnique,
});

queryClient.setMutationDefaults(mutationKeys.techniqueDelete, {
  scope: TECHNIQUE_SCOPE,
  mutationFn: (id: string) => api.delete(`/api/technique/results/${id}`),
  onMutate: (id: string) =>
    queryClient.setQueriesData<TechniqueResult[]>({ queryKey: TECHNIQUE_RESULTS_KEY }, (old) =>
      old?.filter((r) => r.id !== id),
    ),
  onSettled: refreshTechnique,
});

export const TRAINING_MAXES_KEY = ["training", "maxes"] as const;
export const TRAINING_START_KEY = ["training", "start"] as const;
export const TRAINING_RULES_KEY = ["training", "rules"] as const;

export interface TrainingTmInput {
  phase: number;
  /** TM fazy w całości; brak = wartość z planu. */
  values: { S: number | null; B: number | null; D: number | null };
}

// Nowe TM przeliczają ciężary w całym planie: po wysłaniu odświeża się cały trening.
// Nowe pola odpowiedzi (arkusz, święta, opisy sezonu) są opcjonalne, więc starsza kopia
// w telefonie działa dalej i CACHE_VERSION zostaje (podbicie skasowałoby kolejkę zapisów).
queryClient.setMutationDefaults(mutationKeys.trainingTm, {
  scope: TRAINING_SCOPE,
  mutationFn: ({ phase, values }: TrainingTmInput) =>
    api.put<void>(`/api/training/tm/${phase}`, values),
  onSettled: refreshTrainingAfterLastWrite,
});

export const TRAINING_EQUIPMENT_KEY = ["training", "equipment"] as const;

/** Brak pola = bez zmiany na serwerze (stare zapisy w kolejce mają tylko talerze i zaciski). */
export interface TrainingEquipmentInput {
  plates_25?: boolean;
  collars?: boolean;
  track_gym?: boolean;
}

// Talerze i „Ostatnio” przelicza serwer: po wysłaniu odświeżają się tygodnie treningu.
queryClient.setMutationDefaults(mutationKeys.trainingEquipment, {
  scope: TRAINING_SCOPE,
  mutationFn: (body: TrainingEquipmentInput) => api.put<void>("/api/training/equipment", body),
  onMutate: (body: TrainingEquipmentInput) =>
    queryClient.setQueryData<TrainingEquipment>(TRAINING_EQUIPMENT_KEY, (old) =>
      old ? { ...old, ...body } : old,
    ),
  onSettled: refreshTrainingAfterLastWrite,
});

// ---------- profil ----------

export const PROFILE_QUERY_KEY = ["profile"] as const;

export interface ProfilePutInput {
  profile: Profile;
}

// Profil zapisuje się także bez sieci. Plan (kalorie, makro) liczy serwer, więc do czasu
// wysłania ekran pokazuje nowy profil ze starym planem i informację, że plan się przeliczy.
queryClient.setMutationDefaults(mutationKeys.profilePut, {
  mutationFn: ({ profile }: ProfilePutInput) => api.put<ProfileResponse>("/api/profile", profile),
  onMutate: ({ profile }: ProfilePutInput) =>
    queryClient.setQueryData<ProfileResponse>(PROFILE_QUERY_KEY, (old) => ({
      profile,
      plan: old?.plan ?? null,
      measured: profile.use_measurements === false ? null : old?.measured,
    })),
  onSuccess: (response: ProfileResponse) => queryClient.setQueryData(PROFILE_QUERY_KEY, response),
  onError: () => queryClient.invalidateQueries({ queryKey: PROFILE_QUERY_KEY }),
});

// ---------- masa ciała i tydzień startowy ----------

export const WEIGHT_KEY = ["weight"] as const;
export const MEET_WEEK_KEY = ["meet-week"] as const;
// Zmiana i usunięcie tej samej wagi muszą dotrzeć w kolejności.
const WEIGHT_SCOPE = { id: "weight" };
const MEET_WEEK_SCOPE = { id: "meet-week" };

export interface WeightPutInput {
  date: string;
  kg: number;
}

export interface WeightDeleteInput {
  date: string;
}

export interface MeetWeekPutInput {
  threshold_percent: number;
  days: MeetTemplateDay[];
}

export interface MeetWeekCheckInput {
  date: string;
  field: MeetField;
  done: boolean;
}

async function previewWeight(change: (data: Weight) => Weight): Promise<void> {
  // Trwające pobieranie mogłoby nadpisać podgląd starszą odpowiedzią serwera.
  await queryClient.cancelQueries({ queryKey: WEIGHT_KEY });
  queryClient.setQueryData<Weight>(WEIGHT_KEY, (old) => (old ? change(old) : old));
}

async function previewMeetWeek(change: (data: MeetWeek) => MeetWeek): Promise<void> {
  await queryClient.cancelQueries({ queryKey: MEET_WEEK_KEY });
  queryClient.setQueryData<MeetWeek>(MEET_WEEK_KEY, (old) => (old ? change(old) : old));
}

/** Trend i porównania liczy serwer: odświeżenie dopiero po ostatnim zapisie z kolejki. */
function refreshWeightAfterLastWrite(): void {
  const waiting =
    queryClient.isMutating({ mutationKey: WEIGHT_KEY }) +
    queryClient.isMutating({ mutationKey: MEET_WEEK_KEY });
  if (waiting <= 1) {
    for (const key of [WEIGHT_KEY, MEET_WEEK_KEY, ["coach"]]) {
      void queryClient.invalidateQueries({ queryKey: key });
    }
  }
}

queryClient.setMutationDefaults(mutationKeys.weightPut, {
  scope: WEIGHT_SCOPE,
  mutationFn: ({ date, kg }: WeightPutInput) => api.put<void>(`/api/weight/${date}`, { kg }),
  onMutate: ({ date, kg }: WeightPutInput) => previewWeight((data) => withWeight(data, date, kg)),
  onSettled: refreshWeightAfterLastWrite,
});

queryClient.setMutationDefaults(mutationKeys.weightDelete, {
  scope: WEIGHT_SCOPE,
  mutationFn: ({ date }: WeightDeleteInput) => api.delete(`/api/weight/${date}`),
  onMutate: ({ date }: WeightDeleteInput) => previewWeight((data) => withoutWeight(data, date)),
  onSettled: refreshWeightAfterLastWrite,
});

queryClient.setMutationDefaults(mutationKeys.meetWeekPut, {
  scope: MEET_WEEK_SCOPE,
  mutationFn: (body: MeetWeekPutInput) => api.put<void>("/api/meet-week", body),
  // Szablon z datami rozkłada serwer, więc lista dni zmieni się po wysłaniu.
  onMutate: (body: MeetWeekPutInput) =>
    previewMeetWeek((data) => ({
      ...data,
      threshold_percent: body.threshold_percent,
      template: body.days,
    })),
  onSettled: refreshWeightAfterLastWrite,
});

queryClient.setMutationDefaults(mutationKeys.meetWeekCheck, {
  scope: MEET_WEEK_SCOPE,
  mutationFn: ({ date, field, done }: MeetWeekCheckInput) =>
    api.put<void>(`/api/meet-week/checks/${date}/${field}`, { done }),
  onMutate: ({ date, field, done }: MeetWeekCheckInput) =>
    previewMeetWeek((data) => withCheck(data, date, field, done)),
  onSettled: refreshWeightAfterLastWrite,
});

// ---------- Coach ----------

export const coachQueryKey = (scope: CoachScope, date: string) => ["coach", scope, date] as const;

// Początek „coach": zmiana zgody od razu zmienia i ustawienie, i otwarte widoki Coacha.
export const COACH_SETTINGS_KEY = ["coach", "settings"] as const;

export interface CoachSettingsInput {
  share_health: boolean;
}

queryClient.setMutationDefaults(mutationKeys.coachSettings, {
  // Dwie zmiany zgody zrobione bez sieci muszą dotrzeć w kolejności.
  scope: { id: "coach-settings" },
  mutationFn: (body: CoachSettingsInput) => api.put<void>("/api/coach/settings", body),
  onMutate: async (body: CoachSettingsInput) => {
    // Trwające pobieranie mogłoby nadpisać wybór starszą odpowiedzią serwera.
    await queryClient.cancelQueries({ queryKey: ["coach"] });
    queryClient.setQueriesData<Coach>({ queryKey: ["coach"] }, (old) =>
      old ? { ...old, ...body } : old,
    );
  },
  onSettled: () => {
    if (queryClient.isMutating({ mutationKey: mutationKeys.coachSettings }) <= 1) {
      void queryClient.invalidateQueries({ queryKey: ["coach"] });
    }
  },
});

// ---------- dziennik dnia ----------

export const diaryQueryKey = (date: string) => ["diary", date] as const;

/** Napoje do kafelka Płyny (`GET /api/foods/drinks`, 08.12.2026). */
export const DRINKS_QUERY_KEY = ["drinks"] as const;
/** Źródła kofeiny do kafelka Kofeina (`GET /api/foods/caffeine-sources`, 09.12.2026). */
export const CAFFEINE_SOURCES_QUERY_KEY = ["caffeine-sources"] as const;

/** Wspólny początek kluczy zapisów dziennika: do liczenia kolejki i zgłaszania błędów. */
export const DIARY_MUTATIONS = ["diary"] as const;


/** Pełny wpis w stanie po zmianie. Serwer dostaje z niego tylko to, co potrzebne. */
export interface DiaryPutInput {
  entry: DiaryEntry;
  /** Składnik z AI bez produktu w bazie: szacunek modelu na 100 g (tylko przy dodaniu). */
  estimate?: { name: string; per_100: Per100; micros_per_100?: Record<string, number> };
  /** Kopia wpisu z innego dnia lub posiłku: serwer przenosi zamrożone wartości z tego wpisu. */
  copyOf?: string;
}

export interface DiaryDeleteInput {
  id: string;
  date: string;
}

/** Zmiana widoczna od razu, także bez sieci. Sumy z serwera zastąpią podgląd po wysłaniu. */
async function previewDay(date: string, change: (day: DiaryDay) => DiaryDay): Promise<void> {
  // Trwające pobieranie dnia mogłoby nadpisać podgląd starszą odpowiedzią serwera.
  await queryClient.cancelQueries({ queryKey: diaryQueryKey(date) });
  queryClient.setQueryData<DiaryDay>(diaryQueryKey(date), (old) => change(old ?? emptyDay(date)));
}

/**
 * Pobiera dziennik z serwera dopiero po ostatnim zapisie z kolejki. Odświeżenie po każdym
 * zapisie pokazałoby na chwilę dzień bez wpisów, które jeszcze czekają na wysłanie.
 * W trakcie `onSettled` kończący się zapis nadal liczy się jako trwający, stąd 1.
 */
function refreshDiaryAfterLastWrite(): void {
  if (queryClient.isMutating({ mutationKey: DIARY_MUTATIONS }) <= 1) {
    void queryClient.invalidateQueries({ queryKey: ["diary"] });
    // „Ostatnie" bierze się z dziennika: bez tego lista pokazywałaby stan sprzed wpisu.
    void queryClient.invalidateQueries({ queryKey: ["recent"] });
    void queryClient.invalidateQueries({ queryKey: ["recent-meals"] });
    void queryClient.invalidateQueries({ queryKey: DRINKS_QUERY_KEY });
    void queryClient.invalidateQueries({ queryKey: CAFFEINE_SOURCES_QUERY_KEY });
    void queryClient.invalidateQueries({ queryKey: ["diary-month"] });
    void queryClient.invalidateQueries({ queryKey: ["week"] });
    // Szacunek AI zakłada produkt na serwerze: wyszukiwarka ma go znać od razu.
    void queryClient.invalidateQueries({ queryKey: ["search"] });
  }
}

queryClient.setMutationDefaults(mutationKeys.diaryPut, {
  scope: DIARY_SCOPE,
  mutationFn: ({ entry, estimate, copyOf }: DiaryPutInput) =>
    api.put<DiaryEntry>(`/api/diary/entries/${entry.id}`, {
      date: entry.date,
      meal_slot: entry.meal_slot,
      food_id: entry.food_id,
      amount: entry.amount,
      source: entry.source,
      estimate: estimate ?? null,
      copy_of: copyOf ?? null,
      ai_run_id: entry.ai_run_id ?? null,
      // Wpis z pamięci sprzed dań nie ma tych pól: pominięte nie zmieniają dania na serwerze.
      dish_id: entry.dish_id,
      dish_name: entry.dish_name,
    }),
  onMutate: ({ entry }: DiaryPutInput) => previewDay(entry.date, (day) => withEntry(day, entry)),
  onSettled: refreshDiaryAfterLastWrite,
});

queryClient.setMutationDefaults(mutationKeys.diaryDelete, {
  scope: DIARY_SCOPE,
  mutationFn: ({ id }: DiaryDeleteInput) => api.delete(`/api/diary/entries/${id}`),
  onMutate: ({ id, date }: DiaryDeleteInput) => previewDay(date, (day) => withoutEntry(day, id)),
  onSettled: refreshDiaryAfterLastWrite,
});

export interface CaffeineDeleteInput {
  id: string;
  date: string;
}

queryClient.setMutationDefaults(mutationKeys.caffeinePut, {
  scope: DIARY_SCOPE,
  mutationFn: (dose: CaffeineDose) =>
    api.put<CaffeineDose>(`/api/diary/caffeine/${dose.id}`, {
      date: dose.date,
      taken_at: dose.taken_at,
      mg: dose.mg,
      name: dose.name,
    }),
  onMutate: (dose: CaffeineDose) => previewDay(dose.date, (day) => withDose(day, dose)),
  onSettled: refreshDiaryAfterLastWrite,
});

queryClient.setMutationDefaults(mutationKeys.caffeineDelete, {
  scope: DIARY_SCOPE,
  mutationFn: ({ id }: CaffeineDeleteInput) => api.delete(`/api/diary/caffeine/${id}`),
  onMutate: ({ id, date }: CaffeineDeleteInput) => previewDay(date, (day) => withoutDose(day, id)),
  onSettled: refreshDiaryAfterLastWrite,
});

/** Cel płynów dnia (08.12.2026): z masy ciała, liczony na serwerze. */
export const fluidGoalQueryKey = (date: string) => ["fluid-goal", date] as const;

/** Usuwa z pamięci zapisy dziennika odrzucone przez serwer (po pokazaniu błędu). */
export function dismissDiaryErrors(): void {
  const cache = queryClient.getMutationCache();
  for (const mutation of cache.findAll({ mutationKey: DIARY_MUTATIONS, status: "error" })) {
    cache.remove(mutation);
  }
}

// ---------- zmiana aktywnego planu treningowego (etap 7) ----------

/**
 * Zapisy, które serwer przypisuje do aktywnego planu: wpisy, sesje, przełożenia, TM, sprzęt
 * (`training`) i analizy wideo przy ćwiczeniu (`technique`). Zmiana planu czeka, aż dotrą.
 */
export function isPlanWrite(mutationKey: readonly unknown[] | undefined): boolean {
  return mutationKey?.[0] === "training" || mutationKey?.[0] === "technique";
}

export const PLAN_WRITES_FILTER = {
  predicate: (mutation: Mutation) =>
    isPlanWrite(mutation.options.mutationKey),
};

/**
 * Zapisy czekające w kolejce offline (licznik „niewysłane” w nagłówku). Każdy zapis kolejki
 * ma `mutationKey` (zasada 5); wywołania wymagające sieci (szkic posiłku, import planu, plan
 * z AI) go nie mają i trwające kilkanaście sekund nie udają niewysłanych danych.
 */
export const UNSENT_FILTER = {
  status: "pending" as const,
  predicate: (mutation: Mutation) => mutation.options.mutationKey !== undefined,
};

/** Liczba niewysłanych zapisów do aktywnego planu (także wstrzymanych bez sieci). */
export function pendingPlanWrites(client: QueryClient = queryClient): number {
  return client.isMutating(PLAN_WRITES_FILTER);
}

/**
 * Po zmianie, imporcie albo archiwizacji planu: Trening wczytuje się od nowa (indeksy
 * tygodni w pamięci należą do poprzedniego planu), a zakładki, które czytają aktywny plan
 * (Coach, Waga na start, tydzień startowy, cel płynów, historia analiz wideo), odświeżają się.
 */
export async function resetAfterPlanChange(client: QueryClient = queryClient): Promise<void> {
  const dependent = [["coach"], WEIGHT_KEY, MEET_WEEK_KEY, ["fluid-goal"], TECHNIQUE_RESULTS_KEY];
  // Tygodnie najpierw znikają bez ponownego pobrania: reset odświeżyłby otwarty tydzień pod
  // indeksem z poprzedniego planu (w nowym może go nie być). Właściwy tydzień pobierze się
  // po wczytaniu nowego sezonu.
  client.removeQueries({ queryKey: ["training", "week"] });
  await Promise.all([
    client.resetQueries({ queryKey: ["training"] }),
    ...dependent.map((queryKey) => client.invalidateQueries({ queryKey })),
  ]);
}

// ---------- konta (etap 8): wylogowanie i zmiana konta bez przecieku danych ----------

export const SESSION_KEY = ["me"] as const;
/** Id konta, którego dane leżą w pamięci telefonu (IndexedDB i TanStack Query). */
export const ACCOUNT_STORAGE_KEY = "barbellos-account";
/** Konto #1 (`OWNER_ID` w `app/accounts.py`): jedyny użytkownik sprzed etapu 8. */
const OWNER_ID = 1;

type AccountStorage = Pick<Storage, "getItem" | "setItem" | "removeItem">;

interface AccountDeps {
  store?: Pick<Persister, "removeClient">;
  storage?: AccountStorage;
}

/**
 * Usuwa z telefonu wszystko, co należało do konta: dane w pamięci, kolejkę zapisów
 * i kopię w IndexedDB. Następna osoba na tym samym telefonie nie zobaczy ani jednego wpisu.
 */
export async function clearAccountData(
  client: QueryClient = queryClient,
  { store = persister, storage = localStorage }: AccountDeps = {},
): Promise<void> {
  client.getMutationCache().clear();
  client.clear();
  await store.removeClient();
  storage.removeItem(ACCOUNT_STORAGE_KEY);
}

/**
 * Zapamiętuje konto z odpowiedzi „me” albo logowania. Gdy w pamięci są dane INNEGO konta
 * (ktoś zalogował się na tym telefonie bez wylogowania poprzedniej osoby), najpierw je
 * czyści razem z niewysłanymi zapisami: inaczej poszłyby na serwer z sesją nowego konta.
 * Brak zapamiętanego konta znaczy, że dane (jeśli są) pochodzą sprzed etapu 8, czyli należą
 * do właściciela: zostają tylko dla konta #1.
 * Zwraca `true`, gdy dane zostały wyczyszczone (aplikacja powinna się wtedy przeładować).
 */
export async function rememberAccount(
  userId: number,
  client: QueryClient = queryClient,
  deps: AccountDeps = {},
): Promise<boolean> {
  const storage = deps.storage ?? localStorage;
  const previous = storage.getItem(ACCOUNT_STORAGE_KEY);
  const switched = previous === null ? userId !== OWNER_ID : previous !== String(userId);
  if (switched) await clearAccountData(client, deps);
  storage.setItem(ACCOUNT_STORAGE_KEY, String(userId));
  return switched;
}

interface LogoutDeps extends AccountDeps {
  send?: () => Promise<unknown>;
  reload?: () => void;
}

/**
 * Wylogowanie: najpierw serwer usuwa sesję (ciasteczko HttpOnly, JavaScript go nie skasuje),
 * potem telefon usuwa dane konta i przeładowuje aplikację. Przeładowanie zatrzymuje też
 * ponawiane w tle zapisy, których nie da się anulować inaczej. Bez sieci rzuca błąd i niczego
 * nie usuwa: sesja zostałaby na serwerze, a dane pobrałyby się z powrotem.
 */
export async function logoutAndClear(
  client: QueryClient = queryClient,
  {
    send = () => api.post("/api/auth/logout"),
    reload = () => window.location.reload(),
    ...deps
  }: LogoutDeps = {},
): Promise<void> {
  await send();
  await clearAccountData(client, deps);
  reload();
}
