import { useQuery } from "@tanstack/react-query";
import { type HealthRecovery, api } from "../../lib/api";
import { waitText } from "../../lib/bento";
import { dayLabel } from "../../lib/diary";
import { RECOVERY_TONE, STATE_LABELS, recoveryBadge, signalTiles, sleepText, valueText } from "../../lib/recovery";
import { useToday } from "../../lib/useToday";
import { Figure } from "./Figure";

/** Wskaźnik regeneracji (06.12.2026): stan na rano z poświatą w kolorze stanu i pomiary z nocy. */
export function RecoveryCard() {
  const today = useToday();
  const recovery = useQuery({
    queryKey: ["health-recovery", today],
    queryFn: () => api.get<HealthRecovery>(`/api/health/recovery?today=${today}`),
  });
  const data = recovery.data;
  if (!data) {
    return (
      <section className="card">
        <h2>Regeneracja</h2>
        <p className={recovery.error ? "error" : "muted"}>{waitText(recovery)}</p>
      </section>
    );
  }
  // Przed opaską karta zajmuje jedną linijkę, żeby nie spychać kafelków.
  if (data.state === "collecting" && data.collected === 0 && data.signals.length === 0) {
    return (
      <section className="card">
        <h2>Regeneracja</h2>
        <p className="muted">
          Sen, HRV i tętno spoczynkowe przyjdą z opaski przez ten sam skrót co waga i kroki.
          Wskaźnik ruszy po {data.needed} nocach, bo porównuje każdą noc z Twoimi średnimi.
        </p>
      </section>
    );
  }
  const badge = recoveryBadge(data);
  const tone = RECOVERY_TONE[data.state];
  const anyNight = data.nights.some(
    (n) => n.sleep_min != null || n.hrv_ms != null || n.resting_hr != null,
  );
  return (
    <section className={tone ? `card hlth-hero hlth-ink ${tone}` : "card hlth-hero"}>
      <h2>Regeneracja</h2>
      <div className="hlth-state">
        <strong>{STATE_LABELS[data.state]}</strong>
        {badge && <span>{badge}</span>}
      </div>
      <p>{data.headline}</p>

      {data.signals.length > 0 && (
        <ul className="hlth-signals">
          {signalTiles(data.signals).map((s) => (
            <li key={s.key} className={s.flagged ? "hlth-flagged" : undefined}>
              <span>{s.label}</span>
              <Figure text={s.today ?? "–"} />
              {/* Twarde spacje: „7 h 08 min” przechodzi do nowej linii w całości. */}
              <small>{s.usual ? `zwykle ${s.usual.replace(/ /g, "\u00a0")}` : "zbieram"}</small>
              {s.flagged && <em>odbiega od normy</em>}
            </li>
          ))}
        </ul>
      )}

      {anyNight && (
        <details>
          <summary>Ostatnie noce</summary>
          <table className="hlth-days">
            <thead>
              <tr>
                <th scope="col">Rano</th>
                <th scope="col">Sen</th>
                <th scope="col">HRV</th>
                <th scope="col">Tętno</th>
              </tr>
            </thead>
            <tbody>
              {[...data.nights].reverse().map((n) => (
                <tr key={n.date}>
                  <th scope="row">{dayLabel(n.date, today)}</th>
                  <td>{sleepText(n.sleep_min)}</td>
                  <td>{valueText(n.hrv_ms, " ms")}</td>
                  <td>{valueText(n.resting_hr, "/min")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      )}
    </section>
  );
}
