// "Sign in with Google" using Google Identity Services (the official Google button).
// Google gives us an ID token; the backend checks it (POST /auth/google). Setup: docs/google-sign-in.md.
import { useEffect, useRef, useState } from "react";

const CLIENT_ID = import.meta.env.VITE_GOOGLE_CLIENT_ID as string | undefined;
const SCRIPT_URL = "https://accounts.google.com/gsi/client";

interface GoogleId {
  initialize(options: {
    client_id: string;
    callback: (response: { credential: string }) => void;
    ux_mode?: "popup" | "redirect";
    cancel_on_tap_outside?: boolean;
  }): void;
  renderButton(parent: HTMLElement, options: Record<string, string | number>): void;
}

declare global {
  interface Window {
    google?: { accounts: { id: GoogleId } };
  }
}

let scriptLoad: Promise<void> | null = null;

function loadGoogleScript(): Promise<void> {
  if (window.google?.accounts?.id) return Promise.resolve();
  scriptLoad ??= new Promise<void>((resolve, reject) => {
    const script = document.createElement("script");
    script.src = SCRIPT_URL;
    script.async = true;
    script.onload = () => resolve();
    script.onerror = () => {
      scriptLoad = null; // allow a retry on the next visit
      reject(new Error("Google sign-in could not load."));
    };
    document.head.appendChild(script);
  });
  return scriptLoad;
}

export const googleSignInEnabled = !!CLIENT_ID;

export function GoogleButton({ mode, onCredential }: { mode: "login" | "signup"; onCredential: (credential: string) => void }) {
  const box = useRef<HTMLDivElement>(null);
  const callback = useRef(onCredential);
  callback.current = onCredential;
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!CLIENT_ID) return;
    let cancelled = false;
    loadGoogleScript()
      .then(() => {
        const google = window.google?.accounts.id;
        if (cancelled || !box.current || !google) return;
        google.initialize({
          client_id: CLIENT_ID,
          callback: (response) => callback.current(response.credential),
          ux_mode: "popup",
          cancel_on_tap_outside: true,
        });
        box.current.innerHTML = "";
        google.renderButton(box.current, {
          type: "standard",
          theme: "outline",
          size: "large",
          shape: "rectangular",
          text: mode === "signup" ? "signup_with" : "signin_with",
          logo_alignment: "center",
          width: Math.max(200, Math.min(400, box.current.offsetWidth || 320)),
        });
      })
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [mode]);

  if (!CLIENT_ID) {
    // Only developers see this; in the built app the button is simply hidden until it is set up.
    return import.meta.env.DEV
      ? <p className="muted small center">Google sign-in is off. Add VITE_GOOGLE_CLIENT_ID to frontend/.env.local (docs/google-sign-in.md).</p>
      : null;
  }
  if (failed) return <p className="muted small center">Google sign-in could not load. Check your connection, or use your email below.</p>;
  return <div ref={box} className="google-btn" />;
}
