import { type TouchEvent, useEffect, useRef } from "react";
import { TIER_LABEL } from "../../lib/aiLimits";
import type { Session } from "../../lib/api";
import { type TabId, swipe } from "../../lib/nav";
import { type Pill, eatenPill, planLine, recoveryPill, syncText, weekPill } from "../../lib/shell";
import { SHORTCUT_URL } from "../../lib/shortcut";
import { useToday } from "../../lib/useToday";
import { kg } from "../../lib/weight";
import { NavIcon } from "./NavIcon";
import { useShellData } from "./useShellData";

/**
 * Menu boczne (26.12.2026): wszystkie sekcje ze stanem na dziś. Jest w drzewie także zamknięte
 * (`inert`, niewidoczne), żeby wysuwało się i chowało płynnie, ale dane pobiera dopiero otwarte.
 */
export function Sidebar({
  open,
  tab,
  session,
  onOpen,
  onClose,
}: {
  open: boolean;
  tab: TabId;
  session: Session;
  onOpen: (tab: TabId) => void;
  onClose: () => void;
}) {
  const today = useToday();
  const data = useShellData({ today, load: open });
  const panel = useRef<HTMLElement>(null);
  const touch = useRef<{ x: number; y: number } | null>(null);

  useEffect(() => {
    if (!open) return;
    panel.current?.focus({ preventScroll: true });
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  function onTouchEnd(e: TouchEvent) {
    const start = touch.current;
    touch.current = null;
    const end = e.changedTouches[0];
    if (start && swipe(end.clientX - start.x, end.clientY - start.y) === "left") onClose();
  }

  const item = (id: TabId, label: string, pill: Pill | null = null) => (
    <button
      type="button"
      className={id === tab ? `shell-item shell-to-${id} active` : `shell-item shell-to-${id}`}
      aria-current={id === tab ? "page" : undefined}
      onClick={() => onOpen(id)}
    >
      <NavIcon name={id} />
      <span className="shell-label">{label}</span>
      {pill && (
        <span className={pill.tone ? `shell-state ${pill.tone}` : "shell-state"}>
          {pill.tone && <i aria-hidden="true" />}
          {pill.text}
        </span>
      )}
    </button>
  );

  const user = session.user;
  const trend = data.weight?.trend_kg;
  return (
    <div className={open ? "shell-drawer shell-open" : "shell-drawer"} inert={!open}>
      <div className="shell-backdrop" onClick={onClose} />
      <aside
        ref={panel}
        className="shell-panel"
        role="dialog"
        aria-modal="true"
        aria-label="Menu"
        tabIndex={-1}
        onTouchStart={(e) => {
          const t = e.touches[0];
          touch.current = e.touches.length === 1 ? { x: t.clientX, y: t.clientY } : null;
        }}
        onTouchEnd={onTouchEnd}
      >
        <div className="shell-account">
          <div className="shell-brand">
            <strong>BarbellOS</strong>
            {user && (
              <span className={user.tier === "pro" ? "shell-tier pro" : "shell-tier"}>
                {TIER_LABEL[user.tier].toUpperCase()}
              </span>
            )}
            <button type="button" className="shell-close" aria-label="Zamknij menu" onClick={onClose}>
              <NavIcon name="close" />
            </button>
          </div>
          {user && (user.name ? <p className="shell-name">{user.name}</p> : <p>{user.email}</p>)}
          {data.season?.plan_name && <p>{planLine(data.season.plan_name)}</p>}
        </div>

        <nav className="shell-sections" aria-label="Sekcje">
          <h2>Codzienne</h2>
          {item("today", "Dziś")}
          {item("training", "Trening", weekPill(data.season))}
          {item("diet", "Dieta", eatenPill(data.diary, data.targets))}
          <h2>Analiza i ciało</h2>
          {item("health", "Zdrowie i opaska", recoveryPill(data.recovery))}
          {item("coach", "Coach AI")}
          <h2>System</h2>
          {item("profile", "Profil i ustawienia", trend != null ? { text: `${kg(trend)} kg` } : null)}
        </nav>

        <div className="shell-sync">
          <div>
            <strong>Apple Health</strong>
            <span>{syncText(data.health, today)}</span>
          </div>
          <a className="button" href={SHORTCUT_URL} aria-label="Uruchom skrót synchronizacji">
            ↻ Skrót
          </a>
        </div>
      </aside>
    </div>
  );
}
