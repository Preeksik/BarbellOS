import { useMutation, useQuery } from "@tanstack/react-query";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { type Food, type GenericHit, type OffHit, api } from "../../lib/api";
import { formatDecimal } from "../../lib/number";
import { type FoodFavoriteInput, mutationKeys } from "../../lib/offline";
import { formatKcal } from "./macros";

export const MIN_QUERY = 2; // jak na serwerze (`core/search.py`)
const TYPING_PAUSE_MS = 250;
// Duża baza produktów pozwala na kilka wyszukiwań na minutę (limit na serwerze), więc
// pytamy ją dopiero po dłuższej pauzie w pisaniu albo od razu po „Szukaj" na klawiaturze.
const WIDE_QUERY = 3;
const WIDE_PAUSE_MS = 900;

/** Pole wyszukiwania; „Szukaj" na klawiaturze od razu pyta dużą bazę i chowa klawiaturę. */
export function SearchBar({
  query,
  onQuery,
  onSubmit,
  placeholder,
}: {
  query: string;
  onQuery: (query: string) => void;
  onSubmit: () => void;
  placeholder: string;
}) {
  const input = useRef<HTMLInputElement>(null);
  function submit(event: FormEvent) {
    event.preventDefault();
    onSubmit();
    input.current?.blur();
  }
  return (
    <form className="searchbar" role="search" onSubmit={submit}>
      <svg
        aria-hidden="true"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth={2}
        strokeLinecap="round"
      >
        <circle cx="11" cy="11" r="7" />
        <path d="M20 20l-3.5-3.5" />
      </svg>
      <input
        ref={input}
        type="search"
        enterKeyHint="search"
        placeholder={placeholder}
        aria-label="Szukaj produktu"
        value={query}
        onChange={(e) => onQuery(e.target.value)}
      />
    </form>
  );
}

function useDebounced<T>(value: T, delayMs: number): T {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), delayMs);
    return () => clearTimeout(timer);
  }, [value, delayMs]);
  return settled;
}

