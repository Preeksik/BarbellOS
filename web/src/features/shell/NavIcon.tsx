import type { ReactNode } from "react";
import type { TabId } from "../../lib/nav";

const ICONS: Record<TabId | "menu" | "close", ReactNode> = {
  // Wschodzące słońce nad horyzontem.
  today: (
    <>
      <path d="M3 18h18" />
      <path d="M7 18a5 5 0 0 1 10 0" />
      <path d="M12 6v3M5.6 10.6l2 2M18.4 10.6l-2 2" />
    </>
  ),
  diet: (
    <>
      <path d="M7 3v8a2 2 0 0 0 2 2v8" />
      <path d="M11 3v8a2 2 0 0 1-2 2" />
      <path d="M17 21V3c-2 1-3 4-3 8h3" />
    </>
  ),
  // Sztanga z boku: gryf i talerze (etap 4).
  training: <path d="M6 7v10M3 10v4M18 7v10M21 10v4M6 12h12" />,
  // Trzy lampki sędziowskie (etap 5).
  coach: (
    <>
      <circle cx="5" cy="12" r="3" />
      <circle cx="12" cy="12" r="3" />
      <circle cx="19" cy="12" r="3" />
    </>
  ),
  health: <path d="M3 12h4l2-5 4 10 2-5h6" />,
  profile: (
    <>
      <circle cx="12" cy="8" r="4" />
      <path d="M4 20c1.5-4 4.5-6 8-6s6.5 2 8 6" />
    </>
  ),
  menu: <path d="M4 7h16M4 12h16M4 17h16" />,
  close: <path d="M6 6l12 12M18 6L6 18" />,
};

/** Ikona obrysowa 24×24; kolor bierze z tekstu przycisku. */
export function NavIcon({ name }: { name: keyof typeof ICONS }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {ICONS[name]}
    </svg>
  );
}
