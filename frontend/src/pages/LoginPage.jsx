import { usePrefs } from "../preferences.jsx";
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

export default function LoginPage({ onLogin, purpose }) {
  const { t, issue, language, theme } = usePrefs();
  const shopPurpose = {wishlist:t("Wishlist","المفضلة"),cart:t("Cart","السلة"),orders:t("Orders","طلباتي")}[purpose];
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
        buttonRef.current.replaceChildren();
        window.google.accounts.id.renderButton(buttonRef.current, {
          type: "standard",
          theme: theme === "dark" ? "filled_black" : "outline",
          locale: language,
          size: "large",
          text: "signin_with",
          shape: "pill",
          width: Math.min(300, buttonRef.current.clientWidth),
        });
      })
      .catch((problem) => { if (!cancelled) setError(problem.message); });

    return () => { cancelled = true; };
  }, [onLogin, retry, language, theme]);


  return <main className="page login-page">
    <div className="login-card">
      <h1>{t("Shop smarter","اشتري بذكاء")}</h1>
      <p className="login-subtitle">{shopPurpose ? t("Sign in to open " + shopPurpose + ".", "سجّل الدخول عشان تفتح " + shopPurpose + ".") : t("Sign in to chat with the shopping assistant.","سجّل الدخول عشان تتكلم مع مساعد التسوّق.")}</p>
      {CLIENT_ID_IS_SET ? <><div ref={buttonRef} className="google-button" />
        {loading && <p className="small">{t("Signing you in…","جاري تسجيل الدخول…")}</p>}</> :
        <p className="setup-note">{t("Google sign-in is not configured yet.","تسجيل الدخول بجوجل لسه مش متضبط.")}</p>}
      {error && <div role="alert"><p className="error">{issue(error)}</p>
        {CLIENT_ID_IS_SET && <button type="button" className="secondary" onClick={()=>setRetry(n=>n+1)}>{t("Try again","حاول تاني")}</button>}
      </div>}
    </div>
    <p className="small login-footer">{t("Your chat history is scoped to your account.","محادثاتك محفوظة بشكل منفصل حسب حسابك.")}</p>
  </main>;
}
