import { useQuery } from "@tanstack/react-query";
import { AI_USAGE_KEY, TIER_LABEL, limitShare, limitState, limitText } from "../../lib/aiLimits";
import { type AiLimit, type AiUsage, api } from "../../lib/api";

const TASK_LABELS: Record<string, string> = {
  label_to_food: "Zdjęcie etykiety",
  supplement_label: "Etykieta suplementu",
  meal_photo: "Zdjęcie posiłku",
  text_to_items: "Opis posiłku",
  day_summary: "Podsumowanie dnia",
  week_review: "Przegląd tygodnia",
  food_query: "Tłumaczenie nazw do tabel USDA",
  generic_names: "Polskie nazwy z tabel USDA",
  plan_build: "Plan treningowy z AI",
  plan_review: "Ocena własnego planu (AI)",
};

/**
 * AI w bieżącym miesiącu: limity planu konta (etap 8, krok 4) i licznik kosztów (etap 2).
 * Liczby są z serwera, koszt według cennika płatnego poziomu.
 */
export function AiUsageCard() {
  const usage = useQuery({
    queryKey: AI_USAGE_KEY,
    queryFn: () => api.get<AiUsage>("/api/ai/usage"),
  });
  if (!usage.data) return null;
  const { runs, cost_usd, by_task, month, tier, limits } = usage.data;
  return (
    <section className="card">
      <h2>AI w tym miesiącu</h2>
      <ul className="ailimits">
        {limits.map((limit) => (
          <LimitRow key={limit.key} limit={limit} />
        ))}
      </ul>
      <p className="muted">
        Plan {TIER_LABEL[tier]}. Liczą się tylko udane odpowiedzi, a licznik zeruje się 1. dnia miesiąca.
      </p>
      {runs === 0 ? (
        <p className="muted">Jeszcze nie używałeś funkcji AI w {month}.</p>
      ) : (
        <>
          <h3>Wywołania modelu</h3>
          <table>
            <tbody>
              {by_task.map((t) => (
                <tr key={t.task}>
                  <th scope="row">
                    {TASK_LABELS[t.task] ?? t.task}
                    {t.failed > 0 && <span className="muted"> (nieudane: {t.failed})</span>}
                  </th>
                  <td>{t.runs}×</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="muted">
            Według cennika płatnego poziomu: {cost_usd.toLocaleString("pl-PL", { maximumFractionDigits: 4 })}{" "}
            USD. Na darmowym kluczu Gemini płacisz 0 zł.
          </p>
        </>
      )}
    </section>
  );
}

function LimitRow({ limit }: { limit: AiLimit }) {
  const state = limitState(limit);
  return (
    <li className={`ailimit ${state}`}>
      <span className="ailimitname">{limit.label}</span>
      <span className="ailimitvalue">{limitText(limit)}</span>
      {state !== "locked" && (
        <span className="ailimitbar" aria-hidden="true">
          <span style={{ width: `${limitShare(limit) * 100}%` }} />
        </span>
      )}
      {state === "full" && <span className="ailimitnote">Wykorzystany. Nowy limit od 1. dnia miesiąca.</span>}
    </li>
  );
}
