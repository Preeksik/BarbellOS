/**
 * Nawigacja (krok 1 przebudowy układu, 26.12.2026). Sekcja, dodawanie jedzenia i otwarte menu
 * są stanem, a nie adresem URL: iOS potrafi ponownie pytać o zgodę na kamerę po zmianie adresu
 * wewnątrz zainstalowanej aplikacji (dokumentacja 3.3, zasada 11).
 */
import type { MealSlot } from "./api";

export type TabId = "today" | "training" | "diet" | "health" | "coach" | "profile";

/** Tytuł sekcji w nagłówku. */
export const TAB_TITLE: Record<TabId, string> = {
  today: "Dziś",
  training: "Trening",
  diet: "Dieta",
  health: "Zdrowie",
  coach: "Coach",
  profile: "Profil",
};

/** Ekrany używane codziennie: pływająca kapsuła na dole. Reszta jest w menu bocznym. */
export const DOCK_TABS = ["today", "training", "diet"] as const satisfies readonly TabId[];

/** Widok w Zdrowiu: „Opaska i regeneracja” albo „Waga i start”. */
export type HealthSection = "band" | "weight";

/** Widok w Profilu: „Sylwetka”, „Aplikacja” albo „Konto i AI”. */
export type ProfileSection = "body" | "app" | "account";

export interface Nav {
  tab: TabId;
  /** Posiłek, do którego dodajemy (ekran w „Diecie”), albo `null`: lista posiłków. */
  adding: MealSlot | null;
  menu: boolean;
  /** Widoki sekcji są tutaj, a nie w ekranach: wejście z „Dziś” albo z nagłówka wybiera widok
   * także wtedy, gdy ten ekran jest już otwarty na innym. */
  health: HealthSection;
  profile: ProfileSection;
}

export type NavAction =
  | { type: "open"; tab: TabId; health?: HealthSection; profile?: ProfileSection }
  | { type: "health"; section: HealthSection }
  | { type: "profile"; section: ProfileSection }
  | { type: "add"; slot: MealSlot | null }
  | { type: "menu"; open: boolean };

export const START_NAV: Nav = {
  tab: "today",
  adding: null,
  menu: false,
  health: "band",
  profile: "body",
};

export function navReducer(nav: Nav, action: NavAction): Nav {
  switch (action.type) {
    // Wybór sekcji zamyka menu, a „Dieta” w trakcie dodawania wraca do listy posiłków.
    // Bez wskazanego widoku Zdrowie i Profil zaczynają się od pierwszego.
    case "open":
      return {
        ...START_NAV,
        tab: action.tab,
        health: action.health ?? START_NAV.health,
        profile: action.profile ?? START_NAV.profile,
      };
    case "health":
      return { ...nav, health: action.section };
    case "profile":
      return { ...nav, profile: action.section };
    case "add":
      return { ...nav, adding: action.slot };
    case "menu":
      return { ...nav, menu: action.open };
  }
}

/** Od lewej krawędzi zaczyna się gest otwarcia menu. Karty zaczynają się dalej (20 px). */
export const EDGE_PX = 20;
const SWIPE_PX = 50;

/** Gest poziomy, wyraźnie dłuższy niż pionowy, żeby nie mylił się z przewijaniem. */
export function swipe(dx: number, dy: number): "left" | "right" | null {
  if (Math.abs(dx) < SWIPE_PX || Math.abs(dx) < 1.5 * Math.abs(dy)) return null;
  return dx < 0 ? "left" : "right";
}
