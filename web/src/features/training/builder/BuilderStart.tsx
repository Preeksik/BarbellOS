import { PlanImport } from "../PlanImport";

const AI_ICON = (
  <svg className="bicon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
    <path d="M12 3l1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8z" strokeLinejoin="round" />
    <path d="M18 15l.9 2.1L21 18l-2.1.9L18 21l-.9-2.1L15 18l2.1-.9z" strokeLinejoin="round" />
  </svg>
);

/**
 * Wybór metody nowego planu: gotowe plany, plan z AI, plan własny i import z pliku.
 */
export function BuilderStart({
  first,
  aiLocked = false,
  onPreset,
  onAi,
  onManual,
  onClose,
  onImported,
}: {
  first: boolean;
  /** Konto Free: karta AI zostaje jako informacja, bez przejścia do kwestionariusza. */
  aiLocked?: boolean;
  onPreset: () => void;
  onAi: () => void;
  onManual: () => void;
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

        {aiLocked ? (
          <div className="bmethod bai blocked">
            {AI_ICON}
            <span className="btext">
              <span className="btitle">
                Ułóż z AI <span className="tierbadge pro">Pro</span>
              </span>
              <span className="bdesc">
                Układanie planu przez AI jest dostępne w planie Pro. „Dopasuj z gotowych” zada te same pytania
                i ułoży plan bez AI.
              </span>
            </span>
          </div>
        ) : (
          <button type="button" className="bmethod bai" onClick={onAi}>
            {AI_ICON}
            <span className="btext">
              <span className="btitle">Ułóż z AI</span>
              <span className="bdesc">
                Te same pytania i uwagi własnymi słowami. AI ułoży tydzień z ćwiczeń pasujących do
                sprzętu i ograniczeń, a aplikacja sprawdzi serie i czas.
              </span>
            </span>
          </button>
        )}

        <button type="button" className="bmethod bown" onClick={onManual}>
          <svg className="bicon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
            <path d="M4 20h4L19 9l-4-4L4 16z" strokeLinejoin="round" />
            <path d="M13.5 6.5l4 4" />
          </svg>
          <span className="btext">
            <span className="btitle">Ułożę sam</span>
            <span className="bdesc">
              Własne dni i ćwiczenia z katalogu albo spoza niego. Aplikacja policzy czas i serie
              na partię i powie, co poprawić. {aiLocked ? "Ocena AI w planie Pro." : "Ocena AI tylko na życzenie."}
            </span>
          </span>
        </button>
      </div>

      <PlanImport label="Wczytaj plan z pliku JSON" onImported={onImported} />
    </>
  );
}