/** Jedna lista: najpierw Twoje produkty, potem duża baza. Skąd są dane, nie ma znaczenia. */
export function SearchResults({
  query,
  submitted,
  onOpen,
  onOpenBarcode,
  onNew,
  onEstimate,
}: {
  query: string;
  submitted: string | null;
  onOpen: (food: Food) => void;
  onOpenBarcode: (barcode: string) => void;
  /** Bez niego nie ma „Dodaj własny produkt” (wybór składnika szkicu AI). */
  onNew?: () => void;
  onEstimate: (text: string) => void;
}) {
  const settled = useDebounced(query, TYPING_PAUSE_MS);
  const paused = useDebounced(query, WIDE_PAUSE_MS);
  const wide = submitted === query ? query : paused === query ? paused : null;
  const own = useQuery({
    queryKey: ["search", settled],
    queryFn: () =>
      api.get<{ foods: Food[] }>(`/api/foods/search?q=${encodeURIComponent(settled)}`),
    enabled: settled.length >= MIN_QUERY,
    placeholderData: (previous) => previous,
  });
  const big = useQuery({
    queryKey: ["search-off", wide],
    queryFn: () => api.get<OffHit[]>(`/api/foods/search/off?q=${encodeURIComponent(wide!)}`),
    enabled: wide != null && wide.length >= WIDE_QUERY,
    retry: false,
    staleTime: Number.POSITIVE_INFINITY,
    // W trakcie pisania zostają poprzednie wyniki, zamiast znikać do następnej pauzy.
    placeholderData: (previous) => previous,
  });
  // Produkty podstawowe (warzywa, mięso, kasze) z tabel: tłumaczy je serwer, więc też po pauzie.
  const basic = useQuery({
    queryKey: ["search-generic", wide],
    queryFn: () =>
      api.get<GenericHit[]>(`/api/foods/search/generic?q=${encodeURIComponent(wide!)}`),
    enabled: wide != null && wide.length >= WIDE_QUERY,
    retry: false,
    staleTime: Number.POSITIVE_INFINITY,
    placeholderData: (previous) => previous,
  });
  const [opening, setOpening] = useState<number | null>(null);
  const [openError, setOpenError] = useState<string | null>(null);
  const foods = own.data?.foods ?? [];
  const known = new Set(foods.map((food) => food.barcode).filter(Boolean));
  const knownBasic = new Set(foods.filter((f) => !f.barcode).map((f) => f.fdc_id));
  const hits = (big.data ?? []).filter((hit) => !known.has(hit.barcode));
  // Produkty podstawowe z tabel: przy wynikach z polskich sklepów najwyżej 3, żeby nie
  // spychały marek w dół (24.11.2026); bez nich (np. „sałata lodowa") wszystkie.
  const basics = (basic.data ?? [])
    .filter((hit) => !knownBasic.has(hit.fdc_id))
    .slice(0, (big.data ?? []).length > 0 ? 3 : undefined);
  const waitingForBig =
    big.isFetching || basic.isFetching || (wide == null && query.length >= WIDE_QUERY);
  const nothing =
    foods.length === 0 && hits.length === 0 && basics.length === 0 && !own.isPending && !waitingForBig;

  // Wybrany produkt podstawowy zapisuje się w bazie (z witaminami) i otwiera jak każdy inny.
  async function openBasic(hit: GenericHit) {
    setOpening(hit.fdc_id);
    setOpenError(null);
    try {
      onOpen(await api.put<Food>(`/api/foods/generic/${hit.fdc_id}`, { name: hit.name }));
    } catch (err) {
      setOpenError(err instanceof Error ? err.message : String(err));
    } finally {
      setOpening(null);
    }
  }

  return (
    <section className="card">
      {own.error && <p className="error">{own.error.message}</p>}
      {(foods.length > 0 || hits.length > 0 || basics.length > 0) && (
        <ul className="list foods">
          {foods.map((food) => (
            <li key={`own-${food.id}`}>
              <FoodRow food={food} onOpen={() => onOpen(food)} />
            </li>
          ))}
          {basics.map((hit) => (
            <li key={`basic-${hit.fdc_id}`}>
              <button
                type="button"
                className="food"
                disabled={opening != null}
                onClick={() => openBasic(hit)}
              >
                <span className="name">{hit.name}</span>
                <span className="kcal">
                  {opening === hit.fdc_id ? "otwieram…" : `${formatKcal(hit.kcal)} kcal/100 g`}
                </span>
              </button>
            </li>
          ))}
          {hits.map((hit) => (
            <li key={hit.barcode}>
              <button type="button" className="food" onClick={() => onOpenBarcode(hit.barcode)}>
                <span className="name">
                  {hit.name}
                  {hit.brand && <em> · {hit.brand}</em>}
                  {hit.store && <span className="store">{hit.store}</span>}
                </span>
                <span className="kcal">
                  {hit.kcal == null ? "–" : formatKcal(hit.kcal)} kcal/100 {hit.unit}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
      {openError && <p className="error">{openError}</p>}
      {waitingForBig && <p className="muted">Szukam w bazie produktów…</p>}
      {big.error && (
        <div className="row added">
          <p className="muted">{big.error.message}</p>
          <button type="button" onClick={() => big.refetch()}>
            Szukaj ponownie
          </button>
        </div>
      )}
      {nothing && !big.error && (
        <p className="muted">Nic nie znaleziono dla „{query}". Spróbuj innej nazwy albo:</p>
      )}
      {/* Warzywa na wagę i dania domowe rzadko są w bazie produktów: AI je oszacuje. */}
      {!own.isPending && !waitingForBig && (
        <button type="button" className="estimate" onClick={() => onEstimate(query)}>
          <span>
            Oszacuj „{query}" <small>AI</small>
          </span>
          <span className="muted">kalorie, makro i witaminy na podstawie nazwy</span>
        </button>
      )}
      {onNew && nothing && !big.error && (
        <button type="button" onClick={onNew}>
          Dodaj własny produkt
        </button>
      )}
    </section>
  );
}

// ---------- listy produktów ----------

/** Produkt na liście; gwiazdka obok dodaje do ulubionych bez otwierania karty (30.11.2026). */
function FoodRow({ food, amount, onOpen }: { food: Food; amount?: number; onOpen: () => void }) {
  return (
    <>
      <button type="button" className="food" onClick={onOpen}>
        <span className="name">
          {food.name}
          {food.brand && <em> · {food.brand}</em>}
        </span>
        <span className="kcal">
          {amount != null
            ? `${formatDecimal(amount)} ${food.unit}`
            : `${food.per_100.kcal == null ? "–" : formatKcal(food.per_100.kcal)} kcal/100 ${food.unit}`}
        </span>
      </button>
      <FoodStar food={food} />
    </>
  );
}

function FoodStar({ food }: { food: Food }) {
  const favorite = useMutation<Food, Error, FoodFavoriteInput>({
    mutationKey: mutationKeys.foodFavorite,
  });
  return (
    <button
      type="button"
      className={food.favorite ? "star on" : "star"}
      aria-pressed={food.favorite}
      aria-label={`${food.favorite ? "Usuń z ulubionych" : "Dodaj do ulubionych"}: ${food.name}`}
      onClick={() =>
        favorite.mutate({ id: food.id, barcode: food.barcode, favorite: !food.favorite, food })
      }
    >
      {food.favorite ? "★" : "☆"}
    </button>
  );
}

export function FoodRows({
  foods,
  onOpen,
}: {
  foods: { food: Food; amount?: number }[];
  onOpen: (food: Food, amount?: number) => void;
}) {
  return (
    <ul className="list foods">
      {foods.map(({ food, amount }) => (
        <li key={food.id}>
          <FoodRow food={food} amount={amount} onOpen={() => onOpen(food, amount)} />
        </li>
      ))}
    </ul>
  );
}
