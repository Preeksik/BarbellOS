import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type ReactNode, useEffect, useLayoutEffect, useRef, useState } from "react";
import {
  type Lift,
  type NoteSection,
  type TrainingExercise,
  type TrainingSheet,
  type TrainingSeason,
  type TrainingSession,
  type TrainingWarmupStep,
  type TrainingWeek,
  api,
} from "../../lib/api";
import { shiftDay, toIsoDay } from "../../lib/diary";
import { parseDecimal } from "../../lib/number";
import {
  TRAINING_RULES_KEY,
  type TrainingEntryInput,
  type TrainingMoveInput,
  type TrainingSessionInput,
  type TrainingTmInput,
  mutationKeys,
  trainingSeasonKey,
  trainingWeekKey,
} from "../../lib/offline";
import {
  type EntryTexts,
  dayCodeLabel,
  dayMonth,
  daysWord,
  entryFromTexts,
  entryTexts,
  fmt,
  kgPlaceholder,
  longDay,
  plateClass,
  platesText,
  prescription,
  repsPlaceholder,
  rpeText,
  rangeText,
  safeWeekIndex,
  shortDay,
  thirdHintText,
  toggledDone,
  toggledOk,
  weekProgress,
} from "../../lib/training";
import { MaxesView } from "./MaxesView";
import { PlanImport } from "./PlanImport";
import { PlanSwitcher } from "./PlanSwitcher";
import { PlanBuilder } from "./builder/PlanBuilder";
import { ProgressView } from "./ProgressView";
import { NoteSections } from "./Notes";
import { SeasonList } from "./SeasonList";
import { StartView } from "./StartView";
import { VideoCheck } from "./VideoCheck";
import { TechniqueHistory } from "./TechniqueHistory";
import { TechniqueFigure } from "./technique/TechniqueFigure";
import { TechniqueFrames } from "./technique/TechniqueFrames";
import { TechniqueVideo } from "./technique/TechniqueVideo";
import { illustrationFor } from "./technique/illustrations";
import { moveFor } from "./technique/moves";

const LIFT_NAMES = { S: "przysiad", B: "ława", D: "martwy" } as const;
const LIFT_TITLES = { S: "Przysiad", B: "Ława", D: "Martwy ciąg" } as const;
const VIDEO_LIFT = { S: "squat", B: "bench", D: "deadlift" } as const;
const TIER_TAGS = { main: "Bój", var: "Wariant", acc: "Akcesorium" } as const;
const WRITE_DELAY_MS = 900; // zapis po pauzie w pisaniu, a od razu po wyjściu z pola

// Cztery widoki zamiast sześciu podzakładek (wygląd OLED, część 4, 14.12.2026).
// Stan, nie adres (AGENTS.md, zasada 11).
const VIEWS = [
  { id: "session", label: "Sesja" },
  { id: "plan", label: "Plan" },
  { id: "results", label: "Wyniki" },
  { id: "more", label: "Więcej" },
] as const;
const RESULT_VIEWS = [
  { id: "maxes", label: "Maksy" },
  { id: "start", label: "Start" },
] as const;
const MORE_VIEWS = [
  { id: "rules", label: "Zasady" },
  { id: "video", label: "Wideo" },
] as const;
// Plan ogólny (etap 7): bez maksów, startu i wideo bojów; zamiast nich postęp partii.
const GENERAL_VIEWS = [
  { id: "session", label: "Sesja" },
  { id: "plan", label: "Plan" },
  { id: "progress", label: "Postęp" },
  { id: "rules", label: "Zasady" },
] as const;
type View = (typeof VIEWS)[number]["id"] | (typeof GENERAL_VIEWS)[number]["id"];
type ResultView = (typeof RESULT_VIEWS)[number]["id"];
type MoreView = (typeof MORE_VIEWS)[number]["id"];

const fetchWeek = (index: number) => api.get<TrainingWeek>(`/api/training/week/${index}`);

/**
 * Trening (etap 4, 25.11.2026): plan AMP 2027 przeniesiony ze starego pliku HTML.
 * Sesja tygodnia z wpisami, plan sezonu, wyniki i zasady. Wszystkie liczby liczy serwer;
 * wpisy idą przez trwałą kolejkę offline, więc siłownia bez zasięgu niczego nie gubi.
 */
