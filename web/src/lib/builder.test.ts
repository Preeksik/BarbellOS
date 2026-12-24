import { describe, expect, it } from "vitest";

import type { CatalogExercise, Profile } from "./api";
import type { GeneralPlan } from "./api";
import {
  FEEDBACK_MAX,
  MANUAL_MAX_DAYS,
  MANUAL_MAX_EXERCISES,
  type ManualDraft,
  VERDICTS,
  addDay,
  addExercise,
  customExercise,
  filterCatalog,
  filterGroups,
  foldText,
  freeWeekday,
  fromCatalog,
  manualError,
  manualPayload,
  moveExercise,
  moved,
  newManualDraft,
  removeDay,
  removeExercise,
  reviewPayload,
  sameExercise,
  updateExercise,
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
    expect(notesHint("preset", true)).toContain("plan z AI (Pro)");
  });
});

const cat = (key: string, name: string, muscle_group: string, muscle_label: string): CatalogExercise => ({
  key,
  name,
  muscle_group,
  muscle_label,
  pattern: "isolation",
  equipment: "full_gym",
  increment_kg: 2.5,
  is_compound: false,
  cue: "",
});

const CATALOG = [
  cat("bench_press", "Wyciskanie sztangi leżąc", "chest", "Klatka"),
  cat("barbell_row", "Wiosłowanie sztangą w opadzie", "back", "Plecy"),
  cat("db_row", "Wiosłowanie hantlą jednorącz", "back", "Plecy"),
  cat("standing_calf_raise", "Wspięcia na palce stojąc na maszynie", "calves", "Łydki"),
];
const GROUPS = [
  { id: "chest", label: "Klatka" },
  { id: "back", label: "Plecy" },
  { id: "calves", label: "Łydki" },
  { id: "biceps", label: "Biceps" },
  { id: "other", label: "Inne" },
];

function filled(): ManualDraft {
  let draft = newManualDraft("2026-12-17"); // czwartek
  draft = addExercise(draft, draft.days[0].id, fromCatalog(CATALOG[0]));
  draft = addExercise(draft, draft.days[0].id, fromCatalog(CATALOG[1]));
  draft = addExercise(draft, draft.days[1].id, customExercise("  Wiosło   z gumą ", GROUPS[1]));
  return draft;
}

