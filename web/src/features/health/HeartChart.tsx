import { useState } from "react";
import type { HeartPoint } from "../../lib/api";
import { clock, heartScale, heartSegments, heartStrokes } from "../../lib/heart";

const W = 340;
const H = 190;
const M = { l: 30, r: 14, t: 12, b: 24 };
const DAY_MIN = 24 * 60;

const X = (minute: number) => M.l + ((W - M.l - M.r) * minute) / DAY_MIN;

/** Tętno jednej doby, od północy do północy. Stuknięcie pokazuje godzinę i wartość. */
export function HeartChart({ points }: { points: HeartPoint[] }) {
  const [focused, setFocused] = useState<HeartPoint | null>(null);
  const { lo, hi, step } = heartScale(points);
  const Y = (v: number) => M.t + (H - M.t - M.b) * (1 - (v - lo) / (hi - lo));
  const grid: number[] = [];
  for (let v = lo; v <= hi; v += step) grid.push(v);

  const segments = heartSegments(points).map((s) => ({ points: s, ...heartStrokes(s) }));
  const at = (p: HeartPoint) => `${X(p.minute)},${Y(p.bpm)}`;

  function pick(clientX: number, rect: DOMRect) {
    const sx = ((clientX - rect.left) * W) / rect.width;
    setFocused(
      points.reduce((a, b) => (Math.abs(X(b.minute) - sx) < Math.abs(X(a.minute) - sx) ? b : a)),
    );
  }

  return (
    <div className="wt-chart hlth-heart">
      <svg
        viewBox={`0 0 ${W} ${H}`}
        role="img"
        aria-label="Tętno w ciągu doby; wartości w tabeli „Godzina po godzinie” poniżej"
        onPointerDown={(e) => pick(e.clientX, e.currentTarget.getBoundingClientRect())}
        onPointerMove={(e) =>
          (e.buttons > 0 || e.pointerType === "mouse") &&
          pick(e.clientX, e.currentTarget.getBoundingClientRect())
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
        {[0, 6, 12, 18, 24].map((h) => (
          <text
            key={h}
            x={X(h * 60)}
            y={H - 6}
            textAnchor={h === 0 ? "start" : h === 24 ? "end" : "middle"}
          >
            {h}:00
          </text>
        ))}
        {segments.map(({ points: s, runs, gaps }) => (
          <g key={s[0].minute}>
            {s.length > 1 && (
              <polygon
                points={[
                  `${X(s[0].minute)},${H - M.b}`,
                  ...s.map(at),
                  `${X(s[s.length - 1].minute)},${H - M.b}`,
                ].join(" ")}
              />
            )}
            {gaps.map(([a, b]) => (
              <line
                key={a.minute}
                className="hlth-bridge"
                x1={X(a.minute)}
                y1={Y(a.bpm)}
                x2={X(b.minute)}
                y2={Y(b.bpm)}
              />
            ))}
            {runs.map((run) =>
              run.length > 1 ? (
                <polyline key={run[0].minute} points={run.map(at).join(" ")} />
              ) : (
                <circle key={run[0].minute} cx={X(run[0].minute)} cy={Y(run[0].bpm)} r={2} />
              ),
            )}
          </g>
        ))}
        {focused && (
          <>
            <line
              className="wt-cross"
              x1={X(focused.minute)}
              x2={X(focused.minute)}
              y1={M.t}
              y2={H - M.b}
            />
            <circle className="hlth-dot" cx={X(focused.minute)} cy={Y(focused.bpm)} r={5} />
          </>
        )}
      </svg>
      <p className="muted" aria-live="polite">
        {focused
          ? `${clock(focused.minute)}: ${focused.bpm}/min`
          : "Każdy punkt to średnia z 10 minut. Stuknij, żeby zobaczyć godzinę."}
        {!focused && segments.some((s) => s.gaps.length > 0) && " Przerywana kreska: brak danych z opaski."}
      </p>
    </div>
  );
}
