import { useLayoutEffect, useRef, useState } from "react";
import type { BuilderCatalog } from "../../../lib/api";
import {
  EXPERIENCE_OPTIONS,
  GOAL_OPTIONS,
  MANUAL_MAX_DAYS,
  MANUAL_MAX_EXERCISES,
  type ManualDraft,
  NOTES_MAX,
  WEEKDAY_LABELS,
  WEEKS_OPTIONS,
  addDay,
  addExercise,
  manualError,
  moveExercise,
  removeDay,
  removeExercise,
  updateDay,
  updateExercise,
} from "../../../lib/builder";
import { ExercisePicker } from "./ExercisePicker";

/**
 * Plan własny (etap 7, krok 4): dni tygodnia, ćwiczenia z katalogu albo własne, serie,
 * powtórzenia i RPE. Kolejność zmienia się przyciskami ↑ / ↓. Czas, serie na partię
 * i ostrzeżenia policzy serwer w podglądzie; tu są tylko braki, które blokują podgląd.
 */
export function ManualBuilder({
  draft,
  aiLocked = false,
  onChange,
  catalog,
  catalogError,
  busy,
  error,
  onSubmit,
  onClose,
}: {
  draft: ManualDraft;
  /** Konto Free: bez uwag dla AI, bo ocena planu jest w planie Pro. */
  aiLocked?: boolean;
  onChange: (draft: ManualDraft) => void;
  catalog: BuilderCatalog | undefined;
  catalogError: string | null;
  busy: boolean;
  error: string | null;
  onSubmit: () => void;
  onClose: () => void;
}) {
  const rootRef = useRef<HTMLDivElement>(null);
  const [pickerFor, setPickerFor] = useState<string | null>(null);
  // Po wyborze ćwiczeń ekran wraca w to samo miejsce listy dni.
  const savedScroll = useRef(0);
  const scroller = () => rootRef.current?.closest("main") ?? null;
  useLayoutEffect(() => {
    scroller()?.scrollTo({ top: pickerFor ? 0 : savedScroll.current });
  }, [pickerFor]);

  const blocker = manualError(draft);
  const picking = pickerFor ? draft.days.find((d) => d.id === pickerFor) : undefined;

  if (picking && catalog) {
    const index = draft.days.indexOf(picking);
    return (
      <div ref={rootRef} className="mbuilder">
        <ExercisePicker
          catalog={catalog}
          dayTitle={picking.title.trim() || `Dzień ${index + 1}`}
          inDay={picking.exercises}
          onAdd={(exercise) => onChange(addExercise(draft, picking.id, exercise))}
          onDone={() => setPickerFor(null)}
        />
      </div>
    );
  }

  const openPicker = (dayId: string) => {
    savedScroll.current = scroller()?.scrollTop ?? 0;
    setPickerFor(dayId);
  };
  const taken = draft.days.map((d) => d.weekday);

  return (
    <div ref={rootRef} className="mbuilder">
      <header className="bhead">
        <h2 className="bstitle">Własny plan</h2>
        <button type="button" className="link bclose" onClick={onClose}>
          Zamknij
        </button>
      </header>

      <label className="bname">
        <span className="bglabel">Nazwa planu</span>
        <input
          value={draft.name}
          maxLength={128}
          placeholder="Np. Mój plan 4×"
          onChange={(e) => onChange({ ...draft, name: e.target.value })}
        />
      </label>

      <div className="bgroup">
        <span className="bglabel">Długość bloku</span>
        <div className="bchips">
          {WEEKS_OPTIONS.map((weeks) => (
            <button
              key={weeks}
              type="button"
              className="bchip"
              aria-pressed={draft.weeks === weeks}
              onClick={() => onChange({ ...draft, weeks })}
            >
              {weeks} tyg.
            </button>
          ))}
        </div>
        <span className="bgnote">Przy 8 i 12 tygodniach ostatni tydzień bloku jest lżejszy.</span>
      </div>

      <label className="bdate">
        <span className="bglabel">Data startu</span>
        <input
          type="date"
          value={draft.start_date}
          onChange={(e) => onChange({ ...draft, start_date: e.target.value })}
        />
      </label>

      <details className="mgoal">
        <summary>
          <span>Cel i staż</span>
          <small className={aiLocked ? "plain" : undefined}>{aiLocked ? "przerwy i opis bloku" : "do oceny AI"}</small>
        </summary>
        <div className="mgoalbody">
          <div className="bgroup">
            <span className="bglabel">Cel</span>
            <div className="bchips">
              {GOAL_OPTIONS.map((o) => (
                <button
                  key={o.id}
                  type="button"
                  className="bchip"
                  aria-pressed={draft.goal === o.id}
                  onClick={() => onChange({ ...draft, goal: o.id })}
                >
                  {o.label}
                </button>
              ))}
            </div>
          </div>
          <div className="bgroup">
            <span className="bglabel">Staż</span>
            <div className="bchips">
              {EXPERIENCE_OPTIONS.map((o) => (
                <button
                  key={o.id}
                  type="button"
                  className="bchip"
                  aria-pressed={draft.experience === o.id}
                  onClick={() => onChange({ ...draft, experience: o.id })}
                >
                  {o.label}
                </button>
              ))}
            </div>
          </div>
          {!aiLocked && (
            <label className="bnotes bai">
              <span className="bglabel">Uwagi dla AI</span>
              <textarea
                rows={2}
                maxLength={NOTES_MAX}
                placeholder="Np. biegam we wtorki, chcę mocniejsze plecy"
                value={draft.notes}
                onChange={(e) => onChange({ ...draft, notes: e.target.value })}
              />
            </label>
          )}
          <span className="bgnote">Cel ustawia też przerwy w szacunku czasu i opis bloku.</span>
        </div>
      </details>

      {catalogError && <p className="error">{catalogError}</p>}

      {draft.days.map((day, dayIndex) => (
        <section key={day.id} className="mday" aria-label={day.title.trim() || `Dzień ${dayIndex + 1}`}>
          <div className="mdayhead">
            <input
              className="mdaytitle"
              aria-label="Nazwa dnia"
              value={day.title}
              maxLength={40}
              placeholder={`Dzień ${dayIndex + 1}`}
              onChange={(e) => onChange(updateDay(draft, day.id, { title: e.target.value }))}
            />
            {draft.days.length > 1 && (
              <button
                type="button"
                className="micon"
                aria-label={`Usuń dzień ${day.title.trim() || dayIndex + 1}`}
                onClick={() => onChange(removeDay(draft, day.id))}
              >
                ×
              </button>
            )}
          </div>
          <div className="bweek" role="group" aria-label="Dzień tygodnia">
            {WEEKDAY_LABELS.map((label, weekday) => {
              const mine = day.weekday === weekday;
              const other = !mine && taken.includes(weekday);
              return (
                <button
                  key={label}
                  type="button"
                  className={other ? "bwd mtaken" : "bwd"}
                  aria-pressed={mine}
                  disabled={other}
                  aria-label={other ? `${label}, zajęty przez inny dzień` : label}
                  onClick={() => onChange(updateDay(draft, day.id, { weekday }))}
                >
                  {label}
                </button>
              );
            })}
          </div>

          {day.exercises.length > 0 && (
            <ol className="mexes">
              {day.exercises.map((exercise, index) => (
                <li key={exercise.id} className="mex">
                  <div className="mexhead">
                    <span className="mexname">
                      {exercise.name}
                      <small>
                        {exercise.muscle_label}
                        {exercise.exercise_key ? "" : " · własne"}
                      </small>
                    </span>
                    <button
                      type="button"
                      className="micon"
                      aria-label={`${exercise.name} wyżej`}
                      disabled={index === 0}
                      onClick={() => onChange(moveExercise(draft, day.id, index, -1))}
                    >
                      ↑
                    </button>
                    <button
                      type="button"
                      className="micon"
                      aria-label={`${exercise.name} niżej`}
                      disabled={index === day.exercises.length - 1}
                      onClick={() => onChange(moveExercise(draft, day.id, index, 1))}
                    >
                      ↓
                    </button>
                    <button
                      type="button"
                      className="micon"
                      aria-label={`Usuń ${exercise.name}`}
                      onClick={() => onChange(removeExercise(draft, day.id, exercise.id))}
                    >
                      ×
                    </button>
                  </div>
                  <div className="mexdose">
                    <label>
                      <span>Serie</span>
                      <input
                        inputMode="numeric"
                        maxLength={2}
                        value={exercise.sets}
                        onChange={(e) =>
                          onChange(updateExercise(draft, day.id, exercise.id, { sets: e.target.value }))
                        }
                      />
                    </label>
                    <label>
                      <span>Powt.</span>
                      <input
                        maxLength={12}
                        value={exercise.reps}
                        onChange={(e) =>
                          onChange(updateExercise(draft, day.id, exercise.id, { reps: e.target.value }))
                        }
                      />
                    </label>
                    <label>
                      <span>RPE</span>
                      {/* Zwykła klawiatura jak w „Powt.”: numeryczna na iOS nie ma minusa do zakresu 7-8. */}
                      <input
                        maxLength={7}
                        placeholder="—"
                        value={exercise.rpe}
                        onChange={(e) =>
                          onChange(updateExercise(draft, day.id, exercise.id, { rpe: e.target.value }))
                        }
                      />
                    </label>
                  </div>
                </li>
              ))}
            </ol>
          )}

          <button
            type="button"
            className="madd"
            disabled={!catalog || day.exercises.length >= MANUAL_MAX_EXERCISES}
            onClick={() => openPicker(day.id)}
          >
            {catalog ? "+ Dodaj ćwiczenie" : "Wczytuję katalog ćwiczeń…"}
          </button>
        </section>
      ))}

      {draft.days.length < MANUAL_MAX_DAYS && (
        <button type="button" className="madday" onClick={() => onChange(addDay(draft))}>
          + Dodaj dzień
        </button>
      )}

      <div className="bfoot">
        {blocker && <p className="bwarn">{blocker}</p>}
        {error && <p className="error">{error}</p>}
        <div className="bactions">
          <button type="button" className="bgo" disabled={Boolean(blocker) || busy} onClick={onSubmit}>
            {busy ? "Liczę plan…" : "Pokaż podgląd"}
          </button>
        </div>
      </div>
    </div>
  );
}
