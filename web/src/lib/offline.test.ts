import { QueryClient, QueryObserver } from "@tanstack/react-query";
import { describe, expect, it, vi } from "vitest";
import {
  ApiError,
  NetworkError,
  type TechniqueResult,
  type TrainingEquipment,
  type TrainingWeek,
} from "./api";
import {
  GC_TIME_MS,
  MEET_WEEK_KEY,
  ONLINE_MUTATION,
  TECHNIQUE_RESULTS_KEY,
  TRAINING_EQUIPMENT_KEY,
  UNSENT_FILTER,
  WEIGHT_KEY,
  isPlanWrite,
  pendingPlanWrites,
  resetAfterPlanChange,
  type TrainingMoveInput,
  mutationKeys,
  queryClient,
  trainingWeekKey,
} from "./offline";

const MAX_TIMER_MS = 2 ** 31 - 1; // największe opóźnienie, jakie przyjmuje setTimeout

describe("kolejka zapisów offline", () => {
  it("czas trzymania danych mieści się w liczniku przeglądarki", () => {
    // Większa wartość przepełnia licznik: dane znikają natychmiast zamiast po czasie.
    expect(GC_TIME_MS).toBeLessThanOrEqual(MAX_TIMER_MS);
    const defaults = queryClient.getDefaultOptions();
    expect(defaults.queries?.gcTime).toBeLessThanOrEqual(MAX_TIMER_MS);
    expect(defaults.mutations?.gcTime).toBeLessThanOrEqual(MAX_TIMER_MS);
  });

  it("każdy zapis z rejestru ma funkcję znaną po restarcie aplikacji", () => {
    for (const key of Object.values(mutationKeys)) {
      expect(queryClient.getMutationDefaults(key).mutationFn, key.join("/")).toBeTypeOf("function");
    }
  });

  it("przełożony trening widać od razu, także bez sieci", async () => {
    const week = {
      index: 1,
      sessions: [
        { key: "t02-D1", date: "2026-11-03", moved_from: null, pushed: false },
        { key: "t02-D2", date: "2026-11-04", moved_from: null, pushed: false },
      ],
    } as unknown as TrainingWeek;
    queryClient.setQueryData(trainingWeekKey(1), week);
    const preview = queryClient.getMutationDefaults(mutationKeys.trainingMove).onMutate as (
      input: TrainingMoveInput,
    ) => unknown;

    await preview({ week: 1, session: "t02-D1", date: "2026-11-04", planned: "2026-11-03" });
    let [d1, d2] = queryClient.getQueryData<TrainingWeek>(trainingWeekKey(1))!.sessions;
    expect([d1.date, d1.moved_from]).toEqual(["2026-11-04", "2026-11-03"]);
    expect(d2.date).toBe("2026-11-04"); // przesunięcie kolejnych liczy serwer

    // Data z planu cofa przełożenie.
    await preview({ week: 1, session: "t02-D1", date: "2026-11-03", planned: "2026-11-03" });
    [d1] = queryClient.getQueryData<TrainingWeek>(trainingWeekKey(1))!.sessions;
    expect([d1.date, d1.moved_from]).toEqual(["2026-11-03", null]);
    queryClient.removeQueries({ queryKey: trainingWeekKey(1) });
  });

  it("usunięta analiza wideo znika z historii od razu, także bez sieci", async () => {
    const results = [{ id: "a" }, { id: "b" }] as unknown as TechniqueResult[];
    queryClient.setQueryData(TECHNIQUE_RESULTS_KEY, results);
    const preview = queryClient.getMutationDefaults(mutationKeys.techniqueDelete).onMutate as (id: string) => unknown;

    await preview("a");
    const left = queryClient.getQueryData<TechniqueResult[]>(TECHNIQUE_RESULTS_KEY)!;
    expect(left.map((r) => r.id)).toEqual(["b"]);
    queryClient.removeQueries({ queryKey: TECHNIQUE_RESULTS_KEY });
  });

  it("wybór siłowni widać od razu, a talerze i zaciski zostają", async () => {
    const before: TrainingEquipment = {
      plates_25: false,
      collars: true,
      track_gym: false,
      has_plan: false,
    };
    queryClient.setQueryData(TRAINING_EQUIPMENT_KEY, before);
    const preview = queryClient.getMutationDefaults(mutationKeys.trainingEquipment).onMutate as (
      body: { track_gym: boolean },
    ) => unknown;

    await preview({ track_gym: true });
    expect(queryClient.getQueryData(TRAINING_EQUIPMENT_KEY)).toEqual({ ...before, track_gym: true });
    queryClient.removeQueries({ queryKey: TRAINING_EQUIPMENT_KEY });
  });
});

