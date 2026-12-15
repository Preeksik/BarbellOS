import { useIsMutating, useMutation, useQueryClient } from "@tanstack/react-query";
import { type ChangeEvent, useState } from "react";
import { type TrainingImportResult, api } from "../../lib/api";
import { ONLINE_MUTATION, PLAN_WRITES_FILTER, resetAfterPlanChange } from "../../lib/offline";

/** Komunikat, gdy w kolejce offline czekają zapisy do aktywnego planu. */
export const PLAN_WRITES_WAITING =
  "Czekają niewysłane zapisy treningu albo analizy wideo. Plan zmienisz po ich wysłaniu: trafiają do aktywnego planu.";

/**
 * Wgranie planu z pliku JSON: sam plan albo plan z dziennikiem ze starego pliku HTML
 * (`{ plan, settings, logs }`). Wymaga sieci; sesje z pliku zastępują te same w bazie.
 * Wgrany plan staje się aktywny (etap 7), więc import czeka, aż kolejka zapisów planu
 * dotrze na serwer, a po nim odświeżają się zakładki czytające aktywny plan.
 */
export function PlanImport({
  first = false,
  inline = false,
  label = "Wczytaj plan z pliku",
  onImported,
}: {
  first?: boolean;
  /** W Profilu: bez własnej karty i od razu otwarte. */
  inline?: boolean;
  /** Tekst linku, gdy import jest zwinięty. */
  label?: string;
  /** Po udanym imporcie: np. powrót Treningu do sesji i zamknięcie listy planów. */
  onImported?: () => void;
}) {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(first || inline);
  const pending = useIsMutating(PLAN_WRITES_FILTER);
  const upload = useMutation<TrainingImportResult, Error, File>({
    ...ONLINE_MUTATION,
    mutationFn: async (file) => {
      let parsed: unknown;
      try {
        parsed = JSON.parse(await file.text());
      } catch {
        throw new Error("To nie jest plik JSON z planem.");
      }
      const body =
        parsed && typeof parsed === "object" && "plan" in parsed ? parsed : { plan: parsed };
      return api.put<TrainingImportResult>("/api/training/plan", body);
    },
    // Najpierw widok wraca do sesji (wybór tygodnia ze starego planu znika), potem jeden
    // reset pamięci. Odwrotnie Trening przez chwilę pytałby o tydzień, którego nie ma.
    onSuccess: async () => {
      onImported?.();
      await resetAfterPlanChange(queryClient);
    },
  });

  function pick(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (file) upload.mutate(file);
  }

  if (!open) {
    return (
      <button type="button" className="link" onClick={() => setOpen(true)}>
        {label}
      </button>
    );
  }
  const Wrapper = inline ? "div" : "section";
  return (
    <Wrapper className={inline ? "planimport" : "card"}>
      {!inline && <h2>{first ? "Wgraj plan treningowy" : "Wczytaj plan z pliku"}</h2>}
      <p className="muted">
        Plik JSON z planem albo z planem i dziennikiem ze starego pliku. Sesje z pliku zastąpią
        te same sesje w aplikacji, pozostałe zostaną.
      </p>
      <label className={upload.isPending || pending > 0 ? "file busy" : "file"} aria-disabled={pending > 0}>
        {upload.isPending ? "Wgrywam…" : "Wybierz plik"}
        <input
          type="file"
          accept="application/json,.json"
          disabled={upload.isPending || pending > 0}
          onChange={pick}
        />
      </label>
      {pending > 0 && <p className="muted">{PLAN_WRITES_WAITING}</p>}
      {upload.error && <p className="error">{upload.error.message}</p>}
      {upload.data && (
        <p className="status ok">
          Wgrano „{upload.data.plan_name}": {upload.data.weeks} tygodni, {upload.data.sessions} sesji,
          z dziennika {upload.data.imported_sessions}.
          {upload.data.skipped.length > 0 && ` Pominięte: ${upload.data.skipped.join(", ")}.`}
        </p>
      )}
    </Wrapper>
  );
}
