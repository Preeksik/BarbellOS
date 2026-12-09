import { useMutation, useQuery } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { type CaffeineDose, type CaffeineSource, type DiaryDay, type DiaryEntry, api } from "../../lib/api";
import { atTime, clock, since, timeline } from "../../lib/caffeine";
import { DRINKS, caffeineOf, portionOf, toIsoDay } from "../../lib/diary";
import { MAX_AMOUNT } from "../../lib/dishes";
import { formatDecimal, parseDecimal } from "../../lib/number";
import {
  CAFFEINE_SOURCES_QUERY_KEY,
  type CaffeineDeleteInput,
  type DiaryDeleteInput,
  type DiaryPutInput,
  mutationKeys,
} from "../../lib/offline";

const QUICK_MG = [100, 200];
const DEFAULT_MG = 200;
const MAX_MG = 1000; // ta sama granica literówki co na serwerze
const DOSE_NAME = "Tabletka z kofeiną";
// Ostatnia dawka tabletki i ostatnie źródło: podpowiedź na następny raz (ustawienie telefonu).
const LAST_MG_KEY = "barbellos-caffeine-tablet";
const LAST_SOURCE_KEY = "barbellos-caffeine-source";
const TABLET = "tablet";
const OTHER = "other";
// Szybkie ilości: małe porcje (espresso) albo kubek, puszka, butelka.
const QUICK_SMALL_ML = [30, 60];
const QUICK_ML = [250, 330, 500];

type Added = { kind: "dose" | "entry"; id: string; text: string };

/**
 * Kofeina (08.12.2026): kafelek pod Płynami. Suma dnia z napojów i jedzenia (kofeina
 * produktu, zamrożona we wpisie) oraz z tabletek wpisanych z godziną. Pasek do 400 mg to
 * granica z opinii EFSA dla zdrowych dorosłych: informacja, nie zalecenie dawki.
 * Sumę i godzinę ostatniej kofeiny liczy serwer (`core/caffeine.py`).
 *
 * Od 09.12.2026 źródłem jest nie tylko tabletka: kawa, espresso, herbata, energetyk i Twoje
 * produkty z kofeiną (`GET /api/foods/caffeine-sources`). Napój idzie do „Napojów” jak
 * w kafelku Płyny, więc liczy się też do płynów i kalorii dnia.
 */
