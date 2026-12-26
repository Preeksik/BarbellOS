/** Regeneracja (06.12.2026): tylko wyświetlanie, stan liczy serwer (`core/recovery.py`). */
import type { HealthRecovery, RecoveryState } from "./api";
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

/** Poświata karty w kolorze stanu; bez oceny (zbieranie, brak pomiarów) nie ma koloru. */
export const RECOVERY_TONE: Partial<Record<RecoveryState, string>> = {
  green: "tone-green",
  yellow: "tone-yellow",
  red: "tone-red",
};

/** Plakietka przy stanie: „2/3 w normie” z ocenionych pomiarów albo postęp zbierania nocy. */
export function recoveryBadge(data: HealthRecovery): string | null {
  if (data.state === "collecting") return `${data.collected} / ${data.needed} nocy`;
  // Pomiar bez „zwykle” nie jest jeszcze porównywany, więc się nie liczy.
  const judged = data.signals.filter((s) => s.today != null && s.usual != null);
  if (data.state === "no_data" || judged.length === 0) return null;
  return `${judged.filter((s) => !s.flagged).length}/${judged.length} w normie`;
}

type Signal = HealthRecovery["signals"][number];

const SIGNALS: [Signal["key"], string][] = [
  ["sleep", "Sen"],
  ["hrv", "HRV"],
  ["resting_hr", "Tętno"],
];

/** Zawsze trzy kafelki w tej samej kolejności, także gdy któregoś pomiaru jeszcze nie było. */
export function signalTiles(signals: Signal[]) {
  return SIGNALS.map(([key, label]) => {
    const s = signals.find((x) => x.key === key);
    return { key, label, today: s?.today ?? null, usual: s?.usual ?? null, flagged: s?.flagged ?? false };
  });
}
