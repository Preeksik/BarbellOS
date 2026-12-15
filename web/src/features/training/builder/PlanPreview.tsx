import type { BuilderPreview } from "../../../lib/api";
import { FEEDBACK_MAX, canRefine, setsShare, weekdayLabel } from "../../../lib/builder";
import { PLAN_WRITES_WAITING } from "../PlanImport";

/**
 * Podgląd planu z kreatora przed zapisem: nazwa do zmiany, podsumowanie, co dopasowano,
 * ostrzeżenia, serie na partię w tygodniu i dni pierwszego tygodnia. Wszystko policzył serwer.
 */
export function PlanPreview({
  preview,
  name,
  onName,
  pending,
  saving,
  error,
  onBack,
  onSave,
  onClose,
  refine,
}: {
  preview: BuilderPreview;
  name: string;
  onName: (name: string) => void;
  /** Niewysłane zapisy do aktywnego planu: zapis nowego czeka, aż dotrą. */
  pending: number;
  saving: boolean;
  error: string | null;
  onBack: () => void;
  onSave: () => void;
  onClose?: () => void;
  /** Tylko plan z AI: prośba o poprawkę i ponowne wywołanie modelu. */
  refine?: {
    value: string;
    onChange: (value: string) => void;
    onSubmit: () => void;
    busy: boolean;
    error: string | null;
  };
}) {
  const { summary, warnings, plan } = preview;
  const maxSets = Math.max(0, ...summary.weekly_sets.map((g) => g.sets));
  const week = plan.weeks[0];
  const ai = Boolean(refine);
  const blocked = saving || Boolean(refine?.busy);

  return (
    <>
      <header className="bhead">
        <span className="bstepno">{ai ? "Podgląd planu z AI" : "Podgląd planu"}</span>
        {onClose && (
          <button type="button" className="link bclose" onClick={onClose}>
            Zamknij
          </button>
        )}
      </header>

      <label className="bname">
        <span className="bglabel">Nazwa planu</span>
        <input value={name} maxLength={128} onChange={(e) => onName(e.target.value)} />
      </label>

      <section className="bsum" aria-label="Podsumowanie">
        <p className="bsplit">{summary.split_label}</p>
        <dl className="bstats">
          <div>
            <dt>treningi w tygodniu</dt>
            <dd>{summary.sessions_per_week}</dd>
          </div>
          <div>
            <dt>tygodni</dt>
            <dd>{summary.weeks}</dd>
          </div>
          <div>
            <dt>na trening</dt>
            <dd>
              ~{summary.est_minutes}
              <small>min</small>
            </dd>
          </div>
        </dl>
      </section>

      {preview.rationale && (
        <section className="brationale">
          <h3>Dlaczego taki plan</h3>
          <p>{preview.rationale}</p>
        </section>
      )}

      {summary.adaptations.length > 0 && (
        <section className="bblock">
          <h3>Co dopasowaliśmy</h3>
          <ul className="badapt">
            {summary.adaptations.map((text) => (
              <li key={text}>{text}</li>
            ))}
          </ul>
        </section>
      )}

      {warnings.length > 0 && (
        <section className="bblock">
          <h3>Zwróć uwagę</h3>
          <ul className="bwarns">
            {warnings.map((text) => (
              <li key={text}>{text}</li>
            ))}
          </ul>
        </section>
      )}

      <section className="bblock">
        <h3>Serie na partię w tygodniu</h3>
        <ul className="bsets">
          {summary.weekly_sets.map((g) => (
            <li key={g.group}>
              <span className="bsetname">{g.label}</span>
              <div className="bar bsetbar" aria-hidden="true">
                <div style={{ width: `${setsShare(g.sets, maxSets) * 100}%` }} />
              </div>
              <span className="bsetnum">{g.sets}</span>
            </li>
          ))}
        </ul>
      </section>

      {week && (
        <section className="bblock">
          <h3>Pierwszy tydzień</h3>
          <div className="bdays">
            {week.days.map((day) => (
              <details key={day.code} className="bday">
                <summary>
                  <span className="bdaywd">{weekdayLabel(String(plan.meta.start_date), day.day_offset)}</span>
                  <span className="bdaytitle">{day.title}</span>
                  <span className="bdaymeta">
                    {day.exercises.length} ćw., ~{day.minutes} min
                  </span>
                </summary>
                <ol className="bexes">
                  {day.exercises.map((ex) => (
                    <li key={ex.name}>
                      <span className="bexname">{ex.name}</span>
                      <span className="bexdose">
                        {ex.sets} × {ex.reps}
                        {ex.rpe && <small> RPE {ex.rpe}</small>}
                      </span>
                    </li>
                  ))}
                </ol>
              </details>
            ))}
          </div>
        </section>
      )}

      {refine && (
        <section className="brefine">
          <label>
            <span className="bglabel">Popraw z AI</span>
            <textarea
              rows={2}
              maxLength={FEEDBACK_MAX}
              placeholder="Np. za dużo na nogi, zamień hip thrust na uginanie nóg"
              value={refine.value}
              disabled={refine.busy}
              onChange={(e) => refine.onChange(e.target.value)}
            />
          </label>
          {refine.busy && <p className="bwait">AI poprawia plan, to trwa zwykle kilkanaście sekund.</p>}
          {refine.error && <p className="error">{refine.error}</p>}
          <button
            type="button"
            className="bfix"
            disabled={refine.busy || saving || !canRefine(refine.value)}
            onClick={refine.onSubmit}
          >
            {refine.busy ? "AI poprawia plan…" : "Popraw plan"}
          </button>
        </section>
      )}

      <div className="bfoot">
        {pending > 0 && <p className="muted">{PLAN_WRITES_WAITING}</p>}
        {error && <p className="error">{error}</p>}
        <div className="bactions">
          <button type="button" className="bback" disabled={blocked} onClick={onBack}>
            Zmień odpowiedzi
          </button>
          <button type="button" className="bgo" disabled={blocked || pending > 0} onClick={onSave}>
            {saving ? "Zapisuję…" : "Zapisz i aktywuj plan"}
          </button>
        </div>
      </div>
    </>
  );
}
