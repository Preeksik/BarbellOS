import { DOCK_TABS, TAB_TITLE, type TabId } from "../../lib/nav";
import { NavIcon } from "./NavIcon";

/** Pływająca kapsuła z trzema codziennymi ekranami. Poza nimi żadna pozycja nie jest aktywna. */
export function Dock({ tab, inert, onOpen }: { tab: TabId; inert: boolean; onOpen: (tab: TabId) => void }) {
  return (
    <nav className="shell-dock" aria-label="Na co dzień" inert={inert}>
      {DOCK_TABS.map((id) => (
        <button
          key={id}
          type="button"
          className={id === tab ? "active" : undefined}
          aria-current={id === tab ? "page" : undefined}
          onClick={() => onOpen(id)}
        >
          <NavIcon name={id} />
          {TAB_TITLE[id]}
        </button>
      ))}
    </nav>
  );
}
