import type { HealthSection } from "../../lib/nav";
import { BandBento } from "./BandBento";
import { RecoveryCard } from "./RecoveryCard";
import { SyncStrip } from "./SyncStrip";
import { WeightView } from "./WeightView";

const SECTIONS: [HealthSection, string][] = [
  ["band", "Opaska i regeneracja"],
  ["weight", "Waga i start"],
];

/**
 * Zdrowie (krok 2 przebudowy układu, 26.12.2026): dwa widoki zamiast sześciu kart pod sobą.
 * Widok trzyma nawigacja (`lib/nav.ts`), bo „Dziś” otwiera od razu opaskę albo wagę.
 */
export function HealthPage({
  section,
  onSection,
}: {
  section: HealthSection;
  onSection: (section: HealthSection) => void;
}) {
  return (
    <>
      <fieldset className="segmented hlth-switch">
        <legend className="visually-hidden">Widok</legend>
        {SECTIONS.map(([id, label]) => (
          <label key={id} className={section === id ? "active" : ""}>
            <input
              type="radio"
              name="health-section"
              checked={section === id}
              onChange={() => onSection(id)}
            />
            {label}
          </label>
        ))}
      </fieldset>
      {section === "band" ? (
        <>
          <SyncStrip />
          <RecoveryCard />
          <BandBento />
        </>
      ) : (
        <WeightView />
      )}
    </>
  );
}
