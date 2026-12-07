import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import type { DiaryEntry, MealSlot } from "../../lib/api";
import { MEAL_SLOTS, sumValues } from "../../lib/diary";
import {
  type Dish,
  dishAmount,
  dishUnit,
  joinDish,
  scaleDish,
  splitDish,
} from "../../lib/dishes";
import { mealFromEntries } from "../../lib/meals";
import { formatDecimal, parseDecimal } from "../../lib/number";
import {
  type DiaryDeleteInput,
  type DiaryPutInput,
  type MealPutInput,
  mutationKeys,
} from "../../lib/offline";
import { formatKcal } from "../diet/macros";
import { EntryEditor } from "./EntryEditor";
import { EntryMacros } from "./EntryMacros";

const PORTIONS = [
  { ratio: 0.5, label: "½" },
  { ratio: 1.5, label: "1½" },
  { ratio: 2, label: "2×" },
];

function products(n: number): string {
  if (n === 1) return "1 produkt";
  const few = n % 10 >= 2 && n % 10 <= 4 && !(n % 100 >= 12 && n % 100 <= 14);
  return `${n} ${few ? "produkty" : "produktów"}`;
}

/** Danie jako jedna pozycja posiłku; stuknięcie otwiera skład i zmianę porcji. */
export function DishRow({
  dish,
  open,
  waiting,
  onOpen,
  onClose,
}: {
  dish: Dish;
  open: boolean;
  /** Któryś składnik czeka na wysłanie. */
  waiting: boolean;
  onOpen: () => void;
  onClose: () => void;
}) {
  if (open) return <DishEditor dish={dish} onDone={onClose} />;
  const totals = sumValues(dish.entries);
  return (
    <button type="button" className="entry" onClick={onOpen}>
      <span className="name">
        {dish.name}
        {dish.entries.some((e) => e.macro_source === "estimated") && (
          <span className="estimated" title="Część wartości oszacowana przez AI">
            {" "}
            ≈ szacunek AI
          </span>
        )}
        {waiting && <em> · czeka na wysłanie</em>}
      </span>
      <span className="amount">
        <span>
          {formatDecimal(dishAmount(dish.entries))} {dishUnit(dish.entries)},{" "}
          {products(dish.entries.length)}
        </span>
        <EntryMacros values={totals} />
      </span>
      <span className="kcal">
        {formatKcal(totals.kcal)} <small>kcal</small>
      </span>
    </button>
  );
}

function DishEditor({ dish, onDone }: { dish: Dish; onDone: () => void }) {
  const total = dishAmount(dish.entries);
  const [name, setName] = useState(dish.name);
  // null = ilość podąża za składnikami (poprawka składnika nie skaluje reszty dania).
  const [typed, setTyped] = useState<string | null>(null);
  const amountText = typed ?? formatDecimal(total);
  const [slot, setSlot] = useState<MealSlot>(dish.entries[0].meal_slot);
  const [editing, setEditing] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  // Funkcje zapisu są w rejestrze lib/offline.ts: zmiany dania działają bez sieci.
  const put = useMutation<DiaryEntry, Error, DiaryPutInput>({ mutationKey: mutationKeys.diaryPut });
  const remove = useMutation<void, Error, DiaryDeleteInput>({
    mutationKey: mutationKeys.diaryDelete,
  });
  const saveMeal = useMutation<void, Error, MealPutInput>({ mutationKey: mutationKeys.mealPut });

  const parsed = parseDecimal(amountText);
  const amount = typeof parsed === "number" && parsed > 0 ? parsed : null;
  const untouched = amountText === formatDecimal(total);
  const scaled = amount == null ? null : untouched ? dish.entries : scaleDish(dish.entries, amount);
  const unit = dishUnit(dish.entries);

  function save() {
    if (!scaled || !name.trim()) return;
    const changed = name.trim() !== dish.name || slot !== dish.entries[0].meal_slot || !untouched;
    if (changed) {
      for (const entry of joinDish(scaled, dish.id, name.trim())) {
        put.mutate({ entry: { ...entry, meal_slot: slot } });
      }
    }
    onDone();
  }

  function remember() {
    saveMeal.mutate({
      meal: mealFromEntries(crypto.randomUUID(), name.trim() || dish.name, dish.entries, true),
      entryIds: dish.entries.map((e) => e.id),
    });
    setSaved(true);
  }

  return (
    // Nie formularz: w środku jest formularz składnika.
    <div className="editor">
      <label>
        Nazwa dania
        <input value={name} maxLength={120} onChange={(e) => setName(e.target.value)} />
      </label>
      <div className="row">
        <label>
          Całe danie ({unit})
          <input
            inputMode="decimal"
            value={amountText}
            aria-invalid={!scaled}
            onChange={(e) => setTyped(e.target.value)}
            onFocus={(e) => e.target.select()}
          />
        </label>
        <label>
          Posiłek
          <select value={slot} onChange={(e) => setSlot(e.target.value as MealSlot)}>
            {MEAL_SLOTS.map((s) => (
              <option key={s.id} value={s.id}>
                {s.label}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="chips" role="group" aria-label="Porcja dania">
        {PORTIONS.map(({ ratio, label }) => (
          <button
            key={label}
            type="button"
            onClick={() => setTyped(formatDecimal(total * ratio))}
          >
            {label}
          </button>
        ))}
      </div>
      {!scaled && (
        <p className="error">Podaj ilość większą od zera; składnik może mieć najwyżej 5000 g.</p>
      )}
      <ul className="entries dish-parts">
        {dish.entries.map((entry, i) => {
          // Po zmianie porcji od razu widać, ile wyjdzie każdego składnika.
          const shown = scaled?.[i] ?? entry;
          return (
          <li key={entry.id}>
            {editing === entry.id ? (
              <EntryEditor entry={entry} onDone={() => setEditing(null)} />
            ) : (
              <button type="button" className="entry" onClick={() => setEditing(entry.id)}>
                <span className="name">{entry.food_name}</span>
                <span className="amount">
                  <span>
                    {formatDecimal(shown.amount)} {entry.unit}
                  </span>
                  <EntryMacros values={shown.values} />
                </span>
                <span className="kcal">
                  {shown.values.kcal == null ? "–" : formatKcal(shown.values.kcal)}{" "}
                  <small>kcal</small>
                </span>
              </button>
            )}
          </li>
          );
        })}
      </ul>
      <div className="row">
        <button
          type="button"
          className="primary"
          disabled={!scaled || !name.trim()}
          onClick={save}
        >
          Zapisz
        </button>
        <button type="button" onClick={onDone}>
          Anuluj
        </button>
      </div>
      <div className="row">
        {saved ? (
          <p className="status ok">Danie jest w „+ Dodaj", w zakładce Dania.</p>
        ) : (
          <button type="button" onClick={remember}>
            Zapamiętaj danie
          </button>
        )}
        <button
          type="button"
          onClick={() => {
            for (const entry of splitDish(dish.entries)) put.mutate({ entry });
            onDone();
          }}
        >
          Rozdziel na produkty
        </button>
      </div>
      <div className="row">
        <button
          type="button"
          className="danger"
          onClick={() => {
            if (!window.confirm(`Usunąć całe danie „${dish.name}" z Diety?`)) return;
            for (const e of dish.entries) remove.mutate({ id: e.id, date: e.date });
            onDone();
          }}
        >
          Usuń danie
        </button>
      </div>
    </div>
  );
}