export function TrainingPage() {
  const today = toIsoDay(new Date());
  const queryClient = useQueryClient();
  const season = useQuery({
    queryKey: trainingSeasonKey(today),
    queryFn: () => api.get<TrainingSeason>(`/api/training/season?today=${today}`),
  });
  // Wybrany tydzień i dzień. Bez wyboru: to, co podpowiada serwer (kolejna sesja).
  const [picked, setPicked] = useState<{ week: number; day: number } | null>(null);
  const [view, setView] = useState<View>("session");
  const [resultView, setResultView] = useState<ResultView>("maxes");
  const [moreView, setMoreView] = useState<MoreView>("rules");
  // Kreator nowego planu zamiast Treningu (etap 7, krok 2): stan, nie adres (zasada 11).
  const [builderOpen, setBuilderOpen] = useState(false);
  const data = season.data;
  const position = picked ?? (data?.position ? { week: data.position.week, day: data.position.day } : null);
  // Zawsze tydzień tego planu, także zaraz po zmianie na krótszy (zanim wybór się wyczyści).
  const weekIndex = safeWeekIndex(position?.week, data?.weeks.length ?? 0);

  const week = useQuery({
    queryKey: trainingWeekKey(weekIndex),
    queryFn: () => fetchWeek(weekIndex),
    enabled: Boolean(data?.plan_name),
  });

  // Sąsiednie tygodnie trafiają do pamięci telefonu, żeby działały bez zasięgu.
  useEffect(() => {
    if (!data?.plan_name) return;
    for (const i of [weekIndex - 1, weekIndex + 1]) {
      if (i >= 0 && i < data.weeks.length) {
        void queryClient.prefetchQuery({ queryKey: trainingWeekKey(i), queryFn: () => fetchWeek(i) });
      }
    }
  }, [data, weekIndex, queryClient]);

  // Po zmianie, imporcie albo archiwizacji planu: wybór tygodnia z poprzedniego planu znika.
  const resetView = () => {
    setPicked(null);
    setView("session");
  };

  if (!data) {
    return (
      <section className="card">
        {season.error ? (
          <p className="error">{season.error.message}</p>
        ) : season.fetchStatus === "paused" ? (
          <p className="muted">Brak połączenia, a planu nie ma jeszcze w pamięci telefonu.</p>
        ) : (
          <p className="muted">Wczytuję plan…</p>
        )}
      </section>
    );
  }
  if (!data.plan_name || !position) return <PlanBuilder first onDone={resetView} />;
  if (builderOpen) {
    return (
      <PlanBuilder
        onClose={() => setBuilderOpen(false)}
        onDone={() => {
          setBuilderOpen(false);
          resetView();
        }}
      />
    );
  }

  const general = data.mode === "general";
  const views: readonly { id: View; label: string }[] = general ? GENERAL_VIEWS : VIEWS;
  // Po zmianie planu widok spoza jego zestawu wraca do sesji.
  const shown: View = views.some((v) => v.id === view) ? view : "session";
  const atSuggested = !picked || (data.position && picked.week === data.position.week && picked.day === data.position.day);
  const goWeek = (i: number) => {
    setPicked({ week: i, day: 0 });
    setView("session");
  };

  return (
    <>
      <PlanSwitcher name={data.plan_name} onSwitched={resetView} onNewPlan={() => setBuilderOpen(true)} />
      <Segments name="training-view" label="Widok treningu" options={views} value={shown} onChange={setView} />

      {/* Poza warunkiem tygodnia: gryf nie znika, gdy wybrany tydzień dopiero się wczytuje. */}
      {shown === "session" && !general && (
        <SeasonAxis season={data} selected={weekIndex} onPick={goWeek} compact />
      )}

      {shown === "session" &&
        (week.data ? (
          <WeekView
            week={week.data}
            dayIndex={Math.min(position.day, week.data.sessions.length - 1)}
            today={today}
            total={data.weeks.length}
            countdowns={data.countdowns}
            rest={Boolean(atSuggested && data.position?.rest)}
            showToday={!atSuggested}
            onWeek={goWeek}
            onDay={(day) => setPicked({ week: weekIndex, day })}
            onToday={() => setPicked(null)}
          />
        ) : (
          <section className="card">
            {week.error ? (
              <p className="error">{week.error.message}</p>
            ) : week.fetchStatus === "paused" ? (
              <p className="muted">Brak połączenia, a tego tygodnia nie ma w pamięci telefonu.</p>
            ) : (
              <p className="muted">Wczytuję tydzień…</p>
            )}
          </section>
        ))}

      {shown === "plan" && (
        <>
          <section className="card season">
            {data.headline && <h2>{data.headline}</h2>}
            <Countdowns items={data.countdowns} />
            {general ? (
              <WeekAxis season={data} selected={weekIndex} onPick={goWeek} />
            ) : (
              <SeasonAxis season={data} selected={weekIndex} onPick={goWeek} />
            )}
            <p className="muted">
              {general
                ? "Stuknij tydzień na osi albo na liście, żeby otworzyć jego sesje."
                : "Stuknij krążek albo tydzień na liście, żeby otworzyć jego sesje."}
            </p>
          </section>
          <SeasonList season={data} onOpen={goWeek} />
          <PlanImport onImported={resetView} />
        </>
      )}

      {shown === "progress" && <ProgressView today={today} />}

      {shown === "rules" && <RulesView />}

      {shown === "results" && (
        <>
          <Segments
            name="training-results"
            label="Wyniki"
            options={RESULT_VIEWS}
            value={resultView}
            onChange={setResultView}
            small
          />
          {resultView === "maxes" ? <MaxesView /> : <StartView onOpenWeek={goWeek} />}
        </>
      )}

      {shown === "more" && (
        <>
          <Segments
            name="training-more"
            label="Więcej"
            options={MORE_VIEWS}
            value={moreView}
            onChange={setMoreView}
            small
          />
          {moreView === "rules" ? (
            <RulesView />
          ) : (
            <>
              <VideoCheck />
              <TechniqueHistory />
            </>
          )}
        </>
      )}
    </>
  );
}

/** Przełącznik jak w iOS (radio w `fieldset`): widoki treningu i ich wewnętrzne części. */
function Segments<T extends string>({
  name,
  label,
  options,
  value,
  onChange,
  small = false,
}: {
  name: string;
  label: string;
  options: readonly { id: T; label: string }[];
  value: T;
  onChange: (value: T) => void;
  small?: boolean;
}) {
  return (
    <fieldset className={small ? "segmented trainseg small" : "segmented trainseg"}>
      <legend className="visually-hidden">{label}</legend>
      {options.map((o) => (
        <label key={o.id} className={value === o.id ? "active" : ""}>
          <input type="radio" name={name} checked={value === o.id} onChange={() => onChange(o.id)} />
          {o.label}
        </label>
      ))}
    </fieldset>
  );
}

/** Odliczanie do testu i zawodów w jednej linijce. */
function Countdowns({ items }: { items: TrainingSeason["countdowns"] }) {
  if (items.length === 0) return null;
  return (
    <p className="countdowns">
      {items.map((c) => (
        <span key={c.label}>
          {c.days === 0 ? (
            <strong>Dziś {c.label}</strong>
          ) : (
            <>
              <strong>{c.days}</strong> {c.label}
            </>
          )}
        </span>
      ))}
    </p>
  );
}

