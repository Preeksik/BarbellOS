import { useState } from "react";
import { BandBento } from "./BandBento";
import { RecoveryCard } from "./RecoveryCard";
import { SyncStrip } from "./SyncStrip";
import { WeightView } from "./WeightView";

export type HealthSection = "band" | "weight";

const SECTIONS: [HealthSection, string][] = [
  ["band", "Opaska i regeneracja"],
  ["weight", "Waga i start"],
];

/**
 * Zdrowie (krok 2 przebudowy układu, 26.12.2026): dwa widoki zamiast sześciu kart pod sobą.
 * `initialSection` pozwala otworzyć od razu wagę, np. z „Dziś”. Widok jest stanem, nie adresem.
 */
export function HealthPage({ initialSection = "band" }: { initialSection?: HealthSection }) {
  const [section, setSection] = useState(initialSection);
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
              onChange={() => setSection(id)}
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