describe("zmiana aktywnego planu (etap 7)", () => {
  it("odświeża Trening i zakładki, które czytają aktywny plan", async () => {
    const client = new QueryClient();
    const keys = {
      week: ["training", "week", 8],
      season: ["training", "season", "2026-12-14"],
      coach: ["coach", "day", "2026-12-14"],
      weight: [...WEIGHT_KEY],
      meetWeek: [...MEET_WEEK_KEY],
      fluid: ["fluid-goal", "2026-12-14"],
      videos: [...TECHNIQUE_RESULTS_KEY, "squat"],
      diary: ["diary", "2026-12-14"],
    };
    for (const key of Object.values(keys)) client.setQueryData(key, { stary: "plan" });

    await resetAfterPlanChange(client);

    // Trening od nowa: tydzień 8 poprzedniego planu nie zostaje w pamięci.
    expect(client.getQueryData(keys.week)).toBeUndefined();
    expect(client.getQueryData(keys.season)).toBeUndefined();
    for (const name of ["coach", "weight", "meetWeek", "fluid", "videos"] as const) {
      expect(client.getQueryState(keys[name])?.isInvalidated, name).toBe(true);
    }
    // Dziennik jedzenia nie zależy od planu.
    expect(client.getQueryState(keys.diary)?.isInvalidated).toBe(false);
  });

  it("nie pobiera otwartego tygodnia pod indeksem z poprzedniego planu", async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const fetchWeek = vi.fn(async () => ({ stary: "plan" }));
    const observer = new QueryObserver(client, { queryKey: ["training", "week", 8], queryFn: fetchWeek });
    const stop = observer.subscribe(() => {});
    await vi.waitFor(() => expect(fetchWeek).toHaveBeenCalledTimes(1));

    await resetAfterPlanChange(client);

    // Tydzień 8 mógłby nie istnieć w nowym planie (404); pobierze się dopiero właściwy.
    expect(fetchWeek).toHaveBeenCalledTimes(1);
    expect(client.getQueryData(["training", "week", 8])).toBeUndefined();
    stop();
  });

  it("licznik niewysłanych liczy tylko zapisy kolejki, nie wywołania wymagające sieci", () => {
    const client = new QueryClient();
    const never = () => new Promise<void>(() => {});
    // Zapis z kolejki (z kluczem) i plan z AI / szkic posiłku (bez klucza), oba w toku.
    void client.getMutationCache().build(client, { mutationKey: mutationKeys.trainingEntry, mutationFn: never }).execute(undefined);
    void client.getMutationCache().build(client, { mutationFn: never }).execute(undefined);
    expect(client.getMutationCache().findAll({ status: "pending" })).toHaveLength(2);
    expect(client.getMutationCache().findAll(UNSENT_FILTER)).toHaveLength(1);
  });

  it.each([
    ["brak sieci", () => new NetworkError("offline")],
    ["błąd serwera 503", () => new ApiError(503, "Model AI jest teraz niedostępny.")],
    ["błąd modelu 502", () => new ApiError(502, "Model AI dał nieprawidłową odpowiedź.")],
  ])("akcja wymagająca sieci nie ponawia się (%s): błąd od razu na ekranie", async (_name, failure) => {
    // Te same domyślne opcje co w aplikacji: zapisy kolejki ponawiają się, akcje sieciowe nie.
    const client = new QueryClient({ defaultOptions: queryClient.getDefaultOptions() });
    const queued = client.getDefaultOptions().mutations?.retry as (count: number, error: unknown) => boolean;
    expect(queued(0, failure())).toBe(true);
    const call = vi.fn(() => Promise.reject(failure()));
    const mutation = client.getMutationCache().build(client, { ...ONLINE_MUTATION, mutationFn: call });
    await expect(mutation.execute(undefined)).rejects.toBeInstanceOf(Error);
    expect(call).toHaveBeenCalledTimes(1);
    expect(mutation.state.status).toBe("error");
  });

  it("zapisy treningu i analiz wideo blokują zmianę planu, inne nie", () => {
    expect(isPlanWrite(mutationKeys.trainingEntry)).toBe(true);
    expect(isPlanWrite(mutationKeys.trainingMove)).toBe(true);
    expect(isPlanWrite(mutationKeys.trainingEquipment)).toBe(true);
    expect(isPlanWrite(mutationKeys.techniquePut)).toBe(true);
    expect(isPlanWrite(mutationKeys.techniqueDelete)).toBe(true);
    expect(isPlanWrite(mutationKeys.coachSettings)).toBe(false);
    expect(isPlanWrite(undefined)).toBe(false);
  });

  it("liczy niewysłane zapisy do aktywnego planu", () => {
    const client = new QueryClient();
    const start = (mutationKey: readonly string[]) =>
      void client
        .getMutationCache()
        .build(client, { mutationKey, mutationFn: () => new Promise<void>(() => undefined) })
        .execute(undefined)
        .catch(() => undefined);
    expect(pendingPlanWrites(client)).toBe(0);
    start(["coach", "settings"]);
    expect(pendingPlanWrites(client)).toBe(0);
    start(mutationKeys.techniquePut);
    start(mutationKeys.trainingEntry);
    expect(pendingPlanWrites(client)).toBe(2);
  });
});
