import { useMutation, useQuery } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { type StartState, type Weight, type WeightStart, api } from "../../lib/api";
import { dayLabel } from "../../lib/diary";
import { formatDecimal } from "../../lib/number";
import {
  WEIGHT_KEY,
  type WeightDeleteInput,
  type WeightPutInput,
  mutationKeys,
} from "../../lib/offline";
import { dayMonth } from "../../lib/training";
import { useToday } from "../../lib/useToday";
import { SOURCE_LABELS, kg, lastWeighing, parseWeight, signedKg } from "../../lib/weight";
import { Figure } from "./Figure";
import { MeetWeekCard } from "./MeetWeekCard";
import { WeightChart } from "./WeightChart";

/** Masa ciała i waga na start (30.11.2026). Wszystko liczy serwer. */
export function WeightView() {
  const today = useToday();
  const weight = useQuery({
    queryKey: WEIGHT_KEY,
    queryFn: () => api.get<Weight>(`/api/weight?today=${today}`),
  });
  const data = weight.data;
  const last = data ? lastWeighing(data.entries, today) : null;
  if (!data) {
    return (
      <section className="card">
        {weight.error ? (
          <p className="error">{weight.error.message}</p>
        ) : weight.fetchStatus === "paused" ? (
          <p className="muted">Waga wczyta się po powrocie sieci.</p>
        ) : (
          <p className="muted">Wczytuję…</p>
        )}
      </section>
    );
  }
  return (
    <>
      <section className="card tone-blue">
        <h2>Masa ciała</h2>
        {data.trend_kg != null && (
          <p className="hlth-trend">
            <Figure text={`${kg(data.trend_kg)} kg`} />
            <span>
              {data.rate_week != null && <b>{signedKg(data.rate_week)} kg na tydzień</b>}
              <span className="muted">trend z 7 dni</span>
            </span>
          </p>
        )}
        {last && <p className="muted">{last}</p>}
        {data.entries.length > 1 && (
          <WeightChart entries={data.entries} limit={data.start?.limit_kg ?? null} />
        )}
        <WeightForm data={data} />
        {data.entries.length > 0 && <Entries data={data} />}
      </section>
      {data.start && <StartWeight start={data.start} rate={data.rate_week} />}
      {data.start && <MeetWeekCard days={data.start.days} />}
    </>
  );
}

function WeightForm({ data }: { data: Weight }) {
  const today = useToday();
  // Bez wyboru formularz idzie za dzisiejszym dniem, także po północy.
  const [picked, setPicked] = useState<string | null>(null);
  const date = picked ?? today;
  const [text, setText] = useState<string | null>(null);
  const put = useMutation<void, Error, WeightPutInput>({ mutationKey: mutationKeys.weightPut });
  const saved = data.entries.find((e) => e.date === date && e.source === "manual");
  const shown = text ?? formatDecimal(saved?.kg);
  const value = parseWeight(shown);
  const valid = value != null;

  function submit(e: FormEvent) {
    e.preventDefault();
    if (value == null) return;
    put.mutate({ date, kg: value });
    setText(null);
  }

  return (
    <form className="wt-form" onSubmit={submit}>
      <div className="row">
        <label>
          Dzień
          <input
            type="date"
            value={date}
            max={today}
            required
            onChange={(e) => {
              setPicked(e.target.value);
              setText(null);
            }}
          />
        </label>
        <label>
          Poranna waga (kg)
          <input
            inputMode="decimal"
            value={shown}
            aria-invalid={shown.trim() !== "" && !valid}
            onChange={(e) => setText(e.target.value)}
          />
        </label>
      </div>
      {put.error && <p className="error">{put.error.message}</p>}
      <button type="submit" className="primary" disabled={!valid || !date || shown === formatDecimal(saved?.kg)}>
        {saved ? "Zmień wagę" : "Zapisz wagę"}
      </button>
    </form>
  );
}

function Entries({ data }: { data: Weight }) {
  const remove = useMutation<void, Error, WeightDeleteInput>({
    mutationKey: mutationKeys.weightDelete,
  });
  const today = useToday();
  const latest = [...data.entries].reverse().slice(0, 30);
  return (
    <details>
      <summary>Pomiary ({data.entries.length})</summary>
      <table>
        <thead>
          <tr>
            <th scope="col">Dzień</th>
            <th scope="col">Waga</th>
            <th scope="col">Trend</th>
            <th scope="col">Źródło</th>
          </tr>
        </thead>
        <tbody>
          {latest.map((e) => (
            <tr key={e.date}>
              <th scope="row">
                {e.date === today ? dayLabel(e.date, today) : dayMonth(e.date)}
              </th>
              <td>{kg(e.kg)}</td>
              <td>{e.trend == null ? "–" : kg(e.trend)}</td>
              <td>
                {SOURCE_LABELS[e.source]}
                {e.source === "manual" && (
                  <button
                    type="button"
                    className="link"
                    aria-label={`Usuń wagę z ${dayMonth(e.date)}`}
                    onClick={() => remove.mutate({ date: e.date })}
                  >
                    Usuń
                  </button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </details>
  );
}

// Lampka sędziego jak w Coachu: pełna = dobrze, pusta = informacja, żółta = do sprawdzenia.
const LAMP: Record<StartState, "good" | "info" | "warn"> = {
  past: "info",
  no_weight: "info",
  within: "good",
  early: "info",
  diet: "warn",
  fast: "warn",
  final: "info",
  beyond: "warn",
};

function StartWeight({ start, rate }: { start: WeightStart; rate: number | null }) {
  const kind = LAMP[start.state];
  return (
    <section className="card">
      <h2>Waga na start</h2>
      <div className="wt-status" data-kind={kind}>
        <span className="coach-lamp" aria-hidden="true">
          {kind === "warn" ? "!" : ""}
        </span>
        <p>{start.message}</p>
      </div>
      {start.options.length > 0 && (
        <>
          <h3>Możliwości</h3>
          <ul className="wt-options">
            {start.options.map((o) => (
              <li key={o}>{o}</li>
            ))}
          </ul>
        </>
      )}
      <table>
        <tbody>
          <tr>
            <th scope="row">{start.meet_name}</th>
            <td>{dayMonth(start.meet_date)}</td>
          </tr>
          <tr>
            <th scope="row">Limit kategorii</th>
            <td>{kg(start.limit_kg)} kg</td>
          </tr>
          {start.pace_needed != null && (
            <tr>
              <th scope="row">Potrzebne tempo</th>
              <td>{signedKg(-start.pace_needed)} kg/tydz.</td>
            </tr>
          )}
          {rate != null && (
            <tr>
              <th scope="row">Twoje tempo</th>
              <td>{signedKg(rate)} kg/tydz.</td>
            </tr>
          )}
          {start.projected_kg != null && (
            <tr>
              <th scope="row">Przy tym tempie w dniu startu</th>
              <td>ok. {kg(start.projected_kg)} kg</td>
            </tr>
          )}
        </tbody>
      </table>
      {start.state === "early" && (
        <p className="muted">
          Ostrzeżenia zaczynają się 8 tygodni przed startem, {dayMonth(start.warnings_from)}.
        </p>
      )}
    </section>
  );
}
