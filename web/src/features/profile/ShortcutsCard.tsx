import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { type Session, api } from "../../lib/api";
import { ONLINE_MUTATION, SESSION_KEY } from "../../lib/offline";

const TOKEN_URL = "/api/auth/ingest-token";

/**
 * Osobisty token skrótu, który wysyła dane z Apple Zdrowie (etap 8, krok 4). Serwer trzyma
 * tylko hash, więc pełny token widać raz, zaraz po utworzeniu. Nie trafia do IndexedDB:
 * jest w stanie tej karty i znika po wyjściu z Profilu.
 */
export function ShortcutsCard() {
  const client = useQueryClient();
  const session = useQuery({ queryKey: SESSION_KEY, queryFn: () => api.get<Session>("/api/auth/me") });
  const [token, setToken] = useState<string | null>(null);
  const refresh = () => client.invalidateQueries({ queryKey: SESSION_KEY });
  const create = useMutation({
    ...ONLINE_MUTATION,
    gcTime: 0,
    mutationFn: () => api.post<{ token: string }>(TOKEN_URL),
    onSuccess: (data) => {
      setToken(data.token);
      void refresh();
    },
  });
  const remove = useMutation({
    ...ONLINE_MUTATION,
    mutationFn: () => api.delete(TOKEN_URL),
    onSuccess: () => {
      setToken(null);
      void refresh();
    },
  });
  const user = session.data?.user;
  if (!user) return null;
  const active = user.has_ingest_token || token !== null;
  const busy = create.isPending || remove.isPending;

  function generate() {
    const ok =
      !active ||
      window.confirm(
        "Obecny token od razu przestanie działać. Skrót na iPhonie zacznie wysyłać dane dopiero po wklejeniu nowego. Wygenerować nowy token?",
      );
    if (!ok) return;
    remove.reset();
    create.mutate();
  }

  function drop() {
    if (!window.confirm("Skrót z tym tokenem przestanie wysyłać dane z Apple Zdrowie. Usunąć token?")) return;
    create.reset();
    remove.mutate();
  }

  return (
    <section className="card account">
      <h2>Apple Zdrowie (Skróty)</h2>
      <p className="muted">
        Skrót na iPhonie wysyła wagę, kroki i sen na Twoje konto. Token pozwala tylko dopisywać te dane, niczego nie
        odczyta.
      </p>
      <p className={active ? "status ok" : "status todo"}>
        {active ? "Twój token jest aktywny." : "Nie masz jeszcze własnego tokenu."}
      </p>
      {user.is_admin && (
        <p className="muted">Skrót z tokenem INGEST_TOKEN z serwera działa dalej i zapisuje na konto właściciela.</p>
      )}
      {/* `key`: przy następnym tokenie znika „Skopiowano” z poprzedniego. */}
      {token && <NewToken key={token} token={token} />}
      <div className="tokenactions">
        <button type="button" className={active ? "" : "primary"} disabled={busy} onClick={generate}>
          {create.isPending ? "Generuję…" : active ? "Wygeneruj nowy token" : "Wygeneruj token"}
        </button>
        {active && (
          <button type="button" className="danger" disabled={busy} onClick={drop}>
            Usuń token
          </button>
        )}
      </div>
      {create.error && <p className="error">{create.error.message}</p>}
      {remove.error && <p className="error">{remove.error.message}</p>}
    </section>
  );
}

/** Jedyny moment, gdy widać pełny token: z adresem i nagłówkiem do wklejenia w Skrótach. */
export function NewToken({ token, origin = window.location.origin }: { token: string; origin?: string }) {
  return (
    <div className="newtoken" role="status">
      <p className="status todo">Skopiuj token teraz. Po wyjściu z Profilu nie da się go już zobaczyć.</p>
      <CopyRow label="Token" value={token} action="Kopiuj token" />
      <CopyRow label="Adres" value={`${origin}/api/health/ingest`} action="Kopiuj adres" />
      <div className="tokenfield">
        <span className="tokenlabel">Nagłówek w Skrótach</span>
        <code>Authorization: Bearer …</code>
        <span className="muted">Nazwa nagłówka to „Authorization”, a wartość to „Bearer”, spacja i token.</span>
      </div>
    </div>
  );
}

function CopyRow({ label, value, action }: { label: string; value: string; action: string }) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
    } catch {
      window.prompt(`${label}:`, value);
    }
  }
  return (
    <div className="tokenfield">
      <span className="tokenlabel">{label}</span>
      <code>{value}</code>
      <button type="button" onClick={() => void copy()}>
        {copied ? "Skopiowano" : action}
      </button>
    </div>
  );
}