/** Zakładka „Zasady": tekst z pliku planu (jak czytać trening, RPE, sprzęt…). */
function RulesView() {
  const rules = useQuery({
    queryKey: TRAINING_RULES_KEY,
    queryFn: () => api.get<{ sections: NoteSection[] }>("/api/training/rules"),
  });
  if (!rules.data) {
    return (
      <section className="card">
        <p className={rules.error ? "error" : "muted"}>
          {rules.error?.message ??
            (rules.fetchStatus === "paused" ? "Brak połączenia." : "Wczytuję zasady…")}
        </p>
      </section>
    );
  }
  if (rules.data.sections.length === 0) {
    return (
      <section className="card">
        <p className="muted">Ten plan nie ma opisanych zasad.</p>
      </section>
    );
  }
  return (
    <section className="card rules">
      <NoteSections sections={rules.data.sections} as="h2" />
    </section>
  );
}

/**
 * Oś tygodni planu ogólnego (etap 7): numer tygodnia i cienki świecący pasek zrobionych
 * sesji zamiast krążków trójbojowych (plan ogólny nie ma intensywności w kilogramach).
 */
function WeekAxis({
  season,
  selected,
  onPick,
}: {
  season: TrainingSeason;
  selected: number;
  onPick: (index: number) => void;
}) {
  return (
    <div className="weekaxis" role="group" aria-label="Tygodnie planu">
      {season.weeks.map((w) => (
        <button
          key={w.key}
          type="button"
          className={[w.index === season.current_week ? "now" : "", w.done === w.total && w.total > 0 ? "full" : ""]
            .filter(Boolean)
            .join(" ")}
          aria-label={`Tydzień ${w.n}, ${dayMonth(w.start)}–${dayMonth(w.end)}${
            w.index === season.current_week ? ", bieżący" : ""
          }, zrobione ${w.done} z ${w.total}`}
          aria-pressed={w.index === selected}
          onClick={() => onPick(w.index)}
        >
          <span className="wan">{w.n}</span>
          <span className="bar wabar" aria-hidden="true">
            <span style={{ width: `${w.total ? (w.done / w.total) * 100 : 0}%` }} />
          </span>
        </button>
      ))}
    </div>
  );
}

/**
 * Oś sezonu: gryf z krążkiem na każdy tydzień, w kolorze intensywności, jak w starym pliku.
 * W Sesji (`compact`) niższy i prosto na tle, w Planie w karcie sezonu.
 */
function SeasonAxis({
  season,
  selected,
  onPick,
  compact = false,
}: {
  season: TrainingSeason;
  selected: number;
  onPick: (index: number) => void;
  compact?: boolean;
}) {
  return (
    <div className={compact ? "axis sessaxis" : "axis"} role="group" aria-label="Tygodnie sezonu">
      <span className="sleeve" aria-hidden="true" />
      {season.weeks.map((w) => (
        <button
          key={w.key}
          type="button"
          className={[
            "plate",
            plateClass(w.plate ?? 10),
            w.index === selected ? "sel" : "",
            w.index === season.current_week ? "now" : "",
            w.done === w.total ? "full" : "",
          ].join(" ")}
          aria-label={`Tydzień ${w.n}, ${dayMonth(w.start)}–${dayMonth(w.end)}, ${w.block_name}${
            w.index === season.current_week ? ", bieżący" : ""
          }, zrobione ${w.done} z ${w.total}`}
          aria-pressed={w.index === selected}
          onClick={() => onPick(w.index)}
        >
          {w.label && <span className="plab">{w.label}</span>}
        </button>
      ))}
      <span className="sleeve" aria-hidden="true" />
    </div>
  );
}

function WeekView({
  week,
  dayIndex,
  today,
  total,
  countdowns,
  rest,
  showToday,
  onWeek,
  onDay,
  onToday,
}: {
  week: TrainingWeek;
  dayIndex: number;
  today: string;
  total: number;
  countdowns: TrainingSeason["countdowns"];
  rest: boolean;
  showToday: boolean;
  onWeek: (index: number) => void;
  onDay: (index: number) => void;
  onToday: () => void;
}) {
  const session = week.sessions[dayIndex];
  const progress = weekProgress(week.sessions);
  return (
    <>
      <header className="wkhead">
        <div className="daynav wknav">
          <button
            type="button"
            aria-label="Poprzedni tydzień"
            disabled={week.index === 0}
            onClick={() => onWeek(week.index - 1)}
          >
            ‹
          </button>
          <div>
            <strong>
              Tydz. {week.n} · {week.block_name}
            </strong>
            <span className="wkdates">
              {dayMonth(week.start)}–{dayMonth(week.end)}
              {week.repeat_of ? `, powtórka tygodnia ${week.repeat_of}` : ""}
              {week.focus ? `. ${week.focus}` : ""}
            </span>
          </div>
          <button
            type="button"
            aria-label="Następny tydzień"
            disabled={week.index === total - 1}
            onClick={() => onWeek(week.index + 1)}
          >
            ›
          </button>
        </div>
        <Countdowns items={countdowns} />
        <div className="wkprogress">
          <div
            className="bar wkbar"
            role="progressbar"
            aria-label="Zrobione treningi tygodnia"
            aria-valuemin={0}
            aria-valuemax={progress.total}
            aria-valuenow={progress.done}
            aria-valuetext={`${progress.done} z ${progress.total}`}
          >
            <div style={{ width: `${progress.share * 100}%` }} />
          </div>
          <span>
            {progress.done}/{progress.total}
          </span>
        </div>
      </header>

      {showToday && (
        <button type="button" className="link totoday" onClick={onToday}>
          Wróć do najbliższego treningu
        </button>
      )}

      {week.banner && <PhaseBanner week={week} />}

      {rest && <p className="rest">Dziś wolne. Poniżej najbliższy trening.</p>}

      <div className="days" role="tablist" aria-label="Dni treningowe">
        {week.sessions.map((s, i) => (
          <button
            key={s.key}
            type="button"
            role="tab"
            aria-selected={i === dayIndex}
            className={["day", i === dayIndex ? "sel" : "", `st-${s.status}`].join(" ")}
            onClick={() => onDay(i)}
          >
            <span className="wd">
              {shortDay(s.date)}
              {s.date === today ? " · dziś" : ""}
            </span>
            <span className="code">{dayCodeLabel(s.code)}</span>
          </button>
        ))}
      </div>

      {session && <SessionView key={session.key} week={week} session={session} />}
    </>
  );
}

