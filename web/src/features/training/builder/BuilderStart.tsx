import { PlanImport } from "../PlanImport";

/**
 * Wybór metody nowego planu: gotowe plany (działa), AI i własny plan (kolejne kroki etapu 7)
 * oraz import z pliku. Nieaktywne metody są opisane, ale nie da się ich stuknąć.
 */
export function BuilderStart({
  first,
  onPreset,
  onClose,
  onImported,
}: {
  first: boolean;
  onPreset: () => void;
  onClose?: () => void;
  onImported: () => void;
}) {
  return (
    <>
      <header className="bhead">
        <h2>{first ? "Ułóż pierwszy plan" : "Nowy plan"}</h2>
        {onClose && !first && (
          <button type="button" className="link bclose" onClick={onClose}>
            Zamknij
          </button>
        )}
      </header>
      <p className="muted blead">
        {first
          ? "Trening nie ma jeszcze planu. Wybierz, jak go ułożyć."
          : "Nowy plan stanie się aktywny. Poprzednie plany i ich dzienniki zostaną na liście."}
      </p>

      <div className="bmethods">
        <button type="button" className="bmethod bpreset" onClick={onPreset}>
          <svg className="bicon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
            <path d="M4 6h10M4 12h16M4 18h7" strokeLinecap="round" />
            <path d="M16 16.5l2 2 3.5-4" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          <span className="btext">
            <span className="btitle">Dopasuj z gotowych</span>
            <span className="bdesc">
              Cztery krótkie pytania o cel, tydzień i sprzęt. Plan z gotowych schematów, ułożony pod
              Twoje dni. Bez AI.
            </span>
          </span>
        </button>

        <div className="bmethod bai" aria-disabled="true">
          <svg className="bicon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
            <path d="M12 3l1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8z" strokeLinejoin="round" />
            <path d="M18 15l.9 2.1L21 18l-2.1.9L18 21l-.9-2.1L15 18l2.1-.9z" strokeLinejoin="round" />
          </svg>
          <span className="btext">
            <span className="btitle">
              Ułóż z AI <span className="bsoon">Wkrótce</span>
            </span>
            <span className="bdesc">Opiszesz plan własnymi słowami, a Coach ułoży go od zera.</span>
          </span>
        </div>

        <div className="bmethod bown" aria-disabled="true">
          <svg className="bicon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
            <path d="M4 20h4L19 9l-4-4L4 16z" strokeLinejoin="round" />
            <path d="M13.5 6.5l4 4" />
          </svg>
          <span className="btext">
            <span className="btitle">
              Ułożę sam <span className="bsoon">Wkrótce</span>
            </span>
            <span className="bdesc">Własne dni i ćwiczenia z katalogu.</span>
          </span>
        </div>
      </div>

      <PlanImport label="Wczytaj plan z pliku JSON" onImported={onImported} />
    </>
  );
}
