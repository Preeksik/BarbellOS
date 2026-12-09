import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api, type TechniqueLift, type TechniqueResult } from "../../lib/api";
import { mutationKeys, TECHNIQUE_RESULTS_KEY } from "../../lib/offline";
import { dayCodeLabel, shortDay } from "../../lib/training";
import { stillAlt } from "./VideoCheck";

const FILTERS: { id: TechniqueLift | "all"; label: string }[] = [
  { id: "all", label: "Wszystkie" },
  { id: "squat", label: "Przysiad" },
  { id: "bench", label: "Ława" },
  { id: "deadlift", label: "Martwy" },
];

/**
 * Trening → Wideo: zapisane analizy, od najnowszej (09.12.2026). Główną liczbę i zmianę
 * względem poprzedniej analizy tego boju liczy serwer; tu tylko je pokazujemy.
 */
export function TechniqueHistory() {
  const [filter, setFilter] = useState<TechniqueLift | "all">("all");
  const results = useQuery({
    queryKey: TECHNIQUE_RESULTS_KEY,
    queryFn: () => api.get<TechniqueResult[]>("/api/technique/results"),
  });
  const remove = useMutation<void, Error, string>({ mutationKey: mutationKeys.techniqueDelete });
  const all = results.data ?? [];
  const shown = filter === "all" ? all : all.filter((r) => r.lift === filter);

  return (
    <section className="card vid-history">
      <h2>Zapisane analizy</h2>
      {results.isPending && !results.isPaused && <p className="muted">Wczytuję…</p>}
      {results.isPaused && !results.data && <p className="muted">Historia wczyta się po powrocie sieci.</p>}
      {results.isError && <p className="error">Nie udało się wczytać historii.</p>}
      {results.data && all.length === 0 && (
        <p className="muted">
          Brak zapisanych analiz. Otwórz „Wideo” na karcie przysiadu, ławy albo martwego w sesji i po analizie stuknij
          „Zapisz przy ćwiczeniu”. Zapis to same liczby i małe zdjęcia, bez nagrania.
        </p>
      )}
      {all.length > 0 && (
        <>
          <fieldset className="segmented vid-lift">
            <legend className="visually-hidden">Który bój</legend>
            {FILTERS.map((f) => (
              <label key={f.id} className={filter === f.id ? "active" : ""}>
                <input
                  type="radio"
                  name="video-history"
                  checked={filter === f.id}
                  onChange={() => setFilter(f.id)}
                />
                {f.label}
              </label>
            ))}
          </fieldset>
          {shown.length === 0 && <p className="muted">Brak analiz tego boju.</p>}
          <ol className="vid-hist">
            {shown.map((r) => (
              <li key={r.id} className="vid-hist-item">
                {r.thumb && r.thumb_n !== null ? (
                  <img src={r.thumb} alt={stillAlt(r.lift, r.thumb_n)} />
                ) : (
                  <span className="vid-rep-blank" aria-hidden="true" />
                )}
                <div>
                  <p className="vid-hist-head">
                    {shortDay(r.session_date)} · {dayCodeLabel(r.session_code)} · {r.exercise}
                  </p>
                  <p className="vid-hist-main">{r.headline}</p>
                  {r.change && <p className="vid-hist-change">{r.change}</p>}
                  <details>
                    <summary>Szczegóły</summary>
                    <p className="muted">{r.summary}</p>
                    <ol className="vid-hist-reps">
                      {r.reps.map((rep) => (
                        <li key={rep.n}>{rep.text}</li>
                      ))}
                    </ol>
                    <button
                      type="button"
                      className="danger"
                      onClick={() => {
                        if (window.confirm("Usunąć tę analizę? Nagranie i tak zostało tylko na telefonie.")) {
                          remove.mutate(r.id);
                        }
                      }}
                    >
                      Usuń analizę
                    </button>
                  </details>
                </div>
              </li>
            ))}
          </ol>
        </>
      )}
    </section>
  );
}
