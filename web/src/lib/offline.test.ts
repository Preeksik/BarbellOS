import { describe, expect, it } from "vitest";
import type { TrainingWeek } from "./api";
import { GC_TIME_MS, type TrainingMoveInput, mutationKeys, queryClient, trainingWeekKey } from "./offline";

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
});
