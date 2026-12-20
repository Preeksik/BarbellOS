import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { type Session, api } from "../../lib/api";
import { ONLINE_MUTATION, SESSION_KEY, rememberAccount } from "../../lib/offline";

type Mode = "login" | "register";

const MODES: { id: Mode; label: string }[] = [
  { id: "login", label: "Zaloguj się" },
  { id: "register", label: "Mam zaproszenie" },
];

/** Długość hasła jak w `core/accounts.py` (serwer sprawdza to samo). */
const PASSWORD_MIN = 10;

/**
 * Logowanie e-mailem i hasłem albo założenie konta z kodem zaproszenia (etap 8).
 * Tryb jest stanem, a nie adresem (zasada 11). Obie akcje wymagają sieci.
 */
export function LoginForm() {
  const [mode, setMode] = useState<Mode>("login");
  const client = useQueryClient();

  // Inne konto niż to, którego dane są w telefonie: dane poprzedniej osoby znikają, a
  // przeładowanie zatrzymuje jej zapisy ponawiane w tle.
  async function signedIn(session: Session) {
    if (session.user && (await rememberAccount(session.user.id, client))) {
      window.location.reload();
      return;
    }
    client.setQueryData(SESSION_KEY, session);
  }

  return (
    <section className="card loginform">
      <fieldset className="segmented">
        <legend className="visually-hidden">Logowanie albo nowe konto</legend>
        {MODES.map(({ id, label }) => (
          <label key={id} className={mode === id ? "active" : ""}>
            <input type="radio" name="authmode" checked={mode === id} onChange={() => setMode(id)} />
            {label}
          </label>
        ))}
      </fieldset>
      {mode === "login" ? <SignIn onDone={signedIn} /> : <Register onDone={signedIn} />}
    </section>
  );
}

function SignIn({ onDone }: { onDone: (session: Session) => Promise<void> }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const login = useMutation({
    ...ONLINE_MUTATION,
    mutationFn: () => api.post<Session>("/api/auth/login", { email: email.trim(), password }),
    onSuccess: onDone,
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    login.mutate();
  }

  return (
    <form onSubmit={submit}>
      <label>
        E-mail
        <input
          type="email"
          autoComplete="username"
          autoCapitalize="none"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
      </label>
      <label>
        Hasło
        <input
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
      </label>
      <button type="submit" className="primary" disabled={!email.trim() || !password || login.isPending}>
        {login.isPending ? "Loguję…" : "Zaloguj"}
      </button>
      {login.error && <p className="error">{login.error.message}</p>}
    </form>
  );
}

function Register({ onDone }: { onDone: (session: Session) => Promise<void> }) {
  const [code, setCode] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [repeat, setRepeat] = useState("");
  const register = useMutation({
    ...ONLINE_MUTATION,
    mutationFn: () =>
      api.post<Session>("/api/auth/register", { invite_code: code.trim(), email: email.trim(), password }),
    onSuccess: onDone,
  });

  const tooShort = password.length > 0 && password.length < PASSWORD_MIN;
  const mismatch = repeat.length > 0 && repeat !== password;
  const ready =
    code.trim() && email.trim() && password.length >= PASSWORD_MIN && repeat === password;

  function submit(event: FormEvent) {
    event.preventDefault();
    if (ready) register.mutate();
  }

  return (
    <form onSubmit={submit}>
      <label>
        Kod zaproszenia
        <input
          autoComplete="one-time-code"
          autoCapitalize="characters"
          spellCheck={false}
          placeholder="XXXX-XXXX-XXXX"
          value={code}
          onChange={(e) => setCode(e.target.value)}
        />
      </label>
      <label>
        E-mail
        <input
          type="email"
          autoComplete="username"
          autoCapitalize="none"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
      </label>
      <label>
        Hasło
        <input
          type="password"
          autoComplete="new-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
      </label>
      <label>
        Powtórz hasło
        <input
          type="password"
          autoComplete="new-password"
          value={repeat}
          onChange={(e) => setRepeat(e.target.value)}
        />
      </label>
      {tooShort && <p className="muted">Hasło musi mieć co najmniej {PASSWORD_MIN} znaków.</p>}
      {mismatch && <p className="error">Hasła się różnią.</p>}
      <button type="submit" className="primary" disabled={!ready || register.isPending}>
        {register.isPending ? "Zakładam konto…" : "Załóż konto"}
      </button>
      {register.error && <p className="error">{register.error.message}</p>}
    </form>
  );
}
