/** Wyświetlanie Coacha (etap 5). Fakty i ich ocena przychodzą z serwera. */
import type { CoachArea, CoachFact, CoachKind } from "./api";
import { shiftDay } from "./diary";

export const AREA_LABELS: Record<CoachArea, string> = {
  diet: "Dieta",
  training: "Trening",
  weight: "Masa ciała",
  health: "Zdrowie",
  link: "Razem",
};

export const KIND_LABELS: Record<CoachKind, string> = {
  good: "Dobrze",
  info: "Informacja",
  warn: "Do sprawdzenia",
};

/** Ostrzeżenia osobno i na górze; w obu grupach zostaje kolejność z serwera. */
export function splitFacts(facts: CoachFact[]): { check: CoachFact[]; rest: CoachFact[] } {
  return {
    check: facts.filter((f) => f.kind === "warn"),
    rest: facts.filter((f) => f.kind !== "warn"),
  };
}

function short(iso: string): string {
  const [, month, day] = iso.split("-");
  return `${Number(day)}.${month}`;
}

/** Siedem dni do `end` włącznie, np. „22.11–28.11”. */
export function periodLabel(end: string): string {
  return `${short(shiftDay(end, -6))}–${short(end)}`;
}
