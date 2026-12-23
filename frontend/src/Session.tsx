import { Localized } from "./locale";
import { useState, useEffect, type ReactNode } from "react";
import { api, clearSession, saveSession, sessionKey, sessionKindKey } from "./api";

export default function Session({
  children,
}: {
  children: (demo: boolean, guest: boolean) => ReactNode;
}) {
  const [demo, setDemo] = useState<boolean>(),
    [active, setActive] = useState(() => !!localStorage.getItem(sessionKey)),
    [guest, setGuest] = useState(() => localStorage.getItem(sessionKindKey) === "guest");
  const [error, fail] = useState(""),
    [notice, setNotice] = useState(""),
    [busy, wait] = useState(false),
    [signup, setSignup] = useState(false),
    [accountLogin, setAccountLogin] = useState(false),
    [resetting, setResetting] = useState(false);
  const [dark, setDark] = useState(() => localStorage.getItem("niveshsetu-theme") === "dark");

  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    localStorage.setItem("niveshsetu-theme", dark ? "dark" : "light");
  }, [dark]);

  useEffect(() => {
    api("health/ready")
      .then((d) => setDemo(d.demo))
      .catch(() => fail("Backend unavailable. Start npm run dev:all and check database configuration."));
    const exit = () => { setActive(false); setGuest(false); };
    window.addEventListener("signed-out", exit);
    return () => window.removeEventListener("signed-out", exit);
  }, []);

  if (active && demo !== undefined) return children(demo, guest);

  async function enterGuest() {
    wait(true); fail(""); setNotice("");
    try {
      const result = await api("auth/demo", {});
      saveSession(result);
      localStorage.setItem(sessionKindKey, "guest");
      setGuest(true); setActive(true);
    } catch (e) {
      fail((e as Error).message || "Demo sign-in failed. Please retry.");
    } finally { wait(false); }
  }

  return (
    <div className="card stack authShell" style={{ maxWidth: 460, margin: "12vh auto" }}>
      <div className="row authToolbar">
        <button type="button" onClick={() => setDark(v => !v)}><Localized>{dark ? "Light mode" : "Dark mode"}</Localized></button>
      </div>
      <h2><Localized>{"NiveshSetu AI"}</Localized></h2>
      {demo === undefined ? (
        !error && <p role="status"><Localized>{"Connecting…"}</Localized></p>
      ) : (
        <>
          {demo && !signup && !accountLogin && !resetting ? (
            <>
              <p><Localized>{"Continue with a shared sample profile, or create a demo profile using sample credentials. Demo data is temporary and shared."}</Localized></p>
              <button className="primary" type="button" disabled={busy} onClick={() => void enterGuest()}>
                <Localized>{"Continue as guest"}</Localized>
              </button>
              <button type="button" onClick={() => { setAccountLogin(true); fail(""); setNotice(""); }}>
                <Localized>{"Sign in to a demo account"}</Localized>
              </button>
              <button type="button" onClick={() => { setSignup(true); fail(""); setNotice(""); }}>
                <Localized>{"Create account"}</Localized>
              </button>
            </>
          ) : (
            <form className="stack" onSubmit={async (e) => {
              e.preventDefault(); wait(true); fail(""); setNotice("");
              const values: Record<string, FormDataEntryValue> = Object.fromEntries(new FormData(e.currentTarget));
              try {
                if (resetting) {
                  await api("auth/reset-password", { email: values.email });
                  setNotice("If that account exists, a password reset email has been requested.");
                  setResetting(false);
                  return;
                }
                if (signup) values.preferred_language = localStorage.getItem("niveshsetu-language") || "en";
                const result = await api(signup ? "auth/signup" : "auth/login", values);
                if (result.access_token) {
                  saveSession(result);
                  localStorage.setItem(sessionKindKey, "account");
                  setGuest(false); setActive(true);
                } else {
                  setSignup(false); setAccountLogin(false);
                  setNotice("Check your email to confirm registration, then sign in.");
                }
              } catch (e) {
                fail((e as Error).message || "Authentication failed. Please retry.");
              } finally { wait(false); }
            }}>
              {signup && <label><Localized>{"Full name "}</Localized><input required type="text" name="full_name" minLength={2} maxLength={120} autoComplete="name" /></label>}
              <label><Localized>{"Email "}</Localized><input required type="email" name="email" autoComplete="email" /></label>
              {!resetting && <label><Localized>{"Password "}</Localized><input required type="password" name="password" minLength={signup ? 6 : 1} maxLength={128} autoComplete={signup ? "new-password" : "current-password"} /></label>}
              {demo && !resetting && <p><Localized>{"Demo accounts use temporary shared storage. Do not enter a real password."}</Localized></p>}
              <button className="primary" disabled={busy}>
                <Localized>{resetting ? "Send password reset email" : signup ? "Create account" : "Sign in"}</Localized>
              </button>
              {!signup && !resetting && <button type="button" onClick={() => { setResetting(true); setAccountLogin(false); fail(""); setNotice(""); }}><Localized>{"Forgot password?"}</Localized></button>}
              {resetting && <button type="button" onClick={() => setResetting(false)}><Localized>{"Back to sign in"}</Localized></button>}
              {!resetting && <button type="button" onClick={() => { setSignup(v => !v); setAccountLogin(true); fail(""); setNotice(""); }}>
                <Localized>{signup ? "Already registered? Sign in" : "Create account"}</Localized>
              </button>}
              {demo && <button type="button" onClick={() => { setSignup(false); setAccountLogin(false); setResetting(false); fail(""); setNotice(""); }}><Localized>{"Back to demo options"}</Localized></button>}
            </form>
          )}
        </>
      )}
      {notice && <p role="status">{notice}</p>}
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