export function CaffeineCard({
  day,
  data,
  onOther,
}: {
  day: string;
  data: DiaryDay;
  /** „Inny produkt…”: zwykłe dodawanie (wyszukiwarka, kod, AI) do Napojów. */
  onOther: () => void;
}) {
  const caffeine = data.caffeine;
  const sources = useQuery({
    queryKey: CAFFEINE_SOURCES_QUERY_KEY,
    queryFn: () => api.get<CaffeineSource[]>("/api/foods/caffeine-sources"),
  });
  const options = sources.data ?? [];
  // Ostatnio wybrane źródło; bez niego pierwsze z listy (ostatnio pite albo kawa).
  const [choice, setChoice] = useState<string | null>(() => localStorage.getItem(LAST_SOURCE_KEY));
  const source =
    choice === TABLET
      ? null
      : (options.find((o) => `${o.food.id}` === choice) ?? options[0] ?? null);
  // Tabletka także wtedy, gdy lista źródeł jeszcze się nie wczytała (np. bez sieci).
  const tablet = source == null;
  const [typed, setTyped] = useState<string | null>(null);
  const [time, setTime] = useState(() => clock(new Date().toISOString()));
  const [added, setAdded] = useState<Added | null>(null);
  const putDose = useMutation<CaffeineDose, Error, CaffeineDose>({
    mutationKey: mutationKeys.caffeinePut,
  });
  const removeDose = useMutation<void, Error, CaffeineDeleteInput>({
    mutationKey: mutationKeys.caffeineDelete,
  });
  const putEntry = useMutation<DiaryEntry, Error, DiaryPutInput>({
    mutationKey: mutationKeys.diaryPut,
  });
  const removeEntry = useMutation<void, Error, DiaryDeleteInput>({
    mutationKey: mutationKeys.diaryDelete,
  });

  const unit = tablet ? "mg" : source.food.unit;
  const max = tablet ? MAX_MG : MAX_AMOUNT;
  const defaultText = tablet
    ? (localStorage.getItem(LAST_MG_KEY) ?? `${DEFAULT_MG}`)
    : formatDecimal(source.amount);
  const amountText = typed ?? defaultText;
  const parsed = parseDecimal(amountText);
  const amount = typeof parsed === "number" && parsed > 0 && parsed <= max ? parsed : null;
  const takenAt = atTime(day, time);
  // Podgląd kofeiny przed dodaniem; po zapisie liczbę z wpisu podaje serwer.
  const sourceMg = source && amount != null ? caffeineOf(source.food, amount) : null;
  const quick = tablet ? QUICK_MG : source.amount <= QUICK_SMALL_ML[1] ? QUICK_SMALL_ML : QUICK_ML;
  const total = caffeine?.total_mg ?? 0;
  const limit = caffeine?.limit_mg ?? null;
  const items = timeline(day, data);

  function pick(value: string) {
    if (value === OTHER) return onOther();
    setChoice(value);
    setTyped(null);
    localStorage.setItem(LAST_SOURCE_KEY, value);
  }

  function add(event: FormEvent) {
    event.preventDefault();
    if (amount == null) return;
    if (tablet) {
      if (takenAt == null) return;
      const dose: CaffeineDose = { id: crypto.randomUUID(), date: day, taken_at: takenAt, mg: amount, name: DOSE_NAME };
      putDose.mutate(dose);
      localStorage.setItem(LAST_MG_KEY, formatDecimal(amount));
      setAdded({ kind: "dose", id: dose.id, text: `tabletka ${formatDecimal(amount)} mg o ${clock(takenAt)}` });
      return;
    }
    const entry: DiaryEntry = {
      id: crypto.randomUUID(),
      date: day,
      meal_slot: DRINKS,
      food_id: source.food.id,
      food_name: source.food.name,
      amount,
      unit: source.food.unit,
      values: portionOf(source.food.per_100, amount),
      caffeine_mg: sourceMg,
      source: "manual",
      created_at: new Date().toISOString(),
    };
    putEntry.mutate({ entry });
    const mg = sourceMg != null ? ` (${formatDecimal(Math.round(sourceMg))} mg)` : "";
    setAdded({ kind: "entry", id: entry.id, text: `${source.food.name}, ${formatDecimal(amount)} ${unit}${mg}` });
    setTyped(null);
  }

  function undo(item: Added) {
    if (item.kind === "dose") removeDose.mutate({ id: item.id, date: day });
    else removeEntry.mutate({ id: item.id, date: day });
    setAdded(null);
  }

  return (
    <section className="card fluids caffeine" aria-label="Kofeina">
      <div className="fluidhead">
        <h2>Kofeina</h2>
        <p className="fluidtotal">
          {formatDecimal(Math.round(total))} <small>mg</small>
          {limit != null && <span className="of"> / {formatDecimal(limit)}</span>}
        </p>
      </div>
      {limit != null && (
        <div
          className={total > limit ? "bar caffbar over" : "bar caffbar"}
          role="progressbar"
          aria-label="Kofeina względem granicy EFSA"
          aria-valuemin={0}
          aria-valuemax={limit}
          aria-valuenow={Math.round(total)}
        >
          <div style={{ width: `${Math.min(total / limit, 1) * 100}%` }} />
        </div>
      )}
      {caffeine?.last_at && (
        <p className="fluidnote">
          Ostatnia o {clock(caffeine.last_at)}
          {day === toIsoDay(new Date()) && `, ${since(caffeine.last_at)}`}.
        </p>
      )}
      {limit != null && total > limit && (
        <p className="fluidnote warn">Ponad {formatDecimal(limit)} mg dziennie.</p>
      )}
      {caffeine?.over_single && (
        <p className="fluidnote warn">
          Jedna dawka ponad {formatDecimal(caffeine.single_mg)} mg naraz.
        </p>
      )}

      {items.length > 0 && (
        <ul className="entries fluidlist cafflist">
          {items.map((item) => (
            <li key={item.key}>
              <span className="name">
                {item.name}
                {item.time && <small>{item.time}</small>}
              </span>
              <span className="mg">{formatDecimal(Math.round(item.mg))} mg</span>
              {item.dose && (
                <button
                  type="button"
                  className="link"
                  aria-label={`Usuń: ${item.name} o ${item.time}`}
                  onClick={() => removeDose.mutate({ id: item.dose!.id, date: day })}
                >
                  Usuń
                </button>
              )}
            </li>
          ))}
        </ul>
      )}

      <form className="fluidadd" onSubmit={add}>
        <label className="caffsource">
          <span className="muted">Źródło</span>
          <select value={tablet ? TABLET : `${source.food.id}`} onChange={(e) => pick(e.target.value)}>
              {options.map((o) => (
                <option key={o.food.id} value={`${o.food.id}`}>
                  {o.food.name}
                </option>
              ))}
              <option value={TABLET}>{DOSE_NAME}</option>
              <option value={OTHER}>Inny produkt…</option>
          </select>
        </label>
        <div className="fluidrow">
          <label className="fluidamount">
            <span className="visually-hidden">{tablet ? "Dawka, mg kofeiny" : `Ilość (${unit})`}</span>
            <input
              inputMode="decimal"
              value={amountText}
              aria-invalid={amount == null}
              onChange={(e) => setTyped(e.target.value)}
              onFocus={(e) => e.target.select()}
            />
            <span aria-hidden="true">{unit}</span>
          </label>
          {tablet ? (
            <label className="fluidtime">
              <span className="visually-hidden">Godzina wzięcia</span>
              <input type="time" value={time} onChange={(e) => setTime(e.target.value)} />
            </label>
          ) : (
            <span className="fluidspacer" />
          )}
          <button
            type="submit"
            className="addbtn"
            disabled={amount == null || (tablet && takenAt == null)}
          >
            <span aria-hidden="true">+</span> Dodaj
          </button>
        </div>
        <div className="chips" role="group" aria-label="Szybka ilość">
          {quick.map((value) => (
            <button
              key={value}
              type="button"
              className={amount === value ? "active" : ""}
              onClick={() => setTyped(`${value}`)}
            >
              {value} {unit}
            </button>
          ))}
          {tablet && (
            <button type="button" onClick={() => setTime(clock(new Date().toISOString()))}>
              Teraz
            </button>
          )}
        </div>
        {!tablet && sourceMg != null && (
          <p className="fluidnote">
            ok. {formatDecimal(Math.round(sourceMg))} mg kofeiny; napój liczy się też do płynów
          </p>
        )}
        {amount == null && (
          <p className="error">
            Podaj ilość większą od zera, najwyżej {formatDecimal(max)} {unit}.
          </p>
        )}
        {added && (
          <div className="row added">
            <p className="status ok">Dodano: {added.text}.</p>
            <button type="button" className="link" onClick={() => undo(added)}>
              Cofnij
            </button>
          </div>
        )}
        <p className="muted footnote">
          Kawa, herbata i espresso mają kofeinę z tabel USDA, energetyk typową z etykiety
          (32 mg na 100 ml; swoją puszkę najlepiej zeskanować). Kofeinę produktu wpiszesz
          w „Popraw według etykiety”. EFSA: u zdrowych dorosłych do 400 mg dziennie i do
          200 mg naraz; kofeina blisko snu może go skrócić.
        </p>
      </form>
    </section>
  );
}
