import { useMutation, useQuery } from "@tanstack/react-query";
import { type ReactNode, useState } from "react";
import {
  type DiaryDay,
  type DiaryEntry,
  type Food,
  type Meal,
  type MealSlot,
  type RecentFood,
  type RecentMeal,
  api,
} from "../../lib/api";
import { WEEKDAYS, monthGrid, monthLabel, monthOf, shiftMonth } from "../../lib/calendar";
import { MEAL_SLOTS, dayLabel, toIsoDay } from "../../lib/diary";
import { copiedEntries, mealEntries } from "../../lib/meals";
import {
  type DiaryDeleteInput,
  type DiaryPutInput,
  MEALS_QUERY_KEY,
  type MealDeleteInput,
  type MealFavoriteInput,
  diaryQueryKey,
  mutationKeys,
} from "../../lib/offline";
import type { EntrySource } from "./AddToDay";
import { FoodCard, type FoodRef } from "./FoodCard";
import { FoodEditForm } from "./FoodEditForm";
import { MealAi } from "./MealAi";
import { Scanner } from "./Scanner";
import { FoodRows, MIN_QUERY, SearchBar, SearchResults } from "./SearchResults";
import { formatKcal } from "./macros";

type View =
  | { kind: "home" }
  | { kind: "scan" }
  | { kind: "card"; target: FoodRef; source: EntrySource; back: "scan" | "home" }
  | { kind: "new" }
  | { kind: "ai"; mode: "photo" | "text"; text?: string }
  | { kind: "copyday" };

/**
 * Dodawanie do posiłku, otwierane przyciskiem „Dodaj" przy posiłku w Diecie:
 * wyszukiwarka, skan kodu, posiłek ze zdjęcia lub opisu (AI), własny produkt,
 * zakładki Ostatnie, Ulubione i Dania. Widoki są stanem, nie adresami (AGENTS.md, zasada 11).
 */
export function AddPage({
  day,
  slot,
  onClose,
}: {
  day: string;
  slot: MealSlot;
  onClose: () => void;
}) {
  const [view, setView] = useState<View>({ kind: "home" });
  // Wpisany tekst zostaje po powrocie z karty produktu do listy.
  const [query, setQuery] = useState("");
  const home = () => setView({ kind: "home" });
  const slotLabel = MEAL_SLOTS.find((s) => s.id === slot)?.label ?? "";
  const today = toIsoDay(new Date());

  let body: ReactNode;
  if (view.kind === "scan") {
    body = (
      <>
        <Scanner
          onDetected={(barcode) =>
            setView({
              kind: "card",
              target: { kind: "barcode", barcode },
              source: "scan",
              back: "scan",
            })
          }
        />
        <button type="button" className="wide" onClick={home}>
          Wróć do wyszukiwania
        </button>
      </>
    );
  } else if (view.kind === "card") {
    const target = view.target;
    body = (
      <FoodCard
        // `key`: kolejny produkt zaczyna od czystej karty (bez „Dodano" z poprzedniego).
        key={target.kind === "barcode" ? target.barcode : `id-${target.food.id}`}
        target={target}
        day={day}
        slot={slot}
        source={view.source}
        onBack={() => setView({ kind: view.back })}
        backLabel={view.back === "scan" ? "Skanuj kolejny" : "Dodaj kolejny"}
        onShowDiary={onClose}
      />
    );
  } else if (view.kind === "ai") {
    body = (
      <MealAi
        mode={view.mode}
        initialText={view.text}
        day={day}
        slot={slot}
        onBack={home}
        onShowDiary={onClose}
      />
    );
  } else if (view.kind === "copyday") {
    body = <CopyFromDay day={day} slot={slot} />;
  } else if (view.kind === "new") {
    body = (
      <FoodEditForm
        food={null}
        barcode={null}
        onDone={home}
        onSaved={(food) =>
          setView({ kind: "card", target: { kind: "food", food }, source: "search", back: "home" })
        }
      />
    );
  } else {
    const open = (food: Food, amount?: number) =>
      setView({ kind: "card", target: { kind: "food", food, amount }, source: "search", back: "home" });
    body = (
      <Home
        day={day}
        slot={slot}
        query={query}
        onQuery={setQuery}
        onOpen={open}
        onOpenBarcode={(barcode) =>
          setView({ kind: "card", target: { kind: "barcode", barcode }, source: "search", back: "home" })
        }
        onScan={() => setView({ kind: "scan" })}
        onAi={(mode, text) => setView({ kind: "ai", mode, text })}
        onNew={() => setView({ kind: "new" })}
        onCopyDay={() => setView({ kind: "copyday" })}
      />
    );
  }

  return (
    <>
      <div className="addhead">
        <button type="button" className="back" onClick={view.kind === "home" ? onClose : home}>
          ‹ {view.kind === "home" ? "Dieta" : "Wróć"}
        </button>
        <h1>
          Dodaj do: {slotLabel}
          {day !== today && <span className="muted"> ({dayLabel(day, today).toLowerCase()})</span>}
        </h1>
      </div>
      {body}
    </>
  );
}

