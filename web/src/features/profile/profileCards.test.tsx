import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { AI_USAGE_KEY } from "../../lib/aiLimits";
import type { AccountTier, AiUsage, BuilderPreview, Session } from "../../lib/api";
import type { ProfileSection } from "../../lib/nav";
import { COACH_SETTINGS_KEY, PROFILE_QUERY_KEY, SESSION_KEY, TRAINING_EQUIPMENT_KEY } from "../../lib/offline";
import { BuilderStart } from "../training/builder/BuilderStart";
import { PlanPreview } from "../training/builder/PlanPreview";
import { AiUsageCard } from "./AiUsageCard";
import { AccountCard } from "./AccountCards";
import { ProfilePage } from "./ProfilePage";
import { NewToken, ShortcutsCard } from "./ShortcutsCard";

// Te trzy moduły czytają przeglądarkę (instalacja PWA, motyw telefonu), której testy nie mają.
vi.mock("../../lib/appUpdate", () => ({ BUILD_TIME: "", applyUpdate: () => undefined, useUpdateReady: () => false }));
vi.mock("../../lib/theme", async (original) => ({
  ...(await original<typeof import("../../lib/theme")>()),
  useTheme: () => "auto",
}));
vi.mock("./Diagnostics", () => ({ Diagnostics: () => <p>DIAGNOSTYKA</p> }));

function render(node: ReactElement, data: [readonly unknown[], unknown][] = []): string {
  const client = new QueryClient();
  for (const [key, value] of data) client.setQueryData(key, value);
  return renderToStaticMarkup(<QueryClientProvider client={client}>{node}</QueryClientProvider>);
}

const usage = (tier: AccountTier, diet: number, plan: number): AiUsage => ({
  month: "2026-12",
  runs: 0,
  cost_usd: 0,
  unpriced_runs: 0,
  by_task: [],
  tier,
  limits: [
    { key: "diet", label: "Posiłki i etykiety", used: diet, limit: 10, remaining: 10 - diet },
    { key: "coach", label: "Coach", used: 1, limit: 2, remaining: 1 },
    { key: "plan", label: "Plan treningowy AI", used: 0, limit: plan, remaining: plan },
  ],
});

const session = (over: Partial<NonNullable<Session["user"]>> = {}): Session => ({
  authenticated: true,
  auth_required: true,
  user: { id: 2, email: "a@b.pl", tier: "free", is_admin: false, has_ingest_token: false, ...over },
});

describe("Profil w trzech widokach (krok 3 przebudowy, 26.12.2026)", () => {
  const page = (section: ProfileSection) => {
    const html = render(<ProfilePage section={section} onSection={() => undefined} />, [
      [SESSION_KEY, session({ is_admin: true })],
      [PROFILE_QUERY_KEY, { profile: null, plan: null, measured: null }],
      [TRAINING_EQUIPMENT_KEY, { has_plan: false, plan_name: null, plates_25: true, collars: false, track_gym: false }],
      [COACH_SETTINGS_KEY, { share_health: false }],
      [AI_USAGE_KEY, usage("free", 4, 0)],
      [["auth", "invites"], []],
    ]);
    return {
      cards: [...html.matchAll(/<h2>([^<]*)<\/h2>/g)].map((m) => m[1]),
      active: html.match(/<label class="active"><input[^>]*name="profile-section"[^>]*\/>([^<]*)/)?.[1],
      html,
    };
  };

  it("„Sylwetka”: tylko dane ciała i plan kalorii", () => {
    const { cards, active, html } = page("body");
    expect(active).toBe("Sylwetka");
    expect(cards).toEqual(["Twój profil"]);
    expect(html).not.toContain("Diagnostyka");
  });

  it("„Aplikacja”: trening, wygląd i zgoda dla Coacha", () => {
    const { cards, active } = page("app");
    expect(active).toBe("Aplikacja");
    expect(cards).toEqual(["Trening", "Wygląd", "Coach: co dostaje model"]);
  });

  it("„Konto i AI”: konto, limity, token, zaproszenia i zwinięta diagnostyka", () => {
    const { cards, active, html } = page("account");
    expect(active).toBe("Konto i AI");
    expect(cards).toEqual(["Konto", "AI w tym miesiącu", "Apple Zdrowie (Skróty)", "Zaproszenia"]);
    expect(html).toContain('<details class="card diagnostics"><summary>Diagnostyka');
  });

  it("w każdym widoku można przejść do pozostałych", () => {
    for (const section of ["body", "app", "account"] as const) {
      expect(page(section).html.match(/name="profile-section"/g)).toHaveLength(3);
    }
  });
});

