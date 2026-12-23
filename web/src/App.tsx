import { useIsRestoring, useMutationState, useQuery } from "@tanstack/react-query";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { CoachPage } from "./features/coach/CoachPage";
import { DiaryPage } from "./features/diary/DiaryPage";
import { AddPage } from "./features/diet/AddPage";
import { HealthPage } from "./features/health/HealthPage";
import { LoginForm } from "./features/home/LoginForm";
import { ProfilePage } from "./features/profile/ProfilePage";
import { TodayPage } from "./features/today/TodayPage";
import { TrainingPage } from "./features/training/TrainingPage";
import { type MealSlot, type Session, api } from "./lib/api";
import { applyUpdate, useUpdateReady } from "./lib/appUpdate";
import { toIsoDay } from "./lib/diary";
import { SESSION_KEY, UNSENT_FILTER, rememberAccount } from "./lib/offline";

// Zakładki są stanem, a nie adresami URL: iOS potrafi ponownie pytać o zgodę na kamerę
// po zmianie adresu wewnątrz zainstalowanej aplikacji (dokumentacja 3.3).
// Dodawanie jedzenia nie jest osobną zakładką: otwiera się z posiłku w Diecie (19.11.2026).
// „Dziś” (07.12.2026) jest pierwsza i otwiera się na starcie: waga, regeneracja, trening, jedzenie.
// Profil (07.12.2026) jest przyciskiem w górnym pasku, na dole zostaje pięć zakładek.
const TABS = [
  { id: "today", label: "Dziś" },
  { id: "diet", label: "Dieta" },
  { id: "training", label: "Trening" },
  { id: "coach", label: "Coach" },
  { id: "health", label: "Zdrowie" },
] as const;
type TabId = (typeof TABS)[number]["id"] | "profile";

// Ikony obrysowe 24×24; kolor bierze z tekstu przycisku.
const TAB_ICONS: Record<TabId, ReactNode> = {
  // Wschodzące słońce nad horyzontem.
  today: (
    <>
      <path d="M3 18h18" />
      <path d="M7 18a5 5 0 0 1 10 0" />
      <path d="M12 6v3M5.6 10.6l2 2M18.4 10.6l-2 2" />
    </>
  ),
  diet: (
    <>
      <path d="M7 3v8a2 2 0 0 0 2 2v8" />
      <path d="M11 3v8a2 2 0 0 1-2 2" />
      <path d="M17 21V3c-2 1-3 4-3 8h3" />
    </>
  ),
  // Sztanga z boku: gryf i talerze (etap 4).
  training: <path d="M6 7v10M3 10v4M18 7v10M21 10v4M6 12h12" />,
  // Trzy lampki sędziowskie (etap 5).
  coach: (
    <>
      <circle cx="5" cy="12" r="3" />
      <circle cx="12" cy="12" r="3" />
      <circle cx="19" cy="12" r="3" />
    </>
  ),
  health: <path d="M3 12h4l2-5 4 10 2-5h6" />,
  profile: (
    <>
      <circle cx="12" cy="8" r="4" />
      <path d="M4 20c1.5-4 4.5-6 8-6s6.5 2 8 6" />
    </>
  ),
};

