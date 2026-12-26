import { useQuery } from "@tanstack/react-query";
import { type HealthTypeSummary, api } from "../../lib/api";
import { sampleText } from "../../lib/heart";
import { BandCards } from "./BandCards";
import { RecoveryCard } from "./RecoveryCard";
import { StepsCard } from "./StepsCard";
import { WeightView } from "./WeightView";

// Nazwa musi być identyczna z nazwą skrótu w aplikacji Skróty (shortcuts/README.md).
const SHORTCUT_NAME = "BarbellOS Sync";
const SHORTCUT_URL = `shortcuts://run-shortcut?name=${encodeURIComponent(SHORTCUT_NAME)}`;

const TYPE_LABELS: Record<string, string> = {
  weight: "Masa ciała",
  body_fat: "Tkanka tłuszczowa",
  steps: "Kroki",
  active_energy: "Energia aktywna",
  sleep: "Sen",
  hrv: "HRV",
  resting_hr: "Tętno spoczynkowe",
  heart_rate: "Tętno",
  spo2: "Saturacja",
};

export function HealthPage() {
  return (
    <>
      <RecoveryCard />
      <WeightView />
      <BandCards />
      <StepsCard />
      <AppleHealth />
    </>
  );
}

/** Próba B: co i kiedy dotarło z Apple Health przez automatyzację Skrótów. */
function AppleHealth() {
  const summary = useQuery({
    queryKey: ["health-summary"],
    queryFn: () => api.get<HealthTypeSummary[]>("/api/health/summary"),
  });

  return (
    <section className="card">
      <h2>Dane z Apple Health</h2>
      <p className="muted">
        Dane wysyła skrót „{SHORTCUT_NAME}". Instrukcja budowy skrótu jest w repozytorium,
        w pliku shortcuts/README.md.
      </p>
      <div className="row">
        <a className="button primary" href={SHORTCUT_URL}>
          Uruchom skrót
        </a>
        <button type="button" onClick={() => summary.refetch()} disabled={summary.isFetching}>
          Odśwież
        </button>
      </div>

      {summary.error && <p className="error">{summary.error.message}</p>}
      {summary.data?.length === 0 && <p className="muted">Serwer nie dostał jeszcze żadnych danych.</p>}
      {summary.data && summary.data.length > 0 && (
        <table>
          <thead>
            <tr>
              <th scope="col">Typ</th>
              <th scope="col">Próbek</th>
              <th scope="col">Ostatnia</th>
            </tr>
          </thead>
          <tbody>
            {summary.data.map((row) => (
              <tr key={row.type}>
                <th scope="row">{TYPE_LABELS[row.type] ?? row.type}</th>
                <td>{row.count}</td>
                <td>
                  {sampleText(row)}
                  <br />
                  <span className="muted">
                    {formatDate(row.last_starts_at)}
                    {row.source && ` (${row.source === "health_day" ? "suma dnia" : row.source})`}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}

function formatDate(iso: string | null): string {
  if (!iso) return "";
  return new Date(iso).toLocaleString("pl-PL", {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}
