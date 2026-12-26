import { useQuery } from "@tanstack/react-query";
import {
  type Coach,
  type DiaryDay,
  type HealthRecovery,
  type Targets,
  type TrainingSeason,
  type TrainingWeek,
  type Weight,
  api,
} from "../../lib/api";
import { waitText } from "../../lib/bento";
import { coachLine } from "../../lib/coach";
import { shiftDay } from "../../lib/diary";
import type { HealthSection } from "../../lib/nav";
import {
  WEIGHT_KEY,
  coachQueryKey,
  diaryQueryKey,
  targetsQueryKey,
  trainingSeasonKey,
  trainingWeekKey,
} from "../../lib/offline";
import { RECOVERY_TONE, STATE_LABELS, recoveryBadge, signalTiles } from "../../lib/recovery";
import { type LiftRow, foodBars, foodToday, sessionLifts, trainingToday, trendSpark } from "../../lib/today";
import { plateClass, platesText } from "../../lib/training";
import { useToday } from "../../lib/useToday";
import { kg, lastWeighing, signedKg } from "../../lib/weight";
import { TodayCard, TodayTile } from "./TodayCard";
import { TodayWeight } from "./TodayWeight";

export type TodayTarget = "diet" | "training" | "health" | "coach";
type Open = (tab: TodayTarget, section?: HealthSection) => void;

// Stany wagi na start, o których warto powiedzieć rano (jak w Coachu, `core/coach.py`).
const START_STATES = new Set(["diet", "fast", "final", "beyond"]);

const MAX_LIFT_ROWS = 4;

/**
 * Zakładka „Dziś”: start dnia w jednym widoku (układ z 26.12.2026, krok 3 przebudowy). Te same
 * zapytania co inne zakładki, więc dane są z pamięci telefonu także bez sieci, a dodane offline
 * jedzenie od razu się tu liczy. Niczego nie liczy sama: zdania i liczby składa `lib/today.ts`
 * z wyników serwera. Tytuł i data są w nagłówku aplikacji.
 */
export function TodayPage({ onOpen }: { onOpen: Open }) {
  const today = useToday();
  return (
    <>
      <div className="today-pair">
        <RecoveryTile today={today} onOpen={() => onOpen("health", "band")} />
        <WeightTile today={today} onOpen={() => onOpen("health", "weight")} />
      </div>
      {/* Nowy dzień zaczyna od pustego pola i świeżych pomiarów. */}
      <WeighIn key={today} today={today} />
      <Training today={today} onOpen={() => onOpen("training")} />
      <Food today={today} onOpen={() => onOpen("diet")} />
      <CoachBar today={today} onOpen={() => onOpen("coach")} />
    </>
  );
}

function RecoveryTile({ today, onOpen }: { today: string; onOpen: () => void }) {
  const recovery = useQuery({
    queryKey: ["health-recovery", today],
    queryFn: () => api.get<HealthRecovery>(`/api/health/recovery?today=${today}`),
  });
  const data = recovery.data;
  // Konto bez opaski: nie ma jeszcze stanu ani pomiarów.
  const none = data?.state === "collecting" && data.collected === 0 && data.signals.length === 0;
  return (
    <TodayTile title="Regeneracja" tone={data && RECOVERY_TONE[data.state]} onOpen={onOpen}>
      {!data ? (
        <span className="today-sub">{waitText(recovery)}</span>
      ) : none ? (
        <span className="today-sub">Stan na rano pojawi się, gdy opaska zbierze {data.needed} nocy.</span>
      ) : (
        <>
          <strong className="today-state">{STATE_LABELS[data.state]}</strong>
          {data.state === "collecting" && <span className="today-sub">{recoveryBadge(data)}</span>}
          {data.signals.length > 0 && (
            <span className="today-night">
              {signalTiles(data.signals).map((s) => (
                <span key={s.key} className={s.flagged ? "today-flagged" : undefined}>
                  <span>{s.label}</span>
                  <b>
                    {s.flagged && <i aria-hidden="true">!</i>}
                    {s.today ?? "–"}
                    {s.flagged && <span className="visually-hidden">, odbiega od normy</span>}
                  </b>
                </span>
              ))}
            </span>
          )}
        </>
      )}
    </TodayTile>
  );
}

const useWeight = (today: string) =>
  useQuery({
    queryKey: WEIGHT_KEY,
    queryFn: () => api.get<Weight>(`/api/weight?today=${today}`),
  });

