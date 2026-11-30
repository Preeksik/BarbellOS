import { describe, expect, it } from "vitest";
import type { Coach, CoachFact } from "./api";
import { periodLabel, splitFacts } from "./coach";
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