function Home({
  day,
  slot,
  query,
  onQuery,
  onOpen,
  onOpenBarcode,
  onScan,
  onAi,
  onNew,
  onCopyDay,
}: {
  day: string;
  slot: MealSlot;
  query: string;
  onQuery: (query: string) => void;
  onOpen: (food: Food, amount?: number) => void;
  onOpenBarcode: (barcode: string) => void;
  onScan: () => void;
  onAi: (mode: "photo" | "text", text?: string) => void;
  onNew: () => void;
  onCopyDay: () => void;
}) {
  // „Szukaj" na klawiaturze: od razu pyta dużą bazę i chowa klawiaturę, żeby było widać wyniki.
  const [submitted, setSubmitted] = useState<string | null>(null);
  const [tab, setTab] = useState<AddTab>(savedTab);
  const searching = query.trim().length >= MIN_QUERY;

  function choose(next: AddTab) {
    setTab(next);
    try {
      localStorage.setItem(TAB_KEY, next);
    } catch {
      /* tryb prywatny: zakładka po prostu się nie zapamięta */
    }
  }

  return (
    <>
      <SearchBar
        query={query}
        onQuery={onQuery}
        onSubmit={() => setSubmitted(query.trim())}
        placeholder="Szukaj produktu, np. sałata lodowa"
      />

      {searching ? (
        <SearchResults
          query={query.trim()}
          submitted={submitted}
          onOpen={onOpen}
          onOpenBarcode={onOpenBarcode}
          onNew={onNew}
          onEstimate={(text) => onAi("text", text)}
        />
      ) : (
        <>
          <div className="tiles">
            <button type="button" className="tile scan" onClick={onScan}>
              <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round">
                <path d="M4 7V5a1 1 0 0 1 1-1h2M17 4h2a1 1 0 0 1 1 1v2M20 17v2a1 1 0 0 1-1 1h-2M7 20H5a1 1 0 0 1-1-1v-2" />
                <path d="M8 8v8M11 8v8M14 8v8M17 8v8" />
              </svg>
              Skanuj kod
            </button>
            <button type="button" className="tile ai" onClick={() => onAi("photo")}>
              <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round">
                <path d="M4 8h3l2-3h6l2 3h3v11H4z" />
                <circle cx="12" cy="13" r="3.5" />
              </svg>
              <span>
                Zdjęcie posiłku <small>AI</small>
              </span>
            </button>
            <button type="button" className="tile ai" onClick={() => onAi("text")}>
              <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round">
                <path d="M5 19l1-4L16 5l3 3L9 18z" />
                <path d="M14 7l3 3" />
              </svg>
              <span>
                Opisz posiłek <small>AI</small>
              </span>
            </button>
            <button type="button" className="tile own" onClick={onNew}>
              <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round">
                <rect x="4" y="4" width="16" height="16" rx="3" />
                <path d="M12 8v8M8 12h8" />
              </svg>
              Dodaj własny
            </button>
          </div>
          <fieldset className="segmented add-tabs">
            <legend className="visually-hidden">Co pokazać</legend>
            {ADD_TABS.map(({ id, label }) => (
              <label key={id} className={tab === id ? "active" : ""}>
                <input
                  type="radio"
                  name="add-tab"
                  checked={tab === id}
                  onChange={() => choose(id)}
                />
                {label}
              </label>
            ))}
          </fieldset>
          {tab === "recent" && (
            <>
              <button type="button" className="copyday" onClick={onCopyDay}>
                <svg
                  aria-hidden="true"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={2}
                  strokeLinecap="round"
                >
                  <rect x="4" y="5" width="16" height="15" rx="2" />
                  <path d="M4 10h16M9 3v4M15 3v4" />
                </svg>
                Kopiuj posiłek z innego dnia
              </button>
              <RecentMeals day={day} slot={slot} />
              <RecentList onOpen={onOpen} />
            </>
          )}
          {tab === "favorites" && (
            <>
              <MealList day={day} slot={slot} favoritesOnly />
              <FavoriteList onOpen={onOpen} />
            </>
          )}
          {tab === "dishes" && <MealList day={day} slot={slot} />}
        </>
      )}
    </>
  );
}

