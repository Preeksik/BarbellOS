import { useMemo, useState } from "react";
import type { BuilderCatalog } from "../../../lib/api";
import {
  type DraftExercise,
  MANUAL_MAX_EXERCISES,
  customExercise,
  filterCatalog,
  filterGroups,
  fromCatalog,
  sameExercise,
} from "../../../lib/builder";

/**
 * Wybór ćwiczeń do dnia planu własnego (etap 7, krok 4): wyszukiwarka bez polskich znaków,
 * pigułki partii i własne ćwiczenie spoza katalogu. Stuknięcie od razu dodaje ćwiczenie,
 * a wybór zostaje otwarty, żeby dodać kilka po kolei. Stan komponentu, adres się nie zmienia.
 */
export function ExercisePicker({
  catalog,
  dayTitle,
  inDay,
  onAdd,
  onDone,
}: {
  catalog: BuilderCatalog;
  dayTitle: string;
  /** Ćwiczenia już dodane do tego dnia: drugi raz się nie da. */
  inDay: DraftExercise[];
  onAdd: (exercise: DraftExercise) => void;
  onDone: () => void;
}) {
  const [query, setQuery] = useState("");
  const [group, setGroup] = useState<string | null>(null);
  const [customName, setCustomName] = useState("");
  const [customGroup, setCustomGroup] = useState("other");
  const pills = useMemo(() => filterGroups(catalog), [catalog]);
  const found = useMemo(() => filterCatalog(catalog.exercises, query, group), [catalog, query, group]);
  const full = inDay.length >= MANUAL_MAX_EXERCISES;
  const has = (exercise: Pick<DraftExercise, "exercise_key" | "name">) => inDay.some((e) => sameExercise(e, exercise));
  const custom = customName.trim();
  const customTaken = custom !== "" && has({ exercise_key: null, name: custom });

  const addCustom = () => {
    const chosen = catalog.groups.find((g) => g.id === customGroup) ?? { id: "other", label: "Inne" };
    onAdd(customExercise(custom, chosen));
    setCustomName("");
  };

  return (
    <>
      <header className="bhead">
        <h2 className="bstitle">Dodaj ćwiczenie</h2>
        <button type="button" className="link bclose" onClick={onDone}>
          Gotowe
        </button>
      </header>
      <p className="muted blead">
        Do dnia „{dayTitle}”: {inDay.length} z {MANUAL_MAX_EXERCISES} ćwiczeń.
      </p>

      <input
        type="search"
        className="msearch"
        placeholder="Szukaj, np. wiosłowanie"
        aria-label="Szukaj ćwiczenia"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
      />
      <div className="mfilters" role="group" aria-label="Partia mięśniowa">
        <button type="button" className="bchip" aria-pressed={group === null} onClick={() => setGroup(null)}>
          Wszystkie
        </button>
        {pills.map((g) => (
          <button
            key={g.id}
            type="button"
            className="bchip"
            aria-pressed={group === g.id}
            onClick={() => setGroup(group === g.id ? null : g.id)}
          >
            {g.label}
          </button>
        ))}
      </div>

      {full && <p className="bwarn mnote">Ten dzień ma już {MANUAL_MAX_EXERCISES} ćwiczeń.</p>}
      {found.length === 0 ? (
        <p className="muted mnote">Nic nie pasuje. Dodaj własne ćwiczenie niżej.</p>
      ) : (
        <ul className="mpick">
          {found.map((exercise) => {
            const added = has({ exercise_key: exercise.key, name: exercise.name });
            return (
              <li key={exercise.key}>
                <button
                  type="button"
                  className="mpickrow"
                  disabled={added || full}
                  onClick={() => onAdd(fromCatalog(exercise))}
                >
                  <span className="mpickname">{exercise.name}</span>
                  <span className="mpickmeta">{added ? "Dodane" : exercise.muscle_label}</span>
                </button>
              </li>
            );
          })}
        </ul>
      )}

      <section className="mcustom">
        <h3>Nie ma na liście? Dodaj własne ćwiczenie</h3>
        <label>
          <span className="bglabel">Nazwa</span>
          <input
            value={customName}
            maxLength={60}
            placeholder="Np. wiosłowanie z gumą"
            onChange={(e) => setCustomName(e.target.value)}
          />
        </label>
        <label>
          <span className="bglabel">Partia</span>
          <select value={customGroup} onChange={(e) => setCustomGroup(e.target.value)}>
            {catalog.groups.map((g) => (
              <option key={g.id} value={g.id}>
                {g.label}
              </option>
            ))}
          </select>
        </label>
        {customTaken && <p className="bwarn">To ćwiczenie już jest w tym dniu.</p>}
        <button type="button" className="madd" disabled={!custom || customTaken || full} onClick={addCustom}>
          Dodaj własne ćwiczenie
        </button>
      </section>
    </>
  );
}