export function App() {
  const [tab, setTab] = useState<TabId>("today");
  // Dzień oglądany w Diecie. Dodawanie dodaje produkty do tego dnia i wybranego posiłku.
  const [day, setDay] = useState(() => toIsoDay(new Date()));
  const [adding, setAdding] = useState<MealSlot | null>(null);
  const restoring = useIsRestoring();
  const session = useQuery({ queryKey: SESSION_KEY, queryFn: () => api.get<Session>("/api/auth/me") });
  const unsent = useMutationState({ filters: UNSENT_FILTER }).length;
  const updateReady = useUpdateReady();

  const needsLogin = session.data?.auth_required && !session.data.authenticated;
  // Zakładki dopiero przy znanej sesji (z IndexedDB albo z serwera): każda od razu pobiera
  // dane, więc bez sesji kończyło się to salwą 401. Kopia z telefonu wystarcza, także offline.
  const ready = !restoring && session.data !== undefined && !needsLogin;
  const main = useRef<HTMLElement>(null);

  // Dane w telefonie należą do zalogowanego konta (etap 8). Inne konto z serwera niż to
  // zapamiętane: dane poprzedniego znikają, a aplikacja wczytuje się od nowa.
  const userId = session.data?.user?.id;
  useEffect(() => {
    if (userId === undefined) return;
    void rememberAccount(userId).then((switched) => {
      if (switched) window.location.reload();
    });
  }, [userId]);

  // Nowy ekran (zakładka albo dodawanie) zaczyna się od góry, a nie od miejsca przewinięcia.
  useEffect(() => {
    main.current?.scrollTo(0, 0);
  }, [tab, adding]);

  function openTab(next: TabId) {
    // Stuknięcie „Dieta" w trakcie dodawania wraca do listy posiłków.
    setAdding(null);
    setTab(next);
  }

  return (
    <div className="app">
      <header className="topbar">
        <h1>BarbellOS</h1>
        <div className="topbar-end">
          {unsent > 0 && <span className="badge">niewysłane: {unsent}</span>}
          {ready && (
            <button
              type="button"
              className={tab === "profile" ? "profilebtn active" : "profilebtn"}
              aria-label="Profil"
              aria-current={tab === "profile" ? "page" : undefined}
              onClick={() => openTab("profile")}
            >
              <span>
                <Icon tab="profile" />
              </span>
            </button>
          )}
        </div>
      </header>
      {updateReady && (
        <button type="button" className="update" onClick={applyUpdate}>
          Nowa wersja aplikacji · stuknij, żeby odświeżyć
        </button>
      )}

      <main ref={main}>
        {restoring || (session.isPending && !session.data) ? (
          <p className="muted">
            {session.fetchStatus === "paused" && !restoring
              ? "Brak połączenia z serwerem. Aplikacja wczyta się, gdy wróci sieć."
              : "Wczytywanie…"}
          </p>
        ) : !session.data ? (
          <section className="card">
            <p className="error">{session.error?.message}</p>
            <button type="button" onClick={() => void session.refetch()}>
              Spróbuj ponownie
            </button>
          </section>
        ) : needsLogin ? (
          <LoginForm />
        ) : (
          <>
            {tab === "diet" &&
              (adding ? (
                <AddPage day={day} slot={adding} onClose={() => setAdding(null)} />
              ) : (
                <DiaryPage
                  day={day}
                  onDayChange={setDay}
                  onAdd={setAdding}
                  onOpenProfile={() => openTab("profile")}
                />
              ))}
            {tab === "today" && (
              <TodayPage
                onOpen={(next) => {
                  // Z „Dziś” dziennik otwiera się na dzisiejszym dniu.
                  if (next === "diet") setDay(toIsoDay(new Date()));
                  openTab(next);
                }}
              />
            )}
            {tab === "training" && <TrainingPage />}
            {tab === "coach" && <CoachPage />}
            {tab === "health" && <HealthPage />}
            {tab === "profile" && <ProfilePage />}
          </>
        )}
      </main>

      {ready && (
        <nav className="tabs" aria-label="Sekcje">
          {TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              className={t.id === tab ? "active" : ""}
              aria-current={t.id === tab ? "page" : undefined}
              onClick={() => openTab(t.id)}
            >
              <Icon tab={t.id} />
              {t.label}
            </button>
          ))}
        </nav>
      )}
    </div>
  );
}

/** Ikona obrysowa 24×24; kolor bierze z tekstu przycisku. */
function Icon({ tab }: { tab: TabId }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {TAB_ICONS[tab]}
    </svg>
  );
}
