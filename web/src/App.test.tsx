import { IsRestoringProvider, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { App } from "./App";
import type { Session } from "./lib/api";
import { toIsoDay } from "./lib/diary";
import { type Nav, START_NAV, type TabId } from "./lib/nav";
import { SESSION_KEY, diaryQueryKey, targetsQueryKey } from "./lib/offline";
import { datePill } from "./lib/shell";

// Ekran „Dziś” od razu pobiera dane z kilku endpointów. Zamontowany bez sesji dawał salwę 401
// (przegląd etapu 8, 23.12.2026), więc test pilnuje, kiedy w ogóle się montuje.
const todayMounted = vi.hoisted(() => vi.fn());
vi.mock("./features/today/TodayPage", () => ({
  TodayPage: () => {
    todayMounted();
    return <p>EKRAN DZIŚ</p>;
  },
}));
vi.mock("./features/training/TrainingPage", () => ({ TrainingPage: () => <p>EKRAN TRENING</p> }));
vi.mock("./features/diary/DiaryPage", () => ({ DiaryPage: () => <p>EKRAN DIETA</p> }));
vi.mock("./features/health/HealthPage", () => ({
  HealthPage: ({ section }: { section: string }) => <p>EKRAN ZDROWIE {section}</p>,
}));
vi.mock("./features/coach/CoachPage", () => ({ CoachPage: () => <p>EKRAN COACH</p> }));
vi.mock("./features/profile/ProfilePage", () => ({
  ProfilePage: ({ section }: { section: string }) => <p>EKRAN PROFIL {section}</p>,
}));
vi.mock("./lib/appUpdate", () => ({ BUILD_TIME: "", applyUpdate: () => undefined, useUpdateReady: () => false }));

const OWNER = { id: 1, email: "ja@example.com", tier: "pro", is_admin: true, has_ingest_token: false } as const;
const SIGNED_IN: Session = { authenticated: true, auth_required: true, user: OWNER };
const SIGNED_OUT: Session = { authenticated: false, auth_required: true, user: null };

function render(
  prepare: (client: QueryClient) => void = () => undefined,
  restoring = false,
  start: Partial<Nav> = {},
): string {
  todayMounted.mockClear();
  // Bez ponowienia przy montowaniu: inaczej nieudane „me” wyglądałoby od razu jak nowe pobieranie.
  const client = new QueryClient({ defaultOptions: { queries: { retryOnMount: false } } });
  prepare(client);
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <IsRestoringProvider value={restoring}>
        <App start={{ ...START_NAV, ...start }} />
      </IsRestoringProvider>
    </QueryClientProvider>,
  );
}

function expectNoTabs(html: string) {
  expect(todayMounted).not.toHaveBeenCalled();
  expect(html).not.toContain("<nav");
  expect(html).not.toContain('aria-label="Profil"');
  expect(html).not.toContain('aria-label="Menu"');
  expect(html).not.toContain("<aside");
  expect(html).not.toContain("shell-");
  expect(html).toContain("<h1>BarbellOS</h1>");
}

/** Zapytanie „me”, którego ostatnie pobranie się nie udało (z danymi z pamięci albo bez). */
function failedSession(client: QueryClient, data?: Session) {
  if (data) client.setQueryData(SESSION_KEY, data);
  const query = client.getQueryCache().build(client, { queryKey: SESSION_KEY });
  query.setState({ status: "error", error: new Error("Serwer nie odpowiada."), fetchStatus: "idle" });
}

describe("ekran przed poznaniem sesji i po zalogowaniu (etap 8)", () => {
  it("nieznana sesja: samo wczytywanie, bez zakładek i bez ekranu Dziś", () => {
    const html = render();
    expectNoTabs(html);
    expect(html).toContain("Wczytywanie…");
  });

  it("odtwarzanie z IndexedDB: samo wczytywanie", () => {
    const html = render((client) => client.setQueryData(SESSION_KEY, SIGNED_IN), true);
    expectNoTabs(html);
    expect(html).toContain("Wczytywanie…");
  });

  it("logowanie: formularz bez kapsuły, menu i przycisku Profil", () => {
    const html = render((client) => client.setQueryData(SESSION_KEY, SIGNED_OUT));
    expectNoTabs(html);
    expect(html).toContain("Mam zaproszenie");
  });

  it("nieudane pobranie sesji bez kopii w telefonie: błąd i ponowienie zamiast zakładek", () => {
    const html = render((client) => failedSession(client));
    expectNoTabs(html);
    expect(html).toContain("Serwer nie odpowiada.");
    expect(html).toContain("Spróbuj ponownie");
  });

  it("zalogowany: zakładki i ekran Dziś", () => {
    const html = render((client) => client.setQueryData(SESSION_KEY, SIGNED_IN));
    expect(todayMounted).toHaveBeenCalled();
    expect(html).toContain("<nav");
    expect(html).toContain('aria-label="Profil"');
  });

  it("start bez sieci z sesją z pamięci telefonu nie jest blokowany", () => {
    const html = render((client) => failedSession(client, SIGNED_IN));
    expect(todayMounted).toHaveBeenCalled();
    expect(html).toContain("<nav");
  });
});

const signedIn = (start: Partial<Nav> = {}, session: Session = SIGNED_IN, more?: (c: QueryClient) => void) =>
  render(
    (client) => {
      client.setQueryData(SESSION_KEY, session);
      more?.(client);
    },
    false,
    start,
  );

