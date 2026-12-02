import { useQuery } from "@tanstack/react-query";
import { type HealthSteps, api } from "../../lib/api";
import { dayLabel, toIsoDay } from "../../lib/diary";
import { stepsText } from "../../lib/steps";

/** Kroki z Apple Zdrowie (02.12.2026): ostatni tydzień i średnia, której używa profil. */
export function StepsCard() {
  const today = toIsoDay(new Date());
  const steps = useQuery({
    queryKey: ["health-steps", today],
    queryFn: () => api.get<HealthSteps>(`/api/health/steps?today=${today}`),
  });
  const data = steps.data;
  if (!data) return null;
  const any = data.days.some((d) => d.steps != null);
  return (
    <section className="card">
      <h2>Kroki</h2>
      {data.average != null ? (
        <p className="wt-now">
          <strong>{stepsText(data.average)}</strong>
          <span className="muted">średnio z {data.average_days} dni, liczy się do planu kalorii</span>
        </p>
      ) : (
        <p className="muted">
          {any
            ? `Średnia pojawi się po ${data.min_days} dniach z krokami (jest ${data.average_days}). Do tego czasu profil liczy kroki wpisane ręcznie.`
            : "Kroki przychodzą ze skrótu „BarbellOS Sync”. Jak go zbudować, jest poniżej."}
        </p>
      )}
      {any && (
        <table>
          <tbody>
            {[...data.days].reverse().map((d) => (
              <tr key={d.date}>
                <th scope="row">{dayLabel(d.date, today)}</th>
                <td>{d.steps == null ? "brak danych" : stepsText(d.steps)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
