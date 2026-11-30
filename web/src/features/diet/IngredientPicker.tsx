import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { type LocalItem, addedItems, itemFromFood } from "../../lib/aiDraft";
import { type Food, type MealDraft, type RecentFood, api } from "../../lib/api";
import { foodQueryKey, queryClient } from "../../lib/offline";
import { FoodRows, MIN_QUERY, SearchBar, SearchResults } from "./SearchResults";

/**
 * Brakujący składnik szkicu AI (30.11.2026): produkt z wyszukiwarki, ulubionych albo ostatnich,
 * a gdy go nie ma, oszacowanie AI z samej nazwy. Poprawki w szkicu zostają.
 */
export function IngredientPicker({
  onPick,
  onClose,
}: {
  onPick: (items: LocalItem[]) => void;
  onClose: () => void;
}) {
  const [query, setQuery] = useState("");
  const [submitted, setSubmitted] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const favorites = useQuery({
    queryKey: ["favorites"],
    queryFn: () => api.get<Food[]>("/api/foods/favorites"),
  });
  const recent = useQuery({
    queryKey: ["recent"],
    queryFn: () => api.get<RecentFood[]>("/api/foods/recent"),
  });

  async function run(work: () => Promise<LocalItem[]>) {
    setBusy(true);
    setError(null);
    try {
      const items = await work();
      if (items.length === 0) throw new Error("Nie rozpoznano składnika. Wpisz inną nazwę.");
      onPick(items);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setBusy(false);
    }
  }

  const pickBarcode = (barcode: string) =>
    run(async () => [
      itemFromFood(
        await queryClient.fetchQuery({
          queryKey: foodQueryKey(barcode),
          queryFn: () => api.get<Food>(`/api/foods/barcode/${barcode}`),
        }),
      ),
    ]);
  const estimate = (text: string) =>
    run(async () => {
      if (text.length < 3) throw new Error("Wpisz dłuższą nazwę składnika.");
      return addedItems(await api.post<MealDraft>("/api/ai/meal/text", { text }));
    });

  const text = query.trim();
  const favoriteFoods = favorites.data ?? [];
  const shown = new Set(favoriteFoods.map((f) => f.id));
  const recentFoods = (recent.data ?? []).filter((r) => !shown.has(r.food.id)).slice(0, 8);
  return (
    <section className="dish-picker" aria-label="Dodaj składnik">
      <div className="cardhead">
        <h3>Dodaj składnik</h3>
        <button type="button" className="link" onClick={onClose}>
          Zamknij
        </button>
      </div>
      <SearchBar
        query={query}
        onQuery={setQuery}
        onSubmit={() => setSubmitted(text)}
        placeholder="Czego brakuje, np. kurczak"
      />
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {busy ? (
        <p className="muted">Dodaję składnik…</p>
      ) : text.length >= MIN_QUERY ? (
        <SearchResults
          query={text}
          submitted={submitted}
          onOpen={(food) => onPick([itemFromFood(food)])}
          onOpenBarcode={(barcode) => void pickBarcode(barcode)}
          onEstimate={(t) => void estimate(t)}
        />
      ) : (
        <FoodRows
          foods={[
            ...favoriteFoods.map((food) => ({ food })),
            ...recentFoods.map((r) => ({ food: r.food })),
          ]}
          onOpen={(food) => onPick([itemFromFood(food)])}
        />
      )}
    </section>
  );
}
