import { Localized, translate } from "./locale";
import { useWorkspace } from "./api";
import {
  ShieldCheck,
  Percent,
  BriefcaseBusiness,
  Target,
  ChevronDown,
  Info,
  ArrowRight,
  ArrowUpRight,
  Wallet,
} from "lucide-react";
import { Welcome, NextSteps } from "./journey/Path";
import { Link } from "react-router-dom";
import { useDemo } from "./ui";
import { metrics, money, budget, goalPace } from "./math";
export default function Readiness() {
  const { data, demo } = useWorkspace();
  const { p, edit } = useDemo(),
    { surplus, ratio, expenses } = metrics(p);
  const latest = data.readiness?.latest;
  if (!latest && !demo)
    return (
      <button onClick={edit}><Localized>{"Enter positive income to calculate readiness "}</Localized></button>
    );
  const score = latest?.readiness_score ?? metrics(p).score,
    coverage = latest?.emergency_coverage_months ?? metrics(p).coverage;
  const angle = Math.PI * (1 - score / 100);
  const rows = budget(p);
  return (
    <>
      <Welcome />
      <div className="row snapshot">
        <h2><Localized>{"Your financial snapshot"}</Localized></h2>
        <span className="sample">
          <Localized>{demo ? "Synthetic demo" : "Saved profile"}</Localized>
        </span>
      </div>
      <div className="overview">
        <section className="scorePanel">
          <div className="row">
            <h2><Localized>{"Readiness score"}</Localized></h2>
            <span className="statusPill">
              <Localized>{score >= 70
                ? "On track"
                : score >= 40
                  ? "Building momentum"
                  : "Getting started"}</Localized>
            </span>
          </div>
          <div className="gauge">
            <svg viewBox="0 0 240 150" aria-hidden>
              {Array.from({ length: 41 }, (_, i) => (
                <path
                  key={i}
                  d={i % 5 === 0 ? "M34 120h8" : "M34 120h4"}
                  stroke="#b8dcff"
                  opacity=".75"
                  transform={"rotate(" + i * 4.5 + " 120 120)"}
                />
              ))}
              <defs>
                <linearGradient id="score">
                  <stop stopColor="#409aff" />
                  <stop offset=".65" stopColor="#00bdf3" />
                  <stop offset="1" stopColor="#00d5bd" />
                </linearGradient>
              </defs>
              <g fill="none" strokeLinecap="round" strokeWidth="14">
                <path d="M20 120a100 100 0 0 1 200 0" stroke="#ffffff35" />
                <path
                  d="M20 120a100 100 0 0 1 200 0"
                  stroke="url(#score)"
                  pathLength="100"
                  strokeDasharray={score + " 100"}
                />
              </g>
              <circle
                cx={120 + 100 * Math.cos(angle)}
                cy={120 - 100 * Math.sin(angle)}
                r="9"
                stroke="white"
                strokeWidth="4"
                fill="#058fec"
              />
              <text x="15" y="149">
                0
              </text>
              <text x="207" y="149">
                100
              </text>
            </svg>
            <div>
              <Localized>{score}</Localized>
              <small><Localized>{"out of 100"}</Localized></small>
            </div>
          </div>

          <p>
            <Localized>{coverage === null
              ? "Enter essential expenses to see your savings cover."
              : "Savings cover " +
                coverage.toFixed(1) +
                " months of essentials and EMI."}</Localized><Localized>{" "}</Localized>
            <Localized>{surplus < 0
              ? "Spending exceeds income by " + money(-surplus) + "."
              : surplus
                ? "You have " + money(surplus) + " left each month."
                : "Income matches monthly spending."}</Localized>
          </p>
        </section>
        <section className="card cashPanel">
          <div className="row">
            <h2><Localized>{"Monthly cash flow"}</Localized></h2>
            <Link className="deepLink" to="/analytics"><Localized>{"Money insights "}</Localized><ArrowUpRight size={16} />
            </Link>
          </div>
          <div className="cashPair">
            <div>
              <p><Localized>{"Monthly income"}</Localized></p>
              <strong>{money(p.income)}</strong>
            </div>
            <div>
              <p><Localized>{surplus < 0 ? "Shortfall" : "Surplus"}</Localized></p>
              <strong className={surplus < 0 ? "negative" : "positive"}>
                {money(surplus)}
              </strong>
            </div>
          </div>
          <div className="allocation" aria-hidden>
            {rows.map((r, i) => (
              <span
                key={r.name}
                className={"bg" + i}
                style={{ width: r.share + "%" }}
                title={r.name + " " + money(r.value)}
              />
            ))}
          </div>
          <p className="fine"><Localized>{"Total monthly expenses including debt · "}</Localized>{money(expenses)}
          </p>
          <div className="cashKeys">
            {rows.map((r, i) => (
              <div className="row" key={r.name}>
                <span>
                  <i
                    className={r.name === "Shortfall" ? "dangerDot" : "bg" + i}
                  />
                  <Localized>{r.name}</Localized>
                </span>
                <b>{money(r.value)}</b>
              </div>
            ))}
          </div>
          {surplus < 0 && (
            <small><Localized>{"The bar shows spending only. The shortfall is the amount above income. "}</Localized></small>
          )}
        </section>
      </div>
      <details>
        <summary>
          <Info size={17} /><Localized>{"How is this calculated? "}</Localized><ChevronDown size={16} />
        </summary>
        <p><Localized>{"Monthly surplus is income minus essential and discretionary expenses and debt payments. Emergency coverage divides savings by essential expenses plus EMI. Debt ratio divides monthly payments by income. "}</Localized></p>
        <p><Localized>{"The score weights emergency coverage at 35%, savings rate at 25%, debt load at 20% and income stability at 20%. Six months of coverage and a 30% savings rate earn full points in those categories. Debt points fall to zero at 50% of income. "}</Localized></p>
        <p><Localized>{"Savings rate "}</Localized>{((latest?.savings_ratio ?? (p.income ? Math.max(0, surplus) / p.income : 0)) * 100).toFixed(1)}<Localized>{"% · Stability"}</Localized><Localized>{" "}</Localized>
          <Localized>{latest?.income_stability_score ?? (p.stability === "Stable" ? 100 : p.stability === "Variable" ? 55 : 20)}</Localized><Localized>{"/100 · Unallocated surplus"}</Localized><Localized>{" "}</Localized>
          {money(Math.max(0, surplus))}
        </p>
        <h3><Localized>{"Readiness history"}</Localized></h3>
        {data.readiness?.history.map((h) => (
          <p key={h.created_at}>
            {new Date(h.created_at).toLocaleString()} · <Localized>{h.readiness_score}</Localized>/100
          </p>
        ))}
      </details>

      {data.goals.length > 0 && (
        <details className="card">
          <summary><Localized>{"All saved goals"}</Localized></summary>
          {data.goals.map((g, i) => (
            <p key={i}>
              <Localized>{g.goal_name}</Localized> · {money(g.current_savings || 0)}<Localized>{" of"}</Localized><Localized>{" "}</Localized>
              {money(g.target_amount)}<Localized>{" by "}</Localized><Localized>{g.target_date}</Localized>
            </p>
          ))}
        </details>
      )}
      <div className="quickGrid">
        <section className="card">
          <div className="statLabel">
            <span className="icon cyan">
              <ShieldCheck size={20} />
            </span><Localized>{"Emergency savings "}</Localized></div>
          <strong>{money(p.savings)}</strong>
          <p>
            <Localized>{coverage === null
              ? "No monthly essentials entered."
              : coverage.toFixed(1) + " months of emergency coverage"}</Localized>
          </p>
          <Link className="deepLink" to="/digital-twin"><Localized>{"Test a cash emergency "}</Localized><ArrowRight size={16} />
          </Link>
        </section>
        <section className="card">
          <div className="statLabel">
            <span className="icon violet">
              <Percent size={20} />
            </span><Localized>{"Debt ratio "}</Localized></div>
          <strong><Localized>{ratio === null ? "N/A" : ratio.toFixed(1) + "%"}</Localized></strong>
          <p>
            {money(p.debt)}<Localized>{" in monthly repayments "}</Localized><Localized>{ratio === null ? " with no income." : "."}</Localized>
          </p>
          <div className="miniTrack" title={translate("Share of income used for debt")}>
            <span style={{ width: Math.min(100, ratio ?? 0) + "%" }} />
          </div>
        </section>
        <section className="card">
          <div className="statLabel">
            <span className="icon green">
              <BriefcaseBusiness size={20} />
            </span><Localized>{"Income stability "}</Localized></div>
          <strong><Localized>{p.stability}</Localized></strong>
          <p><Localized>{"How predictable your income feels."}</Localized></p>
          <button className="deepLink" onClick={edit}><Localized>{"Update stability "}</Localized><ArrowUpRight size={16} />
          </button>
        </section>
      </div>
      <section className="card goalBand">
        <div className="flex gap-4 items-center">
          <span className="icon blue">
            <Target />
          </span>
          <div>
            <p><Localized>{"Financial goal"}</Localized></p>
            <h2><Localized>{p.goal}</Localized></h2>
          </div>
        </div>
        <div>
          <p><Localized>{"Target in "}</Localized><Localized>{p.months}</Localized><Localized>{" months"}</Localized></p>
          <h3>{money(p.target)}</h3>
        </div>
        <div>
          <p><Localized>{"Per month from zero, no returns"}</Localized></p>
          <h3>≈ {money(goalPace(p))}</h3>
        </div>
        <Link className="deepLink" to="/adaptive-sip"><Localized>{"Compare contributions "}</Localized><ArrowRight size={16} />
        </Link>
      </section>
      <p className="fine flex gap-2">
        <Info size={16} /><Localized>{"This illustrative score is for education only. It is not a credit score, regulated risk assessment or investment recommendation. "}</Localized></p>
      <NextSteps />
    </>
  );
}
