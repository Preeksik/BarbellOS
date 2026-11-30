import { describe, expect, it } from "vitest";
import type { SupplementDay } from "./api";
import { mutationKeys, queryClient, supplementsQueryKey } from "./offline";
import {
  OTHER,
  againOn,
  likeYesterday,
  rowsFromItem,
  rowsFromLabel,
  shortMix,
  splitRows,
  toggled,
  unitsFor,
  withSupplement,
  withTaken,
  yesterdayGain,
} from "./supplements";

const item = (id: string, taken = false) => ({
  id,
  name: id,
  dose: null,
  taken,
  streak: 0,
  last7: [false, false, false, false, false, false, false],
  micros: [],
});

const DAY: SupplementDay = {
  date: "2026-11-23",
  supplements: [item("d3"), item("magnez", true), item("kreatyna")],
  taken_ids: ["magnez"],
  yesterday_ids: ["d3", "kreatyna"],
};

describe("suplementy", () => {
  it("stuknięcie dodaje albo usuwa, w kolejności listy", () => {
    expect(toggled(DAY, "kreatyna")).toEqual(["magnez", "kreatyna"]);
    expect(toggled(DAY, "magnez")).toEqual([]);
  });

  it("„To co wczoraj” dodaje wczorajsze i niczego nie odznacza", () => {
    expect(likeYesterday(DAY)).toEqual(["d3", "magnez", "kreatyna"]);
    expect(yesterdayGain(DAY)).toBe(2);
    expect(yesterdayGain(withTaken(DAY, ["d3", "magnez", "kreatyna"]))).toBe(0);
  });

  it("podgląd ustawia odhaczenia", () => {
    const next = withTaken(DAY, ["kreatyna", "d3"]);
    expect(next.taken_ids).toEqual(["d3", "kreatyna"]);
    expect(next.supplements.map((s) => s.taken)).toEqual([true, false, true]);
  });
});

describe("formularz suplementu (30.11.2026)", () => {
  const collagen = {
    ...item("kolagen"),
    serving_amount: 20,
    taken_amount: 5,
    amount_unit: "g",
    micros: [{ nutrient_id: "vit_c", amount: 250, label_amount: 1000 }],
    extras: [{ name: "Kolagen", amount: 3110, label_amount: 12440, unit: "mg" }],
  };
  const units = [{ id: "vit_c", unit: "mg" }];

  it("edycja pokazuje ilości z etykiety, a nie przeliczone", () => {
    expect(rowsFromItem(collagen, units)).toEqual([
      { nutrient_id: "vit_c", name: "", amount: "1000", unit: "mg" },
      { nutrient_id: OTHER, name: "Kolagen", amount: "12440", unit: "mg" },
    ]);
  });

  it("długi skład na liście jest skrócony", () => {
    expect(shortMix(["a", "b", "c", "d", "e"])).toBe("a, b, c +2");
    expect(shortMix(["a", "b", "c", "d"])).toBe("a, b, c, d"); // „+1" nie oszczędza miejsca
    expect(shortMix(["a"])).toBe("a");
  });

  it("zapis rozdziela witaminy i inne składniki", () => {
    const rows = rowsFromLabel({
      name: null,
      serving_amount: 20,
      amount_unit: "g",
      items: [
        { nutrient_id: null, name: "MSM", amount: 1500, unit: "mg" },
        { nutrient_id: "vit_c", name: "Witamina C", amount: 1000, unit: "mg" },
      ],
    });
    expect(splitRows(rows, [1500, 1000])).toEqual({
      micros: [{ nutrient_id: "vit_c", amount: 1000, unit: "mg" }],
      extras: [{ name: "MSM", amount: 1500, unit: "mg" }],
    });
    expect(unitsFor(OTHER)).toContain("g");
  });

  it("jednorazowy jest odhaczony na swoim dniu i nie ma go w innych", () => {
    const once = { id: "c1000", name: "Witamina C", dose: "1 g", only_on: "2026-11-23" };
    const today = withSupplement(DAY, once);
    expect(today.taken_ids).toEqual(["magnez", "c1000"]);
    expect(today.supplements.at(-1)).toMatchObject({ taken: true, only_on: "2026-11-23" });
    const other = { ...DAY, date: "2026-11-24" };
    expect(withSupplement(other, once)).toBe(other);
    const fixed = withSupplement(DAY, { ...once, only_on: null });
    expect(fixed.taken_ids).toEqual(["magnez"]);
  });

  it("ponowne dodanie jednorazowego bierze skład z etykiety", () => {
    expect(againOn(collagen, "2026-12-01", "nowy", units)).toMatchObject({
      id: "nowy",
      only_on: "2026-12-01",
      serving_amount: 20,
      taken_amount: 5,
      micros: [{ nutrient_id: "vit_c", amount: 1000, unit: "mg" }],
      extras: [{ name: "Kolagen", amount: 12440, unit: "mg" }],
    });
  });

  it("zapis działa z kolejki offline i od razu widać go na liście", async () => {
    const defaults = queryClient.getMutationDefaults(mutationKeys.supplementPut);
    expect(defaults.mutationFn).toBeTypeOf("function");
    queryClient.setQueryData(supplementsQueryKey(DAY.date), DAY);
    const onMutate = defaults.onMutate as unknown as (v: object) => unknown;
    await onMutate({ id: "x", name: "Kolagen", dose: null, micros: [], only_on: DAY.date });
    const cached = queryClient.getQueryData<SupplementDay>(supplementsQueryKey(DAY.date));
    expect(cached?.taken_ids).toContain("x");
    queryClient.clear();
  });
});
