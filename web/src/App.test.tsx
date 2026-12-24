import { IsRestoringProvider, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { App } from "./App";
import type { Session } from "./lib/api";
import { SESSION_KEY } from "./lib/offline";

// Ekran „Dziś” od razu pobiera dane z kilku endpointów. Zamontowany bez sesji dawał salwę 401
// (przegląd etapu 8, 23.12.2026), więc test pilnuje, kiedy w ogóle się montuje.
const todayMounted = vi.hoisted(() => vi.fn());
vi.mock("./features/today/TodayPage", () => ({
  TodayPage: () => {
    todayMounted();
    return <p>EKRAN DZIŚ</p>;
  },
}));
vi.mock("./lib/appUpdate", () => ({ BUILD_TIME: "", applyUpdate: () => undefined, useUpdateReady: () => false }));

const OWNER = { id: 1, email: "ja@example.com", tier: "pro", is_admin: true, has_ingest_token: false } as const;
const SIGNED_IN: Session = { authenticated: true, auth_required: true, user: OWNER };
const SIGNED_OUT: Session = { authenticated: false, auth_required: true, user: null };

function render(prepare: (client: QueryClient) => void = () => undefined, restoring = false): string {
  todayMounted.mockClear();
  // Bez ponowienia przy montowaniu: inaczej nieudane „me” wyglądałoby od razu jak nowe pobieranie.
  const client = new QueryClient({ defaultOptions: { queries: { retryOnMount: false } } });
  prepare(client);
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <IsRestoringProvider value={restoring}>
        <App />
      </IsRestoringProvider>
    </QueryClientProvider>,
  );
}

function expectNoTabs(html: string) {
  expect(todayMounted).not.toHaveBeenCalled();
  expect(html).not.toContain("<nav");
  expect(html).not.toContain('aria-label="Profil"');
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

  it("logowanie: formularz bez dolnego paska i przycisku Profil", () => {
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
