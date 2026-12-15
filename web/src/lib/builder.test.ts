import { describe, expect, it } from "vitest";

import type { Profile } from "./api";
import type { GeneralPlan } from "./api";
import {
  FEEDBACK_MAX,
  aiPayload,
  canRefine,
  defaultAnswers,
  notesHint,
  previewSource,
  submitLabel,
  moveStep,
  nearestMinutes,
  nextMonday,
  setsShare,
  stepError,
  toggled,
  toPayload,
  weekdayLabel,
} from "./builder";

const PROFILE: Profile = {
  sex: "male",
  birth_date: "1995-01-01",
  height_cm: 180,
  weight_kg: 80,
  lifestyle: "mixed",
  steps_per_day: 8000,
  strength_sessions_week: 4,
  strength_minutes: 70,
  cardio_minutes_week: 0,
  goal: "lose",
  pace_kg_week: 0.5,
  protein_g_per_kg: null,
};

describe("nextMonday", () => {
  it("zostawia poniedziałek, inne dni przesuwa na najbliższy poniedziałek", () => {
    expect(nextMonday("2026-12-14")).toBe("2026-12-14"); // poniedziałek
    expect(nextMonday("2026-12-15")).toBe("2026-12-21");
    expect(nextMonday("2026-12-20")).toBe("2026-12-21"); // niedziela
    expect(nextMonday("2026-12-31")).toBe("2027-01-04");
  });
});

describe("nearestMinutes", () => {
  it("wybiera najbliższą długość sesji, przy remisie krótszą", () => {
    expect(nearestMinutes(70)).toBe(75);
    expect(nearestMinutes(52)).toBe(45);
    expect(nearestMinutes(10)).toBe(30);
    expect(nearestMinutes(200)).toBe(90);
    expect(nearestMinutes(67.5)).toBe(60);
  });
});

describe("defaultAnswers", () => {
  it("bez Profilu daje rozsądne wartości i start w najbliższy poniedziałek", () => {
    const { answers, fromProfile } = defaultAnswers("2026-12-15", null);
    expect(fromProfile).toBe(false);
    expect(answers).toMatchObject({
      goal: "hypertrophy",
      experience: "intermediate",
      days_per_week: 3,
      session_minutes: 60,
      equipment: "full_gym",
      other_sport: "none",
      other_sport_sessions: 0,
      priority: "balanced",
      weeks: 8,
      start_date: "2026-12-21",
      injuries: [],
    });
  });

  it("podpowiada cel, liczbę i długość treningów z Profilu", () => {
    const { answers, fromProfile } = defaultAnswers("2026-12-14", PROFILE);
    expect(fromProfile).toBe(true);
    expect(answers.goal).toBe("fat_loss");
    expect(answers.days_per_week).toBe(4);
    expect(answers.session_minutes).toBe(75);
    expect(answers.other_sport).toBe("none");
    expect(defaultAnswers("2026-12-14", { ...PROFILE, goal: "gain" }).answers.goal).toBe("hypertrophy");
    expect(defaultAnswers("2026-12-14", { ...PROFILE, goal: "maintain" }).answers.goal).toBe("general_fitness");
  });

  it("przycina liczbę treningów do 2–6, a zero zostawia domyślne", () => {
    expect(defaultAnswers("2026-12-14", { ...PROFILE, strength_sessions_week: 7 }).answers.days_per_week).toBe(6);
    expect(defaultAnswers("2026-12-14", { ...PROFILE, strength_sessions_week: 1 }).answers.days_per_week).toBe(2);
    const zero = defaultAnswers("2026-12-14", { ...PROFILE, strength_sessions_week: 0, strength_minutes: 0 });
    expect(zero.answers.days_per_week).toBe(3);
    expect(zero.answers.session_minutes).toBe(60);
  });

  it("cardio z Profilu zamienia na sport wytrzymałościowy z liczbą sesji", () => {
    const some = defaultAnswers("2026-12-14", { ...PROFILE, cardio_minutes_week: 150 }).answers;
    expect(some.other_sport).toBe("endurance");
    expect(some.other_sport_sessions).toBe(3);
    expect(defaultAnswers("2026-12-14", { ...PROFILE, cardio_minutes_week: 10 }).answers.other_sport_sessions).toBe(1);
    expect(defaultAnswers("2026-12-14", { ...PROFILE, cardio_minutes_week: 900 }).answers.other_sport_sessions).toBe(7);
  });
});

describe("toggled", () => {
  it("dodaje i usuwa wartość, lista zostaje posortowana", () => {
    expect(toggled([4, 0], 2)).toEqual([0, 2, 4]);
    expect(toggled([0, 2, 4], 2)).toEqual([0, 4]);
    expect(toggled(["knees"], "elbows_wrists")).toEqual(["elbows_wrists", "knees"]);
  });
});

