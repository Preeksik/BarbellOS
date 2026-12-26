import { describe, expect, it } from "vitest";
import { START_NAV, navReducer, swipe } from "./nav";

describe("nawigacja jako stan", () => {
  it("otwieranie i zamykanie menu nie zmienia ekranu ani trwającego dodawania", () => {
    const adding = { ...START_NAV, tab: "diet", adding: "lunch" } as const;
    const open = navReducer(adding, { type: "menu", open: true });
    expect(open).toEqual({ ...adding, menu: true });
    expect(navReducer(open, { type: "menu", open: false })).toEqual(adding);
  });

  it("wybór sekcji zamyka menu", () => {
    for (const tab of ["health", "coach", "profile"] as const) {
      expect(navReducer({ ...START_NAV, menu: true }, { type: "open", tab })).toEqual({ ...START_NAV, tab });
    }
  });

  it("z „Dziś” regeneracja otwiera opaskę, a masa ciała wagę, też gdy Zdrowie było na innym widoku", () => {
    const weight = navReducer(START_NAV, { type: "open", tab: "health", health: "weight" });
    expect([weight.tab, weight.health]).toEqual(["health", "weight"]);
    const back = navReducer(weight, { type: "open", tab: "today" });
    expect(navReducer(back, { type: "open", tab: "health", health: "band" }).health).toBe("band");
    expect(navReducer(weight, { type: "open", tab: "health", health: "band" }).health).toBe("band");
    // Menu boczne nie wskazuje widoku: zawsze pierwszy.
    expect(navReducer(weight, { type: "open", tab: "health" }).health).toBe("band");
  });

  it("Profil: z Diety i menu „Sylwetka”, z plakietki planu „Konto i AI”, też gdy jest już otwarty", () => {
    const profile = navReducer({ ...START_NAV, tab: "diet" }, { type: "open", tab: "profile" });
    expect([profile.tab, profile.profile]).toEqual(["profile", "body"]);
    expect(navReducer(profile, { type: "open", tab: "profile", profile: "account" }).profile).toBe("account");
  });

  it("przełącznik widoku nie rusza reszty stanu", () => {
    const nav = { ...START_NAV, tab: "profile" } as const;
    expect(navReducer(nav, { type: "profile", section: "app" })).toEqual({ ...nav, profile: "app" });
    expect(navReducer(nav, { type: "health", section: "weight" })).toEqual({ ...nav, health: "weight" });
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
