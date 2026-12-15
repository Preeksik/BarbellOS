import { useIsMutating, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { type TrainingPlanSummary, api } from "../../lib/api";
import { ONLINE_MUTATION, PLAN_WRITES_FILTER, TRAINING_PLANS_KEY, resetAfterPlanChange } from "../../lib/offline";
import { planSummaryText } from "../../lib/training";
import { PLAN_WRITES_WAITING, PlanImport } from "./PlanImport";

/**
 * Pigułka z nazwą aktywnego planu u góry Treningu (etap 7): lista zapisanych planów,
 * przełączenie aktywnego i archiwum. Wymaga sieci (jak import planu), więc nie idzie
 * przez kolejkę offline. Dzienniki planów zostają w bazie przy każdej zmianie.
 */
export function PlanSwitcher({
  name,
  onSwitched,
  onNewPlan,
}: {
  name: string;
  onSwitched: () => void;
  /** „+ Nowy plan”: kreator (etap 7, krok 2). */
  onNewPlan: () => void;
}) {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const plans = useQuery({
    queryKey: TRAINING_PLANS_KEY,
    queryFn: () => api.get<{ plans: TrainingPlanSummary[] }>("/api/training/plans"),
    enabled: open,
  });
  // Wpisy treningu i analizy wideo w kolejce trafiają do aktywnego planu: zmiana planu
  // (przełączenie, archiwum, import) czeka, aż dotrą na serwer.
  const pending = useIsMutating(PLAN_WRITES_FILTER);
  // Wspólne zakończenie zmiany planu: lista się zamyka, Trening wraca do sesji, pamięć się
  // odświeża. Import sam robi reset, więc dostaje tylko pierwsze dwa kroki.
  const close = () => {
    setOpen(false);
    onSwitched();
  };
  const after = async () => {
    close();
    await resetAfterPlanChange(queryClient);
  };
  const activate = useMutation<void, Error, number>({
    ...ONLINE_MUTATION,
    mutationFn: (id) => api.put<void>(`/api/training/plans/${id}/activate`),
    onSuccess: after,
  });
  const archive = useMutation<void, Error, number>({
    ...ONLINE_MUTATION,
    mutationFn: (id) => api.delete(`/api/training/plans/${id}`),
    onSuccess: after,
  });
  const busy = activate.isPending || archive.isPending;
  const error = activate.error ?? archive.error;

  return (
    <div className="planswitch">
      <button
        type="button"
        className="planpill"
        aria-expanded={open}
        aria-controls="planlist"
        onClick={() => setOpen(!open)}
      >
        <span className="planpillname">{name}</span>
        <svg className="tchev" aria-hidden="true" viewBox="0 0 12 12" fill="none" stroke="currentColor" strokeWidth={2}>
          <path d="M3 4.5l3 3 3-3" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>
      {open && (
        <div id="planlist" className="planlist">
          {!plans.data ? (
            <p className={plans.error ? "error" : "muted"}>
              {plans.error?.message ??
                (plans.fetchStatus === "paused" ? "Brak połączenia: plany przełączysz z zasięgiem." : "Wczytuję plany…")}
            </p>
          ) : (
            <ul>
              {plans.data.plans.map((p) => (
                <li key={p.id} className={p.is_active ? "on" : ""}>
                  <button
                    type="button"
                    className="planrow"
                    aria-pressed={p.is_active}
                    disabled={busy || pending > 0 || p.is_active}
                    onClick={() => activate.mutate(p.id)}
                  >
                    <span className="planmark" aria-hidden="true" />
                    <span className="plantext">
                      <span className="plantitle">{p.name}</span>
                      <span className="planmeta">{planSummaryText(p)}</span>
                    </span>
                  </button>
                  <button
                    type="button"
                    className="link planarch"
                    disabled={busy || pending > 0}
                    aria-label={`Archiwizuj plan ${p.name}`}
                    onClick={() => {
                      if (window.confirm(`Schować plan „${p.name}”? Dziennik zostanie w bazie.`)) {
                        archive.mutate(p.id);
                      }
                    }}
                  >
                    Archiwizuj
                  </button>
                </li>
              ))}
            </ul>
          )}
          {pending > 0 && <p className="muted">{PLAN_WRITES_WAITING}</p>}
          {error && <p className="error">{error.message}</p>}
          <button
            type="button"
            className="plannew"
            disabled={busy || pending > 0}
            onClick={() => {
              setOpen(false);
              onNewPlan();
            }}
          >
            + Nowy plan
          </button>
          <PlanImport onImported={close} />
        </div>
      )}
    </div>
  );
}