describe("imię i nazwisko na koncie", () => {
  it("pole ma zapisaną wartość, a bez zmiany nie ma czego zapisać", () => {
    const html = render(<AccountCard />, [[SESSION_KEY, session({ name: "Jan Testowy" })]]);
    expect(html).toContain("a@b.pl");
    expect(html).toMatch(/<input id="account-name"[^>]*value="Jan Testowy"/);
    expect(html).toMatch(/<button type="submit" class="primary" disabled="">Zapisz/);
    expect(render(<AccountCard />, [[SESSION_KEY, session()]])).toMatch(/<input id="account-name"[^>]*value=""/);
  });
});

describe("karta limitów AI", () => {
  it("konto Free: zużycie i plan treningowy tylko w Pro", () => {
    const html = render(<AiUsageCard />, [[AI_USAGE_KEY, usage("free", 4, 0)]]);
    expect(html).toContain("4 / 10");
    expect(html).toContain("1 / 2");
    expect(html).toContain("tylko Pro");
    expect(html).not.toContain("0 / 0");
    expect(html).not.toContain("Wykorzystany");
  });

  it("wykorzystany limit mówi, kiedy wróci", () => {
    const html = render(<AiUsageCard />, [[AI_USAGE_KEY, usage("pro", 10, 30)]]);
    expect(html).toContain("10 / 10");
    expect(html).toContain("Nowy limit od 1. dnia miesiąca.");
    expect(html).toContain("0 / 30");
  });
});

describe("token Skrótów", () => {
  it("bez tokenu można tylko wygenerować", () => {
    const html = render(<ShortcutsCard />, [[SESSION_KEY, session()]]);
    expect(html).toContain("Wygeneruj token");
    expect(html).not.toContain("Usuń token");
    expect(html).not.toContain("INGEST_TOKEN"); // dotyczy tylko właściciela serwera
  });

  it("z tokenem: status, nowy token i usunięcie, bez samego tokenu", () => {
    const html = render(<ShortcutsCard />, [[SESSION_KEY, session({ has_ingest_token: true, is_admin: true })]]);
    expect(html).toContain("Twój token jest aktywny.");
    expect(html).toContain("Wygeneruj nowy token");
    expect(html).toContain("Usuń token");
    expect(html).toContain("INGEST_TOKEN");
    expect(html).not.toContain("bos_");
  });

  it("świeży token ma adres, nagłówek i ostrzeżenie", () => {
    const html = render(<NewToken token="bos_test" origin="https://barbellos.example" />);
    expect(html).toContain("<code>bos_test</code>");
    expect(html).toContain("https://barbellos.example/api/health/ingest");
    expect(html).toContain("Authorization: Bearer");
    expect(html).toContain("Kopiuj token");
    expect(html).toContain("nie da się go już zobaczyć");
  });
});

describe("kreator planu a plan konta", () => {
  const start = (aiLocked: boolean) =>
    render(
      <BuilderStart
        first={false}
        aiLocked={aiLocked}
        onPreset={() => undefined}
        onAi={() => undefined}
        onManual={() => undefined}
        onImported={() => undefined}
      />,
    );

  it("Free: karta AI jest informacją z plakietką Pro, nie przyciskiem", () => {
    const html = start(true);
    expect(html).toContain("jest dostępne w planie Pro");
    expect(html).toMatch(/<div class="bmethod bai blocked">/);
    expect(html).not.toMatch(/<button[^>]*bmethod bai/);
  });

  it("Pro: karta AI prowadzi do kwestionariusza", () => {
    const html = start(false);
    expect(html).toMatch(/<button[^>]*bmethod bai/);
    expect(html).not.toContain("tierbadge");
  });

  const preview = {
    plan: { meta: { name: "P", mode: "general", start_date: "2026-12-28", source: "manual" }, weeks: [] },
    summary: {
      name: "P",
      split_label: "Własny plan 2×",
      weeks: 8,
      sessions_per_week: 2,
      est_minutes: 50,
      weekly_sets: [],
      adaptations: [],
    },
    warnings: [],
  } as unknown as BuilderPreview;
  const manual = (locked: boolean, error: string | null = null) =>
    render(
      <PlanPreview
        preview={preview}
        name="P"
        onName={() => undefined}
        pending={0}
        saving={false}
        error={null}
        review={{ locked, data: undefined, busy: false, error, onSubmit: () => undefined }}
        backLabel="Wróć do edycji"
        onBack={() => undefined}
        onSave={() => undefined}
      />,
    );

  it("Free: ocena AI jest informacją, a plan własny dalej można zapisać", () => {
    const html = manual(true);
    expect(html).toContain("Ocena planu przez AI jest dostępna w planie Pro.");
    expect(html).not.toMatch(/<button[^>]*bfix/);
    expect(html).toContain("Zapisz i aktywuj plan");
  });

  it("Pro: odmowa serwera (429) jest widoczna przy przycisku oceny", () => {
    const html = manual(false, "Wykorzystałeś miesięczny limit w grupie Plan treningowy AI (30/30) w planie Pro.");
    expect(html).toMatch(/<button[^>]*bfix/);
    expect(html).toContain("(30/30) w planie Pro");
  });
});
