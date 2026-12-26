import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import {
  type DiaryDay,
  type HealthRecovery,
  type HealthSteps,
  type RecoveryState,
  type Targets,
  type TrainingSeason,
  type TrainingWeek,
  type Weight,
  api,
} from "../../lib/api";
import {
  WEIGHT_KEY,
  diaryQueryKey,
  targetsQueryKey,
  trainingSeasonKey,
  trainingWeekKey,
} from "../../lib/offline";
import { STATE_LABELS } from "../../lib/recovery";
import {
  foodBars,
  foodToday,
  sessionLifts,
  stepsNumbers,
  trainingToday,
  trendSpark,
} from "../../lib/today";
import { useToday } from "../../lib/useToday";
import { kg, lastWeighing, signedKg } from "../../lib/weight";
import { TodayWeight } from "./TodayWeight";

export type TodayTarget = "diet" | "training" | "health";

// Stany wagi na start, o których warto powiedzieć rano (jak w Coachu, `core/coach.py`).
const START_STATES = new Set(["diet", "fast", "final", "beyond"]);

// Kolor stanu regeneracji (tylko ikona i słowo stanu, reszta karty zostaje spokojna).
const TONES: Partial<Record<RecoveryState, string>> = {
  green: "tone-ok",
  yellow: "tone-warn",
  red: "tone-error",
};

// Krótkie nazwy pomiarów w trzech kolumnach.
const SIGNAL_SHORT: Record<HealthRecovery["signals"][number]["key"], string> = {
  sleep: "Sen",
  hrv: "HRV",
  resting_hr: "Tętno",
};

const MAX_LIFT_ROWS = 4;

// Ikony obrysowe 24×24 w nagłówkach kart.
const ICONS = {
  moon: <path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z" />,
  barbell: <path d="M6 7v10M3 10v4M18 7v10M21 10v4M6 12h12" />,
  food: (
    <>
      <path d="M7 3v8a2 2 0 0 0 2 2v8" />
      <path d="M11 3v8a2 2 0 0 1-2 2" />
      <path d="M17 21V3c-2 1-3 4-3 8h3" />
    </>
  ),
  pulse: <path d="M3 12h4l2-5 4 10 2-5h6" />,
};

/**
 * Zakładka „Dziś” (07.12.2026): start dnia w jednym widoku. Te same zapytania co inne
 * zakładki, więc dane są z pamięci telefonu także bez sieci, a dodane offline jedzenie
 * od razu się tu liczy. Niczego nie liczy sama: zdania i liczby składa `lib/today.ts`
 * z wyników serwera. Wygląd OLED (07.12.2026): cała karta jest stukalna, z „›”
 * i mini-wskaźnikami zamiast przycisków „Otwórz…”.
 */
export function TodayPage({ onOpen }: { onOpen: (tab: TodayTarget) => void }) {
  const today = useToday();
  const date = new Date().toLocaleDateString("pl-PL", {
    weekday: "long",
    day: "numeric",
    month: "long",
  });
  return (
    <>
      {/* Tytuł „Dziś” jest w nagłówku aplikacji (26.12.2026), tu zostaje sama data. */}
      <header className="today-head">
        <p>{date}</p>
      </header>
      <Recovery today={today} onOpen={() => onOpen("health")} />
      <Training today={today} onOpen={() => onOpen("training")} />
      <Food today={today} onOpen={() => onOpen("diet")} />
      {/* Nowy dzień zaczyna od pustego pola i świeżych pomiarów. */}
      <Body key={today} today={today} onOpen={() => onOpen("health")} />
    </>
  );
}

/** Karta-przycisk: nagłówek jest przyciskiem, którego pole rozciąga się na całą kartę. */
function TapCard({
  title,
  icon,
  tone,
  onOpen,
  children,
}: {
  title: string;
  icon: keyof typeof ICONS;
  tone?: string;
  onOpen: () => void;
  children: ReactNode;
}) {
  return (
    <section className={tone ? `card tapcard ${tone}` : "card tapcard"}>
      <button type="button" className="tap" onClick={onOpen}>
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth={2}
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          {ICONS[icon]}
        </svg>
        <span>{title}</span>
        <span className="chev" aria-hidden="true">
          ›
        </span>
      </button>
      {children}
    </section>
  );
}

