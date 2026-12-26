/** Tętno i dane z opaski (26.12.2026): tylko wyświetlanie, liczy serwer (`core/vitals.py`). */
import type { HealthTypeSummary, HeartPoint } from "./api";

/** Dłuższa przerwa to luka w danych: Zepp pomija czasem 40–90 minut przy zapisie do Zdrowia. */
const GAP_MIN = 30;
/** Dopiero dłuższa (opaska zdjęta, ładowanie) dzieli wykres na osobne odcinki. */
const OFF_MIN = 180;

/** 1050 → „17:30”. */
export function clock(minute: number): string {
  return `${Math.floor(minute / 60)}:${String(minute % 60).padStart(2, "0")}`;
}

/** Dzieli punkty tam, gdzie przerwa jest dłuższa niż `max` minut. */
function split(points: HeartPoint[], max: number): HeartPoint[][] {
  const out: HeartPoint[][] = [];
  for (const p of points) {
    const last = out[out.length - 1];
    if (last && p.minute - last[last.length - 1].minute <= max) last.push(p);
    else out.push([p]);
  }
  return out;
}

/** Odcinki wykresu: rozdziela je tylko zdjęta opaska, a nie krótka luka w danych. */
export function heartSegments(points: HeartPoint[]): HeartPoint[][] {
  return split(points, OFF_MIN);
}

/** Linia jednego odcinka: zmierzone kawałki i luki między nimi (od ostatniego do pierwszego punktu). */
export function heartStrokes(segment: HeartPoint[]): { runs: HeartPoint[][]; gaps: [HeartPoint, HeartPoint][] } {
  const runs = split(segment, GAP_MIN);
  return { runs, gaps: runs.slice(1).map((run, i) => [runs[i][runs[i].length - 1], run[0]]) };
}

/** Oś co 20 uderzeń, przy dużej rozpiętości co 40. */
export function heartScale(points: HeartPoint[]): { lo: number; hi: number; step: number } {
  const values = points.map((p) => p.bpm);
  const [min, max] = [Math.min(...values), Math.max(...values)];
  const step = max - min > 100 ? 40 : 20;
  const lo = Math.floor(min / step) * step;
  return { lo, hi: Math.max(Math.ceil(max / step) * step, lo + step), step };
}

const UNITS: Record<string, string> = { "count/min": "/min", count: "", "%": "%" };

/** Ostatnia próbka w tabeli „Dane z Apple Health”: „78,3 kg”, „64/min”, „Głęboki”. */
export function sampleText(row: HealthTypeSummary): string {
  if (row.last_value == null) return row.last_label ?? "–";
  const value = row.last_value.toLocaleString("pl-PL", { maximumFractionDigits: 1 });
  const unit = row.unit ?? "";
  return `${value}${UNITS[unit] ?? ` ${unit}`}`.trim();
}