/** Pierwszy tydzień nowej fazy: obecne TM i sugestie z dziennika do zastosowania. */
function PhaseBanner({ week }: { week: TrainingWeek }) {
  const put = useMutation<void, Error, TrainingTmInput>({ mutationKey: mutationKeys.trainingTm });
  const banner = week.banner;
  if (!banner) return null;
  const apply = () => {
    // Pozostałe boje z obecnym TM: serwer zapamięta tylko to, co różni się od planu.
    const values = { ...week.tm } as TrainingTmInput["values"];
    for (const s of banner.suggestions) values[s.lift] = s.kg;
    put.mutate({ phase: week.phase, values });
  };
  return (
    <section className="card banner">
      <p>
        <strong>Nowy blok: {banner.phase_name}.</strong> Ciężary liczę z TM:{" "}
        {(["S", "B", "D"] as const).map((l) => `${LIFT_NAMES[l]} ${fmt(week.tm[l])}`).join(", ")} kg.
      </p>
      <p className="muted">
        {banner.suggestions.length > 0
          ? `Z Twojego dziennika wychodzi: ${banner.suggestions
              .map((s) => `${LIFT_NAMES[s.lift]} ${fmt(s.kg)} kg`)
              .join(", ")}.`
          : "Plan podpowie wyższe TM, gdy pozwolą na to single z poprzedniego bloku."}
      </p>
      {banner.suggestions.length > 0 && (
        <button type="button" className="primary" onClick={apply}>
          Zastosuj
        </button>
      )}
    </section>
  );
}

function SessionView({ week, session }: { week: TrainingWeek; session: TrainingSession }) {
  const attempts = session.exercises.filter((e) => e.kind === "att");
  const meta = [
    longDay(session.date),
    session.minutes ? `ok. ${session.minutes} min` : null,
    session.days_before_meet === 0
      ? "dzień zawodów"
      : session.days_before_meet != null
        ? `${session.days_before_meet} ${daysWord(session.days_before_meet)} przed startem`
        : null,
  ].filter(Boolean);
  return (
    <>
      <section className="sesshead">
        <h2>{session.title}</h2>
        <p className="muted">{meta.join(", ")}</p>
        <SessionTools week={week} session={session} />
        {session.holiday && (
          <p className="warnnote">
            {session.holiday}: siłownia może być zamknięta. Przesuń ten trening o dzień.
          </p>
        )}
        {session.note && <p className="plannote">{session.note}</p>}
      </section>

      {attempts.length > 0 &&
        (session.sheet ? (
          <AttemptSheet week={week} session={session} sheet={session.sheet} />
        ) : (
          <Attempts week={week} session={session} attempts={attempts} />
        ))}
      {session.exercises
        .filter((e) => e.kind !== "att")
        .map((ex) => (
          <ExerciseCard key={ex.index} week={week} session={session} ex={ex} />
        ))}

      <SessionFoot week={week} session={session} />
    </>
  );
}

