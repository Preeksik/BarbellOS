import { useMutation, useMutationState, useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { TIER_LABEL } from "../../lib/aiLimits";
import { type AccountTier, type Invite, type Session, type SessionUser, api } from "../../lib/api";
import { ONLINE_MUTATION, SESSION_KEY, UNSENT_FILTER, logoutAndClear } from "../../lib/offline";

const INVITES_KEY = ["auth", "invites"] as const;
const NAME_MAX = 60;
const PASSWORD_MIN = 10; // jak w `core/accounts.py`

function useSession() {
  return useQuery({ queryKey: SESSION_KEY, queryFn: () => api.get<Session>("/api/auth/me") });
}

function shortDate(iso: string): string {
  return new Date(iso).toLocaleDateString("pl-PL", { day: "numeric", month: "numeric", year: "numeric" });
}

/**
 * Konto (etap 8): e-mail, plan, imię i nazwisko, zmiana hasła i wylogowanie. Wylogowanie usuwa z telefonu
 * dane konta i kolejkę zapisów, więc przy niewysłanych zapisach jest zablokowane.
 */
export function AccountCard() {
  const session = useSession();
  const unsent = useMutationState({ filters: UNSENT_FILTER }).length;
  const logout = useMutation({ ...ONLINE_MUTATION, mutationFn: () => logoutAndClear() });
  const user = session.data?.user;
  if (!user) return null;
  // Lokalnie bez hasła (tryb programisty) nie ma sesji do zamknięcia.
  const canLogOut = session.data?.auth_required !== false;

  function forceLogout() {
    const ok = window.confirm(
      `Niewysłane zapisy (${unsent}) zostaną usunięte z telefonu i nie trafią na serwer. Wylogować mimo to?`,
    );
    if (ok) logout.mutate();
  }

  return (
    <section className="card account">
      <h2>Konto</h2>
      <div className="acctrow">
        <span className="acctemail">{user.email}</span>
        <span className={user.tier === "pro" ? "tierbadge pro" : "tierbadge"}>{TIER_LABEL[user.tier]}</span>
      </div>
      <NameForm key={user.name ?? ""} saved={user.name ?? ""} />
      {canLogOut && (
        <>
          <details className="acctpassword">
            <summary>Zmień hasło</summary>
            <PasswordForm />
          </details>
          {unsent > 0 ? (
            <>
              <p className="status todo">
                Czekają niewysłane zapisy ({unsent}). Wyślij je z siecią przed wylogowaniem.
              </p>
              <button type="button" className="danger" disabled={logout.isPending} onClick={forceLogout}>
                Wyloguj i usuń niewysłane
              </button>
            </>
          ) : (
            <button type="button" disabled={logout.isPending} onClick={() => logout.mutate()}>
              {logout.isPending ? "Wylogowuję…" : "Wyloguj"}
            </button>
          )}
          {logout.error && (
            <p className="error">Nie udało się wylogować: {logout.error.message} Wylogowanie wymaga sieci.</p>
          )}
        </>
      )}
    </section>
  );
}

/** Imię i nazwisko widać w menu zamiast e-maila. Puste pole przywraca e-mail. */
function NameForm({ saved }: { saved: string }) {
  const client = useQueryClient();
  const [name, setName] = useState(saved);
  const save = useMutation({
    ...ONLINE_MUTATION,
    mutationFn: () => api.put<SessionUser>("/api/auth/name", { name }),
    onSuccess: (user) =>
      client.setQueryData<Session>(SESSION_KEY, (session) => (session ? { ...session, user } : session)),
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    if (name.trim() !== saved) save.mutate();
  }

  return (
    <form onSubmit={submit}>
      <label htmlFor="account-name">Imię i nazwisko (widoczne w menu)</label>
      <div className="row">
        <input
          id="account-name"
          autoComplete="name"
          maxLength={NAME_MAX}
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <button type="submit" className="primary" disabled={name.trim() === saved || save.isPending}>
          Zapisz
        </button>
      </div>
      {save.error && (
        <p className="error" role="alert">
          {save.error.message}
        </p>
      )}
    </form>
  );
}

function PasswordForm() {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [repeat, setRepeat] = useState("");
  const change = useMutation({
    ...ONLINE_MUTATION,
    mutationFn: () => api.post<void>("/api/auth/password", { current_password: current, new_password: next }),
    onSuccess: () => {
      setCurrent("");
      setNext("");
      setRepeat("");
    },
  });
  const ready = current && next.length >= PASSWORD_MIN && repeat === next;

  function submit(event: FormEvent) {
    event.preventDefault();
    if (ready) change.mutate();
  }

  return (
    <form onSubmit={submit}>
      <label>
        Obecne hasło
        <input
          type="password"
          autoComplete="current-password"
          value={current}
          onChange={(e) => setCurrent(e.target.value)}
        />
      </label>
      <label>
        Nowe hasło (co najmniej {PASSWORD_MIN} znaków)
        <input type="password" autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} />
      </label>
      <label>
        Powtórz nowe hasło
        <input
          type="password"
          autoComplete="new-password"
          value={repeat}
          onChange={(e) => setRepeat(e.target.value)}
        />
      </label>
      {repeat.length > 0 && repeat !== next && <p className="error">Hasła się różnią.</p>}
      <button type="submit" className="primary" disabled={!ready || change.isPending}>
        Zmień hasło
      </button>
      {change.isSuccess && <p className="status ok">Hasło zmienione.</p>}
      {change.error && <p className="error">{change.error.message}</p>}
    </form>
  );
}

/** Zaproszenia (tylko administrator): jednorazowe kody na konto Free albo Pro. */
export function InvitesCard() {
  const session = useSession();
  const isAdmin = session.data?.user?.is_admin === true;
  const client = useQueryClient();
  const invites = useQuery({
    queryKey: INVITES_KEY,
    queryFn: () => api.get<Invite[]>("/api/auth/invites"),
    enabled: isAdmin,
  });
  const [tier, setTier] = useState<AccountTier>("free");
  const [note, setNote] = useState("");
  const refresh = () => client.invalidateQueries({ queryKey: INVITES_KEY });
  const create = useMutation({
    ...ONLINE_MUTATION,
    mutationFn: () => api.post<Invite>("/api/auth/invites", { tier, note: note.trim() || null }),
    onSuccess: () => {
      setNote("");
      void refresh();
    },
  });
  if (!isAdmin) return null;

  function submit(event: FormEvent) {
    event.preventDefault();
    create.mutate();
  }

  return (
    <section className="card account">
      <h2>Zaproszenia</h2>
      <form onSubmit={submit}>
        <fieldset className="segmented">
          <legend>Plan nowego konta</legend>
          {(["free", "pro"] as const).map((value) => (
            <label key={value} className={tier === value ? "active" : ""}>
              <input type="radio" name="invitetier" checked={tier === value} onChange={() => setTier(value)} />
              {TIER_LABEL[value]}
            </label>
          ))}
        </fieldset>
        <label>
          Dla kogo (widzisz tylko Ty)
          <input
            maxLength={120}
            placeholder="np. Kuba z sekcji"
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
        </label>
        <button type="submit" className="primary" disabled={create.isPending}>
          Utwórz kod
        </button>
        {create.error && <p className="error">{create.error.message}</p>}
      </form>
      {invites.error && <p className="error">{invites.error.message}</p>}
      {invites.data && invites.data.length === 0 && (
        <p className="muted">Nie ma jeszcze kodów. Kod działa raz i wygasa po 14 dniach.</p>
      )}
      {invites.data && invites.data.length > 0 && (
        <ul className="invitelist">
          {invites.data.map((invite) => (
            <InviteRow key={invite.code} invite={invite} onDeleted={refresh} />
          ))}
        </ul>
      )}
    </section>
  );
}

function InviteRow({ invite, onDeleted }: { invite: Invite; onDeleted: () => void }) {
  const [copied, setCopied] = useState(false);
  const remove = useMutation({
    ...ONLINE_MUTATION,
    mutationFn: () => api.delete(`/api/auth/invites/${encodeURIComponent(invite.code)}`),
    onSuccess: onDeleted,
  });
  const expired = !invite.used_at && invite.expires_at !== null && new Date(invite.expires_at) <= new Date();

  async function copy() {
    try {
      await navigator.clipboard.writeText(invite.code);
      setCopied(true);
    } catch {
      window.prompt("Skopiuj kod:", invite.code);
    }
  }

  return (
    <li className={invite.used_at || expired ? "inviterow spent" : "inviterow"}>
      <div className="invitehead">
        <span className="invitecode">{invite.code}</span>
        <span className={invite.tier === "pro" ? "tierbadge pro" : "tierbadge"}>{TIER_LABEL[invite.tier]}</span>
      </div>
      {invite.note && <p className="invitenote">{invite.note}</p>}
      {invite.used_at ? (
        <p className="muted">
          Wykorzystany {shortDate(invite.used_at)}
          {invite.used_by_email ? ` przez ${invite.used_by_email}` : ""}
        </p>
      ) : (
        <>
          <p className="muted">
            {expired
              ? "Wygasł. Usuń go i utwórz nowy."
              : invite.expires_at
                ? `Ważny do ${shortDate(invite.expires_at)}`
                : "Ważny bez terminu"}
          </p>
          <div className="inviteactions">
            {!expired && (
              <button type="button" onClick={() => void copy()}>
                {copied ? "Skopiowano" : "Kopiuj"}
              </button>
            )}
            <button type="button" className="link" disabled={remove.isPending} onClick={() => remove.mutate()}>
              Usuń
            </button>
          </div>
          {remove.error && <p className="error">{remove.error.message}</p>}
        </>
      )}
    </li>
  );
}
