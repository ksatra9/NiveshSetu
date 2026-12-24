import { Localized } from "./locale";
import { useState, useEffect, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { api, clearSession, saveSession, sessionKey, sessionKindKey } from "./api";
import { parseAuthCallback } from "./auth-callback";

export default function Session({
  children,
}: {
  children: (demo: boolean, guest: boolean) => ReactNode;
}) {
  const navigate = useNavigate();
  const [demo, setDemo] = useState<boolean>(),
    [backendReady, setBackendReady] = useState<boolean>(),
    [accountReady, setAccountReady] = useState<boolean>(),
    [active, setActive] = useState(() => !!localStorage.getItem(sessionKey) || localStorage.getItem(sessionKindKey) === "guest"),
    [guest, setGuest] = useState(() => localStorage.getItem(sessionKindKey) === "guest");
  const [error, fail] = useState(""),
    [notice, setNotice] = useState(""),
    [busy, wait] = useState(false),
    [signup, setSignup] = useState(false),
    [accountLogin, setAccountLogin] = useState(false),
    [resetting, setResetting] = useState(false);
  const [recoveryLink, setRecoveryLink] = useState(false);
  const [verificationPending, setVerificationPending] = useState(false);
  const [verificationEmail, setVerificationEmail] = useState("");
  const [sessionChecking, setSessionChecking] = useState(
    () => !!localStorage.getItem(sessionKey) && localStorage.getItem(sessionKindKey) === "account",
  );
  const [dark, setDark] = useState(() => localStorage.getItem("niveshsetu-theme") === "dark");

  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    localStorage.setItem("niveshsetu-theme", dark ? "dark" : "light");
  }, [dark]);

  useEffect(() => {
    const { accessToken, refreshToken, type: authType, error: authError } = parseAuthCallback(window.location);
    const query = new URLSearchParams(window.location.search);
    if (authError) {
      clearSession();
      setActive(false);
      setNotice("That email link has expired or is invalid. Request a new link and try again.");
      setVerificationEmail(query.get("email") || "");
      if (authType === "recovery") {
        setResetting(true);
      } else {
        setVerificationPending(true);
      }
      window.history.replaceState(null, "", window.location.pathname);
    } else if (accessToken && (authType === "recovery" || authType === "signup")) {
      saveSession({ access_token: accessToken, refresh_token: refreshToken });
      localStorage.setItem(sessionKindKey, "account");
      if (authType === "recovery") {
        setRecoveryLink(true);
        setResetting(true);
        setActive(false);
      } else {
        setVerificationPending(false);
        setActive(true);
        navigate("/financial-readiness", { replace: true });
      }
      window.history.replaceState(null, "", window.location.pathname);
    }
    api("health/ready")
      .then(async (d) => {
        setDemo(d.demo); setBackendReady(!!d.ready); setAccountReady(!!d.demo || !!d.auth_configured);
        if (d.ready && localStorage.getItem(sessionKindKey) === "account" && localStorage.getItem(sessionKey) && authType !== "recovery") {
          try {
            await api("auth/me");
            setActive(true);
          } catch {
            clearSession();
            setActive(false);
            fail("Your session expired. Please sign in again.");
          } finally { setSessionChecking(false); }
        } else {
          setSessionChecking(false);
        }
      })
      .catch(() => { setBackendReady(false); setSessionChecking(false); });
    const exit = () => { setActive(false); setGuest(false); };
    window.addEventListener("signed-out", exit);
    return () => window.removeEventListener("signed-out", exit);
  }, []);

  if (active && (guest || (backendReady && !sessionChecking))) return children(demo ?? false, guest);
  if (sessionChecking) return <div className="card authShell" role="status" style={{ maxWidth: 460, margin: "12vh auto" }}><Localized>{"Checking your account session…"}</Localized></div>;

  async function enterGuest() {
    wait(true); fail(""); setNotice("");
    clearSession();
    localStorage.setItem(sessionKindKey, "guest");
    setGuest(true); setActive(true); wait(false);
    navigate("/financial-readiness", { replace: true });
  }

  const chooseAccount = (create: boolean) => {
    setSignup(create); setAccountLogin(!create); setResetting(false); setVerificationPending(false); fail(""); setNotice("");
  };

  return (
    <div className="card stack authShell" style={{ maxWidth: 460, margin: "12vh auto" }}>
      <div className="row authToolbar">
        <button type="button" onClick={() => setDark(v => !v)}><Localized>{dark ? "Light mode" : "Dark mode"}</Localized></button>
      </div>
      <h2><Localized>{"NiveshSetu AI"}</Localized></h2>
      {verificationPending ? (
        <div className="stack" aria-live="polite">
          <p><Localized>{"Check your email for a verification link before signing in. If it expired, request another link."}</Localized></p>
          <label><Localized>{"Email "}</Localized><input type="email" required autoComplete="email" value={verificationEmail} onChange={event => setVerificationEmail(event.target.value)} /></label>
          <button className="primary" type="button" disabled={busy || !verificationEmail.trim()} onClick={async () => {
            wait(true); fail(""); setNotice("");
            try {
              await api("auth/resend-confirmation", { email: verificationEmail.trim() });
              setNotice("If the account still needs verification, a new email has been requested.");
            } catch (e) {
              fail((e as Error).message || "Verification email could not be sent.");
            } finally { wait(false); }
          }}><Localized>{"Resend verification email"}</Localized></button>
          <button type="button" onClick={() => { setVerificationPending(false); setResetting(true); setAccountLogin(false); fail(""); }}><Localized>{"I need a password reset link"}</Localized></button>
          <button type="button" onClick={() => { setVerificationPending(false); setAccountLogin(true); setSignup(false); fail(""); }}><Localized>{"Back to sign in"}</Localized></button>
        </div>
      ) : !(signup || accountLogin || resetting) ? (
        <>
          <p><Localized>{"Explore a sample financial profile with fictional data. The demo stays on this device and does not need an account."}</Localized></p>
          <button className="primary" type="button" disabled={busy} onClick={() => void enterGuest()}>
            <Localized>{"Enter demo"}</Localized>
          </button>
          <button type="button" disabled={!backendReady || accountReady === false} onClick={() => chooseAccount(false)}>
            <Localized>{"Sign in"}</Localized>
          </button>
          <button type="button" disabled={!backendReady || accountReady === false} onClick={() => chooseAccount(true)}>
            <Localized>{"Create account"}</Localized>
          </button>
          {backendReady === undefined && <p role="status"><Localized>{"Checking account services…"}</Localized></p>}
          {backendReady === false && <p role="status"><Localized>{"Account services are temporarily unavailable. You can still enter the demo."}</Localized></p>}
          {backendReady && accountReady === false && <p role="status"><Localized>{"Secure account sign-in is not configured on this deployment. You can still enter the demo."}</Localized></p>}
        </>
      ) : (
            <form className="stack" onSubmit={async (e) => {
              e.preventDefault(); wait(true); fail(""); setNotice("");
              const values: Record<string, FormDataEntryValue> = Object.fromEntries(new FormData(e.currentTarget));
              try {
                if ((signup || recoveryLink) && values.password !== values.confirm_password) {
                  fail(recoveryLink ? "New passwords do not match." : "Passwords do not match.");
                  return;
                }
                delete values.confirm_password;
                if (recoveryLink) {
                  await api("auth/update-password", { password: values.password });
                  clearSession();
                  setRecoveryLink(false); setResetting(false); setSignup(false); setAccountLogin(true);
                  setNotice("Password updated. Sign in with your new password.");
                  return;
                }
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
                  navigate("/financial-readiness", { replace: true });
                } else {
                  setSignup(false); setAccountLogin(false); setResetting(false);
                  setVerificationEmail(String(values.email || ""));
                  setVerificationPending(true);
                  setNotice("Check your email to verify the new account.");
                }
              } catch (e) {
                fail((e as Error).message || "Authentication failed. Please retry.");
              } finally { wait(false); }
            }}>
              {signup && <label><Localized>{"Full name "}</Localized><input required type="text" name="full_name" minLength={2} maxLength={120} autoComplete="name" /></label>}
              {!recoveryLink && <label><Localized>{"Email "}</Localized><input required type="email" name="email" autoComplete="email" /></label>}
              {!resetting && <label><Localized>{"Password "}</Localized><input required type="password" name="password" minLength={signup ? 8 : 1} maxLength={128} autoComplete={signup ? "new-password" : "current-password"} /></label>}
              {signup && <label><Localized>{"Confirm password "}</Localized><input required type="password" name="confirm_password" minLength={8} maxLength={128} autoComplete="new-password" /></label>}
              {recoveryLink && <>
                <label><Localized>{"New password "}</Localized><input required type="password" name="password" minLength={8} maxLength={128} autoComplete="new-password" /></label>
                <label><Localized>{"Confirm new password "}</Localized><input required type="password" name="confirm_password" minLength={8} maxLength={128} autoComplete="new-password" /></label>
              </>}
              {demo && !resetting && <p><Localized>{"Demo accounts use temporary shared storage. Do not enter a real password."}</Localized></p>}
              <button className="primary" disabled={busy}>
                <Localized>{recoveryLink ? "Update password" : resetting ? "Send password reset email" : signup ? "Create account" : "Sign in"}</Localized>
              </button>
              {!signup && !resetting && !recoveryLink && <button type="button" onClick={() => { setResetting(true); setAccountLogin(false); fail(""); setNotice(""); }}><Localized>{"Forgot password?"}</Localized></button>}
              {resetting && <button type="button" onClick={() => {
                if (recoveryLink) { clearSession(); setRecoveryLink(false); setAccountLogin(true); }
                setResetting(false);
              }}><Localized>{"Back to sign in"}</Localized></button>}
              {!resetting && <button type="button" onClick={() => chooseAccount(!signup)}>
                <Localized>{signup ? "Already registered? Sign in" : "Create account"}</Localized>
              </button>}
              {!recoveryLink && <button type="button" onClick={() => { setSignup(false); setAccountLogin(false); setResetting(false); fail(""); setNotice(""); }}><Localized>{"Back to options"}</Localized></button>}
            </form>
      )}
      {notice && <p role="status">{notice}</p>}
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
