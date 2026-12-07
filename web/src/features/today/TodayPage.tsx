import { useQuery } from "@tanstack/react-query";
import {
  type DiaryDay,
  type HealthRecovery,
  type HealthSteps,
  type Targets,
  type TrainingSeason,
  type TrainingWeek,
  type Weight,
  api,
} from "../../lib/api";
import { toIsoDay } from "../../lib/diary";
import {
  WEIGHT_KEY,
  diaryQueryKey,
  targetsQueryKey,
  trainingSeasonKey,
  trainingWeekKey,
} from "../../lib/offline";
import { STATE_LABELS } from "../../lib/recovery";
import { foodToday, stepsYesterday, trainingToday } from "../../lib/today";
import { kg, lastWeighing, signedKg } from "../../lib/weight";

export type TodayTarget = "diet" | "training" | "health";

// Stany wagi na start, o których warto powiedzieć rano (jak w Coachu, `core/coach.py`).
const START_STATES = new Set(["diet", "fast", "final", "beyond"]);

/**
 * Zakładka „Dziś” (07.12.2026): start dnia w jednym widoku. Te same zapytania co inne
 * zakładki, więc dane są z pamięci telefonu także bez sieci, a dodane offline jedzenie
 * od razu się tu liczy. Niczego nie liczy sama: zdania składa `lib/today.ts` z wyników serwera.
 */
export function TodayPage({ onOpen }: { onOpen: (tab: TodayTarget) => void }) {
  const today = toIsoDay(new Date());
  const date = new Date().toLocaleDateString("pl-PL", {
    weekday: "long",
    day: "numeric",
    month: "long",
  });
  return (
    <>
      <p className="today-date">{date}</p>
      <Recovery today={today} onOpen={() => onOpen("health")} />
      <Training today={today} onOpen={() => onOpen("training")} />
      <Food today={today} onOpen={() => onOpen("diet")} />
      <Body today={today} onOpen={() => onOpen("health")} />
    </>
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
      <section className="card recovery">
        <h2>Regeneracja</h2>
        <p className="muted">Stan na rano pojawi się, gdy opaska zbierze {data.needed} nocy.</p>
      </section>
    );
  }
  const flagged = data.signals.filter((s) => s.flagged);
  return (
    <section className={`card recovery recovery-${data.state}`}>
      <h2>Regeneracja</h2>
      <p className="recovery-state">
        <strong>{STATE_LABELS[data.state]}</strong>
        <span>{data.headline}</span>
      </p>
      {flagged.length > 0 && (
        <ul className="today-list">
          {flagged.map((s) => (
            <li key={s.key}>
              {s.name}: {s.today} (zwykle {s.usual})
            </li>
          ))}
        </ul>
      )}
      <button type="button" className="link" onClick={onOpen}>
        Noce i pomiary
      </button>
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
  if (!season.data?.plan_name || !position) return null;
  const sessions = week.data?.sessions ?? [];
  const line = trainingToday(sessions[Math.min(position.day, sessions.length - 1)], today);
  const countdown = season.data.countdowns[0];
  return (
    <section className="card">
      <h2>Trening</h2>
      {line ? (
        <p className="today-line">
          <strong>{line.title}</strong>
          {line.detail && <span className="muted">{line.detail}</span>}
        </p>
      ) : (
        <p className="muted">Wczytuję tydzień…</p>
      )}
      {countdown && (
        <p className="muted">
          {countdown.days === 0 ? `Dziś ${countdown.label}.` : `${countdown.days} ${countdown.label}.`}
        </p>
      )}
      <button type="button" onClick={onOpen}>
        Otwórz trening
      </button>
    </section>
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
  if (!line) return null;
  return (
    <section className="card">
      <h2>Jedzenie</h2>
      <p className="today-line">
        <strong>{line.title}</strong>
        {line.detail && <span className="muted">{line.detail}</span>}
      </p>
      <button type="button" onClick={onOpen}>
        Otwórz dziennik
      </button>
    </section>
  );
}

function Body({ today, onOpen }: { today: string; onOpen: () => void }) {
  const weight = useQuery({
    queryKey: WEIGHT_KEY,
    queryFn: () => api.get<Weight>(`/api/weight?today=${today}`),
  });
  const steps = useQuery({
    queryKey: ["health-steps", today],
    queryFn: () => api.get<HealthSteps>(`/api/health/steps?today=${today}`),
  });
  const data = weight.data;
  const last = data ? lastWeighing(data.entries, today) : null;
  const walked = stepsYesterday(steps.data);
  const start = data?.start && START_STATES.has(data.start.state) ? data.start.message : null;
  if (data?.trend_kg == null && !last && !walked) return null;
  return (
    <section className="card">
      <h2>Masa ciała i kroki</h2>
      {data?.trend_kg != null && (
        <p className="today-line">
          <strong>{kg(data.trend_kg)} kg</strong>
          <span className="muted">
            trend z 7 dni
            {data.rate_week != null && `, ${signedKg(data.rate_week)} kg na tydzień`}
          </span>
        </p>
      )}
      <ul className="today-list">
        {last && <li>{last}</li>}
        {walked && <li>{walked}</li>}
        {start && <li>{start}</li>}
      </ul>
      <button type="button" className="link" onClick={onOpen}>
        Wykres i pomiary
      </button>
    </section>
  );
}
