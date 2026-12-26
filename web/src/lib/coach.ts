/** Wyświetlanie Coacha (etap 5). Fakty i ich ocena przychodzą z serwera. */
import type { Coach, CoachArea, CoachFact, CoachKind } from "./api";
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

/** Skrót tygodnia na „Dziś”: komentarz, a bez niego pierwsza rzecz do sprawdzenia. */
export function coachLine({ note, facts }: Pick<Coach, "note" | "facts">): { text: string; more: string | null } {
  if (note?.headline) {
    return { text: note.headline, more: note.stale ? "Dane zmieniły się od tego komentarza." : null };
  }
  const { check } = splitFacts(facts);
  if (check.length > 0) {
    return { text: check[0].text, more: check.length > 1 ? `Do sprawdzenia w tym tygodniu: ${check.length}` : null };
  }
  if (facts.length > 0) {
    return { text: "Nic do sprawdzenia.", more: `Fakty z ostatnich 7 dni: ${facts.length}` };
  }
  return { text: "Zapisz posiłki albo trening, a tu pojawi się podsumowanie tygodnia.", more: null };
}
