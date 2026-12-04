import { usePrefs } from "../preferences.jsx";
import { useEffect, useRef, useState } from "react";
import { fetchAuthConfig, signInWithGoogle } from "../api.js";

let googleScriptPromise;
const SCRIPT_ID = "google-identity-services";
const CLIENT_ID_PATTERN = /^[a-z0-9-]+\.apps\.googleusercontent\.com$/i;

function loadGoogleScript() {
  if (window.google?.accounts?.id) return Promise.resolve();
  if (googleScriptPromise) return googleScriptPromise;
  googleScriptPromise = new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.id = SCRIPT_ID;
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    const failed = () => reject(new Error("Could not load Google sign-in. Check your connection and try again."));
    const timeout = window.setTimeout(failed, 8000);
    script.onload = () => {
      clearTimeout(timeout);
      if (window.google?.accounts?.id) resolve();
      else failed();
    };
    script.onerror = () => { clearTimeout(timeout); failed(); };
    document.head.appendChild(script);
  }).catch((error) => {
    document.getElementById(SCRIPT_ID)?.remove();
    googleScriptPromise = undefined;
    throw error;
  });
  return googleScriptPromise;
}

export default function LoginPage({ onLogin, purpose, returnTo, failedRedirect }) {
  const { t, language, theme } = usePrefs();
  const shopPurpose = {
    wishlist:t("Wishlist","المفضلة"), cart:t("Cart","السلة"),
    orders:t("Orders","طلباتي"), profile:t("your profile","ملفك الشخصي"),
  }[purpose];
  const buttonRef = useRef(null);
  const returnRef = useRef(returnTo);
  returnRef.current = returnTo;
  const [error, setError] = useState(failedRedirect ? "signin" : "");
  const [status, setStatus] = useState("loading");
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setStatus("loading");
    async function setup() {
      try {
        const config = await fetchAuthConfig();
        if (cancelled) return;
        if (!CLIENT_ID_PATTERN.test(config.google_client_id || "")) {
          setStatus("unavailable");
          return;
        }
        await loadGoogleScript();
        if (cancelled || !buttonRef.current) return;
        const mobile = navigator.userAgentData?.mobile ||
          /Android|iPhone|iPad|iPod/i.test(navigator.userAgent) ||
          matchMedia("(pointer: coarse) and (max-width: 850px)").matches;
        const redirect = config.google_redirect && mobile;
        window.google.accounts.id.initialize({
          client_id: config.google_client_id,
          ...(redirect ? {
            ux_mode: "redirect",
            login_uri: new URL("/api/v1/auth/google/callback", window.location.origin).href,
          } : {
            ux_mode: "popup",
            callback: async (response) => {
              if (cancelled) return;
              setError("");
              setStatus("signing-in");
              try {
                if (!response.credential) throw new Error("No Google credential");
                const { user } = await signInWithGoogle(response.credential);
                if (!user?.sub) throw new Error("No signed-in account");
                if (!cancelled) onLogin(user);
              } catch {
                if (!cancelled) { setError("signin"); setStatus("ready"); }
              }
            },
          }),
        });
        buttonRef.current.replaceChildren();
        window.google.accounts.id.renderButton(buttonRef.current, {
          type: "standard", theme: theme === "dark" ? "filled_black" : "outline",
          locale: language, size: "large", text: "signin_with", shape: "pill",
          width: Math.max(150, Math.min(300, buttonRef.current.clientWidth || 280)),
          ...(redirect ? { click_listener: () => {
            try { sessionStorage.setItem("souqsmartGoogleReturn", returnRef.current); } catch { /* Use the default route. */ }
          }} : {}),
        });
        setStatus("ready");
      } catch {
        if (!cancelled) { setError("load"); setStatus("unavailable"); }
      }
    }
    setup();
    return () => { cancelled = true; };
  }, [onLogin, retry, language, theme]);

  return <main className="page login-page">
    <div className="login-card">
      <h1>{t("Shop smarter","اشتري بذكاء")}</h1>
      <p className="login-subtitle">{shopPurpose
        ? t("Sign in to open " + shopPurpose + ".", "سجّل الدخول عشان تفتح " + shopPurpose + ".")
        : t("Sign in to use the shopping assistant.", "سجّل الدخول عشان تستخدم مساعد التسوّق.")}</p>
      <div ref={buttonRef} className="google-button" hidden={["loading", "unavailable"].includes(status)} />
      {status === "loading" && <p className="small" role="status">{t("Loading Google sign-in…", "جاري تحميل تسجيل الدخول بجوجل…")}</p>}
      {status === "signing-in" && <p className="small" role="status">{t("Signing you in…","جاري تسجيل الدخول…")}</p>}
      {status === "unavailable" && !error && <p className="setup-note">{t("Google sign-in is not configured yet.","تسجيل الدخول بجوجل لسه مش متضبط.")}</p>}
      {error && <div role="alert"><p className="error">{error === "load"
        ? t("Could not load Google sign-in. Check your connection.", "تعذّر تحميل تسجيل الدخول بجوجل. اتأكد من الإنترنت.")
        : t("Could not finish Google sign-in. Please try again.", "تسجيل الدخول بجوجل ما اكتملش. جرّب تاني.")}</p>
        <button type="button" className="secondary" onClick={() => { setError(""); setRetry(n=>n+1); }}>{t("Try again","حاول تاني")}</button>
      </div>}
      <a href="#/">{t("Continue browsing products","كمّل تصفّح المنتجات")}</a>
    </div>
  </main>;
}
