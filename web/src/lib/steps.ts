/** Kroki i pomiary w profilu (02.12.2026): tylko wyświetlanie, liczy serwer. */
import type { Profile, ProfileMeasured } from "./api";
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
