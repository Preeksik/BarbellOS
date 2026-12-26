import { useQuery } from "@tanstack/react-query";
import { type ReactNode, useState } from "react";
import { type HealthSteps, type HeartDay, type HeartPoint, type VitalsDay, api } from "../../lib/api";
import { waitText } from "../../lib/bento";
import { dayLabel, shiftDay } from "../../lib/diary";
import { clock } from "../../lib/heart";
import { SHORTCUT_NAME } from "../../lib/shortcut";
import { stepsText } from "../../lib/steps";
import { HeartChart } from "./HeartChart";

/** Szczegóły kafelka: zawsze jeden panel naraz, w kolorze wybranego kafelka. */
function Panel({ tone, title, children }: { tone: string; title: string; children: ReactNode }) {
  return (
    <section className={`card hlth-panel hlth-ink ${tone}`}>
      <h2>{title}</h2>
      {children}
    </section>
  );
}

function NoData({ what }: { what: string }) {
  return (
    <p className="muted">
      Brak {what} z ostatnich 7 dni. Przysyła je skrót „{SHORTCUT_NAME}”.
    </p>
  );
}

export function HeartPanel({ latest, today }: { latest: string; today: string }) {
  const [picked, setPicked] = useState<string | null>(null);
  const date = picked ?? latest;
  const heart = useQuery({
    queryKey: ["health-heart", date],
    queryFn: () => api.get<HeartDay>(`/api/health/heart-rate/${date}`),
  });
  const data = heart.data;
  return (
    <Panel tone="tone-red" title="Tętno w ciągu dnia">
      <nav className="daynav hlth-daynav" aria-label="Dzień wykresu tętna">
        <button type="button" aria-label="Poprzedni dzień" onClick={() => setPicked(shiftDay(date, -1))}>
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
          <dl className="hlth-stats">
            <Stat name="Średnio" bpm={data.average} />
            <Stat name="Najniżej" bpm={data.low?.bpm} at={data.low} />
            <Stat name="Najwyżej" bpm={data.high?.bpm} at={data.high} />
          </dl>
          <HeartChart key={date} points={data.points} />
          <details>
            <summary>Godzina po godzinie</summary>
            <table className="hlth-days">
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
        <p className={heart.error && !data ? "error hlth-blank" : "muted hlth-blank"}>
          {waitText(heart) ?? "Brak pomiarów tętna z tego dnia."}
        </p>
      )}
    </Panel>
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

/** Kroki z Apple Zdrowie (02.12.2026): średnia, której używa profil, i ostatni tydzień. */
export function StepsPanel({ data, today }: { data?: HealthSteps; today: string }) {
  const any = data?.days.some((d) => d.steps != null);
  return (
    <Panel tone="tone-blue" title="Kroki">
      {data?.average != null ? (
        <p className="hlth-sum">
          <strong>{stepsText(data.average)}</strong>
          <span className="muted">średnio z {data.average_days} dni, liczy się do planu kalorii</span>
        </p>
      ) : (
        any && (
          <p className="muted">
            Średnia pojawi się po {data!.min_days} dniach z krokami (jest {data!.average_days}). Do tego
            czasu profil liczy kroki wpisane ręcznie.
          </p>
        )
      )}
      {any ? (
        <DayTable days={data!.days} today={today} cells={[["Kroki", (d) => d.steps?.toLocaleString("pl-PL")]]} />
      ) : (
        <NoData what="kroków" />
      )}
    </Panel>
  );
}

export function Spo2Panel({ days, today }: { days?: VitalsDay[]; today: string }) {
  return (
    <Panel tone="tone-green" title="Saturacja">
      {days?.some((d) => d.spo2_avg != null) ? (
        <DayTable
          days={days}
          today={today}
          cells={[
            ["Średnia", (d) => d.spo2_avg != null && `${d.spo2_avg}%`],
            ["Najniższa", (d) => d.spo2_low != null && `${d.spo2_low}%`],
          ]}
        />
      ) : (
        <NoData what="pomiarów saturacji" />
      )}
    </Panel>
  );
}

export function EnergyPanel({ days, today }: { days?: VitalsDay[]; today: string }) {
  return (
    <Panel tone="tone-yellow" title="Energia aktywna">
      {days?.some((d) => d.energy_kcal != null) ? (
        <DayTable
          days={days}
          today={today}
          cells={[["Spalone", (d) => d.energy_kcal != null && `${d.energy_kcal.toLocaleString("pl-PL")} kcal`]]}
        />
      ) : (
        <NoData what="spalonych kalorii" />
      )}
      <p className="muted">
        To kalorie z ruchu, bez spoczynkowych. Opaska szacuje je z dużym błędem, więc nie zmieniają
        celu kalorii.
      </p>
    </Panel>
  );
}

/** Ostatnie 7 dni od najnowszego; brak pomiaru to kreska, nigdy zero. */
function DayTable<T extends { date: string }>({
  days,
  today,
  cells,
}: {
  days: T[];
  today: string;
  cells: [name: string, value: (day: T) => string | false | undefined][];
}) {
  return (
    <table className="hlth-days">
      <thead>
        <tr>
          <th scope="col">Dzień</th>
          {cells.map(([name]) => (
            <th key={name} scope="col">
              {name}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {[...days].reverse().map((d) => (
          <tr key={d.date}>
            <th scope="row">{dayLabel(d.date, today)}</th>
            {cells.map(([name, value]) => (
              <td key={name}>{value(d) || "–"}</td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
