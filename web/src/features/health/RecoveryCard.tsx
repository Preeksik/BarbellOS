import { useQuery } from "@tanstack/react-query";
import { type HealthRecovery, api } from "../../lib/api";
import { dayLabel, toIsoDay } from "../../lib/diary";
import { STATE_LABELS, sleepText, valueText } from "../../lib/recovery";

/** Wskaźnik regeneracji (06.12.2026): stan na rano, sygnały i ostatni tydzień nocy. */
export function RecoveryCard() {
  const today = toIsoDay(new Date());
  const recovery = useQuery({
    queryKey: ["health-recovery", today],
    queryFn: () => api.get<HealthRecovery>(`/api/health/recovery?today=${today}`),
  });
  const data = recovery.data;
  if (!data) return null;
  const anyNight = data.nights.some(
    (n) => n.sleep_min != null || n.hrv_ms != null || n.resting_hr != null,
  );
  // Przed opaską karta zajmuje jedną linijkę, żeby nie spychać wagi i kroków.
  if (data.state === "collecting" && data.collected === 0 && data.signals.length === 0) {
    return (
      <section className="card recovery">
        <h2>Regeneracja</h2>
        <p className="muted">
          Sen, HRV i tętno spoczynkowe przyjdą z opaski przez ten sam skrót co waga i kroki.
          Wskaźnik ruszy po {data.needed} nocach, bo porównuje każdą noc z Twoimi średnimi.
        </p>
      </section>
    );
  }
  return (
    <section className={`card recovery recovery-${data.state}`}>
      <h2>Regeneracja</h2>
      <p className="recovery-state">
        <strong>{STATE_LABELS[data.state]}</strong>
        <span>{data.headline}</span>
      </p>

      {data.signals.length > 0 && (
        <table className="recovery-signals">
          <thead>
            <tr>
              <th scope="col">Pomiar</th>
              <th scope="col">Ta noc</th>
              <th scope="col">Zwykle</th>
            </tr>
          </thead>
          <tbody>
            {data.signals.map((s) => (
              <tr key={s.key} className={s.flagged ? "flagged" : undefined}>
                <th scope="row">{s.name}</th>
                <td>
                  {s.today ?? "brak"}
                  {s.flagged && <span className="recovery-flag">odbiega od normy</span>}
                </td>
                <td className="muted">{s.usual ?? "zbieram"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {anyNight && (
        <table>
          <caption>Ostatnie noce</caption>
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
      )}
    </section>
  );
}
