import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { type HeartDay, type HeartPoint, type Vitals, type VitalsDay, api } from "../../lib/api";
import { dayLabel, shiftDay } from "../../lib/diary";
import { clock, lastHeartDay } from "../../lib/heart";
import { useToday } from "../../lib/useToday";
import { HeartChart } from "./HeartChart";

/** Dane z opaski (26.12.2026): tętno w ciągu dnia, saturacja i spalone kalorie. */
export function BandCards() {
  const today = useToday();
  const vitals = useQuery({
    queryKey: ["health-vitals", today],
    queryFn: () => api.get<Vitals>(`/api/health/vitals?today=${today}`),
  });
  const days = vitals.data?.days;
  if (!days) return null;
  const heart = lastHeartDay(days);
  const other = days.some((d) => d.spo2_avg != null || d.energy_kcal != null);
  if (!heart && !other) {
    return (
      <section className="card">
        <h2>Tętno i opaska</h2>
        <p className="muted">
          Wykres tętna, saturacja i spalone kalorie pojawią się, gdy skrót „BarbellOS Sync” zacznie
          je wysyłać.
        </p>
      </section>
    );
  }
  return (
    <>
      {heart && <HeartCard latest={heart} today={today} />}
      {other && <BandTable days={days} today={today} />}
    </>
  );
}

function HeartCard({ latest, today }: { latest: string; today: string }) {
  const [picked, setPicked] = useState<string | null>(null);
  const date = picked ?? latest;
  const heart = useQuery({
    queryKey: ["health-heart", date],
    queryFn: () => api.get<HeartDay>(`/api/health/heart-rate/${date}`),
  });
  const data = heart.data;
  return (
    <section className="card">
      <h2>Tętno</h2>
      <nav className="daynav heart-nav" aria-label="Dzień wykresu tętna">
        <button
          type="button"
          aria-label="Poprzedni dzień"
          onClick={() => setPicked(shiftDay(date, -1))}
        >
          ‹
        </button>
        <div>
          <strong>{dayLabel(date, today)}</strong>
        </div>
        <button
          type="button"
          aria-label="Następny dzień"
          disabled={date >= today}
          onClick={() => setPicked(shiftDay(date, 1))}
        >
          ›
        </button>
      </nav>
      {data && data.points.length > 0 ? (
        <>
          <dl className="heart-stats">
            <Stat name="Średnio" bpm={data.average} />
            <Stat name="Najniżej" bpm={data.low?.bpm} at={data.low} />
            <Stat name="Najwyżej" bpm={data.high?.bpm} at={data.high} />
          </dl>
          <HeartChart key={date} points={data.points} />
          <details>
            <summary>Godzina po godzinie</summary>
            <table>
              <thead>
                <tr>
                  <th scope="col">Od godziny</th>
                  <th scope="col">Średnie tętno</th>
                </tr>
              </thead>
              <tbody>
                {data.hours.map((h) => (
                  <tr key={h.minute}>
                    <th scope="row">{clock(h.minute)}</th>
                    <td>{h.bpm}/min</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </details>
        </>
      ) : (
        <p className="muted heart-empty">
          {data
            ? "Brak pomiarów tętna z tego dnia."
            : heart.error
              ? heart.error.message
              : heart.isPaused
                ? "Ten dzień wczyta się po powrocie sieci."
                : "Wczytywanie…"}
        </p>
      )}
    </section>
  );
}

function Stat({ name, bpm, at }: { name: string; bpm?: number | null; at?: HeartPoint | null }) {
  return (
    <div>
      <dt>{name}</dt>
      <dd>
        <strong>{bpm ?? "–"}</strong>
        {at && <span className="muted">o {clock(at.minute)}</span>}
      </dd>
    </div>
  );
}

function BandTable({ days, today }: { days: VitalsDay[]; today: string }) {
  return (
    <section className="card">
      <h2>Saturacja i spalone kalorie</h2>
      <table className="band-table">
        <thead>
          <tr>
            <th scope="col">Dzień</th>
            <th scope="col">Saturacja</th>
            <th scope="col">Spalone</th>
          </tr>
        </thead>
        <tbody>
          {[...days].reverse().map((d) => (
            <tr key={d.date}>
              <th scope="row">{dayLabel(d.date, today)}</th>
              <td>
                {d.spo2_avg == null ? "–" : `${d.spo2_avg}%`}
                {d.spo2_low != null && d.spo2_low !== d.spo2_avg && (
                  <span className="muted"> min. {d.spo2_low}%</span>
                )}
              </td>
              <td>
                {d.energy_kcal == null ? "–" : `${d.energy_kcal.toLocaleString("pl-PL")} kcal`}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="muted">
        Spalone kalorie to energia aktywna, bez spoczynkowej. Opaska szacuje ją z dużym błędem,
        więc nie zmienia ona celu kalorii.
      </p>
    </section>
  );
}
