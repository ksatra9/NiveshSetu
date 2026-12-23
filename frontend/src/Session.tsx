import { Localized, translate, useLocale, languages } from "./locale";
import { useState, useEffect, type ReactNode } from "react";
import { api, sessionKey } from "./api";
export default function Session({
  children,
}: {
  children: (demo: boolean) => ReactNode;
}) {
  const [demo, setDemo] = useState<boolean>(),
    [active, setActive] = useState(() => {
      const token = sessionStorage.getItem(sessionKey);
      // Clear only at initial mount. Clearing on every render invalidates the token just after login.
      if (token?.startsWith("demo_token:")) {
        sessionStorage.removeItem(sessionKey);
        return false;
      }
      return !!token;
    });
  const [error, fail] = useState(""),
    [busy, wait] = useState(false),
    [signup, change] = useState(false);
  const { language, setLanguage } = useLocale();
  const [dark, setDark] = useState(() => localStorage.getItem("niveshsetu-theme") === "dark");
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    localStorage.setItem("niveshsetu-theme", dark ? "dark" : "light");
  }, [dark]);
  useEffect(() => {
    api("health/ready")
      .then((d) => setDemo(d.demo))
      .catch(() =>
        fail(
          "Backend unavailable. Start npm run dev:all and check database configuration.",
        ),
      );
    const exit = () => setActive(false);
    window.addEventListener("signed-out", exit);
    return () => window.removeEventListener("signed-out", exit);
  }, []);
  if (active && demo !== undefined) return children(demo);
  return (
    <div className="card stack authShell" style={{ maxWidth: 460, margin: "12vh auto" }}>
      <div className="row authToolbar">
        <label className="languagePicker"><span aria-hidden>文</span>
          <select aria-label="Language" value={language} onChange={e => setLanguage(e.target.value as typeof language)}>
            {languages.map(([id,label]) => <option value={id} key={id}>{label}</option>)}
          </select>
        </label>
        <button type="button" onClick={() => setDark(v => !v)}><Localized>{dark ? "Light mode" : "Dark mode"}</Localized></button>
      </div>
      <h2><Localized>{"NiveshSetu AI"}</Localized></h2>
      {demo === undefined ? (
        !error && <p><Localized>{"Connecting…"}</Localized></p>
      ) : (
        <form
          className="stack"
          onSubmit={async (e) => {
            e.preventDefault();
            wait(true);
            fail("");
            const values = Object.fromEntries(new FormData(e.currentTarget));
            try {
              const result = await api(
                signup ? "auth/signup" : demo ? "auth/login" : "auth/login",
                values,
              );
              if (result.access_token) {
                sessionStorage.setItem(sessionKey, result.access_token);
                setActive(true);
              } else {
                change(false);
                fail("Check your email to confirm registration and sign in.");
              }
            } catch {
              fail(
                "Sign-in failed. Check credentials and backend availability.",
              );
            } finally {
              wait(false);
            }
          }}
        >
          {(!demo || signup) && <>
            {signup && <label><Localized>{"Full name "}</Localized><input required type="text" name="full_name" minLength={2} maxLength={120} autoComplete="name" /></label>}
            <label><Localized>{"Email "}</Localized><input required type="email" name="email" autoComplete="email" /></label>
            <label><Localized>{"Password "}</Localized><input required type="password" name="password" minLength={6} maxLength={128} autoComplete={signup ? "new-password" : "current-password"} /></label>
            {demo && <p><Localized>{"Demo accounts use temporary shared storage. Do not enter a real password."}</Localized></p>}
          </>}
          {demo && !signup && <p><Localized>{"Continue with a shared sample profile, or create a demo profile using sample credentials. Demo data is temporary and shared."}</Localized></p>}
          <button type="button" onClick={() => change(!signup)}>
            <Localized>{signup ? "Already registered? Sign in" : "Create account"}</Localized>
          </button>
          {demo && !signup && <button type="button" onClick={async () => {
            wait(true); fail("");
            try { const result = await api("auth/demo", {}); sessionStorage.setItem(sessionKey, result.access_token); setActive(true); }
            catch { fail("Demo sign-in failed. Please retry."); }
            finally { wait(false); }
          }}><Localized>{"Continue as guest"}</Localized></button>}
          <button className="primary" disabled={busy}>
            <Localized>{signup ? "Create account" : demo ? "Sign in to demo profile" : "Sign in"}</Localized>
          </button>
        </form>
      )}
      {error && <p role="alert"><Localized>{error}</Localized></p>}
    </div>
  );
}
