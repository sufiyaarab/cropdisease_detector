import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link, Outlet, useLocation } from "react-router-dom";
import { api, ApiError, loadSession, setSessionExpiredHandler, storeSession } from "../api/client";
import type { Session } from "../api/types";
import { Notice } from "../components/ui";

interface AuthValue {
  session: Session | null;
  /** true while using the app without an account. */
  isGuest: boolean;
  signIn: (session: Session) => void;
  signOut: () => void;
  /** Starts a guest session (or returns the one already starting). */
  startGuest: () => Promise<Session>;
}

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(loadSession);
  const starting = useRef<Promise<Session> | null>(null);

  const signIn = useCallback((next: Session) => {
    storeSession(next);
    setSession(next);
  }, []);

  const signOut = useCallback(() => {
    api.logout().catch(() => {}); // best effort; the local session is cleared either way
    storeSession(null);
    setSession(null);
  }, []);

  const startGuest = useCallback(() => {
    // Only one request at a time, even when several pages ask at once.
    starting.current ??= api.guest()
      .then((guest) => { signIn(guest); return guest; })
      .finally(() => { starting.current = null; });
    return starting.current;
  }, [signIn]);

  useEffect(() => {
    setSessionExpiredHandler(() => {
      storeSession(null);
      setSession(null);
    });
  }, []);

  const value = useMemo(
    () => ({ session, isGuest: !!session?.is_guest, signIn, signOut, startGuest }),
    [session, signIn, signOut, startGuest],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside AuthProvider");
  return value;
}

/** Wraps the pages anyone can use. People without a session get a guest session automatically, no login needed. */
export function RequireSession() {
  const { session, startGuest } = useAuth();
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (session) return;
    setError(null);
    startGuest().catch((e) => setError(e instanceof ApiError ? e.message : "Something went wrong. Please try again."));
  }, [session, startGuest, attempt]);

  if (session) return <Outlet />;
  if (error) {
    return (
      <Notice kind="error">
        <p>{error}</p>
        <button className="btn btn-secondary" onClick={() => setAttempt((n) => n + 1)}>Try again</button>
      </Notice>
    );
  }
  return <p className="muted center" aria-live="polite">Getting things ready…</p>;
}

/** Wraps the pages that need an account (My plants). Guests see why, with sign-up and log-in buttons. */
export function RequireAccount() {
  const { session } = useAuth();
  const location = useLocation();
  if (session && !session.is_guest) return <Outlet />;
  return <AccountNeeded from={location.pathname + location.search} />;
}

export function AccountNeeded({ from, title = "Save your plants with a free account" }: { from: string; title?: string }) {
  return (
    <section className="card account-needed">
      <span className="account-icon" aria-hidden="true">🔒</span>
      <h1>{title}</h1>
      <p className="muted">
        With an account you can save plants, add new photos over time and see how they are doing.
        The scans from this visit come with you.
      </p>
      <Link className="btn btn-primary" to="/login" state={{ from, mode: "signup" }}>Create a free account</Link>
      <Link className="btn btn-secondary" to="/login" state={{ from }}>I already have an account</Link>
    </section>
  );
}
