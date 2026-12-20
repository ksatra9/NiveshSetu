import Observations from "./Observations";
import History from "../teamHistory/History";
import { useState } from "react";
import {
  BookOpen,
  BriefcaseBusiness,
  CalendarDays,
  ChartNoAxesCombined,
  ChartPie,
  ChevronDown,
  ExternalLink,
  HandCoins,
  Landmark,
  Newspaper,
  Percent,
  SlidersHorizontal,
  Sparkles,
  Stethoscope,
  Wallet,
  ArrowDownRight,
  ShieldCheck,
  CalendarPlus,
} from "lucide-react";
import { Card, Note, useDemo } from "../ui";
import { money } from "../math";
import {
  previews,
  covid,
  choices,
  defaults,
  durations,
  lessons,
  presets,
  type Preview,
} from "./data";
import {
  marketImpact,
  cashImpact,
  maxAmount,
  validDrop,
  validAmount,
  type EmergencyInput,
} from "./calculations";
import "./simulator.css";

const icons = [ChartNoAxesCombined, ChartPie, Percent, Newspaper];
function Reading({ item }: { item: Preview }) {
  if ("content" in item)
    return (
      <>
        <b>{item.content}</b>
        <p>
          {item.status} · <a href={item.source.href}>{item.source.name}</a>
        </p>
        <p>
          Observed {item.observed} · Updated {item.updated}
        </p>
      </>
    );
  return (
    <p>
      {item.status === "error"
        ? "Couldn’t load data"
        : item.status === "loading"
          ? "Loading data…"
          : "Data connection pending"}
    </p>
  );
}
function DataPreview() {
  return (
    <section aria-label="Market and economy preview">
      <div className="cs-grid cs-four">
        {previews.map((item, i) => {
          const Icon = icons[i];
          return (
            <div key={item.name} className="card cs-preview">
              <div className="flex items-center gap-3">
                <span
                  className={"icon " + ["blue", "violet", "cyan", "orange"][i]}
                >
                  <Icon size={19} />
                </span>
                <h3>{item.name}</h3>
              </div>
              <Reading item={item} />
            </div>
          );
        })}
      </div>
      <p className="mt-3">
        Market, NAV, inflation, and news data will be available when our data
        sources are connected.
      </p>
      <details className="cs-frequency">
        <summary>
          How often do these figures change?
          <ChevronDown size={16} />
        </summary>
        <p>
          Market quotes depend on trading hours and provider availability. A
          mutual fund’s net asset value (NAV) is the value per unit and is
          generally published daily. Economic indicators such as inflation are
          released periodically.
        </p>
      </details>
    </section>
  );
}
function Lesson({
  type,
  summary,
}: {
  type: keyof typeof lessons;
  summary: string;
}) {
  return (
    <div className="cs-lesson">
      <b className="flex gap-2 items-center">
        <BookOpen size={17} />
        Prepared explanation · No live AI
      </b>
      <dl className="cs-grid cs-three">
        {[
          "What happened?",
          "What does this example show?",
          "What should I understand about the risk?",
        ].map((q, i) => (
          <div key={q}>
            <dt>{q}</dt>
            <dd>{[summary, ...lessons[type]][i]}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
function NumberEntry({
  label,
  value,
  on,
  percent = false,
}: {
  label: string;
  value: number;
  on: (v: number) => void;
  percent?: boolean;
}) {
  const valid = percent ? validDrop(value) : validAmount(value);
  return (
    <label>
      {label}
      <input
        type="number"
        required
        aria-invalid={!valid}
        inputMode={percent ? "decimal" : "numeric"}
        min={0}
        max={percent ? 100 : maxAmount}
        step={percent ? 0.01 : 1}
        value={Number.isFinite(value) ? value : ""}
        onChange={(e) => on(e.target.valueAsNumber)}
      />
      {!valid && (
        <span role="alert">
          {percent
            ? "Enter 0 to 100 with up to two decimal places."
            : "Enter whole rupees from ₹0 to " + money(maxAmount) + "."}
        </span>
      )}
    </label>
  );
}
function Choices() {
  const [index, pick] = useState(0);
  return (
    <section className="cs-choices stack">
      <h3>What would you do?</h3>
      <div
        className="cs-grid cs-three"
        role="group"
        aria-label="Compare decisions"
      >
        {choices.map(([label], i) => {
          const Icon = [HandCoins, ShieldCheck, CalendarPlus][i];
          return (
            <button
              key={label}
              aria-pressed={index === i}
              onClick={() => pick(i)}
            >
              <Icon size={20} />
              {label}
            </button>
          );
        })}
      </div>
      <div>
        <p aria-live="polite" className="cs-answer">
          {choices[index][1]}
        </p>
        <p>
          The trade-offs depend on how long you can wait, your need for cash,
          your circumstances and the investment itself.
        </p>
      </div>
      <p className="fine">
        Detailed historical comparison will be available when the historical
        data service is connected.
      </p>
    </section>
  );
}
const precise = (n: number) => money(n, Number.isInteger(n) ? 0 : 2);
function Market() {
  const [mode, choose] = useState("COVID-19 · 2020");
  const [amount, setAmount] = useState(defaults.investment);
  const [custom, setCustom] = useState(defaults.customDrop);
  const historical = mode === "COVID-19 · 2020";
  const result = marketImpact({
    amount,
    decline: historical ? covid.decline : custom,
  });
  return (
    <Card
      title="Historical crisis explorer"
      extra={<span className="sample">Virtual investment</span>}
    >
      <div className="stack">
        <div className="actions" role="group" aria-label="Market scenario">
          {[
            "COVID-19 · 2020",
            "Global financial crisis · 2008",
            "Custom decline",
          ].map((label, i) => {
            const Icon = [CalendarDays, Landmark, SlidersHorizontal][i];
            return (
              <button
                key={label}
                aria-pressed={mode === label}
                onClick={() => choose(label)}
              >
                <Icon size={17} />
                {label}
              </button>
            );
          })}
        </div>
        {mode === "Global financial crisis · 2008" ? (
          <Note>
            Historical data connection pending. No verified price series is
            available here for 2008. Choose Custom decline to test your own
            percentage.
          </Note>
        ) : (
          <>
            {historical ? (
              <div className="cs-source">
                <div className="cs-rate">
                  <ArrowDownRight />
                  {covid.decline}%
                </div>
                <div>
                  <h3>COVID-19 market decline</h3>
                  <p>
                    The Nifty 50 fell {covid.decline}% from its {covid.peak}{" "}
                    peak to {covid.end} as concerns about the pandemic spread.
                  </p>
                  <a
                    href={covid.href}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    {covid.source}
                    <ExternalLink size={14} />
                  </a>
                </div>
              </div>
            ) : (
              <div
                className="actions"
                role="group"
                aria-label="Quick hypothetical declines"
              >
                {presets.map((n) => (
                  <button
                    key={n}
                    aria-pressed={custom === n}
                    onClick={() => setCustom(n)}
                  >
                    {n}%
                  </button>
                ))}
              </div>
            )}
            <div className="cs-grid cs-comparison">
              <div className="stack content-start">
                <NumberEntry
                  label="Hypothetical starting investment (₹)"
                  value={amount}
                  on={setAmount}
                />
                {historical ? (
                  <p>
                    This uses a reported index decline as an illustration. A
                    mutual fund or an individual portfolio could have performed
                    differently.
                  </p>
                ) : (
                  <NumberEntry
                    percent
                    label="Hypothetical decline (%)"
                    value={custom}
                    on={setCustom}
                  />
                )}
              </div>
              <div className="cs-results" aria-live="polite" aria-atomic="true">
                {result ? (
                  <>
                    {[
                      ["Starting value", amount, 100],
                      [
                        "Value after decline",
                        result.after,
                        100 - result.decline,
                      ],
                    ].map(([label, value, width]) => (
                      <div key={label}>
                        <div className="row">
                          {label}
                          <b>{precise(Number(value))}</b>
                        </div>
                        <div className="cs-track" aria-hidden>
                          <div style={{ width: amount ? width + "%" : 0 }} />
                        </div>
                      </div>
                    ))}
                    <div className="row">
                      <span>Hypothetical decline</span>
                      <b>
                        {precise(result.loss)} · {result.decline ? "−" : ""}
                        {result.decline}%
                      </b>
                    </div>
                  </>
                ) : (
                  <p>Enter valid values to compare amounts.</p>
                )}
              </div>
            </div>
            <p className="fine">
              This is a simplified index-linked illustration. It excludes fees,
              taxes, tracking differences, and individual fund performance.
            </p>
            {result && (
              <Lesson
                type="market"
                summary={
                  amount === 0
                    ? "With no money invested, a price change has no rupee impact."
                    : "A " +
                      result.decline +
                      "% decline changes the virtual value from " +
                      money(amount) +
                      " to " +
                      precise(result.after) +
                      "."
                }
              />
            )}
            <Choices />
          </>
        )}
      </div>
    </Card>
  );
}
function Emergency() {
  const { p, edit } = useDemo();
  const [kind, pick] = useState<EmergencyInput["kind"]>("job");
  const [months, setMonths] = useState<(typeof durations)[number]>(1);
  const [bills, setBills] = useState({
    medical: defaults.medical,
    unexpected: defaults.unexpected,
  });
  const r = cashImpact(
    p,
    kind === "job" ? { kind, months } : { kind, cost: bills[kind] },
  );
  return (
    <Card
      title="Personal emergency impact"
      extra={
        <button className="link" onClick={edit}>
          Edit cash assumptions
        </button>
      }
    >
      <div className="stack">
        <div className="actions" role="group" aria-label="Emergency type">
          {(
            [
              ["job", "Job loss", BriefcaseBusiness],
              ["medical", "Medical expense", Stethoscope],
              ["unexpected", "Custom expense", Wallet],
            ] as const
          ).map(([key, name, Icon]) => (
            <button
              key={key}
              aria-pressed={kind === key}
              onClick={() => pick(key)}
            >
              <Icon size={17} />
              {name}
            </button>
          ))}
        </div>
        {kind === "job" ? (
          <div
            className="actions"
            role="group"
            aria-label="Time without income"
          >
            <b>Time without income</b>
            {durations.map((n) => (
              <button
                key={n}
                aria-pressed={n === months}
                onClick={() => setMonths(n)}
              >
                {n} {n === 1 ? "month" : "months"}
              </button>
            ))}
          </div>
        ) : (
          <NumberEntry
            label={
              kind === "medical" ? "Medical bill (₹)" : "Unexpected expense (₹)"
            }
            value={bills[kind]}
            on={(v) => setBills({ ...bills, [kind]: v })}
          />
        )}
        {r ? (
          <>
            <dl className="cs-grid cs-four" aria-live="polite">
              {(
                [
                  ["Starting savings", p.savings],
                  ["Cash shortfall", r.shortfall],
                  ["Remaining cash", r.remaining],
                  ["Unmet amount", r.unmet],
                ] as const
              ).map(([label, value]) => (
                <div key={label} className="cs-stat">
                  <dt>{label}</dt>
                  <dd
                    className={
                      label === "Unmet amount" && value > 0 ? "cs-deficit" : ""
                    }
                  >
                    {money(value)}
                  </dd>
                </div>
              ))}
            </dl>
            <p>
              Monthly income {money(r.income)} minus {money(r.expenses)} for
              essentials, other spending and debt
              {kind === "job"
                ? " over " + months + " month" + (months === 1 ? "" : "s")
                : " for one month, minus a one-time bill of " + money(r.cost)}
              . Net cash flow is <b>{money(r.flow)}</b>. A negative flow is the
              shortfall before using savings. Compared with a normal period, the
              event reduces cash flow by {money(r.eventImpact)}.
            </p>
            <Lesson
              type="cash"
              summary={
                r.unmet
                  ? "Savings run out, leaving " +
                    money(r.unmet) +
                    " of unpaid expenses."
                  : r.shortfall
                    ? "Savings cover the gap, leaving " +
                      money(r.remaining) +
                      " in cash."
                    : "Income covers all costs in this example. Savings finish at " +
                      money(r.remaining) +
                      "."
              }
            />
          </>
        ) : (
          <p>Enter a valid expense to see its effect on cash.</p>
        )}
      </div>
    </Card>
  );
}
export default function Simulator({ ask }: { ask?: (q: string) => void } = {}) {
  return (
    <section
      className="crisis stack"
      aria-labelledby="crisis-title"
      id="crisis"
    >
      <div className="cs-heading">
        <div className="row">
          <b id="crisis-title">Financial Intelligence &amp; Crisis Simulator</b>
          <span className="sample">Historical learning &amp; simulations</span>
        </div>
        <h2>Understand the market. Prepare for real life.</h2>
        <p>
          Explore historical events and hypothetical scenarios in simple
          language.
        </p>
      </div>
      <History />
      <Observations />
      <Market />
      <Emergency />
      <Note>
        Historical performance does not guarantee future results. Market-linked
        investments can lose value.
      </Note>
      <button
        onClick={() => {
          ask?.("Explain a market crash and how recovery works");
          window.scrollTo(0, 0);
        }}
      >
        <Sparkles size={17} />
        Ask about market recovery
      </button>
    </section>
  );
}
