import { Localized, translate } from "./locale";
import { useState, useEffect, type ReactNode } from "react";
import { api, sessionKey } from "./api";
import { LanguagePicker } from "./locale";
export default function Session({
  children,
}: {
  children: (demo: boolean) => ReactNode;
}) {
  const [demo, setDemo] = useState<boolean>(),
    [active, setActive] = useState(!!sessionStorage.getItem(sessionKey));
  const [error, fail] = useState(""),
    [busy, wait] = useState(false),
    [signup, change] = useState(false);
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
    <div className="card stack" style={{ maxWidth: 460, margin: "12vh auto" }}>
      <LanguagePicker />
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
                demo ? "auth/demo" : signup ? "auth/signup" : "auth/login",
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
          {demo ? (
            <p><Localized>{"Shared synthetic demo. Use sample details only. With live AI enabled, Gemini and Sarvam process messages or audio. All investments are virtual. Demo balances reset on server restart. "}</Localized></p>
          ) : (
            <>
              <label><Localized>{"Email "}</Localized><input required type="email" name="email" />
              </label>
              <label><Localized>{"Password "}</Localized><input required type="password" minLength={6} name="password" />
              </label>
              <button type="button" onClick={() => change(!signup)}>
                <Localized>{signup ? "Already registered? Sign in" : "Create account"}</Localized>
              </button>
            </>
          )}
          <button className="primary" disabled={busy}>
            <Localized>{demo ? "Enter demo" : signup ? "Sign up" : "Sign in"}</Localized>
          </button>
        </form>
      )}
      {error && <p role="alert"><Localized>{error}</Localized></p>}
    </div>
  );
}
