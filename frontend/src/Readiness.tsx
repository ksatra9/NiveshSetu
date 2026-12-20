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
  if (!latest)
    return (
      <button onClick={edit}>
        Enter positive income to calculate readiness
      </button>
    );
  const score = latest.readiness_score,
    coverage = latest.emergency_coverage_months;
  const angle = Math.PI * (1 - score / 100);
  const rows = budget(p);
  return (
    <>
      <Welcome />
      <div className="row snapshot">
        <h2>Your financial snapshot</h2>
        <span className="sample">
          {demo ? "Synthetic demo" : "Saved profile"}
        </span>
      </div>
      <div className="overview">
        <section className="scorePanel">
          <div className="row">
            <h2>Readiness score</h2>
            <span className="statusPill">
              {score >= 70
                ? "On track"
                : score >= 40
                  ? "Building momentum"
                  : "Getting started"}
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
              {score}
              <small>out of 100</small>
            </div>
          </div>

          <p>
            {coverage === null
              ? "Enter essential expenses to see your savings cover."
              : "Savings cover " +
                coverage.toFixed(1) +
                " months of essentials and EMI."}{" "}
            {surplus < 0
              ? "Spending exceeds income by " + money(-surplus) + "."
              : surplus
                ? "You have " + money(surplus) + " left each month."
                : "Income matches monthly spending."}
          </p>
        </section>
        <section className="card cashPanel">
          <div className="row">
            <h2>Monthly cash flow</h2>
            <Link className="deepLink" to="/analytics">
              Money insights <ArrowUpRight size={16} />
            </Link>
          </div>
          <div className="cashPair">
            <div>
              <p>Monthly income</p>
              <strong>{money(p.income)}</strong>
            </div>
            <div>
              <p>{surplus < 0 ? "Shortfall" : "Surplus"}</p>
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
          <p className="fine">
            Total monthly expenses including debt · {money(expenses)}
          </p>
          <div className="cashKeys">
            {rows.map((r, i) => (
              <div className="row" key={r.name}>
                <span>
                  <i
                    className={r.name === "Shortfall" ? "dangerDot" : "bg" + i}
                  />
                  {r.name}
                </span>
                <b>{money(r.value)}</b>
              </div>
            ))}
          </div>
          {surplus < 0 && (
            <small>
              The bar shows spending only. The shortfall is the amount above
              income.
            </small>
          )}
        </section>
      </div>
      <details>
        <summary>
          <Info size={17} />
          How is this calculated?
          <ChevronDown size={16} />
        </summary>
        <p>
          Monthly surplus is income minus essential and discretionary expenses
          and debt payments. Emergency coverage divides savings by essential
          expenses plus EMI. Debt ratio divides monthly payments by income.
        </p>
        <p>
          The score weights emergency coverage at 35%, savings rate at 25%, debt
          load at 20% and income stability at 20%. Six months of coverage and a
          30% savings rate earn full points in those categories. Debt points
          fall to zero at 50% of income.
        </p>
        <p>
          Savings rate {(latest.savings_ratio * 100).toFixed(1)}% · Stability{" "}
          {latest.income_stability_score}/100 · Unallocated surplus{" "}
          {money(Math.max(0, surplus))}
        </p>
        <h3>Readiness history</h3>
        {data.readiness?.history.map((h) => (
          <p key={h.created_at}>
            {new Date(h.created_at).toLocaleString()} · {h.readiness_score}/100
          </p>
        ))}
      </details>

      {data.goals.length > 0 && (
        <details className="card">
          <summary>All saved goals</summary>
          {data.goals.map((g, i) => (
            <p key={i}>
              {g.goal_name} · {money(g.current_savings || 0)} of{" "}
              {money(g.target_amount)} by {g.target_date}
            </p>
          ))}
        </details>
      )}
      <div className="quickGrid">
        <section className="card">
          <div className="statLabel">
            <span className="icon cyan">
              <ShieldCheck size={20} />
            </span>
            Emergency savings
          </div>
          <strong>{money(p.savings)}</strong>
          <p>
            {coverage === null
              ? "No monthly essentials entered."
              : coverage.toFixed(1) + " months of emergency coverage"}
          </p>
          <Link className="deepLink" to="/digital-twin">
            Test a cash emergency <ArrowRight size={16} />
          </Link>
        </section>
        <section className="card">
          <div className="statLabel">
            <span className="icon violet">
              <Percent size={20} />
            </span>
            Debt ratio
          </div>
          <strong>{ratio === null ? "N/A" : ratio.toFixed(1) + "%"}</strong>
          <p>
            {money(p.debt)} in monthly repayments
            {ratio === null ? " with no income." : "."}
          </p>
          <div className="miniTrack" title="Share of income used for debt">
            <span style={{ width: Math.min(100, ratio ?? 0) + "%" }} />
          </div>
        </section>
        <section className="card">
          <div className="statLabel">
            <span className="icon green">
              <BriefcaseBusiness size={20} />
            </span>
            Income stability
          </div>
          <strong>{p.stability}</strong>
          <p>How predictable your income feels.</p>
          <button className="deepLink" onClick={edit}>
            Update stability <ArrowUpRight size={16} />
          </button>
        </section>
      </div>
      <section className="card goalBand">
        <div className="flex gap-4 items-center">
          <span className="icon blue">
            <Target />
          </span>
          <div>
            <p>Financial goal</p>
            <h2>{p.goal}</h2>
          </div>
        </div>
        <div>
          <p>Target in {p.months} months</p>
          <h3>{money(p.target)}</h3>
        </div>
        <div>
          <p>Per month from zero, no returns</p>
          <h3>≈ {money(goalPace(p))}</h3>
        </div>
        <Link className="deepLink" to="/adaptive-sip">
          Compare contributions <ArrowRight size={16} />
        </Link>
      </section>
      <p className="fine flex gap-2">
        <Info size={16} />
        This illustrative score is for education only. It is not a credit score,
        regulated risk assessment or investment recommendation.
      </p>
      <NextSteps />
    </>
  );
}
