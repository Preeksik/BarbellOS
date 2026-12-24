import type { ReactNode } from "react";
import type { BuilderAnswers } from "../../../lib/api";
import {
  type BuilderMode,
  DAYS_OPTIONS,
  EQUIPMENT_OPTIONS,
  EXPERIENCE_OPTIONS,
  GOAL_OPTIONS,
  INJURY_OPTIONS,
  MINUTES_OPTIONS,
  PRIORITY_OPTIONS,
  SPORT_OPTIONS,
  STEP_TITLES,
  WEEKDAY_LABELS,
  WEEKS_OPTIONS,
  WIZARD_STEPS,
  moveStep,
  notesHint,
  stepError,
  submitLabel,
  toggled,
} from "../../../lib/builder";

type Patch = Partial<BuilderAnswers>;

/**
 * Kwestionariusz w czterech krokach, wspólny dla gotowych planów i planu z AI. Odpowiedzi
 * trzyma `PlanBuilder`, więc powrót z podglądu („Zmień odpowiedzi”) niczego nie gubi.
 * Podpowiedzi z Profilu nie zmieniają Profilu.
 */
export function PlanWizard({
  mode,
  aiLocked = false,
  step,
  answers: a,
  fromProfile,
  busy,
  error,
  onStep,
  onChange,
  onSubmit,
  onFallback,
  onClose,
}: {
  mode: BuilderMode;
  /** Konto Free: podpowiedź przy uwagach mówi, że czyta je tylko plan z AI (Pro). */
  aiLocked?: boolean;
  step: number;
  answers: BuilderAnswers;
  fromProfile: boolean;
  busy: boolean;
  error: string | null;
  onStep: (step: number) => void;
  onChange: (patch: Patch) => void;
  onSubmit: () => void;
  /** Plan z AI się nie udał: te same odpowiedzi do gotowych planów. */
  onFallback: () => void;
  onClose: () => void;
}) {
  const ai = mode === "ai";
  const blocker = stepError(step, a);
  const last = step === WIZARD_STEPS;

  return (
    <>
      <header className="bhead">
        <div className="bsteps">
          <span className="bdots" aria-hidden="true">
            {Array.from({ length: WIZARD_STEPS }, (_, i) => (
              <span key={i} className={i + 1 < step ? "bdot past" : i + 1 === step ? "bdot cur" : "bdot"} />
            ))}
          </span>
          <span className="bstepno">
            Krok {step} z {WIZARD_STEPS}
          </span>
        </div>
        <button type="button" className="link bclose" onClick={onClose}>
          Zamknij
        </button>
      </header>
      <h2 className="bstitle">{STEP_TITLES[step - 1]}</h2>
      {fromProfile && step <= 2 && <p className="bhint">Podpowiedziane z Profilu — możesz zmienić.</p>}

      {step === 1 && (
        <>
          <Group label="Cel">
            <Tiles options={GOAL_OPTIONS} value={a.goal} onPick={(goal) => onChange({ goal })} />
          </Group>
          <Group label="Staż na siłowni">
            <Tiles options={EXPERIENCE_OPTIONS} value={a.experience} onPick={(experience) => onChange({ experience })} />
          </Group>
        </>
      )}

      {step === 2 && (
        <>
          <Group label="Treningi siłowe w tygodniu">
            <Numbers
              options={DAYS_OPTIONS}
              value={a.days_per_week}
              label={(n) => `${n}`}
              onPick={(days_per_week) => onChange({ days_per_week })}
            />
          </Group>
          <Group label="W które dni" note="Opcjonalnie. Bez wyboru dni dobierzemy sami.">
            <Weekdays value={a.preferred_weekdays ?? []} onChange={(d) => onChange({ preferred_weekdays: d })} />
          </Group>
          <Group label="Długość treningu">
            <Numbers
              options={MINUTES_OPTIONS}
              value={a.session_minutes}
              label={(m) => `${m}`}
              aria={(m) => `${m} minut`}
              unit="min"
              onPick={(session_minutes) => onChange({ session_minutes })}
            />
          </Group>
          <Group label="Inny sport w tygodniu">
            <Tiles
              options={SPORT_OPTIONS}
              value={a.other_sport}
              compact
              onPick={(other_sport) =>
                onChange({
                  other_sport,
                  other_sport_sessions: other_sport === "none" ? 0 : Math.max(1, a.other_sport_sessions),
                })
              }
            />
          </Group>
          {a.other_sport !== "none" && (
            <>
              <Group label="Ile razy w tygodniu">
                <Numbers
                  options={[1, 2, 3, 4, 5, 6, 7]}
                  value={a.other_sport_sessions}
                  label={(n) => `${n}`}
                  onPick={(other_sport_sessions) => onChange({ other_sport_sessions })}
                />
              </Group>
              <Group label="W które dni" note="Opcjonalnie. Siłownia ominie te dni, a ciężkie nogi dzień przed nimi.">
                <Weekdays value={a.other_sport_weekdays ?? []} onChange={(d) => onChange({ other_sport_weekdays: d })} />
              </Group>
            </>
          )}
        </>
      )}

      {step === 3 && (
        <>
          <Group label="Sprzęt">
            <Tiles options={EQUIPMENT_OPTIONS} value={a.equipment} wide onPick={(equipment) => onChange({ equipment })} />
          </Group>
          <Group label="Co boli albo wymaga oszczędzania" note="Zaznacz wszystkie, które dotyczą. Ćwiczenia obciążające te miejsca zamienimy.">
            <div className="bchips">
              {INJURY_OPTIONS.map((o) => (
                <button
                  key={o.id}
                  type="button"
                  className="bchip"
                  aria-pressed={a.injuries.includes(o.id)}
                  onClick={() => onChange({ injuries: toggled(a.injuries, o.id) })}
                >
                  {o.label}
                </button>
              ))}
            </div>
          </Group>
          <label className={ai ? "bnotes bai" : "bnotes"}>
            <span className="bglabel">Uwagi</span>
            <textarea
              rows={3}
              maxLength={1000}
              placeholder={
                ai
                  ? "Np. lubię wiosłowanie, w piątki mam tylko 40 minut, nie lubię wykroków"
                  : "Np. wolę przysiad przedni, rano mam mało czasu"
              }
              value={a.notes ?? ""}
              onChange={(e) => onChange({ notes: e.target.value })}
            />
            <span className="bgnote">{notesHint(mode, aiLocked)}</span>
          </label>
        </>
      )}

      {step === 4 && (
        <>
          <Group label="Priorytet" note="Wybrana partia dostaje 2–3 serie tygodniowo więcej.">
            <Tiles options={PRIORITY_OPTIONS} value={a.priority} onPick={(priority) => onChange({ priority })} />
          </Group>
          <Group label="Długość bloku" note="Przy 8 i 12 tygodniach plan ma lżejsze tygodnie na regenerację.">
            <Numbers
              options={WEEKS_OPTIONS}
              value={a.weeks}
              label={(w) => `${w}`}
              aria={(w) => `${w} tygodni`}
              unit="tyg."
              onPick={(weeks) => onChange({ weeks })}
            />
          </Group>
          <label className="bdate">
            <span className="bglabel">Start</span>
            <input type="date" value={a.start_date} onChange={(e) => onChange({ start_date: e.target.value })} />
          </label>
        </>
      )}

      <div className="bfoot">
        {blocker && <p className="bwarn">{blocker}</p>}
        {busy && ai && <p className="bwait">To trwa zwykle kilkanaście sekund.</p>}
        {error && <p className="error">{error}</p>}
        {error && ai && (
          <button type="button" className="bfallback" onClick={onFallback}>
            Ułóż z gotowych zamiast AI
          </button>
        )}
        <div className="bactions">
          {step > 1 && (
            <button
              type="button"
              className="bback"
              // Ankieta nie zmienia się, gdy serwer układa plan z tych odpowiedzi.
              disabled={busy}
              onClick={() => onStep(moveStep(step, -1))}
            >
              Wstecz
            </button>
          )}
          <button
            type="button"
            className={ai && last ? "bgo bai" : "bgo"}
            disabled={Boolean(blocker) || busy}
            onClick={() => (last ? onSubmit() : onStep(moveStep(step, 1)))}
          >
            {last ? submitLabel(mode, busy) : "Dalej"}
          </button>
        </div>
      </div>
    </>
  );
}