type AddTab = "recent" | "favorites" | "dishes";
const ADD_TABS: { id: AddTab; label: string }[] = [
  { id: "recent", label: "Ostatnie" },
  { id: "favorites", label: "Ulubione" },
  { id: "dishes", label: "Dania" },
];
const TAB_KEY = "barbellos-add-tab";

/** Ostatnio wybrana zakładka na tym telefonie (wygoda, nie dane). */
function savedTab(): AddTab {
  try {
    const saved = localStorage.getItem(TAB_KEY);
    return ADD_TABS.find((t) => t.id === saved)?.id ?? "recent";
  } catch {
    return "recent";
  }
}

function FavoriteList({ onOpen }: { onOpen: (food: Food) => void }) {
  const favorites = useQuery({
    queryKey: ["favorites"],
    queryFn: () => api.get<Food[]>("/api/foods/favorites"),
  });
  if (favorites.error && !favorites.data) return <p className="error">{favorites.error.message}</p>;
  return (
    <section className="card">
      <h2>Ulubione produkty</h2>
      {favorites.data?.length === 0 && (
        <p className="muted">Stuknij gwiazdkę przy produkcie na liście, a pojawi się tutaj.</p>
      )}
      <FoodRows foods={(favorites.data ?? []).map((food) => ({ food }))} onOpen={onOpen} />
    </section>
  );
}

function RecentList({ onOpen }: { onOpen: (food: Food, amount?: number) => void }) {
  const recent = useQuery({
    queryKey: ["recent"],
    queryFn: () => api.get<RecentFood[]>("/api/foods/recent"),
  });
  return (
    <section className="card">
      <h2>Ostatnie</h2>
      {recent.error ? (
        <p className="error">{recent.error.message}</p>
      ) : recent.data?.length === 0 ? (
        <p className="muted">Tu pojawią się produkty, które dodasz.</p>
      ) : (
        <FoodRows
          foods={(recent.data ?? []).map((r) => ({ food: r.food, amount: r.last_amount }))}
          onOpen={onOpen}
        />
      )}
    </section>
  );
}

// ---------- poprzednie posiłki ----------

/**
 * Posiłki z ostatnich dwóch tygodni: stuknięcie kopiuje cały posiłek do tego, przy którym
 * stuknięto „Dodaj" (22.11.2026: „wczoraj spaghetti, dziś to samo"). Działa bez sieci, jak
 * każdy wpis; wartości przenosi serwer z oryginalnych wpisów.
 */
