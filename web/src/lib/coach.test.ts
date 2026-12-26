import { describe, expect, it } from "vitest";
import type { Coach, CoachFact } from "./api";
import { coachLine, periodLabel, splitFacts } from "./coach";
import { COACH_SETTINGS_KEY, coachQueryKey, mutationKeys, queryClient } from "./offline";

const fact = (key: string, kind: CoachFact["kind"]): CoachFact => ({
  key,
  area: "diet",
  kind,
  text: key,
  health: false,
});

describe("coach", () => {
  it("ostrzeżenia są osobno, kolejność zostaje", () => {
    const { check, rest } = splitFacts([
      fact("a", "info"),
      fact("b", "warn"),
      fact("c", "good"),
      fact("d", "warn"),
    ]);
    expect(check.map((f) => f.key)).toEqual(["b", "d"]);
    expect(rest.map((f) => f.key)).toEqual(["a", "c"]);
  });

  it("skrót na „Dziś”: komentarz, potem ostrzeżenie, potem liczba faktów, potem zachęta", () => {
    const note = { headline: "Dobry tydzień", observations: [], next_steps: [], created_at: "", stale: false };
    const facts = [fact("a", "info"), fact("b", "warn"), fact("c", "warn")];
    expect(coachLine({ note, facts })).toEqual({ text: "Dobry tydzień", more: null });
    expect(coachLine({ note: { ...note, stale: true }, facts }).more).toContain("Dane zmieniły się");
    expect(coachLine({ note: null, facts })).toEqual({ text: "b", more: "Do sprawdzenia w tym tygodniu: 2" });
    expect(coachLine({ note: null, facts: facts.slice(0, 2) })).toEqual({ text: "b", more: null });
    expect(coachLine({ note: null, facts: facts.slice(0, 1) })).toEqual({
      text: "Nic do sprawdzenia.",
      more: "Fakty z ostatnich 7 dni: 1",
    });
    expect(coachLine({ note: null, facts: [] }).text).toContain("Zapisz posiłki albo trening");
  });

  it("tydzień obejmuje 7 dni, także na przełomie miesiąca i roku", () => {
    expect(periodLabel("2026-11-28")).toBe("22.11–28.11");
    expect(periodLabel("2027-01-03")).toBe("28.12–3.01");
  });

  it("zgoda działa z kolejki offline i od razu zmienia wszystkie widoki", async () => {
    const defaults = queryClient.getMutationDefaults(mutationKeys.coachSettings);
    expect(defaults.mutationFn).toBeTypeOf("function");
    const key = coachQueryKey("week", "2026-11-28");
    const data: Coach = {
      scope: "week",
      date: "2026-11-28",
      facts: [],
      note: null,
      share_health: false,
    };
    queryClient.setQueryData(key, data);
    queryClient.setQueryData(COACH_SETTINGS_KEY, { share_health: false });
    const onMutate = defaults.onMutate as unknown as (v: { share_health: boolean }) => Promise<void>;
    await onMutate({ share_health: true });
    expect(queryClient.getQueryData<Coach>(key)?.share_health).toBe(true);
    expect(queryClient.getQueryData(COACH_SETTINGS_KEY)).toEqual({ share_health: true });
    queryClient.clear();
  });
});
