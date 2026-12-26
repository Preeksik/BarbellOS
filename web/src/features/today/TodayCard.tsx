import type { ReactNode } from "react";

/** Kafelek w parze na górze „Dziś”: cały jest przyciskiem. */
export function TodayTile({
  title,
  tone,
  onOpen,
  children,
}: {
  title: string;
  tone?: string;
  onOpen: () => void;
  children: ReactNode;
}) {
  return (
    <button type="button" className={tone ? `today-tile ${tone}` : "today-tile"} onClick={onOpen}>
      <span className="today-head">
        {title}
        <Chevron />
      </span>
      {children}
    </button>
  );
}

/** Karta na całą szerokość: nagłówek jest przyciskiem, którego pole przykrywa kartę. */
export function TodayCard({
  title,
  side,
  kind,
  tone,
  onOpen,
  children,
}: {
  title: string;
  /** Pigułka po prawej stronie nagłówka, np. odliczanie do zawodów. */
  side?: string | null;
  kind: "training" | "food" | "coach";
  tone?: string;
  onOpen: () => void;
  children: ReactNode;
}) {
  return (
    <section className={`card today-card today-${kind}${tone ? ` ${tone}` : ""}`}>
      <button type="button" className="today-head today-tap" onClick={onOpen}>
        <span>{title}</span>
        {side && <span className="today-side">{side}</span>}
        <Chevron />
      </button>
      {children}
    </section>
  );
}

function Chevron() {
  return (
    <svg className="today-chev" aria-hidden="true" viewBox="0 0 24 24">
      <path d="M9 6l6 6-6 6" />
    </svg>
  );
}
