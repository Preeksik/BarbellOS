import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { type TrainingProgress, api } from "../../lib/api";
import { trainingProgressKey } from "../../lib/offline";
import { dayMonth, fmt, volumeShare } from "../../lib/training";

/**
 * Postęp w planie ogólnym (etap 7): serie na partię mięśniową w tygodniu (zrobione
 * z zaplanowanych) i najlepsze wyniki ćwiczeń. Liczy serwer (`core/progression.py`).
 */
export function ProgressView({ today }: { today: string }) {
  const progress = useQuery({
    queryKey: trainingProgressKey(today),
    queryFn: () => api.get<TrainingProgress>(`/api/training/progress?today=${today}`),
  });
  const [picked, setPicked] = useState<number | null>(null);
  const data = progress.data;
  if (!data) {
    return (
      <section className="card">
        <p className={progress.error ? "error" : "muted"}>
          {progress.error?.message ??
            (progress.fetchStatus === "paused"
              ? "Brak połączenia, a postępu nie ma jeszcze w pamięci telefonu."
              : "Wczytuję postęp…")}
        </p>
      </section>
    );
  }
  if (data.weeks.length === 0) return null;
  const last = data.weeks.length - 1;
  const index = Math.min(picked ?? data.current_week ?? (today < data.weeks[0].start ? 0 : last), last);
  const week = data.weeks[index];
  const done = week.groups.reduce((sum, g) => sum + g.done, 0);
  const planned = week.groups.reduce((sum, g) => sum + g.planned, 0);

  return (
    <>
      <section className="card volume">
        <div className="daynav wknav">
          <button
            type="button"
            aria-label="Poprzedni tydzień"
            disabled={index === 0}
            onClick={() => setPicked(index - 1)}
          >
            ‹
          </button>
          <div>
            <strong>Serie w tygodniu {week.n}</strong>
            <span className="wkdates">
              {dayMonth(week.start)}–{dayMonth(week.end)} · {done} z {planned}
            </span>
          </div>
          <button
            type="button"
            aria-label="Następny tydzień"
            disabled={index === last}
            onClick={() => setPicked(index + 1)}
          >
            ›
          </button>
        </div>
        {week.groups.length === 0 ? (
          <p className="muted">Ten tydzień nie ma ćwiczeń.</p>
        ) : (
          <ul className="volrows">
            {week.groups.map((g) => (
              <li key={g.group} className={g.done >= g.planned && g.planned > 0 ? "full" : ""}>
                <span className="volname">{g.label}</span>
                <div
                  className="bar volbar"
                  role="progressbar"
                  aria-label={`${g.label}: serie`}
                  aria-valuemin={0}
                  aria-valuemax={g.planned}
                  aria-valuenow={Math.min(g.done, g.planned)}
                  aria-valuetext={`${g.done} z ${g.planned}`}
                >
                  <div style={{ width: `${volumeShare(g.done, g.planned) * 100}%` }} />
                </div>
                <span className="volnum">
                  {g.done}
                  <small>/{g.planned}</small>
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="card records">
        <h2>Rekordy</h2>
        {data.records.length === 0 ? (
          <p className="muted">Rekordy pojawią się po pierwszym wpisanym ciężarze.</p>
        ) : (
          <ul className="recrows">
            {data.records.map((r) => (
              <li key={r.name}>
                <div>
                  <span className="recname">{r.name}</span>
                  <span className="recmeta">
                    {[r.label, dayMonth(r.date)].filter(Boolean).join(" · ")}
                  </span>
                </div>
                <span className="recval">
                  {fmt(r.kg)}
                  <small> kg{r.reps ? ` × ${r.reps}` : ""}</small>
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
