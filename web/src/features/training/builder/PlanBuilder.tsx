import { useIsMutating, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { type BuilderAnswers, type BuilderCommitResult, type BuilderPreview, type ProfileResponse, api } from "../../../lib/api";
import { defaultAnswers, toPayload } from "../../../lib/builder";
import { toIsoDay } from "../../../lib/diary";
import { PLAN_WRITES_FILTER, PROFILE_QUERY_KEY, resetAfterPlanChange } from "../../../lib/offline";
import { BuilderStart } from "./BuilderStart";
import { PlanPreview } from "./PlanPreview";
import { PlanWizard } from "./PlanWizard";

type Stage = "start" | "wizard" | "preview";

/**
 * Nowy plan treningowy (etap 7, krok 2): wybór metody, kwestionariusz i podgląd gotowego
 * planu. Etapy są stanem komponentu, nie adresem (zasada 11). Plan układa serwer bez AI
 * (`core/plan_builder.py`); podgląd i zapis wymagają sieci, więc nie idą przez kolejkę offline.
 */
export function PlanBuilder({
  first = false,
  onClose,
  onDone,
}: {
  /** Pusty Trening: kreator zamiast planu, bez przycisku „Zamknij” na starcie. */
  first?: boolean;
  onClose?: () => void;
  /** Po zapisaniu planu: Trening wraca do sesji nowego planu. */
  onDone: () => void;
}) {
  const queryClient = useQueryClient();
  const rootRef = useRef<HTMLDivElement>(null);
  const [stage, setStage] = useState<Stage>("start");
  const [step, setStep] = useState(1);
  const [answers, setAnswers] = useState<BuilderAnswers | null>(null);
  const [fromProfile, setFromProfile] = useState(false);
  const [name, setName] = useState("");
  const pending = useIsMutating(PLAN_WRITES_FILTER);

  const profile = useQuery({
    queryKey: PROFILE_QUERY_KEY,
    queryFn: () => api.get<ProfileResponse>("/api/profile"),
  });
  // Bez Profilu (brak sieci, błąd, nie wypełniony) kreator startuje z domyślnymi odpowiedziami.
  const profileSettled = profile.data !== undefined || profile.isError || profile.fetchStatus === "paused";

  useEffect(() => {
    if (stage !== "wizard" || answers || !profileSettled) return;
    const start = defaultAnswers(toIsoDay(new Date()), profile.data?.profile ?? null);
    setAnswers(start.answers);
    setFromProfile(start.fromProfile);
  }, [stage, answers, profileSettled, profile.data]);

  // Nowy krok albo etap zaczyna się od góry ekranu.
  useEffect(() => {
    rootRef.current?.closest("main")?.scrollTo({ top: 0 });
  }, [stage, step]);

  // Bez sieci podgląd i zapis od razu kończą się błędem zamiast czekać w tle: zapis planu
  // wysłany później, po powrocie zasięgu, zmieniłby aktywny plan bez wiedzy użytkownika.
  const preview = useMutation<BuilderPreview, Error, BuilderAnswers>({
    networkMode: "always",
    mutationFn: (a) => api.post<BuilderPreview>("/api/training/builder/preset/preview", toPayload(a)),
    onSuccess: (data) => {
      setName(data.summary.name);
      setStage("preview");
    },
  });

  const commit = useMutation<BuilderCommitResult, Error, BuilderPreview>({
    networkMode: "always",
    mutationFn: (data) =>
      api.post<BuilderCommitResult>("/api/training/builder/commit", {
        plan: data.plan,
        source: "preset",
        activate: true,
        custom_name: name.trim() || null,
      }),
    // Jak przy imporcie: najpierw widok wraca do sesji, potem jeden reset pamięci.
    onSuccess: async () => {
      onDone();
      await resetAfterPlanChange(queryClient);
    },
  });

  if (stage === "start") {
    return (
      <div ref={rootRef} className="builder">
        <BuilderStart first={first} onPreset={() => setStage("wizard")} onClose={onClose} onImported={onDone} />
      </div>
    );
  }

  if (stage === "wizard") {
    return (
      <div ref={rootRef} className="builder">
        {answers ? (
          <PlanWizard
            step={step}
            answers={answers}
            fromProfile={fromProfile}
            busy={preview.isPending}
            error={preview.error?.message ?? null}
            onStep={setStep}
            onChange={(patch) => setAnswers({ ...answers, ...patch })}
            onSubmit={() => preview.mutate(answers)}
            onClose={() => {
              preview.reset();
              // Pusty Trening nie ma dokąd wrócić: „Zamknij” prowadzi do wyboru metody.
              if (onClose) onClose();
              else setStage("start");
            }}
          />
        ) : (
          <p className="muted">Wczytuję dane z Profilu…</p>
        )}
      </div>
    );
  }

  return (
    <div ref={rootRef} className="builder">
      {preview.data && (
        <PlanPreview
          preview={preview.data}
          name={name}
          onName={setName}
          pending={pending}
          saving={commit.isPending}
          error={commit.error?.message ?? null}
          onBack={() => {
            commit.reset();
            setStage("wizard");
          }}
          onSave={() => preview.data && commit.mutate(preview.data)}
          onClose={onClose}
        />
      )}
    </div>
  );
}
