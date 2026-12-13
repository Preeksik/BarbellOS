import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../lib/api";
import { BUILD_TIME } from "../../lib/appUpdate";

const VERSION_FORMAT: Intl.DateTimeFormatOptions = { dateStyle: "short", timeStyle: "short" };

/** Diagnostyka w Profilu: czy serwer odpowiada, czy aplikacja jest zainstalowana i z kiedy jest kod. */
export function Diagnostics() {
  return (
    <>
      <ServerStatus />
      <InstallStatus />
    </>
  );
}

function ServerStatus() {
  const [elapsedMs, setElapsedMs] = useState<number | null>(null);
  const ping = useQuery({
    queryKey: ["healthz"],
    queryFn: async () => {
      const started = performance.now();
      const result = await api.get<{ status: string; version: string }>("/api/healthz");
      setElapsedMs(Math.round(performance.now() - started));
      return result;
    },
    gcTime: 0,
    staleTime: 0,
    retry: false,
  });

  return (
    <section className="card">
      <h2>Serwer</h2>
      {ping.isFetching ? (
        <p className="muted">Sprawdzam… (uśpiony serwer budzi się do minuty)</p>
      ) : ping.error ? (
        <p className="error">{ping.error.message}</p>
      ) : (
        <p>
          Działa, wersja {ping.data?.version}. Odpowiedź po <strong>{elapsedMs} ms</strong>.
        </p>
      )}
      <button type="button" onClick={() => ping.refetch()} disabled={ping.isFetching}>
        Sprawdź ponownie
      </button>
    </section>
  );
}

function InstallStatus() {
  const standalone =
    window.matchMedia("(display-mode: standalone)").matches ||
    (navigator as Navigator & { standalone?: boolean }).standalone === true;
  return (
    <section className="card">
      <h2>Instalacja</h2>
      {standalone ? (
        <p>Aplikacja działa z ekranu początkowego.</p>
      ) : (
        <p>
          Otwarta w przeglądarce. Na iPhonie: Safari → Udostępnij → „Do ekranu początkowego".
        </p>
      )}
      {/* Po tej dacie widać, czy telefon ma już kod z ostatniego wdrożenia. */}
      <p className="muted">
        Wersja aplikacji: {new Date(BUILD_TIME).toLocaleString("pl-PL", VERSION_FORMAT)}
      </p>
    </section>
  );
}
