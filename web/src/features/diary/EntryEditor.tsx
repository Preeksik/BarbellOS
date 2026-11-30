import { useMutation } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import type { DiaryEntry, MealSlot } from "../../lib/api";
import { MEAL_SLOTS, withAmount } from "../../lib/diary";
import { MAX_AMOUNT, moveEntry } from "../../lib/dishes";
import { formatDecimal, parseDecimal } from "../../lib/number";
import { type DiaryDeleteInput, type DiaryPutInput, mutationKeys } from "../../lib/offline";

/** Zmiana ilości i posiłku jednego wpisu albo jego usunięcie (działa bez sieci). */
export function EntryEditor({ entry, onDone }: { entry: DiaryEntry; onDone: () => void }) {
  const [amountText, setAmountText] = useState(formatDecimal(entry.amount));
  const [slot, setSlot] = useState<MealSlot>(entry.meal_slot);
  const put = useMutation<DiaryEntry, Error, DiaryPutInput>({ mutationKey: mutationKeys.diaryPut });
  const remove = useMutation<void, Error, DiaryDeleteInput>({
    mutationKey: mutationKeys.diaryDelete,
  });

  const parsed = parseDecimal(amountText);
  const amount =
    typeof parsed === "number" && parsed > 0 && parsed <= MAX_AMOUNT ? parsed : null;

  function save(event: FormEvent) {
    event.preventDefault();
    if (amount == null) return;
    if (amount !== entry.amount || slot !== entry.meal_slot) {
      put.mutate({ entry: moveEntry(withAmount(entry, amount), slot) });
    }
    onDone();
  }

  return (
    <form className="editor" onSubmit={save}>
      <strong>{entry.food_name}</strong>
      <div className="row">
        <label>
          Ilość ({entry.unit})
          <input
            inputMode="decimal"
            value={amountText}
            aria-invalid={amount == null}
            onChange={(e) => setAmountText(e.target.value)}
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
      {amount == null && (
        <p className="error">
          Podaj ilość większą od zera, najwyżej {MAX_AMOUNT} {entry.unit}.
        </p>
      )}
      <div className="row">
        <button type="submit" className="primary" disabled={amount == null}>
          Zapisz
        </button>
        <button
          type="button"
          className="danger"
          onClick={() => {
            remove.mutate({ id: entry.id, date: entry.date });
            onDone();
          }}
        >
          Usuń
        </button>
        <button type="button" onClick={onDone}>
          Anuluj
        </button>
      </div>
    </form>
  );
}