function WeightTile({ today, onOpen }: { today: string; onOpen: () => void }) {
  const weight = useWeight(today);
  const data = weight.data;
  const spark = data ? trendSpark(data.entries, today) : null;
  return (
    <TodayTile title="Masa ciała" tone="tone-blue" onOpen={onOpen}>
      {!data ? (
        <span className="today-sub">{waitText(weight)}</span>
      ) : data.trend_kg == null ? (
        <>
          <strong className="today-trend">–</strong>
          <span className="today-sub">Zważ się, a pojawi się tu trend.</span>
        </>
      ) : (
        <>
          <strong className="today-trend">
            {kg(data.trend_kg)}
            <small> kg</small>
          </strong>
          <span className="today-sub">
            {data.rate_week != null && <b>{signedKg(data.rate_week)} kg na tydzień</b>}
            <span>trend z 7 dni</span>
          </span>
          {spark && <Spark points={spark} />}
        </>
      )}
    </TodayTile>
  );
}

/** Mały wykres trendu masy ciała z ostatnich dwóch tygodni (punkty 0–1 z `trendSpark`). */
function Spark({ points }: { points: [number, number][] }) {
  const xy = points.map(([x, y]) => [x * 100, 26 - y * 22] as const);
  const [lx, ly] = xy[xy.length - 1];
  return (
    <svg className="today-spark" viewBox="0 0 100 30" preserveAspectRatio="none" aria-hidden="true">
      <polyline points={xy.map(([x, y]) => `${x},${y}`).join(" ")} vectorEffect="non-scaling-stroke" />
      {/* Kropka jako odcinek zerowej długości: przy rozciągniętym wykresie zostaje okrągła. */}
      <line x1={lx} y1={ly} x2={lx} y2={ly} vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

/** Wpis dzisiejszej wagi na pełną szerokość, pod kafelkami. */
export function WeighIn({ today }: { today: string }) {
  const { data } = useWeight(today);
  // Bez wczytanych pomiarów zapis nie miałby podglądu.
  if (!data) return null;
  // Dzisiejsza waga ma własny wiersz, więc „Ostatnie ważenie” dotyczy tylko wcześniejszych dni.
  const weighed = data.entries.some((e) => e.date === today);
  const last = weighed ? null : lastWeighing(data.entries, today);
  const start = data.start && START_STATES.has(data.start.state) ? data.start.message : null;
  return (
    <section className="card today-weigh">
      <TodayWeight entries={data.entries} today={today} />
      {last && <p className="today-sub">{last}</p>}
      {start && <p className="today-sub">{start}</p>}
    </section>
  );
}

function Training({ today, onOpen }: { today: string; onOpen: () => void }) {
  const season = useQuery({
    queryKey: trainingSeasonKey(today),
    queryFn: () => api.get<TrainingSeason>(`/api/training/season?today=${today}`),
  });
  const position = season.data?.position ?? null;
  const week = useQuery({
    queryKey: trainingWeekKey(position?.week ?? 0),
    queryFn: () => api.get<TrainingWeek>(`/api/training/week/${position?.week ?? 0}`),
    enabled: Boolean(season.data?.plan_name && position),
  });
  if (!season.data) {
    return (
      <TodayCard title="Trening" kind="training" onOpen={onOpen}>
        <p className="today-sub">{waitText(season)}</p>
      </TodayCard>
    );
  }
  if (!season.data.plan_name) {
    return (
      <TodayCard title="Trening" kind="training" onOpen={onOpen}>
        <p className="today-big">Ułóż pierwszy plan</p>
        <p className="today-sub">
          Wybierz gotowy szablon albo zbuduj własny. Potem zobaczysz tu trening na dziś.
        </p>
      </TodayCard>
    );
  }
  if (!position) return null;
  const sessions = week.data?.sessions ?? [];
  const session = sessions[Math.min(position.day, sessions.length - 1)];
  const line = trainingToday(session, today);
  const { rows, others } = sessionLifts(session);
  const rest = others + Math.max(0, rows.length - MAX_LIFT_ROWS);
  const [next, ...later] = season.data.countdowns.map((c) =>
    c.days === 0 ? `Dziś ${c.label}` : `${c.days} ${c.label}`,
  );
  return (
    <TodayCard title={line?.heading ?? "Trening"} side={next} kind="training" onOpen={onOpen}>
      {line ? (
        <>
          <p className="today-big">{line.title}</p>
          {line.detail && <p className="today-sub">{line.detail}</p>}
        </>
      ) : (
        <p className="today-sub">{waitText(week) ?? "W tym tygodniu planu nie ma treningów."}</p>
      )}
      {rows.length > 0 && (
        <ul className="today-lifts">
          {rows.slice(0, MAX_LIFT_ROWS).map((r, i) => (
            <Lift key={i} row={r} />
          ))}
        </ul>
      )}
      {(rest > 0 || later.length > 0) && (
        <p className="today-foot">
          {rest > 0 && <span>Pozostałe ćwiczenia: {rest}</span>}
          {later.map((text) => (
            <span key={text}>{text}</span>
          ))}
        </p>
      )}
    </TodayCard>
  );
}

/** Bój z planu: nazwa i ciężar, pod nimi serie i talerze na jedną stronę gryfu. */
function Lift({ row }: { row: LiftRow }) {
  const { plates } = row;
  return (
    <li className={`today-lift-${row.lift}`}>
      <i className="today-dot" aria-hidden="true" />
      <span className="today-name">{row.name}</span>
      <strong>{row.load ?? ""}</strong>
      <span className="today-sets">{row.sets}</span>
      {plates && plates.length > 0 && (
        <span className="today-plates" role="img" aria-label={`Na stronę: ${platesText(plates)}`}>
          {plates.map((p, i) => (
            <i key={i} className={plateClass(p)} />
          ))}
        </span>
      )}
    </li>
  );
}

function Food({ today, onOpen }: { today: string; onOpen: () => void }) {
  const diary = useQuery({
    queryKey: diaryQueryKey(today),
    queryFn: () => api.get<DiaryDay>(`/api/diary/${today}`),
  });
  const targets = useQuery({
    queryKey: targetsQueryKey(today),
    queryFn: () => api.get<Targets>(`/api/targets/${today}`),
  });
  const line = foodToday(diary.data, targets.data);
  const bars = foodBars(diary.data, targets.data);
  if (!line || !bars) {
    return (
      <TodayCard title="Jedzenie" kind="food" onOpen={onOpen}>
        <p className="today-sub">{waitText(diary)}</p>
      </TodayCard>
    );
  }
  return (
    <TodayCard title="Jedzenie" kind="food" onOpen={onOpen}>
      <p className="today-kcal">
        <strong>{bars.eaten}</strong>
        <span>{bars.goal ? ` / ${bars.goal} kcal` : " kcal zjedzone"}</span>
      </p>
      {/* Cele wczytują się osobno: dopóki ich nie ma, nie twierdzimy, że konto ich nie ustawiło. */}
      {line.detail && targets.data && <p className="today-sub">{line.detail}</p>}
      {bars.fill != null && (
        <div className="bar today-bar" aria-hidden="true">
          <div style={{ width: `${bars.fill * 100}%` }} />
        </div>
      )}
      {bars.macros.length > 0 && (
        <div className="today-macros">
          {bars.macros.map((m) => (
            <div key={m.key} className={`today-${m.key} today-is-${m.state}`}>
              <span>{m.label}</span>
              <strong>
                {m.value}
                <small> / {m.goal} g</small>
              </strong>
              <div className="bar" aria-hidden="true">
                <div style={{ width: `${m.fill * 100}%` }} />
              </div>
            </div>
          ))}
        </div>
      )}
    </TodayCard>
  );
}

/**
 * Skrót tygodnia z Coacha. To sam odczyt faktów i zapisanego komentarza, z tego samego okresu,
 * na którym otwiera się Coach: nie wywołuje modelu i nie zużywa limitu.
 */
function CoachBar({ today, onOpen }: { today: string; onOpen: () => void }) {
  const date = shiftDay(today, -1);
  const coach = useQuery({
    queryKey: coachQueryKey("week", date),
    queryFn: () => api.get<Coach>(`/api/coach/week/${date}`),
  });
  const line = coach.data && coachLine(coach.data);
  return (
    <TodayCard title="Coach AI" kind="coach" tone="tone-ai" onOpen={onOpen}>
      <p className={line ? "today-line" : "today-sub"}>{line ? line.text : waitText(coach)}</p>
      {line?.more && <p className="today-sub">{line.more}</p>}
    </TodayCard>
  );
}
