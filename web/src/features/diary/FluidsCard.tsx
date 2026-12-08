import { useMutation, useQuery } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import {
  type DiaryDay,
  type DiaryEntry,
  type DrinkOption,
  type FluidGoal,
  api,
} from "../../lib/api";
import {
  DRINKS,
  caffeineOf,
  drinkGroups,
  formatFluids,
  portionOf,
  sumValues,
} from "../../lib/diary";
import { MAX_AMOUNT } from "../../lib/dishes";
import { formatDecimal, parseDecimal } from "../../lib/number";
import {
  DRINKS_QUERY_KEY,
  type DiaryDeleteInput,
  type DiaryPutInput,
  fluidGoalQueryKey,
  mutationKeys,
} from "../../lib/offline";
import { formatKcal } from "../diet/macros";
import { EntryEditor } from "./EntryEditor";
import { EntryMacros } from "./EntryMacros";

const QUICK_ML = [200, 250, 330, 500];
const DEFAULT_ML = 250;
const OTHER = "other";

/**
 * Płyny (08.12.2026): kafelek na dole Diety. U góry suma wypitych płynów, pod nią napoje
 * dnia (ten sam napój w jednym wierszu), a na dole szybkie dodawanie: napój (domyślnie woda)
 * i ilość. Napój to zwykły wpis w „Napojach”, więc jego kalorie liczą się do dnia, a zapis
 * działa bez sieci (kolejka w `lib/offline.ts`). Sumę płynów liczy serwer (`core/fluids.py`).
 */