function RecentMeals({ day, slot }: { day: string; slot: MealSlot }) {
  const [added, setAdded] = useState<{ label: string; ids: string[] } | null>(null);
  const recent = useQuery({
    queryKey: ["recent-meals", day],
    queryFn: () => api.get<RecentMeal[]>(`/api/diary/recent-meals/${day}`),
  });
  const put = useMutation<DiaryEntry, Error, DiaryPutInput>({ mutationKey: mutationKeys.diaryPut });
  const remove = useMutation<void, Error, DiaryDeleteInput>({
    mutationKey: mutationKeys.diaryDelete,
  });
  const today = toIsoDay(new Date());
  // Bez posiłku, do którego właśnie dodajesz: kopiowanie go do siebie nie ma sensu.
  const meals = (recent.data ?? [])
    .filter((m) => !(m.date === day && m.meal_slot === slot))
    .slice(0, 10);
  if (meals.length === 0) return null;

  const label = (meal: RecentMeal) =>
    `${MEAL_SLOTS.find((s) => s.id === meal.meal_slot)?.label}, ${dayLabel(meal.date, today).toLowerCase()}`;

  function copy(meal: RecentMeal) {
    const copies = copiedEntries(meal, day, slot, new Date(), () => crypto.randomUUID());
    for (const input of copies) put.mutate(input);
    setAdded({ label: label(meal), ids: copies.map((c) => c.entry.id) });
  }

  function undo() {
    if (!added) return;
    for (const id of added.ids) remove.mutate({ id, date: day });
    setAdded(null);
  }

  return (
    <section className="card">
      <h2>Poprzednie posiłki</h2>
      {added && (
        <div className="row added">
          <p className="status ok">Skopiowano: {added.label}</p>
          <button type="button" onClick={undo}>
            Cofnij
          </button>
        </div>
      )}
      <ul className="list meals">
        {meals.map((meal) => (
          <li key={`${meal.date}-${meal.meal_slot}`}>
            <button type="button" className="food" onClick={() => copy(meal)}>
              <span className="name">
                {label(meal)}
                <em> · {meal.entries.map((e) => e.food_name).join(", ")}</em>
              </span>
              <span className="kcal">{formatKcal(meal.kcal)} kcal</span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}

// ---------- kopiowanie z wybranego dnia ----------

/**
 * „Kopiuj posiłek z innego dnia" (22.11.2026): mini-kalendarz z kropkami przy dniach
 * z wpisami, potem posiłki wybranego dnia. Stuknięcie kopiuje posiłek do tego, przy którym
 * stuknięto „Dodaj" (te same wpisy z `copy_of` co w „Poprzednich posiłkach").
 */
function CopyFromDay({ day, slot }: { day: string; slot: MealSlot }) {
  const today = toIsoDay(new Date());
  const [month, setMonth] = useState(() => monthOf(day));
  const [picked, setPicked] = useState<string | null>(null);
  const [added, setAdded] = useState<{ label: string; ids: string[] } | null>(null);
  const logged = useQuery({
    queryKey: ["diary-month", month],
    queryFn: () =>
      api.get<{ date: string; entries: number; kcal: number }[]>(`/api/diary/month/${month}`),
  });
  const chosen = useQuery({
    queryKey: diaryQueryKey(picked ?? ""),
    queryFn: () => api.get<DiaryDay>(`/api/diary/${picked}`),
    enabled: picked != null,
  });
  const put = useMutation<DiaryEntry, Error, DiaryPutInput>({ mutationKey: mutationKeys.diaryPut });
  const remove = useMutation<void, Error, DiaryDeleteInput>({
    mutationKey: mutationKeys.diaryDelete,
  });
  const withEntries = new Set((logged.data ?? []).map((d) => d.date));
  const slotLabel = (id: MealSlot) => MEAL_SLOTS.find((s) => s.id === id)?.label ?? id;

  function copy(meal: RecentMeal) {
    const copies = copiedEntries(meal, day, slot, new Date(), () => crypto.randomUUID());
    for (const input of copies) put.mutate(input);
    const label = `${slotLabel(meal.meal_slot)}, ${dayLabel(meal.date, today).toLowerCase()}`;
    setAdded({ label, ids: copies.map((c) => c.entry.id) });
  }

  function undo() {
    if (!added) return;
    for (const id of added.ids) remove.mutate({ id, date: day });
    setAdded(null);
  }

  const data = chosen.data;
  const meals: RecentMeal[] =
    data && picked
      ? MEAL_SLOTS.flatMap(({ id }) => {
          const entries = data.entries.filter((e) => e.meal_slot === id);
          const totals = data.by_slot[id];
          // Bez posiłku, do którego właśnie dodajesz: kopiowanie go do siebie nie ma sensu.
          if (!entries.length || !totals || (picked === day && id === slot)) return [];
          return [{ date: picked, meal_slot: id, kcal: totals.kcal, entries }];
        })
      : [];

  return (
    <>
      <section className="card">
        <div className="calhead">
          <button
            type="button"
            aria-label="Poprzedni miesiąc"
            onClick={() => setMonth(shiftMonth(month, -1))}
          >
            ‹
          </button>
          <h2>{monthLabel(month)}</h2>
          <button
            type="button"
            aria-label="Następny miesiąc"
            onClick={() => setMonth(shiftMonth(month, 1))}
          >
            ›
          </button>
        </div>
        <div className="calendar">
          {WEEKDAYS.map((name) => (
            <span key={name} className="weekday" aria-hidden="true">
              {name}
            </span>
          ))}
          {monthGrid(month)
            .flat()
            .map((cell, index) =>
              cell == null ? (
                <span key={`pusty-${index}`} />
              ) : (
                <button
                  key={cell}
                  type="button"
                  className={[
                    withEntries.has(cell) ? "has" : "",
                    cell === picked ? "picked" : "",
                    cell === today ? "today" : "",
                  ]
                    .join(" ")
                    .trim()}
                  disabled={!withEntries.has(cell)}
                  aria-pressed={cell === picked}
                  aria-label={`${dayLabel(cell, today)}${withEntries.has(cell) ? "" : ", bez wpisów"}`}
                  onClick={() => {
                    setPicked(cell);
                    setAdded(null);
                  }}
                >
                  {Number(cell.slice(8))}
                </button>
              ),
            )}
        </div>
        {logged.data?.length === 0 && (
          <p className="muted">W tym miesiącu nie ma wpisów. Zobacz poprzedni miesiąc.</p>
        )}
      </section>

      {picked && (
        <section className="card">
          <h2>{dayLabel(picked, today)}: co skopiować?</h2>
          {added && (
            <div className="row added">
              <p className="status ok">Skopiowano: {added.label}</p>
              <button type="button" onClick={undo}>
                Cofnij
              </button>
            </div>
          )}
          {chosen.isPending ? (
            <p className="muted">Wczytuję dzień…</p>
          ) : chosen.error ? (
            <p className="error">{chosen.error.message}</p>
          ) : (
            <ul className="list meals">
              {meals.map((meal) => (
                <li key={meal.meal_slot}>
                  <button type="button" className="food" onClick={() => copy(meal)}>
                    <span className="name">
                      {slotLabel(meal.meal_slot)}
                      <em> · {meal.entries.map((e) => e.food_name).join(", ")}</em>
                    </span>
                    <span className="kcal">{formatKcal(meal.kcal)} kcal</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </>
  );
}

// ---------- zapisane posiłki ----------

/**
 * Zapisane dania i zestawy trafiają do posiłku, przy którym stuknięto „Dodaj": danie jako
 * jedna pozycja, zestaw jako osobne produkty (30.11.2026).
 */
function MealList({
  day,
  slot,
  favoritesOnly = false,
}: {
  day: string;
  slot: MealSlot;
  favoritesOnly?: boolean;
}) {
  const [added, setAdded] = useState<{ meal: Meal; entries: DiaryEntry[] } | null>(null);
  const meals = useQuery({
    queryKey: MEALS_QUERY_KEY,
    queryFn: () => api.get<Meal[]>("/api/meals"),
  });
  // Funkcje zapisu są w rejestrze lib/offline.ts: dodanie posiłku działa bez sieci.
  const put = useMutation<DiaryEntry, Error, DiaryPutInput>({ mutationKey: mutationKeys.diaryPut });
  const remove = useMutation<void, Error, DiaryDeleteInput>({
    mutationKey: mutationKeys.diaryDelete,
  });
  const removeMeal = useMutation<void, Error, MealDeleteInput>({
    mutationKey: mutationKeys.mealDelete,
  });
  const star = useMutation<void, Error, MealFavoriteInput>({
    mutationKey: mutationKeys.mealFavorite,
  });

  function add(meal: Meal) {
    const entries = mealEntries(meal, day, slot, new Date(), () => crypto.randomUUID());
    for (const entry of entries) put.mutate({ entry });
    setAdded({ meal, entries });
  }

  function undo() {
    if (!added) return;
    for (const entry of added.entries) remove.mutate({ id: entry.id, date: entry.date });
    setAdded(null);
  }

  function forget(meal: Meal) {
    if (window.confirm(`Usunąć zapisane „${meal.name}"? Wpisy w Diecie się nie zmienią.`)) {
      removeMeal.mutate({ id: meal.id });
    }
  }

  const shown = (meals.data ?? []).filter((meal) => !favoritesOnly || meal.favorite);
  // W ulubionych pusta karta dań tylko zajmowałaby miejsce nad produktami.
  if (favoritesOnly && shown.length === 0) return null;

  return (
    <section className="card">
      <h2>{favoritesOnly ? "Ulubione dania" : "Zapisane dania i zestawy"}</h2>
      {meals.data && shown.length === 0 && (
        <p className="muted">
          Nie masz jeszcze dań. W Diecie przy posiłku stuknij „Zapisz jako danie" albo zapisz
          składniki z AI jako jedno danie.
        </p>
      )}
      {added && (
        <div className="row added">
          <p className="status ok">
            Dodano „{added.meal.name}"
            {added.meal.as_dish ? " jako jedną pozycję" : ` (pozycje: ${added.entries.length})`}
          </p>
          <button type="button" onClick={undo}>
            Cofnij
          </button>
        </div>
      )}
      {meals.error ? (
        <p className="error">{meals.error.message}</p>
      ) : (
        <ul className="list meals">
          {shown.map((meal) => (
            <li key={meal.id}>
              <button type="button" className="food" onClick={() => add(meal)}>
                <span className="name">
                  {meal.name}
                  <em>
                    {" "}
                    · {meal.as_dish ? "" : "osobno: "}
                    {meal.items.map((item) => item.food_name).join(", ")}
                  </em>
                </span>
                <span className="kcal">{formatKcal(meal.totals.kcal)} kcal</span>
              </button>
              <button
                type="button"
                className={meal.favorite ? "star on" : "star"}
                aria-pressed={Boolean(meal.favorite)}
                aria-label={`${meal.favorite ? "Usuń z ulubionych" : "Dodaj do ulubionych"}: ${meal.name}`}
                onClick={() => star.mutate({ id: meal.id, favorite: !meal.favorite })}
              >
                {meal.favorite ? "★" : "☆"}
              </button>
              <button
                type="button"
                className="forget"
                aria-label={`Usuń zapisane: ${meal.name}`}
                onClick={() => forget(meal)}
              >
                ✕
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