describe("plan własny (krok 4)", () => {
  it("wyszukuje w katalogu bez polskich znaków i po partii", () => {
    expect(foldText("  Łydki   ŻÓŁTE ")).toBe("lydki zolte");
    expect(filterCatalog(CATALOG, "wioslowanie", null).map((e) => e.key)).toEqual(["barbell_row", "db_row"]);
    expect(filterCatalog(CATALOG, "hantla wiosł", null).map((e) => e.key)).toEqual(["db_row"]);
    expect(filterCatalog(CATALOG, "lydki", null).map((e) => e.key)).toEqual(["standing_calf_raise"]);
    expect(filterCatalog(CATALOG, "", "chest").map((e) => e.key)).toEqual(["bench_press"]);
    expect(filterCatalog(CATALOG, "wiosl", "chest")).toEqual([]);
    expect(filterGroups({ exercises: CATALOG, groups: GROUPS }).map((g) => g.id)).toEqual(["chest", "back", "calves"]);
  });

  it("nowy plan ma dwa dni (Pn i Cz) i start w najbliższy poniedziałek", () => {
    const draft = newManualDraft("2026-12-17");
    expect(draft.start_date).toBe("2026-12-21");
    expect(draft.days.map((d) => [d.title, d.weekday])).toEqual([
      ["Dzień 1", 0],
      ["Dzień 2", 3],
    ]);
    expect(manualError(draft)).toBe("„Dzień 1” nie ma ćwiczeń.");
  });

  it("dodaje dni w wolne dni tygodnia, najwyżej sześć, i nie usuwa ostatniego", () => {
    expect(freeWeekday([0, 3])).toBe(5); // So: dwa dni od Cz i od Pn (przez Nd)
    expect(freeWeekday([])).toBe(0);
    expect(freeWeekday([0, 1, 2, 3, 4, 5, 6])).toBeNull();
    let draft = newManualDraft("2026-12-17");
    for (let i = 0; i < 10; i += 1) draft = addDay(draft);
    expect(draft.days).toHaveLength(MANUAL_MAX_DAYS);
    expect(new Set(draft.days.map((d) => d.weekday)).size).toBe(MANUAL_MAX_DAYS);
    expect(draft.days[2].title).toBe("Dzień 3");
    let one = newManualDraft("2026-12-17");
    one = removeDay(one, one.days[1].id);
    expect(removeDay(one, one.days[0].id).days).toHaveLength(1);
  });

  it("zmienia kolejność ćwiczeń przyciskami i nie wychodzi poza listę", () => {
    expect(moved(["a", "b", "c"], 2, -1)).toEqual(["a", "c", "b"]);
    expect(moved(["a", "b", "c"], 0, 1)).toEqual(["b", "a", "c"]);
    expect(moved(["a", "b", "c"], 0, -1)).toEqual(["a", "b", "c"]);
    expect(moved(["a", "b", "c"], 2, 1)).toEqual(["a", "b", "c"]);
    const draft = filled();
    const day = draft.days[0];
    const after = moveExercise(draft, day.id, 1, -1);
    expect(after.days[0].exercises.map((e) => e.exercise_key)).toEqual(["barbell_row", "bench_press"]);
    expect(draft.days[0].exercises[0].exercise_key).toBe("bench_press"); // bez mutacji
  });

  it("nie dodaje tego samego ćwiczenia dwa razy ani ponad limit dnia", () => {
    let draft = filled();
    const dayId = draft.days[0].id;
    draft = addExercise(draft, dayId, fromCatalog(CATALOG[0]));
    expect(draft.days[0].exercises).toHaveLength(2);
    draft = addExercise(draft, draft.days[1].id, customExercise("wiosło z GUMĄ", GROUPS[1]));
    expect(draft.days[1].exercises).toHaveLength(1);
    // Własne ćwiczenie o nazwie z katalogu to to samo ćwiczenie (serwer i tak by je odrzucił).
    draft = addExercise(draft, dayId, customExercise(" wyciskanie SZTANGI leżąc ", GROUPS[4]));
    expect(draft.days[0].exercises).toHaveLength(2);
    expect(sameExercise(fromCatalog(CATALOG[0]), { exercise_key: null, name: "Wyciskanie sztangi lezac" })).toBe(true);
    expect(sameExercise(fromCatalog(CATALOG[0]), fromCatalog(CATALOG[1]))).toBe(false);
    for (let i = 0; i < 20; i += 1) draft = addExercise(draft, dayId, customExercise(`Ćwiczenie ${i}`, GROUPS[4]));
    expect(draft.days[0].exercises).toHaveLength(MANUAL_MAX_EXERCISES);
  });

  it("waliduje braki, które blokują podgląd", () => {
    const draft = filled();
    expect(manualError(draft)).toBeNull();
    const [first] = draft.days[0].exercises;
    const sets = (value: string) => updateExercise(draft, draft.days[0].id, first.id, { sets: value });
    expect(manualError(sets(""))).toBe("„Wyciskanie sztangi leżąc”: liczba serii od 1 do 10.");
    expect(manualError(sets("11"))).toMatch(/od 1 do 10/);
    expect(manualError(sets("2.5"))).toMatch(/od 1 do 10/);
    expect(manualError(updateExercise(draft, draft.days[0].id, first.id, { reps: " " }))).toMatch(/wpisz powtórzenia/);
    const sameDay = { ...draft, days: draft.days.map((d) => ({ ...d, weekday: 2 })) };
    expect(manualError(sameDay)).toBe("Dwa dni treningowe mają ten sam dzień tygodnia.");
    const empty = removeExercise(draft, draft.days[1].id, draft.days[1].exercises[0].id);
    expect(manualError({ ...empty, days: empty.days.map((d, i) => (i === 1 ? { ...d, title: "Nogi" } : d)) })).toBe(
      "„Nogi” nie ma ćwiczeń.",
    );
  });

  it("wysyła plan w kształcie, jakiego oczekuje serwer", () => {
    const draft = { ...filled(), name: "  Mój plan  " };
    const withRpe = updateExercise(draft, draft.days[0].id, draft.days[0].exercises[1].id, { rpe: " ", sets: "4" });
    const payload = manualPayload({ ...withRpe, days: withRpe.days.map((d, i) => (i === 1 ? { ...d, title: " " } : d)) });
    expect(payload.name).toBe("Mój plan");
    expect(payload.days[0].exercises).toEqual([
      { exercise_key: "bench_press", name: null, muscle_group: null, sets: 3, reps: "8-10", rpe: "8" },
      { exercise_key: "barbell_row", name: null, muscle_group: null, sets: 4, reps: "8-10", rpe: null },
    ]);
    expect(payload.days[1]).toEqual({
      title: "Dzień 2",
      weekday: 3,
      exercises: [{ exercise_key: null, name: "Wiosło z gumą", muscle_group: "back", sets: 3, reps: "8-10", rpe: "8" }],
    });
  });

  it("prośba o ocenę AI: plan z podglądu, cel, staż i przycięte uwagi", () => {
    const plan = { meta: { name: "x", mode: "general", start_date: "2026-12-21", source: "manual" }, weeks: [] } as GeneralPlan;
    expect(previewSource(plan)).toBe("manual");
    expect(reviewPayload(plan, { goal: "strength", experience: "beginner", notes: "  " })).toEqual({
      plan,
      goal: "strength",
      experience: "beginner",
      notes: null,
    });
    expect(reviewPayload(plan, { goal: "strength", experience: "beginner", notes: "x".repeat(600) }).notes).toHaveLength(500);
    expect(Object.keys(VERDICTS)).toEqual(["solid", "needs_tweaks", "risky"]);
  });
});
