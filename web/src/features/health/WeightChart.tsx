import { useState } from "react";
import type { WeightEntry } from "../../lib/api";
import { dayMonth } from "../../lib/training";
import { kg, weightScale } from "../../lib/weight";

const W = 340;
const H = 190;
const M = { l: 30, r: 14, t: 12, b: 24 };

const time = (iso: string) => new Date(`${iso}T12:00:00`).getTime();

/** Trend masy ciała (linia) i pomiary (kropki). Stuknięcie pokazuje wartości z dnia. */
export function WeightChart({ entries, limit }: { entries: WeightEntry[]; limit: number | null }) {
  const [focus, setFocus] = useState<string | null>(null);
  const line = entries.filter((e) => e.trend != null);
  const { lo, hi, step } = weightScale(
    entries.flatMap((e) => (e.trend == null ? [e.kg] : [e.kg, e.trend])),
    limit,
  );
  const x0 = time(entries[0].date);
  const x1 = Math.max(time(entries[entries.length - 1].date), x0 + 1);
  const X = (iso: string) => M.l + ((W - M.l - M.r) * (time(iso) - x0)) / (x1 - x0);
  const Y = (v: number) => M.t + (H - M.t - M.b) * (1 - (v - lo) / (hi - lo));
  const grid: number[] = [];
  for (let v = lo; v <= hi + 1e-9; v += step) grid.push(v);
  const limitVisible = limit != null && limit >= lo && limit <= hi;

  function pick(clientX: number, rect: DOMRect) {
    const sx = ((clientX - rect.left) * W) / rect.width;
    const nearest = entries.reduce((a, b) =>
      Math.abs(X(b.date) - sx) < Math.abs(X(a.date) - sx) ? b : a,
    );
    setFocus(nearest.date);
  }
  const focused = entries.find((e) => e.date === focus);

  return (
    <div className="wt-chart">
      <svg
        viewBox={`0 0 ${W} ${H}`}
        role="img"
        aria-label="Trend masy ciała; wartości w tabeli „Pomiary” poniżej"
        onPointerDown={(e) => pick(e.clientX, e.currentTarget.getBoundingClientRect())}
        onPointerMove={(e) =>
          e.buttons && pick(e.clientX, e.currentTarget.getBoundingClientRect())
        }
      >
        {grid.map((v) => (
          <g key={v}>
            <line className="wt-grid" x1={M.l} x2={W - M.r} y1={Y(v)} y2={Y(v)} />
            <text x={M.l - 6} y={Y(v) + 4} textAnchor="end">
              {v}
            </text>
          </g>
        ))}
        <text x={M.l} y={H - 6}>
          {dayMonth(entries[0].date)}
        </text>
        <text x={W - M.r} y={H - 6} textAnchor="end">
          {dayMonth(entries[entries.length - 1].date)}
        </text>
        {limitVisible && (
          <>
            <line className="wt-limit" x1={M.l} x2={W - M.r} y1={Y(limit)} y2={Y(limit)} />
            <text x={W - M.r} y={Y(limit) - 4} textAnchor="end">
              limit {kg(limit)}
            </text>
          </>
        )}
        {entries.map((e) => (
          <circle key={e.date} cx={X(e.date)} cy={Y(e.kg)} r={2.5} />
        ))}
        {line.length > 1 && (
          <polyline points={line.map((e) => `${X(e.date)},${Y(e.trend as number)}`).join(" ")} />
        )}
        {focused && (
          <line
            className="wt-cross"
            x1={X(focused.date)}
            x2={X(focused.date)}
            y1={M.t}
            y2={H - M.b}
          />
        )}
      </svg>
      <p className="muted" aria-live="polite">
        {focused
          ? `${dayMonth(focused.date)}: ${kg(focused.kg)} kg${
              focused.trend == null ? "" : `, trend ${kg(focused.trend)} kg`
            }`
          : "Linia to średnia z 7 dni, kropki to pomiary. Stuknij, żeby zobaczyć dzień."}
      </p>
    </div>
  );
}