export function FluidsCard({
  day,
  data,
  waiting,
  editingId,
  onEdit,
  onOther,
}: {
  day: string;
  data: DiaryDay;
  /** Wpisy, które czekają na wysłanie. */
  waiting: Set<string>;
  editingId: string | null;
  onEdit: (id: string | null) => void;
  /** „Inny napój…”: zwykłe dodawanie (wyszukiwarka, kod, AI) do Napojów. */
  onOther: () => void;
}) {
  const drinks = useQuery({
    queryKey: DRINKS_QUERY_KEY,
    queryFn: () => api.get<DrinkOption[]>("/api/foods/drinks"),
  });
  // Cel z masy ciała liczy serwer; w tygodniu startowym celu nie ma (szablon użytkownika).
  const goal = useQuery({
    queryKey: fluidGoalQueryKey(day),
    queryFn: () => api.get<FluidGoal>(`/api/diary/fluid-goal/${day}`),
  });
  const options = drinks.data ?? [];
  const [foodId, setFoodId] = useState<number | null>(null);
  const chosen = options.find((o) => o.food.id === foodId) ?? options[0] ?? null;
  // null: ilość z ostatniego razu dla wybranego napoju.
  const [typed, setTyped] = useState<string | null>(null);
  const amountText = typed ?? formatDecimal(chosen?.last_amount ?? DEFAULT_ML);
  const parsed = parseDecimal(amountText);
  const amount = typeof parsed === "number" && parsed > 0 && parsed <= MAX_AMOUNT ? parsed : null;
  const [added, setAdded] = useState<{ id: string; text: string } | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const put = useMutation<DiaryEntry, Error, DiaryPutInput>({ mutationKey: mutationKeys.diaryPut });
  const remove = useMutation<void, Error, DiaryDeleteInput>({
    mutationKey: mutationKeys.diaryDelete,
  });

  const drunk = data.fluids_ml ?? 0;
  const goalMl = goal.data?.goal_ml ?? null;
  const groups = drinkGroups(data.entries);
  const kcal = data.by_slot[DRINKS]?.kcal ?? 0;
  const unit = chosen?.food.unit ?? "ml";

  function add(event: FormEvent) {
    event.preventDefault();
    if (!chosen || amount == null) return;
    const entry: DiaryEntry = {
      id: crypto.randomUUID(),
      date: day,
      meal_slot: DRINKS,
      food_id: chosen.food.id,
      food_name: chosen.food.name,
      amount,
      unit: chosen.food.unit,
      values: portionOf(chosen.food.per_100, amount),
      caffeine_mg: caffeineOf(chosen.food, amount),
      source: "manual",
      created_at: new Date().toISOString(),
    };
    put.mutate({ entry });
    setAdded({ id: entry.id, text: `${chosen.food.name}, ${formatDecimal(amount)} ${unit}` });
    setTyped(null);
  }

  return (
    <section className="card fluids" aria-label="Płyny">
      <div className="fluidhead">
        <h2>Płyny</h2>
        <p className="fluidtotal">
          {formatFluids(drunk)}
          {goalMl != null && <span className="of"> / {formatFluids(goalMl)}</span>}
        </p>
      </div>
      {goalMl != null && (
        <div
          className="bar fluidbar"
          role="progressbar"
          aria-label="Płyny względem celu"
          aria-valuemin={0}
          aria-valuemax={goalMl}
          aria-valuenow={Math.round(drunk)}
        >
          <div style={{ width: `${Math.min(drunk / goalMl, 1) * 100}%` }} />
        </div>
      )}
      {goal.data && <p className="fluidnote">{goalText(goal.data, drunk)}</p>}
      {kcal > 0 && (
        <p className="fluidnote">
          w tym {formatKcal(kcal)} kcal z napojów, liczone do dnia
        </p>
      )}

      {groups.length > 0 && (
        <ul className="entries fluidlist">
          {groups.map((group) => {
            const key = group.entries[0].id;
            const values = sumValues(group.entries);
            const expanded = open === key;
            return (
              <li key={key}>
                <button
                  type="button"
                  className="entry"
                  aria-expanded={expanded}
                  onClick={() => {
                    setOpen(expanded ? null : key);
                    onEdit(null);
                  }}
                >
                  <span className="name">
                    {group.name}
                    {group.entries.some((e) => waiting.has(e.id)) && (
                      <em> · czeka na wysłanie</em>
                    )}
                  </span>
                  <span className="amount">
                    <span>
                      {group.entries.length > 1 && `${group.entries.length} × · `}
                      {group.unit === "ml"
                        ? formatFluids(group.amount)
                        : `${formatDecimal(group.amount)} g`}
                    </span>
                    {values.kcal > 0 && <EntryMacros values={values} />}
                  </span>
                  <span className="kcal">
                    {formatKcal(values.kcal)} <small>kcal</small>
                  </span>
                </button>
                {expanded && (
                  <ul className="entries fluidparts">
                    {group.entries.map((entry) => (
                      <li key={entry.id}>
                        {editingId === entry.id ? (
                          <EntryEditor entry={entry} onDone={() => onEdit(null)} />
                        ) : (
                          <button
                            type="button"
                            className="entry"
                            onClick={() => onEdit(entry.id)}
                          >
                            <span className="name">{clock(entry.created_at)}</span>
                            <span className="amount">
                              <span>
                                {formatDecimal(entry.amount)} {entry.unit}
                              </span>
                            </span>
                            <span className="kcal">
                              {entry.values.kcal == null ? "–" : formatKcal(entry.values.kcal)}{" "}
                              <small>kcal</small>
                            </span>
                          </button>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </li>
            );
          })}
        </ul>
      )}

      {chosen ? (
        <form className="fluidadd" onSubmit={add}>
          <div className="fluidrow">
            <label className="fluiddrink">
              <span className="visually-hidden">Napój</span>
              <select
                value={chosen.food.id}
                onChange={(e) => {
                  if (e.target.value === OTHER) return onOther();
                  setFoodId(Number(e.target.value));
                  setTyped(null);
                }}
              >
                {options.map((o) => (
                  <option key={o.food.id} value={o.food.id}>
                    {o.food.name}
                  </option>
                ))}
                <option value={OTHER}>Inny napój…</option>
              </select>
            </label>
            <label className="fluidamount">
              <span className="visually-hidden">Ilość ({unit})</span>
              <input
                inputMode="decimal"
                value={amountText}
                aria-invalid={amount == null}
                onChange={(e) => setTyped(e.target.value)}
                onFocus={(e) => e.target.select()}
              />
              <span aria-hidden="true">{unit}</span>
            </label>
            <button type="submit" className="addbtn" disabled={amount == null}>
              <span aria-hidden="true">+</span> Dodaj
            </button>
          </div>
          <div className="chips" role="group" aria-label="Szybka ilość">
            {QUICK_ML.map((ml) => (
              <button
                key={ml}
                type="button"
                className={amount === ml ? "active" : ""}
                onClick={() => setTyped(formatDecimal(ml))}
              >
                {ml} {unit}
              </button>
            ))}
          </div>
          {amount == null && (
            <p className="error">
              Podaj ilość większą od zera, najwyżej {MAX_AMOUNT} {unit}.
            </p>
          )}
          {added && (
            <div className="row added">
              <p className="status ok">Dodano: {added.text}.</p>
              <button
                type="button"
                className="link"
                onClick={() => {
                  remove.mutate({ id: added.id, date: day });
                  setAdded(null);
                }}
              >
                Cofnij
              </button>
            </div>
          )}
        </form>
      ) : drinks.isError || drinks.fetchStatus === "paused" ? (
        <p className="muted">
          Lista napojów wczyta się po połączeniu z siecią. Napój możesz dodać przez{" "}
          <button type="button" className="link" onClick={onOther}>
            wyszukiwarkę
          </button>
          .
        </p>
      ) : (
        <p className="muted">Wczytuję napoje…</p>
      )}
    </section>
  );
}

/** Podpis pod paskiem: ile zostało (albo że cel osiągnięty) i skąd cel. */
function goalText(goal: FluidGoal, drunk: number): string {
  if (goal.goal_ml == null) return goal.note;
  const left = goal.goal_ml - drunk;
  const state = left > 0 ? `Zostało ${formatFluids(left)}.` : "Cel osiągnięty.";
  // Opis celu z serwera zaczyna się od rodzaju dnia („Dzień treningowy: …”) albo od „Cel:”.
  return `${state} ${goal.note}`;
}

/** Godzina wpisu na zegarze telefonu, np. „08:15”. */
function clock(iso: string): string {
  return new Date(iso).toLocaleTimeString("pl-PL", { hour: "2-digit", minute: "2-digit" });
}
