import { useIsRestoring, useMutationState, useQuery } from "@tanstack/react-query";
import { type TouchEvent, useCallback, useEffect, useReducer, useRef, useState } from "react";
import { CoachPage } from "./features/coach/CoachPage";
import { DiaryPage } from "./features/diary/DiaryPage";
import { AddPage } from "./features/diet/AddPage";
import { HealthPage } from "./features/health/HealthPage";
import { LoginForm } from "./features/home/LoginForm";
import { ProfilePage } from "./features/profile/ProfilePage";
import { Dock } from "./features/shell/Dock";
import { Sidebar } from "./features/shell/Sidebar";
import { TopBar } from "./features/shell/TopBar";
import { TodayPage } from "./features/today/TodayPage";
import { TrainingPage } from "./features/training/TrainingPage";
import { type Session, api } from "./lib/api";
import { applyUpdate, useUpdateReady } from "./lib/appUpdate";
import { toIsoDay } from "./lib/diary";
import {
  EDGE_PX,
  type HealthSection,
  type Nav,
  type ProfileSection,
  START_NAV,
  type TabId,
  navReducer,
  swipe,
} from "./lib/nav";
import { SESSION_KEY, UNSENT_FILTER, rememberAccount } from "./lib/offline";

/** `start` podają tylko testy: aplikacja otwiera się zawsze na „Dziś” z zamkniętym menu. */
export function App({ start = START_NAV }: { start?: Nav }) {
  const [{ tab, adding, menu, health, profile }, dispatch] = useReducer(navReducer, start);
  // Dzień oglądany w Diecie. Dodawanie dodaje produkty do tego dnia i wybranego posiłku.
  const [day, setDay] = useState(() => toIsoDay(new Date()));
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

  // Nowy ekran (zakładka, jej widok albo dodawanie) zaczyna się od góry, a nie od miejsca przewinięcia.
  useEffect(() => {
    main.current?.scrollTo(0, 0);
  }, [tab, adding, health, profile]);

  // Po zamknięciu menu fokus wraca na przycisk, którym się je otwiera.
  const menuButton = useRef<HTMLButtonElement>(null);
  const menuWasOpen = useRef(false);
  useEffect(() => {
    if (menuWasOpen.current && !menu) menuButton.current?.focus({ preventScroll: true });
    menuWasOpen.current = menu;
  }, [menu]);

  const openTab = (next: TabId, view?: { health?: HealthSection; profile?: ProfileSection }) =>
    dispatch({ type: "open", tab: next, ...view });
  const closeMenu = useCallback(() => dispatch({ type: "menu", open: false }), []);

  // Gest od lewej krawędzi otwiera menu. Tylko obserwuje dotyk, więc nie psuje przewijania.
  const edge = useRef<{ x: number; y: number } | null>(null);
  function onTouchStart(e: TouchEvent<HTMLDivElement>) {
    const t = e.touches[0];
    const left = e.currentTarget.getBoundingClientRect().left;
    const fromEdge = ready && !menu && e.touches.length === 1 && t.clientX - left <= EDGE_PX;
    edge.current = fromEdge ? { x: t.clientX, y: t.clientY } : null;
  }
  function onTouchEnd(e: TouchEvent) {
    const from = edge.current;
    edge.current = null;
    const t = e.changedTouches[0];
    if (from && swipe(t.clientX - from.x, t.clientY - from.y) === "right") {
      dispatch({ type: "menu", open: true });
    }
  }

  return (
    <div className={ready ? "app with-dock" : "app"} onTouchStart={onTouchStart} onTouchEnd={onTouchEnd}>
      {ready && session.data ? (
        <TopBar
          tab={tab}
          day={day}
          menuOpen={menu}
          unsent={unsent}
          session={session.data}
          menuButton={menuButton}
          onMenu={() => dispatch({ type: "menu", open: true })}
          onProfile={(section) => openTab("profile", { profile: section })}
        />
      ) : (
        <header className="topbar">
          <h1>BarbellOS</h1>
          {unsent > 0 && (
            <div className="topbar-end">
              <span className="badge">niewysłane: {unsent}</span>
            </div>
          )}
        </header>
      )}
      {updateReady && (
        <button type="button" className="update" inert={menu} onClick={applyUpdate}>
          Nowa wersja aplikacji · stuknij, żeby odświeżyć
        </button>
      )}

      <main ref={main} inert={menu}>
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
                <AddPage day={day} slot={adding} onClose={() => dispatch({ type: "add", slot: null })} />
              ) : (
                <DiaryPage
                  day={day}
                  onDayChange={setDay}
                  onAdd={(slot) => dispatch({ type: "add", slot })}
                  onOpenProfile={() => openTab("profile")}
                />
              ))}
            {tab === "today" && (
              <TodayPage
                onOpen={(next, section) => {
                  // Z „Dziś” dziennik otwiera się na dzisiejszym dniu.
                  if (next === "diet") setDay(toIsoDay(new Date()));
                  openTab(next, { health: section });
                }}
              />
            )}
            {tab === "training" && <TrainingPage />}
            {tab === "coach" && <CoachPage />}
            {tab === "health" && (
              <HealthPage
                section={health}
                onSection={(section) => dispatch({ type: "health", section })}
              />
            )}
            {tab === "profile" && (
              <ProfilePage
                section={profile}
                onSection={(section) => dispatch({ type: "profile", section })}
              />
            )}
          </>
        )}
      </main>

      {ready && session.data && (
        <>
          <Dock tab={tab} inert={menu} onOpen={(next) => openTab(next)} />
          <Sidebar open={menu} tab={tab} session={session.data} onOpen={(next) => openTab(next)} onClose={closeMenu} />
        </>
      )}
    </div>
  );
}
