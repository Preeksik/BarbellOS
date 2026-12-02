import { describe, expect, it } from "vitest";
import type { Plan, Profile } from "./api";
import { stepsText, tdeeSource, usedValues } from "./steps";

const PROFILE = { weight_kg: 80, steps_per_day: 5000 } as Profile;

describe("kroki i pomiary w profilu", () => {
  it("pokazuje to, z czego liczy plan", () => {
    const measured = { weight_kg: 76.4, steps_per_day: 8123, steps_days: 12 };
    expect(usedValues(PROFILE, measured)).toEqual({
      weight: "76,4 kg (trend z pomiarów)",
      steps: `${(8123).toLocaleString("pl-PL")} kroków (Apple Zdrowie)`,
    });
    const few = { weight_kg: null, steps_per_day: null, steps_days: 3 };
    expect(usedValues(PROFILE, few).weight).toBe("80 kg");
    expect(usedValues(PROFILE, null).steps).toBe(`${(5000).toLocaleString("pl-PL")} kroków`);
  });

  it("liczba kroków po polsku", () => {
    expect(stepsText(1)).toBe("1 krok");
  });
});

describe("skąd zapotrzebowanie w planie", () => {
  const plan = { tdee: 2650, formula_tdee: 2800 } as Plan;
  const base = { weight_kg: 76, steps_per_day: null, steps_days: 0, weight_days: 9, food_days: 12 };

  it("przed 14 dniami mówi, ile brakuje", () => {
    const text = tdeeSource(plan, { ...base, tdee_kcal: null, tdee_share: 0 });
    expect(text).toContain("9 dni z wagą i 12 z dziennikiem");
  });

  it("łączy dane ze wzorem, a po 28 dniach bierze same dane", () => {
    const part = tdeeSource(plan, { ...base, tdee_kcal: 2600, tdee_share: 0.75 });
    expect(part).toContain("plan bierze 75% danych");
    const full = tdeeSource(plan, { ...base, tdee_kcal: 2600, tdee_share: 1 });
    expect(full).toContain("wzór dawał");
  });

  it("bez pomiarów i przy odbiegających danych nic nie dopisuje", () => {
    expect(tdeeSource(plan, null)).toBeNull();
    expect(tdeeSource(plan, { ...base, tdee_kcal: 1500, tdee_share: 0 })).toBeNull();
  });
});
