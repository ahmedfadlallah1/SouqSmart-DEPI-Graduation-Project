import { useEffect, useRef, useState } from "react";
import { saveSessionToken, signInWithGoogle } from "../api.js";

const GOOGLE_CLIENT_ID = import.meta.env.VITE_GOOGLE_CLIENT_ID || "";
const CLIENT_ID_IS_SET = /^[a-z0-9-]+\.apps\.googleusercontent\.com$/i.test(GOOGLE_CLIENT_ID);
let googleScriptPromise;
const SCRIPT_ID = "google-identity-services";

function loadGoogleScript() {
  if (window.google?.accounts?.id) return Promise.resolve();
  if (googleScriptPromise) return googleScriptPromise;
  googleScriptPromise = new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.id = SCRIPT_ID;
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.defer = true;
    script.onload = () => {
      if (window.google?.accounts?.id) resolve();
      else reject(new Error("Google sign-in did not initialize. Check your connection and try again."));
    };
    script.onerror = () => reject(new Error("Could not load Google sign-in. Check your connection and try again."));
    document.head.appendChild(script);
  }).catch((error) => {
    document.getElementById(SCRIPT_ID)?.remove();
    googleScriptPromise = undefined;
    throw error;
  });
  return googleScriptPromise;
}

export default function LoginPage({ onLogin }) {
  const buttonRef = useRef(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    if (!CLIENT_ID_IS_SET) return;
    let cancelled = false;
    setError("");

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
      .catch((problem) => { if (!cancelled) setError(problem.message); });

    return () => { cancelled = true; };
  }, [onLogin, retry]);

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
              Authorized JavaScript origin: <code>{window.location.origin}</code>.
            </p>
          </div>
        )}

        {error && <div role="alert"><p className="error">{error}</p>
          {CLIENT_ID_IS_SET && <button type="button" className="secondary" onClick={() => setRetry(n => n + 1)}>Try again</button>}
        </div>}
      </div>
      <p className="small login-footer">Signing in keeps your conversations separate. Local admins can see request activity.</p>
    </div>
  );
}