describe("toPayload", () => {
  const base = defaultAnswers("2026-12-14", null).answers;

  it("puste listy dni wysyła jako null, dni sortuje bez powtórzeń", () => {
    expect(toPayload({ ...base, preferred_weekdays: [] }).preferred_weekdays).toBeNull();
    expect(toPayload({ ...base, preferred_weekdays: [4, 0, 2, 0] }).preferred_weekdays).toEqual([0, 2, 4]);
  });

  it("bez innego sportu zeruje sesje i dni sportu", () => {
    const payload = toPayload({ ...base, other_sport: "none", other_sport_sessions: 3, other_sport_weekdays: [1] });
    expect(payload.other_sport_sessions).toBe(0);
    expect(payload.other_sport_weekdays).toBeNull();
    const sport = toPayload({ ...base, other_sport: "combat", other_sport_sessions: 2, other_sport_weekdays: [3, 1] });
    expect(sport.other_sport_sessions).toBe(2);
    expect(sport.other_sport_weekdays).toEqual([1, 3]);
  });

  it("przycina uwagi, puste wysyła jako null", () => {
    expect(toPayload({ ...base, notes: "   " }).notes).toBeNull();
    expect(toPayload({ ...base, notes: " bez martwego " }).notes).toBe("bez martwego");
  });

  it("nie zmienia odpowiedzi wejściowych", () => {
    const answers = { ...base, preferred_weekdays: [4, 0] };
    toPayload(answers);
    expect(answers.preferred_weekdays).toEqual([4, 0]);
  });
});

describe("stepError i moveStep", () => {
  const base = defaultAnswers("2026-12-14", null).answers;

  it("w kroku 2 wymaga tylu dni tygodnia, ile treningów, albo żadnego", () => {
    expect(stepError(2, base)).toBeNull();
    expect(stepError(2, { ...base, preferred_weekdays: [0, 2] })).toMatch(/Zaznacz 3 dni/);
    expect(stepError(2, { ...base, preferred_weekdays: [0, 2, 4] })).toBeNull();
  });

  it("w kroku 2 wymaga liczby sesji innego sportu", () => {
    expect(stepError(2, { ...base, other_sport: "endurance", other_sport_sessions: 0 })).toMatch(/ile razy/);
    expect(stepError(2, { ...base, other_sport: "endurance", other_sport_sessions: 2 })).toBeNull();
  });

  it("w kroku 4 wymaga daty startu, kroki 1 i 3 zawsze przechodzą", () => {
    expect(stepError(4, { ...base, start_date: "" })).toMatch(/datę startu/);
    expect(stepError(4, base)).toBeNull();
    expect(stepError(1, base)).toBeNull();
    expect(stepError(3, base)).toBeNull();
  });

  it("kroki zostają w zakresie 1–4", () => {
    expect(moveStep(1, -1)).toBe(1);
    expect(moveStep(2, 1)).toBe(3);
    expect(moveStep(4, 1)).toBe(4);
  });
});

describe("podgląd planu", () => {
  it("podpisuje dni planu dniem tygodnia od daty startu", () => {
    expect(weekdayLabel("2026-12-21", 0)).toBe("Pn");
    expect(weekdayLabel("2026-12-21", 2)).toBe("Śr");
    expect(weekdayLabel("2026-12-21", 6)).toBe("Nd");
    expect(weekdayLabel("2026-12-23", 3)).toBe("So"); // start w środę
  });

  it("liczy szerokość paska serii względem największej partii", () => {
    expect(setsShare(12, 12)).toBe(1);
    expect(setsShare(6, 12)).toBe(0.5);
    expect(setsShare(0, 12)).toBe(0);
    expect(setsShare(1, 100)).toBe(0.04);
    expect(setsShare(3, 0)).toBe(0);
  });
});

describe("plan z AI (krok 3)", () => {
  const base = defaultAnswers("2026-12-14", null).answers;
  const plan = (source?: string) =>
    ({ meta: { name: "P", mode: "general", start_date: "2026-12-14", source }, weeks: [] }) as GeneralPlan;

  it("wysyła odpowiedzi jak gotowiec, a poprzedni plan tylko z prośbą o poprawkę", () => {
    const first = aiPayload({ ...base, notes: "  lubię wiosłowanie " });
    expect(first.notes).toBe("lubię wiosłowanie");
    expect(first.feedback).toBeNull();
    expect(first.previous_plan).toBeNull();
    const refine = aiPayload(base, "  mniej nóg ", plan("ai"));
    expect(refine.feedback).toBe("mniej nóg");
    expect(refine.previous_plan?.meta.source).toBe("ai");
    expect(aiPayload(base, "   ", plan("ai")).previous_plan).toBeNull();
    expect(aiPayload(base, "x".repeat(FEEDBACK_MAX + 50)).feedback).toHaveLength(FEEDBACK_MAX);
  });

  it("źródło zapisu bierze z planu w podglądzie", () => {
    expect(previewSource(plan("ai"))).toBe("ai");
    expect(previewSource(plan("preset"))).toBe("preset");
    expect(previewSource(plan())).toBe("preset");
  });

  it("poprawka wymaga kilku znaków i mieści się w limicie", () => {
    expect(canRefine("  ")).toBe(false);
    expect(canRefine("ok")).toBe(false);
    expect(canRefine("mniej nóg")).toBe(true);
    expect(canRefine("x".repeat(FEEDBACK_MAX + 1))).toBe(false);
  });

  it("teksty przycisku i podpowiedzi zależą od trybu", () => {
    expect(submitLabel("ai", false)).toBe("Ułóż plan z AI");
    expect(submitLabel("ai", true)).toBe("AI układa plan…");
    expect(submitLabel("preset", false)).toBe("Pokaż plan");
    expect(submitLabel("preset", true)).toBe("Układam plan…");
    expect(notesHint("ai")).toMatch(/AI weźmie te uwagi pod uwagę/);
    expect(notesHint("preset")).toMatch(/nie czytają uwag/);
  });
});
