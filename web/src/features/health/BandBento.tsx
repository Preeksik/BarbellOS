import { useQuery } from "@tanstack/react-query";
import { type ReactNode, useState } from "react";
import { type HealthSteps, type HeartDay, type Vitals, api } from "../../lib/api";
import {
  type Picked,
  SPO2_FROM,
  type TileKey,
  barHeights,
  openTile,
  pressTile,
  spo2Span,
  sparkLines,
  tileDays,
  waitText,
} from "../../lib/bento";
import { dayLabel } from "../../lib/diary";
import { SHORTCUT_NAME } from "../../lib/shortcut";
import { useToday } from "../../lib/useToday";
import { EnergyPanel, HeartPanel, Spo2Panel, StepsPanel } from "./BandPanels";
import { Figure } from "./Figure";

const count = (n: number) => n.toLocaleString("pl-PL");

/**
 * Tętno, kroki, saturacja i energia aktywna jako siatka 2×2, a pod nią szczegóły jednego
 * kafelka. `start` podają tylko testy: ekran otwiera się na pierwszym kafelku z danymi.
 */
export function BandBento({ start }: { start?: Picked }) {
  const today = useToday();
  const [picked, setPicked] = useState<Picked>(start);
  const vitals = useQuery({
    queryKey: ["health-vitals", today],
    queryFn: () => api.get<Vitals>(`/api/health/vitals?today=${today}`),
  });
  const steps = useQuery({
    queryKey: ["health-steps", today],
    queryFn: () => api.get<HealthSteps>(`/api/health/steps?today=${today}`),
  });
  const days = tileDays(vitals.data, steps.data);
  const heart = useQuery({
    queryKey: ["health-heart", days.heart?.date],
    queryFn: () => api.get<HeartDay>(`/api/health/heart-rate/${days.heart?.date}`),
    enabled: days.heart != null,
  });

  // Panel otwiera się sam dopiero, gdy wiadomo, co ma dane: inaczej kroki, które przyszły
  // wcześniej, ustąpiłyby po chwili miejsca tętnu.
  const loading = vitals.isLoading || steps.isLoading;
  const open = loading && picked === undefined ? null : openTile(picked, days);
  const wait = waitText(vitals) ?? waitText(steps);
  const failed = (vitals.error && !vitals.data) || (steps.error && !steps.data);
  const empty = !wait && Object.values(days).every((d) => d == null);
  const tile = (id: TileKey) => ({ open: open === id, onPress: () => setPicked(pressTile(open, id)) });
  const when = (day: { date: string } | null) => (day ? dayLabel(day.date, today) : null);

  return (
    <>
      {wait && <p className={failed ? "error hlth-hint" : "muted hlth-hint"}>{wait}</p>}
      {empty && open == null && (
        <p className="muted hlth-hint">
          Kafelki wypełnią się, gdy skrót „{SHORTCUT_NAME}” przyśle pierwsze dane z opaski albo telefonu.
        </p>
      )}

      <div className="hlth-bento">
        <Tile
          {...tile("heart")}
          tone="tone-red"
          name="Tętno"
          when={when(days.heart)}
          value={days.heart ? `${days.heart.heart_avg}/min` : "–"}
          note={days.heart?.heart_high != null && `max ${days.heart.heart_high}`}
        >
          <svg className="hlth-spark" viewBox="0 0 100 30" preserveAspectRatio="none">
            {sparkLines(heart.data?.points ?? []).map((line) => (
              <polyline key={line} points={line} vectorEffect="non-scaling-stroke" />
            ))}
          </svg>
        </Tile>
        <Tile
          {...tile("steps")}
          tone="tone-blue"
          name="Kroki"
          when={when(days.steps)}
          value={days.steps ? count(days.steps.steps!) : "–"}
          note={steps.data?.average != null && `śr. ${count(steps.data.average)}`}
        >
          <Bars values={steps.data?.days.map((d) => d.steps)} now={steps.data?.days.indexOf(days.steps!)} />
        </Tile>
        <Tile
          {...tile("spo2")}
          tone="tone-green"
          name="Saturacja"
          when={when(days.spo2)}
          value={days.spo2 ? `${days.spo2.spo2_avg}%` : "–"}
          note={days.spo2?.spo2_low != null && `min. ${days.spo2.spo2_low}%`}
        >
          {days.spo2 && <Range low={days.spo2.spo2_low} avg={days.spo2.spo2_avg!} />}
        </Tile>
        <Tile
          {...tile("energy")}
          tone="tone-yellow"
          name="Aktywne"
          when={when(days.energy)}
          value={days.energy ? `${count(days.energy.energy_kcal!)} kcal` : "–"}
          note={days.energy && "poza celem kcal"}
        >
          <Bars
            values={vitals.data?.days.map((d) => d.energy_kcal)}
            now={vitals.data?.days.indexOf(days.energy!)}
          />
        </Tile>
      </div>

      {open === "heart" && <HeartPanel latest={days.heart?.date ?? today} today={today} />}
      {open === "steps" && <StepsPanel data={steps.data} today={today} />}
      {open === "spo2" && <Spo2Panel days={vitals.data?.days} today={today} />}
      {open === "energy" && <EnergyPanel days={vitals.data?.days} today={today} />}
    </>
  );
}

function Tile({
  tone,
  name,
  when,
  value,
  note,
  open,
  onPress,
  children,
}: {
  tone: string;
  name: string;
  /** Dzień pomiaru: ostatni z danymi nie musi być dzisiejszy. */
  when: string | null;
  value: string;
  note?: ReactNode;
  open: boolean;
  onPress: () => void;
  children: ReactNode;
}) {
  return (
    <button type="button" className={`hlth-tile hlth-ink ${tone}`} aria-pressed={open} onClick={onPress}>
      <span className="hlth-tilehead">
        <b>{name}</b>
        {when && <span>{when}</span>}
      </span>
      <Figure text={value} />
      <span className="hlth-mini" aria-hidden="true">
        {children}
      </span>
      <span className="hlth-note">{note || "\u00a0"}</span>
    </button>
  );
}

/** Siedem dni jako słupki od zera; dzień z kafelka w pełnym kolorze, brak danych jako kreska. */
function Bars({ values, now }: { values?: (number | null)[]; now?: number }) {
  return (
    <span className="hlth-bars">
      {barHeights(values ?? []).map((h, i) => (
        <i
          key={i}
          className={h == null ? "hlth-gap" : i === now ? "hlth-now" : undefined}
          style={h == null ? undefined : { height: `${h * 100}%` }}
        />
      ))}
    </span>
  );
}

/** Od najniższej do średniej na podziałce 80–100%: cały pasek od zera byłby zawsze pełny. */
function Range({ low, avg }: { low: number | null; avg: number }) {
  const { left, width } = spo2Span(low, avg);
  return (
    <span className="hlth-range">
      <span>{SPO2_FROM}</span>
      <span className="hlth-track">
        <i style={{ left: `${left}%`, width: `${width}%` }} />
      </span>
      <span>100</span>
    </span>
  );
}
