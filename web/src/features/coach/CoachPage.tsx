import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { AI_USAGE_KEY } from "../../lib/aiLimits";
import { type Coach, type CoachFact, type CoachNote, type CoachScope, api } from "../../lib/api";
import { AREA_LABELS, KIND_LABELS, periodLabel, splitFacts } from "../../lib/coach";
import { dayLabel, shiftDay, toIsoDay } from "../../lib/diary";
import { coachQueryKey } from "../../lib/offline";

const SCOPES: { id: CoachScope; label: string }[] = [
  { id: "day", label: "Dzień" },
  { id: "week", label: "Tydzień" },
];

/** Coach (etap 5): fakty policzone przez serwer i komentarz modelu na żądanie. */
export function CoachPage() {
  const today = toIsoDay(new Date());
  const [scope, setScope] = useState<CoachScope>("week");
  // Ostatni pełny dzień: dzisiejszy dziennik zwykle jest jeszcze w połowie.
  const [date, setDate] = useState(() => shiftDay(today, -1));
  const coach = useQuery({
    queryKey: coachQueryKey(scope, date),
    queryFn: () => api.get<Coach>(`/api/coach/${scope}/${date}`),
  });
  const week = scope === "week";
  const step = week ? 7 : 1;
  const next = shiftDay(date, step);

  return (
    <>
      <fieldset className="segmented coach-scope">
        {SCOPES.map(({ id, label }) => (
          <label key={id} className={scope === id ? "active" : ""}>
            <input
              type="radio"
              name="coach-scope"
              checked={scope === id}
              onChange={() => setScope(id)}
            />
            {label}
          </label>
        ))}
      </fieldset>
      <nav className="daynav" aria-label={week ? "Tydzień" : "Dzień"}>
        <button
          type="button"
          aria-label={week ? "Poprzedni tydzień" : "Poprzedni dzień"}
          onClick={() => setDate(shiftDay(date, -step))}
        >
          ‹
        </button>
        <div>
          <strong>{week ? periodLabel(date) : dayLabel(date, today)}</strong>
        </div>
        <button
          type="button"
          aria-label={week ? "Następny tydzień" : "Następny dzień"}
          disabled={date >= today}
          onClick={() => setDate(next > today ? today : next)}
        >
          ›
        </button>
      </nav>

      {coach.isLoading && <p className="muted">Wczytywanie…</p>}
      {!coach.data && coach.isPaused && <p className="muted">Ten okres wczyta się po powrocie sieci.</p>}
      {coach.error && !coach.data && <p className="error">{coach.error.message}</p>}
      {coach.data && (
        <>
          <Facts facts={coach.data.facts} />
          {/* Inny okres to inny komentarz: błąd i stan przycisku nie przechodzą dalej. */}
          <Comment key={`${scope}-${date}`} coach={coach.data} />
        </>
      )}
    </>
  );
}

function Facts({ facts }: { facts: CoachFact[] }) {
  const { check, rest } = splitFacts(facts);
  if (facts.length === 0) {
    return <p className="muted">Nie ma tu wpisów. Zapisz posiłki albo trening z tego okresu.</p>;
  }
  return (
    <>
      {check.length > 0 && <FactList title="Do sprawdzenia" facts={check} />}
      {rest.length > 0 && (
        <FactList title={check.length > 0 ? "Pozostałe" : "Jak poszło"} facts={rest} />
      )}
    </>
  );
}

/** Znacznik jak lampka sędziego: pełna, pusta albo z wykrzyknikiem. */
function FactList({ title, facts }: { title: string; facts: CoachFact[] }) {
  return (
    <section className="coach-facts">
      <h2>{title}</h2>
      <ul>
        {facts.map((f) => (
          <li key={f.key} data-kind={f.kind}>
            <span className="coach-lamp" role="img" aria-label={KIND_LABELS[f.kind]}>
              {f.kind === "warn" ? "!" : ""}
            </span>
            <p>{f.text}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Comment({ coach }: { coach: Coach }) {
  const client = useQueryClient();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { scope, date, note, facts } = coach;
  const sendable = facts.some((f) => coach.share_health || !f.health);

  // Komentarz wymaga sieci i nie jest zapisem użytkownika, więc nie trafia do kolejki offline.
  async function ask() {
    setBusy(true);
    setError(null);
    try {
      const result = await api.post<Coach>(`/api/coach/${scope}/${date}`);
      client.setQueryData(coachQueryKey(scope, date), result);
      void client.invalidateQueries({ queryKey: AI_USAGE_KEY });
    } catch (e) {
      setError(e instanceof Error ? e.message : "Nie udało się pobrać komentarza.");
    } finally {
      setBusy(false);
    }
  }

  if (!note && !sendable) return null;
  return (
    <section className="card coach-comment" aria-busy={busy}>
      {note ? <Note note={note} /> : <h2>Komentarz</h2>}
      {!note && <p className="muted">Model przeczyta fakty powyżej i powie, co z nich wynika.</p>}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {sendable && (
        <button type="button" onClick={() => void ask()} disabled={busy}>
          {busy ? "Czytam fakty…" : note ? "Skomentuj ponownie (AI)" : "Skomentuj (AI)"}
        </button>
      )}
    </section>
  );
}

function Note({ note }: { note: CoachNote }) {
  return (
    <>
      <h2>{note.headline}</h2>
      {note.observations.map((o) => (
        <p key={o.text}>
          <strong>{AREA_LABELS[o.area]}:</strong> {o.text}
        </p>
      ))}
      {note.next_steps.length > 0 && (
        <>
          <h3>Co zrobić</h3>
          <ul>
            {note.next_steps.map((s) => (
              <li key={s}>{s}</li>
            ))}
          </ul>
        </>
      )}
      {note.stale && <p className="muted">Dane zmieniły się od tego komentarza.</p>}
    </>
  );
}
