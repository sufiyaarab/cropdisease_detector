import { useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api/client";
import type { Session } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { GoogleButton, googleSignInEnabled } from "../components/GoogleButton";
import { Notice } from "../components/ui";
import { validateEmail, validatePassword } from "../lib/validation";

// Matches the account the backend creates at start-up (backend/app/store.py).
const DEMO = { email: "demo@example.com", password: "demo-password" };

type Mode = "login" | "signup";

export function LoginPage() {
  const { session, isGuest, signIn, startGuest } = useAuth();
  const navigate = useNavigate();
  const state = useLocation().state as { from?: string; mode?: Mode } | null;
  const from = state?.from && state.from !== "/login" ? state.from : "/";

  const [mode, setMode] = useState<Mode>(state?.mode ?? "login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [showErrors, setShowErrors] = useState(false);
  const [serverError, setServerError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (session && !isGuest) return <Navigate to={from} replace />;

  // A guest who signs in keeps the scans from this visit: the backend moves them to the account.
  const guestToken = isGuest ? session?.token : undefined;

  const emailCheck = validateEmail(email);
  // Only new passwords get the length rule; logging in just needs something typed.
  const passwordCheck = mode === "signup" ? validatePassword(password) : password ? { ok: true as const } : { ok: false as const, message: "Enter your password." };

  async function finish(request: () => Promise<Session>) {
    setBusy(true);
    setServerError(null);
    try {
      signIn(await request());
      navigate(from, { replace: true });
    } catch (e) {
      setServerError(e instanceof ApiError ? e.message : "Something went wrong. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    setShowErrors(true);
    if (!emailCheck.ok || !passwordCheck.ok) return;
    finish(() => mode === "signup" ? api.signup(email, password, guestToken) : api.login(email, password, guestToken));
  }

  async function continueAsGuest() {
    if (session) return navigate(from, { replace: true });
    setBusy(true);
    try {
      await startGuest();
      navigate("/", { replace: true });
    } catch (e) {
      setServerError(e instanceof ApiError ? e.message : "Something went wrong. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  function switchMode(next: Mode) {
    setMode(next);
    setShowErrors(false);
    setServerError(null);
  }

  return (
    <div className="narrow auth">
      <h1>{mode === "login" ? "Welcome back" : "Create your free account"}</h1>
      <p className="muted">
        {mode === "login"
          ? "Log in to see your saved plants."
          : "Save your plants, track them with new photos, and share outbreak reports with gardeners near you."}
      </p>
      {isGuest && <Notice kind="info">The scans from this visit will be kept in your account.</Notice>}

      <div className="segmented" role="group" aria-label="Log in or sign up">
        <button type="button" aria-pressed={mode === "login"} onClick={() => switchMode("login")}>Log in</button>
        <button type="button" aria-pressed={mode === "signup"} onClick={() => switchMode("signup")}>Sign up</button>
      </div>

      <section className="card form auth-card">
        {serverError && <Notice kind="error">{serverError}</Notice>}
        <GoogleButton mode={mode} onCredential={(credential) => finish(() => api.google(credential, guestToken))} />
        {(googleSignInEnabled || import.meta.env.DEV) && <div className="divider"><span>or use your email</span></div>}

        <form onSubmit={submit} noValidate className="form">
          <label htmlFor="email">Email</label>
          <input id="email" type="email" autoComplete="email" inputMode="email" value={email}
            onChange={(e) => setEmail(e.target.value)}
            aria-invalid={showErrors && !emailCheck.ok} aria-describedby="email-error" />
          <p id="email-error" className="field-error">{showErrors && !emailCheck.ok ? emailCheck.message : ""}</p>

          <label htmlFor="password">Password</label>
          <div className="password-field">
            <input id="password" type={showPassword ? "text" : "password"} value={password}
              autoComplete={mode === "signup" ? "new-password" : "current-password"}
              onChange={(e) => setPassword(e.target.value)}
              aria-invalid={showErrors && !passwordCheck.ok} aria-describedby="password-error" />
            <button type="button" className="reveal" onClick={() => setShowPassword(!showPassword)}
              aria-label={showPassword ? "Hide password" : "Show password"} aria-pressed={showPassword}>
              {showPassword ? "Hide" : "Show"}
            </button>
          </div>
          <p id="password-error" className="field-error">
            {showErrors && !passwordCheck.ok ? passwordCheck.message : mode === "signup" ? "At least 8 characters." : ""}
          </p>

          <button className="btn btn-primary" disabled={busy}>
            {busy ? "Please wait…" : mode === "login" ? "Log in" : "Create account"}
          </button>
        </form>
      </section>

      <button type="button" className="link-btn center" disabled={busy} onClick={continueAsGuest}>
        {isGuest ? "Not now, keep using the app" : "Continue without an account"}
      </button>

      {/* Only shown while developing (npm run dev), never in the built app. */}
      {import.meta.env.DEV && (
        <section className="card center">
          <p className="muted small">Testing? Use the demo account: {DEMO.email} / {DEMO.password}</p>
          <button type="button" className="btn btn-secondary" disabled={busy}
            onClick={() => finish(() => api.login(DEMO.email, DEMO.password, guestToken))}>
            Log in as demo user
          </button>
        </section>
      )}
    </div>
  );
}
