import { useState, useEffect, lazy, Suspense } from "react";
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
} from "lucide-react";
import { initial, load, save, type Demo } from "./demo";
import { Context, Editor, Modal } from "./ui";
import Readiness from "./Readiness";

import { Learn, Compare } from "./journey/Pages";
import Chat from "./Chat";
import "@fontsource-variable/plus-jakarta-sans";
import "./style.css";
import "./design.css";
import "./conversation.css";
import "./responsive.css";
import "./journey/journey.css";
import { money } from "./math";
import { Target, ArrowUpRight } from "lucide-react";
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
function App() {
  const [demo, set] = useState(load),
    [menu, open] = useState(false),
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
  function update(d: Partial<Demo>, msg = "") {
    const next = { ...demo, ...d };
    set(next);
    tell(msg);
    try {
      save(next);
    } catch {
      tell("Storage unavailable. Changes last until refresh.");
    }
  }
  function reset() {
    update(initial, "Demo data restored");
    bump((v) => v + 1);
    edit(false);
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
        </svg>
        NiveshSetu <span>AI</span>
      </div>
      <div className="caption">Your workspace</div>
      <nav>
        {pages.map(([path, name, Icon]) => (
          <NavLink key={path} to={path} onClick={() => open(false)}>
            <Icon />
            {name}
          </NavLink>
        ))}
      </nav>
      <div className="mt-auto">
        <button
          className="sideGoal"
          onClick={editor}
          aria-label="Edit financial goal"
        >
          <span>
            <Target size={16} /> Your goal <ArrowUpRight size={15} />
          </span>
          <b>{demo.p.goal}</b>
          <span>
            {money(demo.p.target)} · {demo.p.months} months
          </span>
        </button>
        <div className="demo">
          <FlaskConical size={17} /> Hackathon prototype · Demo data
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
            {demo.p.name}
            <small>Demo profile · Edit</small>
          </span>
          <ChevronsUpDown size={17} className="ml-auto" />
        </button>
      </div>
    </>
  );
  return (
    <Context.Provider value={{ ...demo, update, edit: editor }}>
      <aside>{sidebar}</aside>
      {menu && (
        <Modal title="Navigation" drawer close={() => open(false)}>
          <div className="mobileNav">{sidebar}</div>
        </Modal>
      )}
      <main>
        <div className="wrap">
          <header className="row">
            <div className="flex items-center gap-2">
              <button
                className="mobile"
                aria-label="Open navigation"
                onClick={() => open(true)}
              >
                <Menu />
              </button>
              <div>
                <h1>{page[1]}</h1>
                <p>
                  {page[4]}
                  {page === pages[0]
                    ? ", " + demo.p.name.trim().split(" ")[0] + "."
                    : ""}
                </p>
              </div>
            </div>
            <button
              className="edit"
              onClick={editor}
              aria-label="Edit demo profile"
            >
              <PencilLine size={17} />
              <span>Edit demo profile</span>
            </button>
          </header>
          <div className="mobile text-xs mb-4">
            Hackathon prototype · Demo data
          </div>
          <div key={version} className="stack">
            <Suspense fallback={<p role="status">Loading dashboard…</p>}>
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
          <footer>
            For education only. Market-linked investments can lose value.
            Historical performance does not guarantee future results. No real
            money moves. For personal securities advice, consult a{" "}
            <a
              href="https://investor.sebi.gov.in/investment_advisor.html"
              target="_blank"
              rel="noreferrer"
            >
              SEBI-registered investment adviser
            </a>
            .
            <br />
            Built for the Paytm Build for India AI Hackathon
          </footer>
        </div>
      </main>
      {editing && <Editor close={() => edit(false)} reset={reset} />}{" "}
      {toast && (
        <div className="toast" role="status">
          {toast}
        </div>
      )}
    </Context.Provider>
  );
}
createRoot(document.getElementById("root")!).render(
  <BrowserRouter>
    <App />
  </BrowserRouter>,
);
