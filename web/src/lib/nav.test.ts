import { describe, expect, it } from "vitest";
import { START_NAV, navReducer, swipe } from "./nav";

describe("nawigacja jako stan", () => {
  it("otwieranie i zamykanie menu nie zmienia ekranu ani trwającego dodawania", () => {
    const adding = { tab: "diet", adding: "lunch", menu: false } as const;
    const open = navReducer(adding, { type: "menu", open: true });
    expect(open).toEqual({ ...adding, menu: true });
    expect(navReducer(open, { type: "menu", open: false })).toEqual(adding);
  });

  it("wybór sekcji zamyka menu", () => {
    for (const tab of ["health", "coach", "profile"] as const) {
      expect(navReducer({ ...START_NAV, menu: true }, { type: "open", tab })).toEqual({
        tab,
        adding: null,
        menu: false,
      });
    }
  });

  it("„Dieta” w trakcie dodawania wraca do listy posiłków", () => {
    const adding = navReducer({ ...START_NAV, tab: "diet" }, { type: "add", slot: "lunch" });
    expect(adding.adding).toBe("lunch");
    expect(navReducer(adding, { type: "open", tab: "diet" }).adding).toBeNull();
  });
});

describe("gest przesunięcia", () => {
  it("rozpoznaje kierunek, a przewijanie w pionie i drobny ruch pomija", () => {
    expect(swipe(-80, 10)).toBe("left");
    expect(swipe(80, -20)).toBe("right");
    expect(swipe(60, 60)).toBeNull();
    expect(swipe(-30, 0)).toBeNull();
    expect(swipe(0, 300)).toBeNull();
  });
});
