import { useIsMutating, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { AI_USAGE_KEY, planAiLocked } from "../../../lib/aiLimits";
import {
  type BuilderAnswers,
  type BuilderCatalog,
  type BuilderCommitResult,
  type BuilderPreview,
  type PlanReview,
  type ProfileResponse,
  type Session,
  api,
} from "../../../lib/api";
import {
  type BuilderMode,
  type ManualDraft,
  aiPayload,
  defaultAnswers,
  manualPayload,
  newManualDraft,
  previewSource,
  reviewPayload,
  toPayload,
} from "../../../lib/builder";
import { toIsoDay } from "../../../lib/diary";
import {
  ONLINE_MUTATION,
  PLAN_WRITES_FILTER,
  PROFILE_QUERY_KEY,
  SESSION_KEY,
  resetAfterPlanChange,
} from "../../../lib/offline";
import { BuilderStart } from "./BuilderStart";
import { ManualBuilder } from "./ManualBuilder";
import { PlanPreview } from "./PlanPreview";
import { PlanWizard } from "./PlanWizard";

type Stage = "start" | "wizard" | "manual" | "preview";
type PreviewRequest = { answers: BuilderAnswers; mode: BuilderMode; feedback?: string; previous?: BuilderPreview };

const CATALOG_KEY = ["training-builder-catalog"];
const DAY_MS = 24 * 60 * 60 * 1000;

/** Podgląd planu: gotowy (bez AI) albo szkic z AI sprawdzony i rozwinięty przez serwer. */
function fetchPreview({ answers, mode, feedback, previous }: PreviewRequest): Promise<BuilderPreview> {
  if (mode === "ai") {
    return api.post<BuilderPreview>("/api/training/builder/ai/preview", aiPayload(answers, feedback, previous?.plan));
  }
  return api.post<BuilderPreview>("/api/training/builder/preset/preview", toPayload(answers));
}

/**
 * Nowy plan treningowy (etap 7, kroki 2–4): wybór metody, kwestionariusz albo plan własny
 * i podgląd planu gotowego, z AI albo własnego. Etapy są stanem komponentu, nie adresem (zasada 11). Plan liczy serwer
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
  const [mode, setMode] = useState<BuilderMode>("preset");
  const [step, setStep] = useState(1);
  const [answers, setAnswers] = useState<BuilderAnswers | null>(null);
  const [fromProfile, setFromProfile] = useState(false);
  const [name, setName] = useState("");
  // Pokazany podgląd trzymany osobno: przy „Popraw plan” zostaje na ekranie do nowej wersji.
  const [shown, setShown] = useState<BuilderPreview | null>(null);
  const [feedback, setFeedback] = useState("");
  // Plan własny zostaje w stanie po „Wróć do edycji” i po zamknięciu podglądu.
  const [draft, setDraft] = useState<ManualDraft | null>(null);
  const pending = useIsMutating(PLAN_WRITES_FILTER);

  // Plan z AI i ocena AI są w planie Pro. To tylko podpowiedź na ekranie: limit pilnuje serwer.
  const session = useQuery({ queryKey: SESSION_KEY, queryFn: () => api.get<Session>("/api/auth/me") });
  const aiLocked = planAiLocked(session.data?.user?.tier);

  const profile = useQuery({
    queryKey: PROFILE_QUERY_KEY,
    queryFn: () => api.get<ProfileResponse>("/api/profile"),
  });
  // Bez Profilu (brak sieci, błąd, nie wypełniony) kreator startuje z domyślnymi odpowiedziami.
  const profileSettled = profile.data !== undefined || profile.isError || profile.fetchStatus === "paused";

  // Katalog zmienia się tylko z nową wersją aplikacji; z pamięci podręcznej działa też bez sieci.
  const catalog = useQuery({
    queryKey: CATALOG_KEY,
    queryFn: () => api.get<BuilderCatalog>("/api/training/builder/catalog"),
    enabled: stage === "manual",
    staleTime: DAY_MS,
  });

  useEffect(() => {
    if (stage !== "wizard" || answers || !profileSettled) return;
    const start = defaultAnswers(toIsoDay(new Date()), profile.data?.profile ?? null);
    setAnswers(start.answers);
    setFromProfile(start.fromProfile);
  }, [stage, answers, profileSettled, profile.data]);

  // Nowy krok, etap albo poprawiona wersja planu zaczyna się od góry ekranu.
  useEffect(() => {
    rootRef.current?.closest("main")?.scrollTo({ top: 0 });
  }, [stage, step, shown]);

  const show = (data: BuilderPreview) => {
    setShown(data);
    setName(data.summary.name);
    setFeedback("");
    setStage("preview");
  };
  // Wywołanie modelu kosztuje także bez zapisu: licznik w Profilu odświeża się po każdym.
  const countAiCall = (request: PreviewRequest) => {
    if (request.mode === "ai") void queryClient.invalidateQueries({ queryKey: AI_USAGE_KEY });
  };

  // Bez sieci podgląd i zapis od razu kończą się błędem zamiast czekać w tle: zapis planu
  // wysłany później, po powrocie zasięgu, zmieniłby aktywny plan bez wiedzy użytkownika.
  // Bez ponowień: błąd modelu ponowiony przez klienta to kolejne płatne wywołanie AI.
  const preview = useMutation<BuilderPreview, Error, PreviewRequest>({
    ...ONLINE_MUTATION,
    mutationFn: fetchPreview,
    onSuccess: show,
    onSettled: (_data, _error, request) => countAiCall(request),
  });
  const refine = useMutation<BuilderPreview, Error, PreviewRequest>({
    ...ONLINE_MUTATION,
    mutationFn: fetchPreview,
    onSuccess: show,
    onSettled: (_data, _error, request) => countAiCall(request),
  });

  const manualPreview = useMutation<BuilderPreview, Error, ManualDraft>({
    ...ONLINE_MUTATION,
    mutationFn: (plan) => api.post<BuilderPreview>("/api/training/builder/manual/preview", manualPayload(plan)),
    onSuccess: show,
  });
  // Ocena dotyczy pokazanej wersji: znika po powrocie do edycji (`review.reset()`).
  const review = useMutation<PlanReview, Error, { preview: BuilderPreview; plan: ManualDraft }>({
    ...ONLINE_MUTATION,
    mutationFn: ({ preview, plan }) =>
      api.post<PlanReview>("/api/training/builder/manual/review", reviewPayload(preview.plan, plan)),
    onSettled: () => void queryClient.invalidateQueries({ queryKey: AI_USAGE_KEY }),
  });

  const commit = useMutation<BuilderCommitResult, Error, BuilderPreview>({
    ...ONLINE_MUTATION,
    mutationFn: (data) =>
      api.post<BuilderCommitResult>("/api/training/builder/commit", {
        plan: data.plan,
        source: previewSource(data.plan),
        activate: true,
        custom_name: name.trim() || null,
      }),
    // Jak przy imporcie: najpierw widok wraca do sesji, potem jeden reset pamięci.
    onSuccess: async () => {
      onDone();
      await Promise.all([
        resetAfterPlanChange(queryClient),
        queryClient.invalidateQueries({ queryKey: AI_USAGE_KEY }),
      ]);
    },
  });

  const open = (next: BuilderMode) => {
    setMode(next);
    preview.reset();
    setStage("wizard");
  };

  if (stage === "start") {
    return (
      <div ref={rootRef} className="builder">
        <BuilderStart
          first={first}
          aiLocked={aiLocked}
          onPreset={() => open("preset")}
          onAi={() => open("ai")}
          onManual={() => {
            setDraft((current) => current ?? newManualDraft(toIsoDay(new Date())));
            manualPreview.reset();
            setStage("manual");
          }}
          onClose={onClose}
          onImported={onDone}
        />
      </div>
    );
  }

  if (stage === "wizard") {
    return (
      <div ref={rootRef} className="builder">
        {answers ? (
          <PlanWizard
            mode={mode}
            aiLocked={aiLocked}
            step={step}
            answers={answers}
            fromProfile={fromProfile}
            busy={preview.isPending}
            error={preview.error?.message ?? null}
            onStep={(next) => {
              // Błąd poprzedniej próby (i „Ułóż z gotowych zamiast AI”) nie zostaje przy innym kroku.
              preview.reset();
              setStep(next);
            }}
            onChange={(patch) => setAnswers({ ...answers, ...patch })}
            onSubmit={() => preview.mutate({ answers, mode })}
            // Model nie odpowiada: te same odpowiedzi idą do gotowych planów, ankieta zostaje.
            onFallback={() => {
              setMode("preset");
              preview.mutate({ answers, mode: "preset" });
            }}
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

  if (stage === "manual" && draft) {
    return (
      <div ref={rootRef} className="builder">
        <ManualBuilder
          draft={draft}
          aiLocked={aiLocked}
          onChange={setDraft}
          catalog={catalog.data}
          catalogError={catalog.isError && !catalog.data ? "Nie udało się wczytać katalogu ćwiczeń. Sprawdź połączenie." : null}
          busy={manualPreview.isPending}
          error={manualPreview.error?.message ?? null}
          onSubmit={() => manualPreview.mutate(draft)}
          onClose={() => {
            manualPreview.reset();
            if (onClose) onClose();
            else setStage("start");
          }}
        />
      </div>
    );
  }

  const source = shown ? previewSource(shown.plan) : "preset";
  const isAi = source === "ai";
  return (
    <div ref={rootRef} className="builder">
      {shown && (
        <PlanPreview
          preview={shown}
          name={name}
          onName={setName}
          pending={pending}
          saving={commit.isPending}
          error={commit.error?.message ?? null}
          refine={
            isAi && answers
              ? {
                  value: feedback,
                  onChange: setFeedback,
                  busy: refine.isPending,
                  error: refine.error?.message ?? null,
                  onSubmit: () => refine.mutate({ answers, mode: "ai", feedback, previous: shown }),
                }
              : undefined
          }
          review={
            source === "manual" && draft
              ? {
                  locked: aiLocked,
                  data: review.data,
                  busy: review.isPending,
                  error: review.error?.message ?? null,
                  onSubmit: () => review.mutate({ preview: shown, plan: draft }),
                }
              : undefined
          }
          backLabel={source === "manual" ? "Wróć do edycji" : "Zmień odpowiedzi"}
          onBack={() => {
            commit.reset();
            refine.reset();
            review.reset();
            setStage(source === "manual" ? "manual" : "wizard");
          }}
          onSave={() => commit.mutate(shown)}
          onClose={onClose}
        />
      )}
    </div>
  );
}
