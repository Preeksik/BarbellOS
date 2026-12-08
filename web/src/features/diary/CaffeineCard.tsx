import { useMutation } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import type { CaffeineDose, DiaryDay } from "../../lib/api";
import { atTime, clock, since, timeline } from "../../lib/caffeine";
import { toIsoDay } from "../../lib/diary";
import { formatDecimal, parseDecimal } from "../../lib/number";
import { type CaffeineDeleteInput, mutationKeys } from "../../lib/offline";

const QUICK_MG = [100, 200];
const DEFAULT_MG = 200;
const MAX_MG = 1000; // ta sama granica literówki co na serwerze
const DOSE_NAME = "Tabletka z kofeiną";
// Ostatnia dawka tabletki: podpowiedź na następny raz (ustawienie telefonu, jak motyw).
const LAST_MG_KEY = "barbellos-caffeine-tablet";

/**
 * Kofeina (08.12.2026): kafelek pod Płynami. Suma dnia z napojów i jedzenia (kofeina
 * produktu, zamrożona we wpisie) oraz z tabletek wpisanych z godziną. Pasek do 400 mg to
 * granica z opinii EFSA dla zdrowych dorosłych: informacja, nie zalecenie dawki.
 * Sumę i godzinę ostatniej kofeiny liczy serwer (`core/caffeine.py`).
 */
export function CaffeineCard({ day, data }: { day: string; data: DiaryDay }) {
  const caffeine = data.caffeine;
  const [mgText, setMgText] = useState(() => localStorage.getItem(LAST_MG_KEY) ?? `${DEFAULT_MG}`);
  const [time, setTime] = useState(() => clock(new Date().toISOString()));
  const [added, setAdded] = useState<CaffeineDose | null>(null);
  const put = useMutation<CaffeineDose, Error, CaffeineDose>({
    mutationKey: mutationKeys.caffeinePut,
  });
  const remove = useMutation<void, Error, CaffeineDeleteInput>({
    mutationKey: mutationKeys.caffeineDelete,
  });

  const parsed = parseDecimal(mgText);
  const mg = typeof parsed === "number" && parsed > 0 && parsed <= MAX_MG ? parsed : null;
  const takenAt = atTime(day, time);
  const total = caffeine?.total_mg ?? 0;
  const limit = caffeine?.limit_mg ?? null;
  const items = timeline(day, data);

  function add(event: FormEvent) {
    event.preventDefault();
    if (mg == null || takenAt == null) return;
    const dose: CaffeineDose = { id: crypto.randomUUID(), date: day, taken_at: takenAt, mg, name: DOSE_NAME };
    put.mutate(dose);
    localStorage.setItem(LAST_MG_KEY, formatDecimal(mg));
    setAdded(dose);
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
                  onClick={() => remove.mutate({ id: item.dose!.id, date: day })}
                >
                  Usuń
                </button>
              )}
            </li>
          ))}
        </ul>
      )}

      <form className="fluidadd" onSubmit={add}>
        <div className="fluidrow">
          <label className="fluidamount">
            <span className="visually-hidden">Tabletka, mg kofeiny</span>
            <input
              inputMode="decimal"
              value={mgText}
              aria-invalid={mg == null}
              onChange={(e) => setMgText(e.target.value)}
              onFocus={(e) => e.target.select()}
            />
            <span aria-hidden="true">mg</span>
          </label>
          <label className="fluidtime">
            <span className="visually-hidden">Godzina wzięcia</span>
            <input type="time" value={time} onChange={(e) => setTime(e.target.value)} />
          </label>
          <button type="submit" className="addbtn" disabled={mg == null || takenAt == null}>
            <span aria-hidden="true">+</span> Tabletka
          </button>
        </div>
        <div className="chips" role="group" aria-label="Szybka dawka tabletki">
          {QUICK_MG.map((value) => (
            <button
              key={value}
              type="button"
              className={mg === value ? "active" : ""}
              onClick={() => setMgText(`${value}`)}
            >
              {value} mg
            </button>
          ))}
          <button type="button" onClick={() => setTime(clock(new Date().toISOString()))}>
            Teraz
          </button>
        </div>
        {mg == null && (
          <p className="error">Podaj dawkę większą od zera, najwyżej {MAX_MG} mg.</p>
        )}
        {added && (
          <div className="row added">
            <p className="status ok">
              Dodano: tabletka {formatDecimal(added.mg)} mg o {clock(added.taken_at)}.
            </p>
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
        <p className="muted footnote">
          Kofeina z napojów i jedzenia liczy się, gdy produkt ją ma (etykieta, tabela, AI);
          w produkcie wpiszesz ją w „Popraw według etykiety”. EFSA: u zdrowych dorosłych do
          400 mg dziennie i do 200 mg naraz; kofeina blisko snu może go skrócić.
        </p>
      </form>
    </section>
  );
}
