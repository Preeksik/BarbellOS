import { useMutation, useQuery } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { type MeetField, type MeetPlanDay, type MeetWeek, api } from "../../lib/api";
import { toIsoDay } from "../../lib/diary";
import { INVALID, formatDecimal, parseDecimal } from "../../lib/number";
import {
  MEET_WEEK_KEY,
  type MeetWeekCheckInput,
  type MeetWeekPutInput,
  mutationKeys,
} from "../../lib/offline";
import { dayMonth } from "../../lib/training";
import { kg, signedKg } from "../../lib/weight";

const FIELDS: MeetField[] = ["food", "sodium", "fluids", "after"];
const OPEN_DAYS = 14; // wcześniej karta jest zwinięta, żeby nie zajmowała ekranu

function beforeLabel(n: number): string {
  if (n === 0) return "Dzień startu";
  return n === 1 ? "1 dzień przed" : `${n} dni przed`;
}

/** Tydzień startowy: szablon, który wypełnia użytkownik. Aplikacja niczego nie proponuje. */
export function MeetWeekCard({ days }: { days: number }) {
  const [editing, setEditing] = useState(false);
  const week = useQuery({
    queryKey: MEET_WEEK_KEY,
    queryFn: () => api.get<MeetWeek>("/api/meet-week"),
  });
  const data = week.data;
  if (!data) return null;
  return (
    <details className="card wt-week" open={days <= OPEN_DAYS || undefined}>
      <summary>
        <h2>Tydzień startowy</h2>
      </summary>
      {editing ? (
        <Editor data={data} onClose={() => setEditing(false)} />
      ) : (
        <>
          {data.days.length === 0 ? (
            <p className="muted">
              Szablon jest pusty. Wartości wpisujesz Ty, najlepiej z trenerem albo dietetykiem
              sportowym. Aplikacja je wyświetla, odhacza i porównuje z poranną wagą.
            </p>
          ) : (
            data.days.map((d) => <PlanDay key={d.date} day={d} />)
          )}
          <button type="button" onClick={() => setEditing(true)}>
            {data.days.length === 0 ? "Wypełnij szablon" : "Edytuj szablon"}
          </button>
        </>
      )}
      <p className="muted">
        Poza zakresem aplikacji: odwadnianie (sauna, gorące kąpiele) oraz środki moczopędne i
        przeczyszczające.
      </p>
    </details>
  );
}

function PlanDay({ day }: { day: MeetPlanDay }) {
  const check = useMutation<void, Error, MeetWeekCheckInput>({
    mutationKey: mutationKeys.meetWeekCheck,
  });
  const today = toIsoDay(new Date()) === day.date;
  return (
    <section className={`wt-day${today ? " today" : ""}`}>
      <h3>
        {beforeLabel(day.days_before)}, {dayMonth(day.date)}
        {today && " (dziś)"}
      </h3>
      {day.target_kg != null && (
        <p>
          Plan {kg(day.target_kg)} kg
          {day.weight_kg != null &&
            day.diff_kg != null &&
            `, rano ${kg(day.weight_kg)} kg (${signedKg(day.diff_kg, 1)} kg)`}
        </p>
      )}
      {day.items.map((item) => (
        <label key={item.field} className="wt-item">
          <input
            type="checkbox"
            checked={item.done}
            onChange={(e) =>
              check.mutate({ date: day.date, field: item.field, done: e.target.checked })
            }
          />
          <span>
            <strong>{item.label}</strong>
            <br />
            {item.text}
          </span>
        </label>
      ))}
    </section>
  );
}

function Editor({ data, onClose }: { data: MeetWeek; onClose: () => void }) {
  const [threshold, setThreshold] = useState(formatDecimal(data.threshold_percent));
  const [rows, setRows] = useState(() =>
    data.template.map((d) => ({ ...d, target: formatDecimal(d.target_kg) })),
  );
  const put = useMutation<void, Error, MeetWeekPutInput>({ mutationKey: mutationKeys.meetWeekPut });

  const limit = parseDecimal(threshold);
  const targets = rows.map((r) => parseDecimal(r.target));
  const limitOk = limit !== INVALID && limit != null && limit >= 0.5 && limit <= 5;
  const targetOk = (t: (typeof targets)[number]) =>
    t === null || (t !== INVALID && t >= 30 && t <= 250);
  const valid = limitOk && targets.every(targetOk);

  function change(index: number, patch: Partial<(typeof rows)[number]>) {
    setRows(rows.map((r, i) => (i === index ? { ...r, ...patch } : r)));
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    if (!valid || !limitOk) return;
    put.mutate({
      threshold_percent: limit,
      days: rows.map(({ target: _, ...row }, i) => ({
        ...row,
        target_kg: targets[i] as number | null,
      })),
    });
    onClose();
  }

  return (
    <form className="wt-form" onSubmit={submit}>
      <label>
        Próg ostatniego tygodnia (% masy ciała)
        <input
          inputMode="decimal"
          value={threshold}
          aria-invalid={!limitOk}
          onChange={(e) => setThreshold(e.target.value)}
        />
        <span className="muted">
          Powyżej progu aplikacja powie wprost, że to więcej, niż obejmuje szablon. Ustal go z
          trenerem (0,5–5).
        </span>
      </label>
      {rows.map((row, i) => (
        <fieldset key={row.days_before} className="wt-edit">
          <legend>{beforeLabel(row.days_before)}</legend>
          <label>
            Waga w planie (kg)
            <input
              inputMode="decimal"
              value={row.target}
              aria-invalid={!targetOk(targets[i])}
              onChange={(e) => change(i, { target: e.target.value })}
            />
          </label>
          {FIELDS.map((f) => (
            <label key={f}>
              {data.fields[f]}
              <textarea
                rows={2}
                maxLength={500}
                value={row[f]}
                onChange={(e) => change(i, { [f]: e.target.value })}
              />
            </label>
          ))}
        </fieldset>
      ))}
      {!valid && (
        <p className="error">Sprawdź próg (0,5–5) i wagi w planie: liczby od 30 do 250 kg.</p>
      )}
      <div className="row">
        <button type="submit" className="primary" disabled={!valid}>
          Zapisz szablon
        </button>
        <button type="button" onClick={onClose}>
          Anuluj
        </button>
      </div>
    </form>
  );
}
