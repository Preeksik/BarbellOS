/** Regeneracja (06.12.2026): tylko wyświetlanie, stan liczy serwer (`core/recovery.py`). */
import type { RecoveryState } from "./api";
import { formatDecimal } from "./number";

/** Krótka nazwa stanu nad zdaniem z serwera. */
export const STATE_LABELS: Record<RecoveryState, string> = {
  green: "W normie",
  yellow: "Uwaga",
  red: "Lżejszy dzień",
  no_data: "Brak pomiarów",
  collecting: "Zbieram dane",
};

/** „7 h 05 min”, brak to „–”. */
export function sleepText(minutes: number | null): string {
  if (minutes == null) return "–";
  const total = Math.round(minutes);
  return `${Math.floor(total / 60)} h ${String(total % 60).padStart(2, "0")} min`;
}

/** Liczba z serwera albo „–”. */
export function valueText(value: number | null, unit: string): string {
  return value == null ? "–" : `${formatDecimal(Math.round(value))}${unit}`;
}
