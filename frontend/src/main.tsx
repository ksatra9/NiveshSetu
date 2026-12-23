import { Localized, translate } from "./locale";
import { useMemo, useState, useEffect, lazy, Suspense } from "react";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  NavLink,
  Routes,
  Route,
  Navigate,
  useLocation,
} from "react-router-dom";
import {
  BookOpen,
  Scale,
  Gauge,
  Layers,
  Coins,
  ChartNoAxesCombined,
  ChartPie,
  Sparkles,
  Menu,
  PencilLine,
  ChevronsUpDown,
  FlaskConical,
  Moon,
  Sun,
} from "lucide-react";
import { initial, type Demo } from "./demo";
import Session from "./Session";
import {
  api,
  clearSession,
  mapData,
  saveProfile,
  WorkspaceContext,
  type Workspace,
} from "./api";
import { Context, Editor, Modal } from "./ui";
import Readiness from "./Readiness";

import "@fontsource-variable/plus-jakarta-sans";
import "./style.css";
import "./design.css";
import "./conversation.css";
import "./responsive.css";
import "./journey/journey.css";
import "./theme.css";
import { money } from "./math";
import { Target, ArrowUpRight } from "lucide-react";
import { LanguagePicker, LocaleProvider, useLocale, languages, type Locale } from "./locale";
const Learn = lazy(async () => ({ default: (await import("./journey/Pages")).Learn }));
const Compare = lazy(async () => ({ default: (await import("./journey/Pages")).Compare }));
const Chat = lazy(async () => ({ default: (await import("./Chat")).default }));
const Twin = lazy(async () => ({
  default: (await import("./Dashboards")).Twin,
}));
const Shadow = lazy(async () => ({
  default: (await import("./Dashboards")).Shadow,
}));
const Sip = lazy(async () => ({ default: (await import("./Dashboards")).Sip }));
const Analytics = lazy(async () => ({
  default: (await import("./Dashboards")).Analytics,
}));
const pages = [
  [
    "/financial-readiness",
    "My Money Overview",
    Gauge,
    Readiness,
    "Here’s your monthly overview",
  ],
  [
    "/learn-investing",
    "Learn Investing",
    BookOpen,
    Learn,
    "Short lessons, simple examples and a quiz you can retry.",
  ],
  [
    "/compare-options",
    "Compare Options",
    Scale,
    Compare,
    "See how bank deposits, gold and mutual funds work side by side.",
  ],
  [
    "/digital-twin",
    "Try a Scenario",
    Layers,
    Twin,
    "Explore how a sudden change could affect your finances.",
  ],
  [
    "/shadow-investment",
    "Practise Investing",
    Coins,
    Shadow,
    "Explore how virtual contributions might work. No real money is moved.",
  ],
  [
    "/adaptive-sip",
    "Monthly Investment Planner",
    ChartNoAxesCombined,
    Sip,
    "Compare fixed monthly contributions with a flexible schedule.",
  ],
  [
    "/analytics",
    "Money Insights",
    ChartPie,
    Analytics,
    "Explore spending, savings and virtual portfolio trends.",
  ],
  [
    "/ai-companion",
    "Ask NiveshSetu",
    Sparkles,
    Chat,
    "Learn at your own pace with guided examples.",
  ],
] as const;
function ThemeToggle() {
  const [dark, setDark] = useState(() => localStorage.getItem("niveshsetu-theme") === "dark");
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    localStorage.setItem("niveshsetu-theme", dark ? "dark" : "light");
  }, [dark]);
  return <button aria-label={dark ? "Switch to light mode" : "Switch to dark mode"}
    title={dark ? "Light mode" : "Dark mode"} onClick={() => setDark(v => !v)}>
    {dark ? <Sun size={17} /> : <Moon size={17} />}
  </button>;
}
function App({ guest }: { guest: boolean }) {
  const { language, setLanguage } = useLocale();
  const [data, assign] = useState<Workspace>(),
    [error, fail] = useState(""),
    [busy, wait] = useState(false),
    [rate, setRate] = useState(5);
  const demo = useMemo(() => {
    if (!data) return initial;
    const mapped = mapData(data, rate);
    // A guest always gets a useful, local synthetic snapshot even if the API
    // has no seeded workspace yet. Registered accounts remain tied to their API data.
    return guest && !data.financial ? { ...initial, p: { ...initial.p, name: "Guest Learner" }, rate } : mapped;
  }, [data, rate, guest]);
  const [menu, open] = useState(false),
    [editing, edit] = useState(false),
    [version, bump] = useState(0),
    [toast, tell] = useState("");
  const { pathname, hash } = useLocation(),
    page = pages.find((p) => p[0] === pathname.replace(/\/$/, "")) || pages[0];
  useEffect(() => {
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView();
    else window.scrollTo(0, 0);
    document.title = page[1] + " | NiveshSetu AI";
  }, [page, hash]);
  useEffect(() => {
    if (toast) {
      const timer = setTimeout(() => tell(""), 3000);
      return () => clearTimeout(timer);
    }
  }, [toast]);
  async function refresh() {
    const fresh = await api<Workspace>("workspace");
    assign(fresh);
  }
  useEffect(() => {
    refresh().catch((e) => fail(e.message));
  }, []);
  useEffect(() => {
    const preferred = data?.profile?.preferred_language;
    if (!guest && !localStorage.getItem("niveshsetu-language") && languages.some(([code]) => code === preferred)) {
      setLanguage(preferred as Locale);
    }
  }, [data?.profile?.preferred_language, guest, setLanguage]);
  useEffect(() => {
    if (data && !guest && !data.financial) edit(true);
  }, [data, guest]);
  async function run(fn: () => Promise<unknown>, msg: string) {
    if (busy) return false;
    wait(true);
    fail("");
    try {
      await fn();
      await refresh();
      tell(msg);
      return true;
    } catch (e) {
      fail((e as Error).message);
      return false;
    } finally {
      wait(false);
    }
  }
  if (!data)
    return (
      <div className="card" role="status">
        <Localized>{error || "Loading your workspace…"}</Localized>
        {error && <button onClick={() => location.reload()}><Localized>{"Retry"}</Localized></button>}
      </div>
    );
  const current = data;
  async function update(d: Partial<Demo>, msg = "") {
    if (d.rate !== undefined) setRate(d.rate);
    if (!d.p && !d.tx) return true;
    return run(async () => {
      if (d.p) await saveProfile(d.p, current);
      if (d.tx) {
        const transactions = d.tx.slice(demo.tx.length).map((t) => ({
          amount: t.paise / 100,
          category: t.category,
          merchant_name: t.merchant,
          transaction_type: "debit",
          transaction_at: t.date + "T12:00:00Z",
          source: guest ? "synthetic" : "manual_entry",
          external_event_id: JSON.stringify([
            t.date,
            t.merchant,
            t.paise,
            t.category,
          ]),
        }));
        if (transactions.length) {
          const result = await api("dashboards/analytics/transactions", {
            transactions,
          });
          if (!result.inserted_count)
            throw Error("Duplicate purchase. No extra credit.");
        }
      }
    }, msg);
  }
  function reset() {
    if (
      guest &&
      window.confirm("Restore the sample profile? Transactions stay unchanged.")
    )
      void update(
        {
          p: {
            ...initial.p,
            name: "Aarav Demo",
            income: 35000,
            essential: 18000,
            extra: 4000,
            debt: 5000,
            savings: 50000,
          },
        },
        "Profile restored",
      ).then((ok) => {
        if (ok) {
          bump((v) => v + 1);
          edit(false);
        }
      });
  }
  function logout() {
    void api("auth/logout", {}).catch(() => {});
    clearSession();
    location.assign("/");
  }
  function editor() {
    open(false);
    edit(true);
  }
  const sidebar = (
    <>
      <div className="brand">
        <svg width="39" height="39" viewBox="0 0 40 40" aria-hidden>
          <rect width="40" height="40" rx="12" fill="#1261ec" />
          <path
            d="M9 28V18M17 28V13M25 28V9"
            stroke="white"
            strokeWidth="4"
            strokeLinecap="round"
          />
          <path d="M5 32Q23 31 34 12L34 23Q23 34 5 32" fill="#45e6ff" />
        </svg><Localized>{"NiveshSetu "}</Localized><span><Localized>{"AI"}</Localized></span>
      </div>
      <div className="caption"><Localized>{"Your workspace"}</Localized></div>
      <nav>
        {pages.map(([path, name, Icon]) => (
          <NavLink key={path} to={path} onClick={() => open(false)}>
            <Icon />
            <Localized>{name}</Localized>
          </NavLink>
        ))}
        <button onClick={logout}><Localized>{"Sign out"}</Localized></button>
      </nav>
      <div className="mt-auto">
        <button
          className="sideGoal"
          onClick={editor}
          aria-label={translate("Edit financial goal")}
        >
          <span>
            <Target size={16} /><Localized>{" Your goal "}</Localized><ArrowUpRight size={15} />
          </span>
          <b><Localized>{demo.p.goal}</Localized></b>
          <span>
            {money(demo.p.target)} · <Localized>{demo.p.months}</Localized><Localized>{" months "}</Localized></span>
        </button>
        <div className="demo">
          <FlaskConical size={17} /><Localized>{" "}</Localized>
          <Localized>{guest ? "Synthetic demo · Virtual only" : "Virtual only"}</Localized>
        </div>
        <button className="profile" onClick={editor}>
          <span className="avatar">
            {demo.p.name
              .trim()
              .split(/\s+/)
              .slice(0, 2)
              .map((n) => n[0])
              .join("")
              .toUpperCase()}
          </span>
          <span className="truncate">
            <Localized>{demo.p.name}</Localized>
            <small><Localized>{"Profile · Edit"}</Localized></small>
          </span>
          <ChevronsUpDown size={17} className="ml-auto" />
        </button>
      </div>
    </>
  );
  return (
    <WorkspaceContext.Provider
      value={{ data, demo: guest, run, refresh, busy }}
    >
      <Context.Provider value={{ ...demo, update, edit: editor }}>
        <aside><Localized>{sidebar}</Localized></aside>
        {menu && (
          <Modal title={translate("Navigation")} drawer close={() => open(false)}>
            <div className="mobileNav"><Localized>{sidebar}</Localized></div>
          </Modal>
        )}
        <main>
          <div className="wrap">
            <header className="row">
              <div className="flex items-center gap-2">
                <button
                  className="mobile"
                  aria-label={translate("Open navigation")}
                  onClick={() => open(true)}
                >
                  <Menu />
                </button>
                <div>
                  <h1><Localized>{page[1]}</Localized></h1>
                  <p>
                    <Localized>{page[4]}</Localized>
                    <Localized>{page === pages[0]
                      ? ", " + demo.p.name.trim().split(" ")[0] + "."
                      : ""}</Localized>
                  </p>
                </div>
              </div>
              <div className="headerActions">
              {page[0] === "/financial-readiness" && <LanguagePicker />}
              <ThemeToggle />
              <button
                className="edit"
                onClick={editor}
                aria-label={translate("Edit profile")}
              >
                <PencilLine size={17} />
                <span><Localized>{"Edit profile"}</Localized></span>
              </button>
              </div>
            </header>
            <div className="mobile text-xs mb-4">
              <Localized>{guest ? "Synthetic demo · Virtual only" : "Virtual only"}</Localized>
            </div>
            {error && <p role="alert"><Localized>{error}</Localized></p>}
            {busy && <p role="status"><Localized>{"Updating…"}</Localized></p>}
            <div key={version} className="stack">
              <Suspense fallback={<p role="status"><Localized>{"Loading dashboard…"}</Localized></p>}>
                <Routes>
                  {pages.map(([path, , , Screen]) => (
                    <Route key={path} path={path} element={<Screen />} />
                  ))}
                  <Route
                    path="*"
                    element={<Navigate replace to={pages[0][0]} />}
                  />
                </Routes>
              </Suspense>
            </div>
            <footer><Localized>{"For education only. Market-linked investments can lose value. Historical performance does not guarantee future results. No real money moves. For personal securities advice, consult a"}</Localized><Localized>{" "}</Localized>
              <a
                href="https://investor.sebi.gov.in/investment_advisor.html"
                target="_blank"
                rel="noreferrer"
              ><Localized>{"SEBI-registered investment adviser "}</Localized></a>
              .
            </footer>
          </div>
        </main>
        {editing && <Editor title={!guest && !current.financial ? "Profile setup" : "Edit profile"} close={() => edit(false)} reset={reset} />}<Localized>{" "}</Localized>
        {toast && (
          <div className="toast" role="status">
            <Localized>{toast}</Localized>
          </div>
        )}
      </Context.Provider>
    </WorkspaceContext.Provider>
  );
}
createRoot(document.getElementById("root")!).render(
  <LocaleProvider><BrowserRouter>
    <Session>{(_sample, guest) => <App guest={guest} />}</Session>
  </BrowserRouter></LocaleProvider>,
);
