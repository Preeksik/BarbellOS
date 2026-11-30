import { useMutation } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import type { DiaryEntry } from "../../lib/api";
import { joinDish } from "../../lib/dishes";
import { mealFromEntries } from "../../lib/meals";
import { formatDecimal } from "../../lib/number";
import { type DiaryPutInput, type MealPutInput, mutationKeys } from "../../lib/offline";
import { formatKcal } from "./macros";

/**
 * Zapis wpisów jako posiłku do dodawania jednym stuknięciem, z wyborem produktów
 * (22.11.2026: np. spaghetti bez zjedzonych przy okazji żelków). Od 30.11.2026 posiłek może
 * być daniem: w Diecie jedną pozycją. Używany w Diecie przy posiłku i po dodaniu szacunku AI.
 * Posiłek wskazuje wpisy, a produkty bierze z nich serwer, więc działa także dla szacunków
 * AI, których produktu telefon jeszcze nie zna.
 */
export function SaveMealForm({
  defaultName,
  entries,
  onDone,
}: {
  defaultName: string;
  entries: DiaryEntry[];
  /** Nazwa zapisanego posiłku albo null po „Anuluj". */
  onDone: (savedName: string | null) => void;
}) {
  const [name, setName] = useState(defaultName);
  const [chosen, setChosen] = useState<Set<string>>(() => new Set(entries.map((e) => e.id)));
  const [asDish, setAsDish] = useState(entries.length > 1);
  const [joinNow, setJoinNow] = useState(true);
  const save = useMutation<void, Error, MealPutInput>({ mutationKey: mutationKeys.mealPut });
  const put = useMutation<DiaryEntry, Error, DiaryPutInput>({ mutationKey: mutationKeys.diaryPut });
  const selected = entries.filter((entry) => chosen.has(entry.id));
  const canJoin = asDish && selected.length > 1;

  function toggle(id: string) {
    const next = new Set(chosen);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setChosen(next);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!name.trim() || selected.length === 0) return;
    if (canJoin && joinNow) {
      for (const entry of joinDish(selected, crypto.randomUUID(), name.trim())) put.mutate({ entry });
    }
    const meal = mealFromEntries(crypto.randomUUID(), name, selected, asDish);
    save.mutate({ meal, entryIds: selected.map((entry) => entry.id) });
    onDone(meal.name);
  }

  return (
    <form className="savemeal" onSubmit={submit}>
      <label>
        Nazwa
        <input value={name} maxLength={120} onChange={(e) => setName(e.target.value)} />
      </label>
      <DishChoice value={asDish} onChange={setAsDish} />
      {entries.length > 1 && (
        <fieldset className="pick">
          <legend>Co wchodzi w skład</legend>
          {entries.map((entry) => (
            <label key={entry.id} className={chosen.has(entry.id) ? "pickrow on" : "pickrow"}>
              <input
                type="checkbox"
                checked={chosen.has(entry.id)}
                onChange={() => toggle(entry.id)}
              />
              <span className="name">
                {entry.food_name}
                <span className="muted">
                  {" "}
                  {formatDecimal(entry.amount)} {entry.unit}
                </span>
              </span>
              <span className="muted">
                {entry.values.kcal == null ? "–" : formatKcal(entry.values.kcal)} kcal
              </span>
            </label>
          ))}
        </fieldset>
      )}
      {canJoin && (
        <label className="dish-check">
          <input type="checkbox" checked={joinNow} onChange={(e) => setJoinNow(e.target.checked)} />
          Połącz też te produkty w tym dniu
        </label>
      )}
      <div className="row">
        <button type="submit" className="primary" disabled={!name.trim() || selected.length === 0}>
          Zapisz ({selected.length})
        </button>
        <button type="button" onClick={() => onDone(null)}>
          Anuluj
        </button>
      </div>
    </form>
  );
}

/** Wybór: jedna pozycja w Diecie (danie) albo osobne produkty. */
export function DishChoice({
  value,
  onChange,
}: {
  value: boolean;
  onChange: (asDish: boolean) => void;
}) {
  return (
    <fieldset className="segmented">
      <legend>W Diecie jako</legend>
      {[
        { asDish: true, label: "Jedno danie" },
        { asDish: false, label: "Osobne produkty" },
      ].map(({ asDish, label }) => (
        <label key={label} className={value === asDish ? "active" : ""}>
          <input
            type="radio"
            name="as-dish"
            checked={value === asDish}
            onChange={() => onChange(asDish)}
          />
          {label}
        </label>
      ))}
    </fieldset>
  );
}
