import { useSyncExternalStore } from "react";
import { toIsoDay } from "./diary";

const CHECK_MS = 60_000;

const currentDay = () => toIsoDay(new Date());

/** Woła `check` po powrocie do aplikacji i co minutę. Zwraca funkcję, która to kończy. */
export function watchDay(check: () => void): () => void {
  document.addEventListener("visibilitychange", check);
  window.addEventListener("pageshow", check);
  const timer = window.setInterval(check, CHECK_MS);
  return () => {
    document.removeEventListener("visibilitychange", check);
    window.removeEventListener("pageshow", check);
    window.clearInterval(timer);
  };
}

/**
 * Dzisiejszy dzień, który zmienia się po północy. Aplikacja zostawiona na noc w tle wraca
 * bez ponownego rysowania, więc bez tego poranna waga zapisałaby się pod wczorajszą datą.
 */
export function useToday(): string {
  return useSyncExternalStore(watchDay, currentDay, currentDay);
}