function Group({ label, note, children }: { label: string; note?: string; children: ReactNode }) {
  return (
    <fieldset className="bgroup">
      <legend className="bglabel">{label}</legend>
      {children}
      {note && <p className="bgnote">{note}</p>}
    </fieldset>
  );
}

function Tiles<T extends string>({
  options,
  value,
  onPick,
  compact = false,
  wide = false,
}: {
  options: readonly { id: T; label: string; hint?: string }[];
  value: T;
  onPick: (value: T) => void;
  /** Same nazwy w trzech kolumnach (np. rodzaj sportu). */
  compact?: boolean;
  /** Jedna kolumna (dłuższe opisy). */
  wide?: boolean;
}) {
  return (
    <div className={compact ? "btiles bcompact" : wide ? "btiles bwide" : "btiles"}>
      {options.map((o) => (
        <button key={o.id} type="button" className="btile" aria-pressed={o.id === value} onClick={() => onPick(o.id)}>
          <span className="btlabel">{o.label}</span>
          {o.hint && !compact && <span className="bthint">{o.hint}</span>}
        </button>
      ))}
    </div>
  );
}

function Numbers<T extends number>({
  options,
  value,
  label,
  aria,
  unit,
  onPick,
}: {
  options: readonly T[];
  value: number;
  label: (value: T) => string;
  aria?: (value: T) => string;
  unit?: string;
  onPick: (value: T) => void;
}) {
  return (
    <div className="bnums">
      {options.map((o) => (
        <button
          key={o}
          type="button"
          className="bnum"
          aria-pressed={o === value}
          aria-label={aria?.(o)}
          onClick={() => onPick(o)}
        >
          {label(o)}
          {unit && <small>{unit}</small>}
        </button>
      ))}
    </div>
  );
}

function Weekdays({ value, onChange }: { value: number[]; onChange: (days: number[]) => void }) {
  return (
    <div className="bweek">
      {WEEKDAY_LABELS.map((label, i) => (
        <button
          key={label}
          type="button"
          className="bwd"
          aria-pressed={value.includes(i)}
          onClick={() => onChange(toggled(value, i))}
        >
          {label}
        </button>
      ))}
    </div>
  );
}