/** Strzałka przy przycisku, który coś rozwija; obraca się, gdy otwarte (CSS). */
function Chevron() {
  return (
    <svg className="tchev" aria-hidden="true" viewBox="0 0 12 12" fill="none" stroke="currentColor" strokeWidth={2}>
      <path d="M3 4.5l3 3 3-3" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

// Przełożenie najwyżej o tyle dni od daty z planu; tę samą granicę sprawdza serwer.
const MAX_MOVE_DAYS = 6;

/**
 * Siłownia i przełożenie jako dwa małe przyciski pod tytułem sesji; stuknięcie rozwija wybór.
 * Otwarty jest najwyżej jeden z nich, żeby góra ekranu nie rosła.
 */
function SessionTools({ week, session }: { week: TrainingWeek; session: TrainingSession }) {
  const [panel, setPanel] = useState<"gym" | "move" | null>(null);
  const fixed = session.exercises.some((e) => e.kind === "att");
  // Zaczęty albo zrobiony trening już ma swój dzień (dzień zapisu).
  const movable = !fixed && session.status === "none";
  // Jedna siłownia (Profil, 18.12.2026): bez przycisku; zapisane siłownie zostają w dzienniku.
  const gymTool = week.track_gym !== false;
  const toggle = (next: "gym" | "move") => setPanel(panel === next ? null : next);
  return (
    <>
      {(gymTool || movable) && (
        <div className="sesstools">
          {gymTool && (
            <button
              type="button"
              className="tchip gymchip"
              aria-expanded={panel === "gym"}
              onClick={() => toggle("gym")}
            >
              <span className="tchiplabel">Siłownia:</span>
              <span className="tchipvalue">{session.gym ?? "wybierz"}</span>
              <Chevron />
            </button>
          )}
          {movable && (
            <button type="button" className="tchip" aria-expanded={panel === "move"} onClick={() => toggle("move")}>
              Przełóż
              <Chevron />
            </button>
          )}
        </div>
      )}
      {gymTool && panel === "gym" && (
        <GymField week={week} session={session} onDone={() => setPanel(null)} />
      )}
      <MoveSession
        week={week}
        session={session}
        movable={movable}
        open={panel === "move"}
        onClose={() => setPanel(null)}
      />
    </>
  );
}

/**
 * Przełożenie treningu (08.12.2026): np. D1 z poniedziałku na wtorek. Kolejne treningi,
 * które wypadłyby tego samego dnia, przesuwa serwer; test i zawody mają stałą datę.
 * Zapis idzie przez kolejkę offline, więc działa też na siłowni bez zasięgu.
 */
function MoveSession({
  week,
  session,
  movable,
  open,
  onClose,
}: {
  week: TrainingWeek;
  session: TrainingSession;
  movable: boolean;
  open: boolean;
  onClose: () => void;
}) {
  const put = useMutation<void, Error, TrainingMoveInput>({ mutationKey: mutationKeys.trainingMove });
  const today = toIsoDay(new Date());
  const planned = session.moved_from ?? session.date;
  const from = session.moved_from ? shortDay(session.moved_from).toLowerCase() : "";
  const [other, setOther] = useState("");
  const min = shiftDay(planned, -MAX_MOVE_DAYS);
  const max = shiftDay(planned, MAX_MOVE_DAYS);
  const quick = [
    { label: "Na dziś", date: today },
    { label: "Na jutro", date: shiftDay(today, 1) },
  ].filter((q) => q.date !== session.date && q.date >= min && q.date <= max);

  function send(date: string) {
    put.mutate({ week: week.index, session: session.key, date, planned });
    onClose();
    setOther("");
  }

  return (
    <>
      {session.moved_from && (
        <p className="movednote">
          {session.pushed
            ? `Przesunięty z ${from}, bo wcześniejszy trening przełożono.`
            : `Przełożony z ${from}.`}
          {!session.pushed && movable && (
            <>
              {" "}
              <button type="button" className="link" onClick={() => send(planned)}>
                Wróć do dnia z planu
              </button>
            </>
          )}
        </p>
      )}
      {movable && open && (
        <form
          className="moveform"
          onSubmit={(e) => {
            e.preventDefault();
            if (other) send(other);
          }}
        >
          {quick.length > 0 && (
            <div className="chips" role="group" aria-label="Przełóż na">
              {quick.map((q) => (
                <button key={q.date} type="button" onClick={() => send(q.date)}>
                  {q.label} ({shortDay(q.date)})
                </button>
              ))}
            </div>
          )}
          <div className="moverow">
            <label>
              <span className="visually-hidden">Inny dzień</span>
              <input
                type="date"
                value={other}
                min={min}
                max={max}
                onChange={(e) => setOther(e.target.value)}
              />
            </label>
            <button type="submit" disabled={!other || other === session.date}>
              Przełóż
            </button>
          </div>
          <p className="muted">
            Kolejny trening, który wypadłby tego samego dnia, przesunie się o dzień.
          </p>
        </form>
      )}
      {put.error && <p className="error">{put.error.message}</p>}
    </>
  );
}

function useSessionWriter(week: TrainingWeek, session: TrainingSession) {
  const put = useMutation<void, Error, TrainingSessionInput>({
    mutationKey: mutationKeys.trainingSession,
  });
  return (patch: Partial<Pick<TrainingSessionInput, "gym" | "bodyweight" | "note">>) => {
    const next = {
      gym: session.gym,
      bodyweight: session.bodyweight,
      note: session.log_note,
      ...patch,
    };
    if (
      next.gym === session.gym &&
      next.bodyweight === session.bodyweight &&
      next.note === session.log_note
    ) {
      return;
    }
    put.mutate({ week: week.index, session: session.key, ...next });
  };
}

/** Wybór siłowni po stuknięciu w przycisk: pole z podpowiedziami z dziennika i ostatnie siłownie. */
function GymField({ week, session, onDone }: { week: TrainingWeek; session: TrainingSession; onDone: () => void }) {
  const write = useSessionWriter(week, session);
  const [gym, setGym] = useState(session.gym ?? "");
  const listId = `gyms-${session.key}`;
  // Po wyborze pole znika; jego późne `blur` (iOS nie zabiera fokusu przy stuknięciu w przycisk)
  // nie może nadpisać wybranej siłowni starym tekstem z pola.
  const chosen = useRef(false);
  const commit = (value: string) => {
    if (!chosen.current) write({ gym: value.trim() || null });
  };
  const choose = (value: string) => {
    commit(value);
    chosen.current = true;
    onDone();
  };
  const recent = week.gyms.filter((g) => g !== gym).slice(0, 3);
  return (
    <form
      className="gym"
      onSubmit={(e) => {
        e.preventDefault();
        choose(gym);
      }}
    >
      <div className="gymrow">
        <label>
          <span className="visually-hidden">Siłownia</span>
          <input
            list={listId}
            autoComplete="off"
            value={gym}
            placeholder={week.gyms[0] ? `Ostatnio: ${week.gyms[0]}` : "np. nazwa i miasto"}
            onChange={(e) => setGym(e.target.value)}
            onBlur={() => commit(gym)}
          />
        </label>
        <button type="submit">Gotowe</button>
      </div>
      <datalist id={listId}>
        {week.gyms.map((g) => (
          <option key={g} value={g} />
        ))}
      </datalist>
      {recent.length > 0 && (
        <div className="chips">
          {recent.map((g) => (
            <button
              key={g}
              type="button"
              onClick={() => choose(g)}
            >
              {g}
            </button>
          ))}
        </div>
      )}
    </form>
  );
}

/** Masa ciała i notatka w jednej karcie na dole sesji. */
function SessionFoot({ week, session }: { week: TrainingWeek; session: TrainingSession }) {
  const write = useSessionWriter(week, session);
  const [bw, setBw] = useState(session.bodyweight == null ? "" : fmt(session.bodyweight));
  const [note, setNote] = useState(session.log_note ?? "");
  const parsedBw = parseDecimal(bw);
  const bwValid = parsedBw === null || (typeof parsedBw === "number" && parsedBw > 20 && parsedBw < 400);
  const bwId = `bw-${session.key}`;
  return (
    <section className="card sessfoot">
      <div className="bwrow">
        <label htmlFor={bwId}>Masa ciała rano</label>
        <input
          id={bwId}
          inputMode="decimal"
          autoComplete="off"
          value={bw}
          placeholder="kg"
          aria-invalid={!bwValid}
          onChange={(e) => setBw(e.target.value)}
          onBlur={() => {
            if (bwValid) write({ bodyweight: typeof parsedBw === "number" ? parsedBw : null });
          }}
        />
      </div>
      {!bwValid && <p className="error">Podaj masę ciała w kg, np. 78,4.</p>}
      <label>
        <span className="visually-hidden">Notatki</span>
        <textarea
          rows={2}
          value={note}
          placeholder="Notatki: jak poszło, co poprawić, link do nagrania"
          onChange={(e) => setNote(e.target.value)}
          onBlur={() => write({ note: note.trim() || null })}
        />
      </label>
    </section>
  );
}

/** Zapis wpisu ćwiczenia: po pauzie w pisaniu albo od razu (wyjście z pola, przycisk). */
function useEntryWriter(week: TrainingWeek, session: TrainingSession, ex: TrainingExercise) {
  const put = useMutation<void, Error, TrainingEntryInput>({
    mutationKey: mutationKeys.trainingEntry,
  });
  const [texts, setTexts] = useState<EntryTexts>(() => entryTexts(ex.entry));
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const latest = useRef(ex.entry);
  latest.current = ex.entry;

  useEffect(() => () => {
    if (timer.current) clearTimeout(timer.current);
  }, []);

  function send(next: TrainingEntryInput["entry"]) {
    const cur = latest.current;
    if (
      next.kg === cur.kg &&
      next.reps === cur.reps &&
      next.rpe === cur.rpe &&
      next.done === cur.done &&
      next.ok === cur.ok
    ) {
      return;
    }
    latest.current = next;
    put.mutate({ week: week.index, session: session.key, index: ex.index, entry: next });
  }

  function flush(current: EntryTexts = texts) {
    if (timer.current) clearTimeout(timer.current);
    timer.current = null;
    const next = entryFromTexts(current, latest.current);
    if (next) send(next);
  }

  function change(field: keyof EntryTexts, value: string) {
    const next = { ...texts, [field]: value };
    setTexts(next);
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => flush(next), WRITE_DELAY_MS);
  }

  /** Zmiana stanu (odhaczenie, ocena podejścia) razem z tym, co wpisane w polach. */
  function apply(update: (entry: TrainingEntryInput["entry"]) => TrainingEntryInput["entry"]) {
    if (timer.current) clearTimeout(timer.current);
    const base = entryFromTexts(texts, latest.current) ?? latest.current;
    const next = update(base);
    setTexts(entryTexts(next));
    send(next);
  }

  const invalid = entryFromTexts(texts, ex.entry) === null;
  return { texts, change, flush, apply, invalid };
}

/** Talerze na stronę; `perSide={false}` bez dopisku „/str.” (rozgrzewka mówi to raz pod listą). */
function Plates({ plates, perSide = true }: { plates: number[] | null; perSide?: boolean }) {
  const full = platesText(plates);
  const text = perSide ? full : full?.replace(" /str.", "");
  if (text == null || plates == null) return null;
  return (
    <div className="barplates" role="img" aria-label={`Na stronę: ${full}`}>
      {plates.map((p, i) => (
        <span key={i} className={`pl ${plateClass(p)}`} />
      ))}
      <span className="pltxt">{text}</span>
    </div>
  );
}

/** Rozgrzewka pod ciężar z planu: kroki i talerze liczy serwer (`core/warmup.py`). */
function Warmup({ steps, load, single }: { steps: TrainingWarmupStep[]; load: number | null; single: boolean }) {
  return (
    <div className="warmup">
      <ol>
        {steps.map((s) => (
          <li key={s.kg}>
            <span className="wkg">
              {fmt(s.kg)}
              <small>kg</small>
            </span>
            <span className="wreps">× {s.reps}</span>
            <Plates plates={s.plates} perSide={false} />
          </li>
        ))}
      </ol>
      {load != null && (
        <p className="muted">
          Talerze na stronę. Potem {single ? "singiel ok." : "serie robocze:"} {fmt(load)} kg. Przerwy między
          krokami krótkie, przed serią roboczą pełna.
        </p>
      )}
    </div>
  );
}

/**
 * Wskazówka techniczna w jednej linijce pod zaleceniem; dłuższa ucięta z „więcej”, żeby nie
 * rozpychała karty. Czy tekst się nie mieści, sprawdza przeglądarka po narysowaniu.
 */
function Cue({ text }: { text: string }) {
  const ref = useRef<HTMLSpanElement>(null);
  const [open, setOpen] = useState(false);
  const [long, setLong] = useState(false);
  useLayoutEffect(() => {
    const el = ref.current;
    if (el && !open) setLong(el.scrollWidth > el.clientWidth + 1);
  }, [text, open]);
  return (
    <p className={open ? "cue open" : "cue"}>
      <span ref={ref} className="cuetext">
        {text}
      </span>
      {(long || open) && (
        <button type="button" className="link cuemore" aria-expanded={open} onClick={() => setOpen(!open)}>
          {open ? "mniej" : "więcej"}
        </button>
      )}
    </p>
  );
}

/** Przycisk narzędzia ćwiczenia (rozgrzewka, technika, wideo): tonalna pigułka. */
function ToolPill({
  open,
  onToggle,
  chevron = true,
  children,
}: {
  open: boolean;
  onToggle: () => void;
  chevron?: boolean;
  children: ReactNode;
}) {
  return (
    <button type="button" className="tpill" aria-expanded={open} onClick={onToggle}>
      {children}
      {chevron && <Chevron />}
    </button>
  );
}

function ExerciseCard({
  week,
  session,
  ex,
}: {
  week: TrainingWeek;
  session: TrainingSession;
  ex: TrainingExercise;
}) {
  const entry = useEntryWriter(week, session, ex);
  const move = moveFor(ex.name);
  const illustration = illustrationFor(ex.name);
  const [showTechnique, setShowTechnique] = useState(false);
  const [showVideo, setShowVideo] = useState(false);
  const [showWarmup, setShowWarmup] = useState(false);
  const videoLift = ex.kind === "sets" || ex.kind === "single" ? (ex.lift ? VIDEO_LIFT[ex.lift] : null) : null;
  const id = `${session.key}-${ex.index}`;
  const hasTools = Boolean(ex.warmup || illustration || move || videoLift);
  return (
    <article className={["card", "ex", `ex-${ex.tier}`, ex.entry.done ? "done" : ""].join(" ")}>
      <div className="extop">
        <div className="exname">
          <span className="extag">
            {ex.entry.done && (
              <span className="exstatus">
                <span className="visually-hidden">Zrobione. </span>
              </span>
            )}
            {ex.muscle_label ?? TIER_TAGS[ex.tier]}
          </span>
          <h3>{ex.name}</h3>
          <p className="rx">{prescription(ex)}</p>
        </div>
        {ex.load != null && (
          <div className="load">
            <span className="kg">
              {ex.kind === "single" && (
                <span className="approx" title="Orientacyjnie, decyduje RPE">
                  ≈
                </span>
              )}
              {fmt(ex.load)}
              <small>kg</small>
            </span>
            <Plates plates={ex.plates} />
          </div>
        )}
      </div>
      {ex.progression && (
        <p className={`hintchip hint-${ex.progression.kind}`}>
          <span className="visually-hidden">Podpowiedź: </span>
          {ex.progression.text}
        </p>
      )}
      {ex.cue && <Cue text={ex.cue} />}
      {hasTools && (
        <div className="extools">
          {ex.warmup && (
            <ToolPill open={showWarmup} onToggle={() => setShowWarmup(!showWarmup)}>
              Rozgrzewka
            </ToolPill>
          )}
          {(illustration || move) && (
            <ToolPill open={showTechnique} onToggle={() => setShowTechnique(!showTechnique)}>
              Technika
            </ToolPill>
          )}
          {videoLift && (
            <ToolPill open={showVideo} onToggle={() => setShowVideo(!showVideo)} chevron={false}>
              <svg
                className="vidicon"
                aria-hidden="true"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth={2}
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <rect x="3" y="6" width="13" height="12" rx="2" />
                <path d="M16 10.5l5-3v9l-5-3" />
              </svg>
              Wideo
            </ToolPill>
          )}
        </div>
      )}
      {ex.warmup && showWarmup && <Warmup steps={ex.warmup} load={ex.load} single={ex.kind === "single"} />}
      {showTechnique &&
        (illustration?.video ? (
          <TechniqueVideo
            illustration={{ ...illustration, video: illustration.video }}
            name={ex.name}
            points={move?.points ?? []}
          />
        ) : illustration ? (
          <TechniqueFrames illustration={illustration} name={ex.name} points={move?.points ?? []} />
        ) : (
          move && <TechniqueFigure move={move} name={ex.name} />
        ))}
      {videoLift && showVideo && (
        <VideoCheck target={{ session_key: session.key, ex_index: ex.index, lift: videoLift, label: ex.name }} />
      )}
      {ex.video && !showVideo && (
        <p className="last vidlast">
          Wideo {dayMonth(toIsoDay(new Date(ex.video.analyzed_at)))}: {ex.video.headline}
        </p>
      )}
      {ex.last && (
        <p className="last">
          Ostatnio:{" "}
          {[
            `${fmt(ex.last.kg)} kg${ex.last.reps ? ` × ${fmt(ex.last.reps)}` : ""}`,
            ex.last.rpe ? `RPE ${fmt(ex.last.rpe)}` : null,
            dayMonth(ex.last.date),
            ex.last.gym || null,
          ]
            .filter(Boolean)
            .join(", ")}
        </p>
      )}
      <div className={ex.kind === "single" ? "log nreps" : "log"}>
        <label htmlFor={`kg-${id}`}>
          kg
          <input
            id={`kg-${id}`}
            inputMode="decimal"
            autoComplete="off"
            value={entry.texts.kg}
            placeholder={kgPlaceholder(ex)}
            onChange={(e) => entry.change("kg", e.target.value)}
            onBlur={() => entry.flush()}
          />
        </label>
        {ex.kind !== "single" && (
          <label htmlFor={`reps-${id}`}>
            Powt.
            <input
              id={`reps-${id}`}
              inputMode="decimal"
              autoComplete="off"
              value={entry.texts.reps}
              placeholder={repsPlaceholder(ex)}
              onChange={(e) => entry.change("reps", e.target.value)}
              onBlur={() => entry.flush()}
            />
          </label>
        )}
        <label htmlFor={`rpe-${id}`}>
          RPE
          <input
            id={`rpe-${id}`}
            inputMode="decimal"
            autoComplete="off"
            value={entry.texts.rpe}
            placeholder={ex.rpe ? rpeText(ex.rpe) : ""}
            onChange={(e) => entry.change("rpe", e.target.value)}
            onBlur={() => entry.flush()}
          />
        </label>
        <button
          type="button"
          className={ex.entry.done ? "donebtn on" : "donebtn"}
          aria-pressed={ex.entry.done}
          aria-label={`Odhacz: ${ex.name}`}
          onClick={() => entry.apply((e) => toggledDone(e, ex))}
        >
          <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={3}>
            <path d="M5 12.5l4.5 4.5L19 7" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </button>
      </div>
      {entry.invalid ? (
        <p className="error">Wpisz liczby, np. 92,5. RPE najwyżej 10.</p>
      ) : (
        ex.e1rm != null && <p className="e1">e1RM {fmt(ex.e1rm)} kg</p>
      )}
    </article>
  );
}

/** Podejścia na teście i zawodach: ciężar, RPE i ocena sędziów. Arkusz z podpowiedziami dojdzie. */
function Attempts({
  week,
  session,
  attempts,
}: {
  week: TrainingWeek;
  session: TrainingSession;
  attempts: TrainingExercise[];
}) {
  const lifts = [...new Set(attempts.map((a) => a.lift))];
  return (
    <section className="card attempts">
      <h2>Podejścia</h2>
      {lifts.map((lift) => (
        <div key={lift ?? "x"} className="attlift">
          <h3>{lift ? LIFT_TITLES[lift] : "Bój"}</h3>
          {attempts
            .filter((a) => a.lift === lift)
            .map((a) => (
              <AttemptRow key={a.index} week={week} session={session} ex={a} />
            ))}
        </div>
      ))}
    </section>
  );
}

/**
 * Arkusz podejść (test, zawody), jak w starym planie: przy każdym podejściu ciężar z planu,
 * pod bojem podpowiedź trzeciego po drugim, na dole najlepsze zaliczone, suma i punkty GL.
 */
function AttemptSheet({
  week,
  session,
  sheet,
}: {
  week: TrainingWeek;
  session: TrainingSession;
  sheet: TrainingSheet;
}) {
  const best = (["S", "B", "D"] as Lift[]).map((l) => fmt(sheet.best[l])).join(" / ");
  return (
    <section className="card attempts">
      <h2>Podejścia</h2>
      {sheet.lifts.map((lift) => {
        const hint = thirdHintText(lift.hint, lift.lift);
        const plans = [fmt(lift.first), fmt(lift.second), rangeText(lift.third)];
        return (
          <div key={lift.lift} className="attlift">
            <h3>
              {LIFT_TITLES[lift.lift]} <span className="muted">maks ≈ {fmt(lift.max)}</span>
            </h3>
            {session.exercises
              .filter((e) => e.kind === "att" && e.lift === lift.lift)
              .map((ex) => (
                <AttemptRow
                  key={ex.index}
                  week={week}
                  session={session}
                  ex={ex}
                  plan={plans[(ex.attempt ?? 1) - 1] ?? ""}
                />
              ))}
            <p className="third">
              {hint.strong ? (
                <>
                  {hint.text.split(hint.strong)[0]}
                  <strong>{hint.strong}</strong>
                  {hint.text.split(hint.strong)[1]}
                </>
              ) : (
                hint.text
              )}
            </p>
          </div>
        );
      })}
      <p className="sheettotal">
        {sheet.total != null ? (
          <>
            {best}: <strong>{fmt(sheet.total)} kg</strong>, {fmt(Math.round((sheet.gl ?? 0) * 100) / 100)} pkt
            GL
          </>
        ) : (
          `Najlepsze zaliczone: ${best}. Suma pojawi się po trzech zaliczonych bojach.`
        )}
      </p>
    </section>
  );
}

function AttemptRow({
  week,
  session,
  ex,
  plan,
}: {
  week: TrainingWeek;
  session: TrainingSession;
  ex: TrainingExercise;
  plan?: string;
}) {
  const entry = useEntryWriter(week, session, ex);
  const label = `${ex.lift ? LIFT_NAMES[ex.lift] : ex.name}, ${ex.attempt}. podejście`;
  return (
    <div className={`att${ex.entry.ok ? ` ok-${ex.entry.ok}` : ""}`}>
      <span className="attn">
        {ex.attempt}.{plan && <small>plan {plan}</small>}
      </span>
      <input
        inputMode="decimal"
        autoComplete="off"
        aria-label={`${label}, kg`}
        placeholder={plan?.split("–")[0] || "kg"}
        value={entry.texts.kg}
        onChange={(e) => entry.change("kg", e.target.value)}
        onBlur={() => entry.flush()}
      />
      <input
        inputMode="decimal"
        autoComplete="off"
        aria-label={`${label}, RPE`}
        placeholder="RPE"
        value={entry.texts.rpe}
        onChange={(e) => entry.change("rpe", e.target.value)}
        onBlur={() => entry.flush()}
      />
      <button
        type="button"
        className="good"
        aria-pressed={ex.entry.ok === "y"}
        aria-label={`${label}: zaliczone`}
        onClick={() => entry.apply((e) => toggledOk(e, "y"))}
      >
        ✓
      </button>
      <button
        type="button"
        className="bad"
        aria-pressed={ex.entry.ok === "n"}
        aria-label={`${label}: spalone`}
        onClick={() => entry.apply((e) => toggledOk(e, "n"))}
      >
        ✕
      </button>
    </div>
  );
}

