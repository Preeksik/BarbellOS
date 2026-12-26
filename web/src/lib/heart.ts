/** Tętno i dane z opaski (26.12.2026): tylko wyświetlanie, liczy serwer (`core/vitals.py`). */
import type { HealthTypeSummary, HeartPoint, VitalsDay } from "./api";

/** Dłuższa przerwa w pomiarze (opaska zdjęta, ładowanie) przerywa linię na wykresie. */
const GAP_MIN = 30;

/** 1050 → „17:30”. */
export function clock(minute: number): string {
  return `${Math.floor(minute / 60)}:${String(minute % 60).padStart(2, "0")}`;
}

/** Odcinki linii bez przerw w pomiarze. */
export function heartSegments(points: HeartPoint[]): HeartPoint[][] {
  const out: HeartPoint[][] = [];
  for (const p of points) {
    const last = out[out.length - 1];
    if (last && p.minute - last[last.length - 1].minute <= GAP_MIN) last.push(p);
    else out.push([p]);
  }
  return out;
}

/** Oś co 20 uderzeń, przy dużej rozpiętości co 40. */
export function heartScale(points: HeartPoint[]): { lo: number; hi: number; step: number } {
  const values = points.map((p) => p.bpm);
  const [min, max] = [Math.min(...values), Math.max(...values)];
  const step = max - min > 100 ? 40 : 20;
  const lo = Math.floor(min / step) * step;
  return { lo, hi: Math.max(Math.ceil(max / step) * step, lo + step), step };
}

/** Ostatni dzień z tętnem, żeby karta nie otwierała się na pustym wykresie. */
export function lastHeartDay(days: VitalsDay[]): string | null {
  return days.filter((d) => d.heart_avg != null).at(-1)?.date ?? null;
}

const UNITS: Record<string, string> = { "count/min": "/min", count: "", "%": "%" };

/** Ostatnia próbka w tabeli „Dane z Apple Health”: „78,3 kg”, „64/min”, „Głęboki”. */
export function sampleText(row: HealthTypeSummary): string {
  if (row.last_value == null) return row.last_label ?? "–";
  const value = row.last_value.toLocaleString("pl-PL", { maximumFractionDigits: 1 });
  const unit = row.unit ?? "";
  return `${value}${UNITS[unit] ?? ` ${unit}`}`.trim();
}
