import { useMutation } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import type { WeightEntry } from "../../lib/api";
import { formatDecimal } from "../../lib/number";
import { type WeightPutInput, mutationKeys } from "../../lib/offline";
import { SOURCE_LABELS, WEIGHT_RANGE_TEXT, kg, parseWeight } from "../../lib/weight";

/**
 * Szybki wpis porannej wagi na „Dziś” (25.12.2026). Ten sam zapis co w Zdrowiu, więc działa
 * bez sieci. Ma pełną szerokość pod kafelkami. Po zapisaniu zostaje sama wartość z „Zmień”; usuwanie i inne dni są w Zdrowiu.
 */
export function TodayWeight({ entries, today }: { entries: WeightEntry[]; today: string }) {
  const entry = entries.find((e) => e.date === today);
  // null = nikt nie pisze. Zaczęte wpisywanie nie znika, gdy w tle przyjdzie pomiar z Apple Zdrowie.
  const [text, setText] = useState<string | null>(null);
  const [invalid, setInvalid] = useState(false);
  const put = useMutation<void, Error, WeightPutInput>({ mutationKey: mutationKeys.weightPut });

  function edit(next: string | null) {
    setText(next);
    setInvalid(false);
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    const value = parseWeight(text ?? "");
    if (value == null) {
      setInvalid(true);
      return;
    }
    // Ta sama wartość wpisana ręcznie nie potrzebuje zapisu; z Apple Zdrowie: potwierdza ją.
    if (entry?.source !== "manual" || entry.kg !== value) put.mutate({ date: today, kg: value });
    edit(null);
  }

  return (
    <div className="today-weight">
      {entry && text === null ? (
        <div className="today-weighed">
          <p>
            <span>Dzisiejsza waga</span>
            <strong>{kg(entry.kg)} kg</strong>
            {entry.source !== "manual" && <small>{SOURCE_LABELS[entry.source]}</small>}
          </p>
          <button
            type="button"
            aria-label="Zmień dzisiejszą wagę"
            onClick={() => edit(formatDecimal(entry.kg))}
          >
            Zmień
          </button>
        </div>
      ) : (
        <form onSubmit={submit}>
          <label htmlFor="today-weight">Dzisiejsza waga (kg)</label>
          <div className="row">
            <input
              id="today-weight"
              inputMode="decimal"
              autoComplete="off"
              autoFocus={entry !== undefined}
              value={text ?? ""}
              aria-invalid={invalid}
              aria-describedby={invalid ? "today-weight-error" : undefined}
              onChange={(e) => edit(e.target.value)}
            />
            <button type="submit" className="primary" disabled={!text?.trim()}>
              Zapisz
            </button>
            {entry && (
              <button type="button" onClick={() => edit(null)}>
                Anuluj
              </button>
            )}
          </div>
          {invalid && (
            <p id="today-weight-error" className="error" role="alert">
              {WEIGHT_RANGE_TEXT}
            </p>
          )}
        </form>
      )}
      {put.error && (
        <p className="error" role="alert">
          {put.error.message}
        </p>
      )}
    </div>
  );
}
