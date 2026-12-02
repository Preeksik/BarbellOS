/** Kroki i pomiary w profilu (02.12.2026): tylko wyświetlanie, liczy serwer. */
import type { Plan, Profile, ProfileMeasured } from "./api";
import { formatDecimal } from "./number";

/** „7 512 kroków” (twarda spacja tysięcy, jak po polsku). */
export function stepsText(steps: number): string {
  return `${steps.toLocaleString("pl-PL")} ${steps === 1 ? "krok" : "kroków"}`;
}

/** Masa ciała i kroki, z których naprawdę liczy plan: z pomiarów, a bez nich wpisane. */
export function usedValues(profile: Profile, measured: ProfileMeasured | null | undefined) {
  const fromWeight = measured?.weight_kg != null;
  const fromSteps = measured?.steps_per_day != null;
  return {
    weight: `${formatDecimal(fromWeight ? measured!.weight_kg : profile.weight_kg)} kg${fromWeight ? " (trend z pomiarów)" : ""}`,
    steps: `${(fromSteps ? measured!.steps_per_day! : profile.steps_per_day).toLocaleString("pl-PL")} kroków${fromSteps ? " (Apple Zdrowie)" : ""}`,
  };
}

const MIN_DAYS = 14; // jak na serwerze (`core/energy.py`, adaptive_tdee)

/** Skąd plan wziął zapotrzebowanie: ze wzoru, z danych, czy z obu (liczy serwer). */
export function tdeeSource(plan: Plan, measured: ProfileMeasured | null | undefined): string | null {
  const kcal = (n: number) => Math.round(n).toLocaleString("pl-PL");
  if (!measured) return null;
  const share = measured.tdee_share ?? 0;
  if (share > 0 && measured.tdee_kcal != null && plan.formula_tdee != null) {
    const percent = Math.round(share * 100);
    return percent >= 100
      ? `Z Twojej wagi i dziennika: ${kcal(measured.tdee_kcal)} kcal (wzór dawał ${kcal(plan.formula_tdee)}).`
      : `Z Twojej wagi i dziennika ${kcal(measured.tdee_kcal)} kcal, ze wzoru ${kcal(plan.formula_tdee)}: plan bierze ${percent}% danych, a po 28 dniach same dane.`;
  }
  if (measured.tdee_kcal != null) return null; // dane są, ale odbiegają: mówi o tym ostrzeżenie
  const weight = measured.weight_days ?? 0;
  const food = measured.food_days ?? 0;
  return `Na razie ze wzoru. Z Twoich danych policzy się po ${MIN_DAYS} dniach ważenia i zapisywania jedzenia: w ostatnich 4 tygodniach jest ${weight} dni z wagą i ${food} z dziennikiem.`;
}