/** Kapsuła: podpisy przycisków i ten, który jest aktywny. */
function dock(html: string) {
  const nav = html.match(/<nav class="shell-dock"[\s\S]*?<\/nav>/)![0];
  const buttons = [...nav.matchAll(/<button([^>]*)>[\s\S]*?<\/svg>([^<]*)<\/button>/g)];
  return {
    labels: buttons.map((b) => b[2]),
    active: buttons.filter((b) => b[1].includes('aria-current="page"')).map((b) => b[2]),
  };
}

const drawer = (html: string) => html.slice(html.indexOf('<div class="shell-drawer'));

describe("nawigacja po zalogowaniu (krok 1 przebudowy, 26.12.2026)", () => {
  it("nagłówek z menu i Profilem, kapsuła z trzema ekranami", () => {
    const html = signedIn();
    expect(html).toMatch(/aria-label="Menu" aria-expanded="false"/);
    expect(html).toContain("<h1>Dziś</h1>");
    expect(html).toContain('<span class="shell-tier pro">Pro</span>');
    expect(dock(html)).toEqual({ labels: ["Dziś", "Trening", "Dieta"], active: ["Dziś"] });
  });

  it("zamknięte menu nie przyjmuje fokusu, otwarte blokuje resztę ekranu", () => {
    const closed = signedIn();
    expect(closed).toContain('<div class="shell-drawer" inert="">');
    expect(closed).toContain("<main>");
    const open = signedIn({ menu: true });
    expect(open).toContain('<div class="shell-drawer shell-open">');
    expect(open).toContain('aria-expanded="true"');
    expect(open).toContain('<main inert="">');
    expect(open).toMatch(/<nav class="shell-dock"[^>]*inert=""/);
  });

  it("menu ma wszystkie sekcje, konto i skrót synchronizacji", () => {
    const menu = drawer(signedIn({ menu: true }));
    for (const label of ["Dziś", "Trening", "Dieta", "Zdrowie i opaska", "Coach AI", "Profil i ustawienia"]) {
      expect(menu).toContain(`<span class="shell-label">${label}</span>`);
    }
    // Pozycja „Profil” miała klasę przycisku z nagłówka i jego wygląd: w jasnym motywie znikała.
    expect(menu).not.toContain("shell-profile");
    expect(menu).toContain("ja@example.com");
    expect(menu).toContain(">PRO</span>");
    expect(menu).toContain('href="shortcuts://run-shortcut?name=BarbellOS%20Sync"');
  });

  it("menu pokazuje imię i nazwisko zamiast e-maila, gdy konto je ma", () => {
    const user = { ...OWNER, name: "Jan Testowy" };
    const menu = drawer(
      render((client) => client.setQueryData(SESSION_KEY, { ...SIGNED_IN, user }), false, { menu: true }),
    );
    expect(menu).toContain('<p class="shell-name">Jan Testowy</p>');
    expect(menu).not.toContain("ja@example.com");
  });

  it("Zdrowie, Coach i Profil: tytuł w nagłówku, w kapsule nic nie udaje aktywnego", () => {
    const cases: [TabId, string, string][] = [
      ["health", "Zdrowie", "EKRAN ZDROWIE"],
      ["coach", "Coach", "EKRAN COACH"],
      ["profile", "Profil", "EKRAN PROFIL"],
    ];
    for (const [tab, title, screen] of cases) {
      const html = signedIn({ tab });
      expect(html).toContain(`<h1>${title}</h1>`);
      expect(html).toContain(screen);
      expect(dock(html).active).toEqual([]);
      expect(drawer(html)).toMatch(new RegExp(`shell-to-${tab} active" aria-current="page"`));
    }
  });

  it("Zdrowie i Profil otwierają się na widoku z nawigacji", () => {
    expect(signedIn({ tab: "health" })).toContain("EKRAN ZDROWIE band");
    expect(signedIn({ tab: "health", health: "weight" })).toContain("EKRAN ZDROWIE weight");
    expect(signedIn({ tab: "profile" })).toContain("EKRAN PROFIL body");
    expect(signedIn({ tab: "profile", profile: "account" })).toContain("EKRAN PROFIL account");
  });

  it("„Dziś” ma w nagłówku datę, a niewysłane zapisy ją zastępują dopiero, gdy są", () => {
    const html = signedIn();
    expect(html).toContain(`<span class="shell-pill"><span>${datePill(toIsoDay(new Date())).text}</span></span>`);
    expect(html).not.toContain("niewysłane");
  });

  it("plakietki biorą dane z pamięci telefonu", () => {
    const today = toIsoDay(new Date());
    const html = signedIn({ tab: "diet", menu: true }, SIGNED_IN, (client) => {
      client.setQueryData(diaryQueryKey(today), { totals: { kcal: 640, protein_g: 0, carbs_g: 0, fat_g: 0 } });
      client.setQueryData(targetsQueryKey(today), { goals: { kcal: 990 }, kinds: { kcal: "target" } });
    });
    expect(html).toContain("zostało 350 kcal");
    expect(drawer(html)).toContain("640 / 990 kcal");
  });

  it("konto Free i praca bez logowania", () => {
    const free = signedIn({}, { ...SIGNED_IN, user: { ...OWNER, tier: "free" } });
    expect(free).toContain('<span class="shell-tier">Free</span>');
    const local = signedIn({}, { authenticated: true, auth_required: false, user: null });
    expect(local).toContain('class="shell-avatar"');
    expect(local).not.toContain("shell-tier");
    expect(local).toContain('aria-label="Profil"');
  });
});
