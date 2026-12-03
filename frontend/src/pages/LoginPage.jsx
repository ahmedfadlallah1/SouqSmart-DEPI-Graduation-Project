import { useEffect, useRef, useState } from "react";
import { saveSessionToken, signInWithGoogle } from "../api.js";

const GOOGLE_CLIENT_ID = import.meta.env.VITE_GOOGLE_CLIENT_ID || "";
const CLIENT_ID_IS_SET = GOOGLE_CLIENT_ID && !GOOGLE_CLIENT_ID.startsWith("your_");
const SCRIPT_ID = "google-identity-services";

function loadGoogleScript() {
  if (window.google?.accounts?.id) return Promise.resolve();
  const existing = document.getElementById(SCRIPT_ID);
  if (existing) {
    return new Promise((resolve, reject) => {
      existing.addEventListener("load", resolve, { once: true });
      existing.addEventListener("error", () => reject(new Error("Could not load Google sign-in.")), { once: true });
    });
  }
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.id = SCRIPT_ID;
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.defer = true;
    script.onload = resolve;
    script.onerror = () => reject(new Error("Could not load Google sign-in."));
    document.head.appendChild(script);
  });
}

export default function LoginPage({ onLogin }) {
  const buttonRef = useRef(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!CLIENT_ID_IS_SET) return;
    let cancelled = false;

    loadGoogleScript()
      .then(() => {
        if (cancelled || !buttonRef.current) return;
        window.google.accounts.id.initialize({
          client_id: GOOGLE_CLIENT_ID,
          callback: async (response) => {
            setError("");
            setLoading(true);
            try {
              const data = await signInWithGoogle(response.credential);
              saveSessionToken(data.token);
              onLogin(data.user);
            } catch (problem) {
              setError(problem.message);
            } finally {
              setLoading(false);
            }
          },
        });
        window.google.accounts.id.renderButton(buttonRef.current, {
          type: "standard",
          theme: "outline",
          size: "large",
          text: "signin_with",
          shape: "pill",
          width: 300,
        });
      })
      .catch((problem) => setError(problem.message));

    return () => { cancelled = true; };
  }, [onLogin]);

  return (
    <div className="page login-page">
      <div className="login-card">
        <h1>SouqSmart</h1>
        <p className="login-subtitle">Sign in to chat with the smart shopping assistant.</p>

        {CLIENT_ID_IS_SET && (
          <>
            <div ref={buttonRef} className="google-button" />
            {loading && <p className="small">Signing you in...</p>}
          </>
        )}

        {!CLIENT_ID_IS_SET && (
          <div className="setup-note">
            <strong>Google login is not configured yet.</strong>
            <p>
              Add <code>VITE_GOOGLE_CLIENT_ID</code> to <code>frontend/.env.local</code> and{" "}
              <code>GOOGLE_CLIENT_ID</code> to the project <code>.env</code>, then restart both servers.
            </p>
            <p className="small">
              Create the OAuth client at console.cloud.google.com → APIs &amp; Services → Credentials.
              Authorised JavaScript origin: <code>http://localhost:5173</code>.
            </p>
          </div>
        )}

        {error && <p className="error">{error}</p>}
      </div>
      <p className="small login-footer">Your email is only used to keep your conversations separate.</p>
    </div>
  );
}