function Recovery({ today, onOpen }: { today: string; onOpen: () => void }) {
  const recovery = useQuery({
    queryKey: ["health-recovery", today],
    queryFn: () => api.get<HealthRecovery>(`/api/health/recovery?today=${today}`),
  });
  const data = recovery.data;
  if (!data) return null;
  if (data.state === "collecting" && data.collected === 0 && data.signals.length === 0) {
    return (
      <TapCard title="Regeneracja" icon="moon" onOpen={onOpen}>
        <p className="muted">Stan na rano pojawi się, gdy opaska zbierze {data.needed} nocy.</p>
      </TapCard>
    );
  }
  return (
    <TapCard title="Regeneracja" icon="moon" tone={TONES[data.state]} onOpen={onOpen}>
      <p className="today-state">{STATE_LABELS[data.state]}</p>
      <p className="today-note">{data.headline}</p>
      {data.signals.length > 0 && (
        <div className="today-minis">
          {data.signals.map((s) => (
            <div key={s.key} className={s.flagged ? "flagged" : undefined}>
              <span>{SIGNAL_SHORT[s.key]}</span>
              <strong>{s.today ?? "–"}</strong>
              {s.usual && <small>zwykle {s.usual}</small>}
            </div>
          ))}
        </div>
      )}
    </TapCard>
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
  if (!season.data?.plan_name || !position) return null;
  const sessions = week.data?.sessions ?? [];
  const session = sessions[Math.min(position.day, sessions.length - 1)];
  const line = trainingToday(session, today);
  const { rows, others } = sessionLifts(session);
  const rest = others + Math.max(0, rows.length - MAX_LIFT_ROWS);
  const countdowns = season.data.countdowns;
  return (
    <TapCard title="Trening" icon="barbell" onOpen={onOpen}>
      {line ? (
        <>
          <p className="today-big">{line.title}</p>
          {line.detail && <p className="today-sub">{line.detail}</p>}
        </>
      ) : (
        <p className="muted">Wczytuję tydzień…</p>
      )}
      {rows.length > 0 && (
        <ul className="today-lifts">
          {rows.slice(0, MAX_LIFT_ROWS).map((r, i) => (
            <li key={i} className={`lift-${r.lift}`}>
              <i aria-hidden="true" />
              <span>{r.name}</span>
              <span className="muted">{r.sets}</span>
              <strong>{r.load ?? ""}</strong>
            </li>
          ))}
          {rest > 0 && <li className="today-more">Pozostałe ćwiczenia: {rest}</li>}
        </ul>
      )}
      {countdowns.length > 0 && (
        <p className="today-chips">
          {countdowns.map((c) => (
            <span key={c.label}>{c.days === 0 ? `Dziś ${c.label}` : `${c.days} ${c.label}`}</span>
          ))}
        </p>
      )}
    </TapCard>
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
  if (!line || !bars) return null;
  return (
    <TapCard title="Jedzenie" icon="food" onOpen={onOpen}>
      <p className="today-kcal">
        <strong>{bars.eaten}</strong>
        <span>{bars.goal ? ` / ${bars.goal} kcal` : " kcal zjedzone"}</span>
      </p>
      {line.detail && <p className="today-sub">{line.detail}</p>}
      {bars.fill != null && (
        <div className="bar today-bar" aria-hidden="true">
          <div style={{ width: `${bars.fill * 100}%` }} />
        </div>
      )}
      {bars.macros.length > 0 && (
        <div className="today-macros">
          {bars.macros.map((m) => (
            <div key={m.key} className={`${m.key} ${m.state}`}>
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
    </TapCard>
  );
}

export function Body({ today, onOpen }: { today: string; onOpen: () => void }) {
  const weight = useQuery({
    queryKey: WEIGHT_KEY,
    queryFn: () => api.get<Weight>(`/api/weight?today=${today}`),
  });
  const steps = useQuery({
    queryKey: ["health-steps", today],
    queryFn: () => api.get<HealthSteps>(`/api/health/steps?today=${today}`),
  });
  const data = weight.data;
  // Dzisiejsza waga ma własny wiersz, więc „Ostatnie ważenie” dotyczy tylko wcześniejszych dni.
  const weighed = data?.entries.some((e) => e.date === today);
  const last = data && !weighed ? lastWeighing(data.entries, today) : null;
  const walked = stepsNumbers(steps.data);
  const spark = data ? trendSpark(data.entries, today) : null;
  const start = data?.start && START_STATES.has(data.start.state) ? data.start.message : null;
  if (!data && !walked) return null;
  return (
    <TapCard title="Masa ciała i kroki" icon="pulse" onOpen={onOpen}>
      {(data?.trend_kg != null || walked) && (
        <div className="today-body">
          {data?.trend_kg != null && (
            <div>
              <span>Trend z 7 dni</span>
              <strong>
                {kg(data.trend_kg)}
                <small> kg</small>
              </strong>
              {data.rate_week != null && <small>{signedKg(data.rate_week)} kg na tydzień</small>}
              {spark && <Spark points={spark} />}
            </div>
          )}
          {walked && (
            <div>
              <span>Kroki wczoraj</span>
              <strong>{walked.yesterday}</strong>
              {walked.average && <small>średnio {walked.average}</small>}
            </div>
          )}
        </div>
      )}
      {last && <p className="today-sub">{last}</p>}
      {start && <p className="today-sub">{start}</p>}
      {data && <TodayWeight entries={data.entries} today={today} />}
    </TapCard>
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
