import type { MacroKey, Per100 } from "../../lib/api";

// Kolejność jak talerze na sztandze i jak paski na górze Diety: B, W, T.
const PLATES: { key: MacroKey; letter: string; name: string }[] = [
  { key: "protein_g", letter: "B", name: "białko" },
  { key: "carbs_g", letter: "W", name: "węglowodany" },
  { key: "fat_g", letter: "T", name: "tłuszcz" },
];

/** Gramy bez jednostki, najwyżej jedno miejsce po przecinku; brak danych jako kreska. */
function grams(value: number | null | undefined): string {
  if (value == null) return "–";
  return value.toLocaleString("pl-PL", { maximumFractionDigits: 1 });
}

/**
 * B, W, T wpisu albo dania pod nazwą (08.12.2026): litera w kolorze talerza, liczba w gramach.
 * Czytnik ekranu dostaje pełne nazwy zamiast liter.
 */
export function EntryMacros({ values }: { values: Per100 }) {
  return (
    <span className="entrymacros">
      {PLATES.map(({ key, letter, name }) => (
        <span key={key} className={key}>
          <span aria-hidden="true">{letter} </span>
          <span className="visually-hidden">{name} </span>
          {grams(values[key])}
          <span className="visually-hidden"> g</span>
        </span>
      ))}
    </span>
  );
}
