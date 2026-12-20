import { useState, useEffect, type ReactNode } from "react";
import { api, sessionKey } from "./api";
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
      <a href="/">← Pehla Kadam</a>
      <h2>NiveshSetu AI</h2>
      {demo === undefined ? (
        !error && <p>Connecting…</p>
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
            <p>
              Shared synthetic demo. Use sample details only. With live AI
              enabled, Gemini and Sarvam process messages or audio. All
              investments are virtual. Demo balances reset on server restart.
            </p>
          ) : (
            <>
              <label>
                Email
                <input required type="email" name="email" />
              </label>
              <label>
                Password
                <input required type="password" minLength={6} name="password" />
              </label>
              <button type="button" onClick={() => change(!signup)}>
                {signup ? "Already registered? Sign in" : "Create account"}
              </button>
            </>
          )}
          <button className="primary" disabled={busy}>
            {demo ? "Enter demo" : signup ? "Sign up" : "Sign in"}
          </button>
        </form>
      )}
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
