import type { Ref } from "react";
import { TIER_LABEL } from "../../lib/aiLimits";
import type { Session } from "../../lib/api";
import { type ProfileSection, TAB_TITLE, type TabId } from "../../lib/nav";
import { type Pill, datePill, leftPill, recoveryPill } from "../../lib/shell";
import { useToday } from "../../lib/useToday";
import { NavIcon } from "./NavIcon";
import { useShellData } from "./useShellData";

/** Nagłówek po zalogowaniu: menu, tytuł sekcji ze stanem i Profil z planem konta. */
export function TopBar({
  tab,
  day,
  menuOpen,
  unsent,
  session,
  menuButton,
  onMenu,
  onProfile,
}: {
  tab: TabId;
  /** Dzień oglądany w Diecie: jego dotyczą kalorie w nagłówku. */
  day: string;
  menuOpen: boolean;
  unsent: number;
  session: Session;
  menuButton: Ref<HTMLButtonElement>;
  onMenu: () => void;
  /** Plan konta prowadzi do „Konto i AI”, a bez logowania ikona do „Sylwetki”. */
  onProfile: (section: ProfileSection) => void;
}) {
  const today = useToday();
  const data = useShellData({ today, day, load: false });
  const pills: Partial<Record<TabId, Pill | null>> = {
    today: datePill(today),
    training: data.season?.plan_name ? { text: data.season.plan_name } : null,
    diet: leftPill(data.diary, data.targets),
    health: recoveryPill(data.recovery),
  };
  // Znacznik „niewysłane” jest ważniejszy, a na wąskim ekranie oba się nie mieszczą.
  const pill = unsent > 0 ? null : pills[tab];
  const user = session.auth_required === false ? null : session.user;
  return (
    <header className="topbar" inert={menuOpen}>
      <button
        ref={menuButton}
        type="button"
        className="shell-menu"
        aria-label="Menu"
        aria-expanded={menuOpen}
        onClick={onMenu}
      >
        <NavIcon name="menu" />
      </button>
      <h1>{TAB_TITLE[tab]}</h1>
      {pill && (
        <span className={pill.tone ? `shell-pill ${pill.tone}` : "shell-pill"}>
          {pill.tone && <i aria-hidden="true" />}
          <span>{pill.text}</span>
        </span>
      )}
      <div className="topbar-end">
        {unsent > 0 && <span className="badge">niewysłane: {unsent}</span>}
        <button
          type="button"
          className={tab === "profile" ? "shell-profile active" : "shell-profile"}
          aria-label="Profil"
          aria-current={tab === "profile" ? "page" : undefined}
          onClick={() => onProfile(user ? "account" : "body")}
        >
          {user ? (
            <span className={user.tier === "pro" ? "shell-tier pro" : "shell-tier"}>
              {TIER_LABEL[user.tier]}
            </span>
          ) : (
            <span className="shell-avatar">
              <NavIcon name="profile" />
            </span>
          )}
        </button>
      </div>
    </header>
  );
}
