/**
 * Siatka kafelków w Zdrowiu (krok 2 przebudowy układu, 26.12.2026): który dzień pokazuje kafelek,
 * który panel jest otwarty i kształt mini-wykresów. Liczby przychodzą policzone z serwera.
 */
import type { HealthSteps, HeartPoint, Vitals } from "./api";
import { heartSegments } from "./heart";

export const TILES = ["heart", "steps", "spo2", "energy"] as const;
export type TileKey = (typeof TILES)[number];

/** Najnowszy dzień z pomiarem (dni idą od najstarszego). */
export function lastWith<T>(days: T[] | undefined, has: (day: T) => boolean): T | null {
  return days?.filter(has).at(-1) ?? null;
}

/** Dzień, z którego kafelek bierze liczbę; `null` to brak danych z ostatniego tygodnia. */
export function tileDays(vitals: Vitals | undefined, steps: HealthSteps | undefined) {
  return {
    heart: lastWith(vitals?.days, (d) => d.heart_avg != null),
    steps: lastWith(steps?.days, (d) => d.steps != null),
    spo2: lastWith(vitals?.days, (d) => d.spo2_avg != null),
    energy: lastWith(vitals?.days, (d) => d.energy_kcal != null),
  };
}

/** `undefined`: nic jeszcze nie wybrano; `null`: panel zwinięty ponownym stuknięciem. */
export type Picked = TileKey | null | undefined;

/** Otwarty panel. Bez wyboru jest to pierwszy kafelek, który ma dane. */
export function openTile(picked: Picked, days: Record<TileKey, unknown>): TileKey | null {
  return picked === undefined ? (TILES.find((key) => days[key] != null) ?? null) : picked;
}

/** Stuknięcie: otwiera panel kafelka zamiast poprzedniego, a otwarty zwija. */
export function pressTile(open: TileKey | null, pressed: TileKey): TileKey | null {
  return open === pressed ? null : pressed;
}

/** Wysokości słupków od 0 do 1 względem największej wartości; brak danych zostaje brakiem. */
export function barHeights(values: (number | null)[]): (number | null)[] {
  const top = Math.max(0, ...values.map((v) => v ?? 0));
  return values.map((v) => (v == null ? null : top > 0 ? v / top : 0));
}

/** Początek podziałki saturacji: niżej pasek i tak zaczyna się od krawędzi. */
export const SPO2_FROM = 80;

/** Odcinek od najniższej do średniej na podziałce 80–100%, w procentach szerokości paska. */
export function spo2Span(low: number | null, avg: number): { left: number; width: number } {
  const at = (v: number) => (Math.min(Math.max(v, SPO2_FROM), 100) - SPO2_FROM) * (100 / (100 - SPO2_FROM));
  const left = at(low ?? avg);
  return { left, width: at(avg) - left };
}

/** Mini-wykres doby na polu 100×30: krótkie luki są połączone, linię dzieli tylko zdjęta opaska. */
export function sparkLines(points: HeartPoint[]): string[] {
  if (points.length === 0) return [];
  const values = points.map((p) => p.bpm);
  const [lo, hi] = [Math.min(...values), Math.max(...values)];
  const x = (minute: number) => Math.round((minute / 1440) * 1000) / 10;
  const y = (bpm: number) => Math.round((27 - (24 * (bpm - lo)) / Math.max(hi - lo, 1)) * 10) / 10;
  return heartSegments(points)
    .filter((s) => s.length > 1)
    .map((s) => s.map((p) => `${x(p.minute)},${y(p.bpm)}`).join(" "));
}

/** Zdanie zamiast danych, których telefon jeszcze nie ma; `null`, gdy dane przyszły. */
export function waitText(query: {
  data: unknown;
  error: Error | null;
  fetchStatus: "fetching" | "paused" | "idle";
}): string | null {
  if (query.data !== undefined) return null;
  if (query.error) return query.error.message;
  return query.fetchStatus === "paused" ? "Dane wczytają się po powrocie sieci." : "Wczytywanie…";
}
