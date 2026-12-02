import { describe, expect, it } from "vitest";
import type { Profile } from "./api";
import { stepsText, usedValues } from "./steps";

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
