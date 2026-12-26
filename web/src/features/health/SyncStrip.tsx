import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { type HealthTypeSummary, api } from "../../lib/api";
import { waitText } from "../../lib/bento";
import { sampleText } from "../../lib/heart";
import { syncText, syncTone } from "../../lib/shell";
import { SHORTCUT_NAME, SHORTCUT_URL } from "../../lib/shortcut";
import { useToday } from "../../lib/useToday";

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

/**
 * Pasek synchronizacji: kiedy skrót ostatnio coś przysłał. Co dokładnie dotarło z Apple Health,
 * widać dopiero po rozwinięciu. `startOpen` podają tylko testy.
 */
export function SyncStrip({ startOpen = false }: { startOpen?: boolean }) {
  const today = useToday();
  const [open, setOpen] = useState(startOpen);
  const summary = useQuery({
    queryKey: ["health-summary"],
    queryFn: () => api.get<HealthTypeSummary[]>("/api/health/summary"),
  });
  const rows = summary.data;
  const text = summary.isLoading ? "Sprawdzam dane…" : syncText(rows, today);
  const tone = syncTone(rows, today);
  const wait = waitText(summary);

  return (
    <section className="hlth-sync" aria-label="Synchronizacja z Apple Health">
      <div className="hlth-syncbar">
        <button
          type="button"
          aria-expanded={open}
          aria-controls={open ? "hlth-sync-details" : undefined}
          aria-label={`${text}. Szczegóły synchronizacji`}
          onClick={() => setOpen(!open)}
        >
          <i className={tone} aria-hidden="true" />
          <span>{text}</span>
          <svg aria-hidden="true" viewBox="0 0 24 24">
            <path d="M6 9l6 6 6-6" />
          </svg>
        </button>
        <a className="button" href={SHORTCUT_URL} aria-label="Uruchom skrót synchronizacji">
          ↻ Skrót
        </a>
      </div>
      {open && (
        <div className="hlth-syncmore" id="hlth-sync-details">
          <h2>Dane z Apple Health</h2>
          {wait && <p className={summary.error ? "error" : "muted"}>{wait}</p>}
          {rows?.length === 0 && <p className="muted">Serwer nie dostał jeszcze żadnych danych.</p>}
          {rows && rows.length > 0 && (
            <table>
              <thead>
                <tr>
                  <th scope="col">Typ</th>
                  <th scope="col">Próbek</th>
                  <th scope="col">Ostatnia</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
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
          <p className="muted">
            Dane wysyła skrót „{SHORTCUT_NAME}”. Instrukcja jego budowy jest w repozytorium, w pliku
            shortcuts/README.md.
          </p>
          <button type="button" onClick={() => summary.refetch()} disabled={summary.isFetching}>
            Odśwież
          </button>
        </div>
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
