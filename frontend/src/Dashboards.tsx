import { useWorkspace, api, saveProfile, monthly } from "./api";
import { Continue } from "./journey/Path";
import { Link } from "react-router-dom";
import { marketImpact } from "./crisis/calculations";
import { useState, useRef } from "react";
import {
  Download,
  ArrowRight,
  Wallet,
  Coins,
  BriefcaseBusiness,
  Stethoscope,
  TrendingDown,
  RotateCcw,
  Play,
  CalendarDays,
  ShoppingBasket,
  Coffee,
  HeartPulse,
  Bus,
  Store,
  ArrowDownToLine,
  ArrowUpFromLine,
  PiggyBank,
  ChevronDown,
  ReceiptText,
  Plus,
} from "lucide-react";
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import { transactions, baseline, presets, type Scenario } from "./demo";
import {
  money,
  metrics,
  portfolio,
  roundUp,
  simulate,
  sip,
  historyFor,
} from "./math";
import { Card, Field, Note, ProfileFields, Stats, useDemo } from "./ui";
import { Chart, Portfolio, colors } from "./Charts";
export function Twin() {
  const { data, run: submit, busy } = useWorkspace();
  const { p } = useDemo(),
    [draft, set] = useState<Scenario>(baseline),
    [run, apply] = useState(baseline);
  const [amount, changeAmount] = useState(50000),
    [starting, setStarting] = useState(50000);
  const results = useRef<HTMLParagraphElement>(null);
  const market = marketImpact({ amount: starting, decline: run.drop })!;
  const rows = simulate(p, run, starting),
    end = rows.at(-1)!;
  const peakGap = Math.max(...rows.map((row) => row.Gap));
  function choose(s: Scenario) {
    const start = s.drop ? 100000 : 50000;
    changeAmount(start);
    setStarting(start);
    set(s);
    apply(s);
  }
  const coverage = (v: number | null) =>
    v === null ? "N/A" : v.toFixed(1) + " months";
  return (
    <>
      <div className="row">
        <span className="sample">Hypothetical scenarios</span>
        <Link className="deepLink" to="/ai-companion#crisis">
          Explore the 2020 decline and cash emergencies <ArrowRight size={16} />
        </Link>
      </div>
      <details className="card">
        <summary>Saved simulations ({data.simulations.length})</summary>
        {data.simulations.map((item) => (
          <details key={item.created_at}>
            <summary>
              {item.title} · {item.created_at.slice(0, 10)}
            </summary>
            <pre style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>
              {JSON.stringify(
                {
                  inputs: item.input_parameters,
                  results: item.simulation_results,
                },
                null,
                2,
              )}
            </pre>
          </details>
        ))}
        <button
          disabled={busy}
          onClick={() =>
            submit(
              () => api("dashboards/digital-twin", { years: 5 }),
              "Saved projection",
            )
          }
        >
          Save 5-year projection · 8% growth, 6% inflation
        </button>
      </details>
      <div
        className="scenarioChoices"
        role="group"
        aria-label="Choose a scenario"
      >
        {presets.map(([label, s], i) => {
          const Icon = [BriefcaseBusiness, Stethoscope, TrendingDown][i];
          return (
            <button
              key={label}
              title={label}
              aria-pressed={draft === s && amount === (s.drop ? 100000 : 50000)}
              onClick={() => choose(s)}
            >
              <span className={"icon " + ["violet", "cyan", "orange"][i]}>
                <Icon />
              </span>
              <span>
                <b>
                  {
                    [
                      "What if my income stops?",
                      "What if I need money urgently?",
                      "What if the market falls?",
                    ][i]
                  }
                </b>
                <small>
                  {
                    [
                      "No income for 2 months",
                      "₹20,000 one-time bill",
                      "20% fall on ₹1,00,000",
                    ][i]
                  }
                </small>
              </span>
              <ArrowRight size={16} />
            </button>
          );
        })}
      </div>
      <div className="workbench">
        <Card
          title="Scenario settings"
          extra={
            <button className="deepLink" onClick={() => choose(baseline)}>
              <RotateCcw size={15} />
              Reset
            </button>
          }
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void submit(
                () => api("workspace/scenario", { ...draft, amount }),
                "Simulation saved",
              );
              apply(draft);
              setStarting(amount);
              if (matchMedia("(max-width:850px)").matches)
                results.current?.scrollIntoView({ block: "start" });
            }}
          >
            <div className="fields">
              <Field
                label="Virtual investment (₹)"
                value={amount}
                on={changeAmount}
              />
              {(
                [
                  ["loss", "Income reduction (%)", 100],
                  ["cost", "Unexpected expense (₹)", 99999999],
                  ["drop", "Market decline (%)", 100],
                  ["duration", "Duration (months)", 24],
                ] as const
              ).map(([k, label, max]) => (
                <Field
                  key={k}
                  label={label}
                  value={draft[k]}
                  min={k === "duration" ? 1 : 0}
                  max={max}
                  on={(v) => set({ ...draft, [k]: v })}
                />
              ))}
            </div>
            <button className="primary full mt-5">
              <Play size={16} />
              Run simulation
            </button>
            <p className="fine mt-3">
              {draft !== run || amount !== starting
                ? "Settings changed. Run to update the results."
                : "Choose a preset to run it instantly, or enter your own assumptions."}
            </p>
          </form>
        </Card>
        <Card
          title="Before and after"
          extra={<span className="sample">{run.duration} months</span>}
        >
          <p role="status" ref={results} style={{ scrollMarginTop: 80 }}>
            {run.loss}% income loss · {money(run.cost)} expense · {run.drop}%
            market decline
          </p>
          <div className="comparisonRows">
            {(
              [
                [Wallet, "Cash savings", money(p.savings), money(end.Cash)],
                [
                  CalendarDays,
                  "Emergency coverage",
                  coverage(rows[0].Coverage),
                  coverage(end.Coverage),
                ],
                [
                  Coins,
                  "Virtual investment",
                  money(starting),
                  money(market.after, Number.isInteger(market.after) ? 0 : 2),
                ],
              ] as const
            ).map(([Icon, label, start, end]) => (
              <div key={label}>
                <span className="statLabel">
                  <Icon size={18} />
                  {label}
                </span>
                <span>{start}</span>
                <ArrowRight size={17} />
                <b>{end}</b>
              </div>
            ))}
          </div>
          <p className="example marketLine">
            Hypothetical market loss of{" "}
            {money(market.loss, Number.isInteger(market.loss) ? 0 : 2)}.
            Individual mutual funds can move differently. This market change
            does not reduce bank cash or fixed deposits.
          </p>
          {peakGap > 0 ? (
            <div className="warning">
              Uncovered expenses reach {money(peakGap)}. At the end of this
              period, {money(end.Gap)} remains unpaid.
            </div>
          ) : (
            <p className="positive">
              No unpaid expenses at the end of this period.
            </p>
          )}
        </Card>
      </div>
      <Card title="Monthly balances">
        <Chart data={rows} keys={["Cash", "Virtual", "Gap"]} />
        <details className="mt-4">
          <summary>
            Simulation assumptions <ChevronDown size={15} />
          </summary>
          <p>
            Each month adds reduced income less normal expenses to cash. The
            one-time expense and decline occur in month one. This separate
            {money(starting)} virtual example stays invested. Coverage equals
            cash divided by monthly essentials and EMI.
          </p>
        </details>
      </Card>
      <Continue to="/shadow-investment" label="Practise with virtual money" />
    </>
  );
}
export function Shadow() {
  const { data, demo, run, busy } = useWorkspace();
  const wallet = data.wallet;
  const { tx, rate, update } = useDemo(),
    [amount, set] = useState(NaN);
  const [payFromWallet, setPayFromWallet] = useState(true);
  const [rewardNotice, setRewardNotice] = useState<{
    added: number;
    amount: number;
    merchant: string;
    fromWallet: boolean;
  } | null>(null);
  const [walletOp, setWalletOp] = useState<"invest" | "redeem" | "deposit">("invest");
  const [walletAsset, setWalletAsset] = useState("index_basket");
  const [walletAmount, setWalletAmount] = useState(NaN);
  const pending = useRef<{signature: string; id: string} | null>(null);
  const balance = Math.round(wallet.wallet.virtual_cash_balance * 100);
  const investedTotal = wallet.holdings.reduce((n, h) => n + h.invested_amount, 0);
  const investedPaise = Math.round(investedTotal * 100);
  const selectedAssetValue = Math.round(
    wallet.holdings
      .filter((h) => h.asset_type === walletAsset)
      .reduce((n, h) => n + h.current_value, 0) * 100,
  );
  const walletAmtPaise = Math.round(walletAmount * 100);
  const investInsufficient =
    walletOp === "invest" && walletAmtPaise > 0 && walletAmtPaise > balance;
  const redeemInsufficient =
    walletOp === "redeem" && walletAmtPaise > 0 && walletAmtPaise > selectedAssetValue;
  const walletBlocked = investInsufficient || redeemInsufficient;
  const walletProjected =
    walletOp === "invest"
      ? balance - (walletAmtPaise > 0 ? walletAmtPaise : 0)
      : balance + (walletAmtPaise > 0 ? walletAmtPaise : 0);
  const investedProjected =
    walletOp === "invest" && walletAmtPaise > 0
      ? investedPaise + walletAmtPaise
      : walletOp === "redeem" && walletAmtPaise > 0
        ? Math.max(0, investedPaise - walletAmtPaise)
        : investedPaise;
  const cost = Math.round(amount * 100);
  const insufficient = payFromWallet && cost > balance;
  const last = {
    Virtual: wallet.portfolio_total_value,
    Contributed: tx.reduce((sum, t) => sum + (t.roundup ?? 0), 0) / 100,
  };
  const missing = transactions.filter(
    (t) =>
      !tx.some(
        (row) =>
          row.merchant === t.merchant &&
          row.date === t.date &&
          row.paise === t.paise,
      ),
  );
  const delta = wallet.portfolio_total_value - investedTotal;
  const merchants: Record<string, typeof Store> = {
    Groceries: ShoppingBasket,
    Dining: Coffee,
    Health: HeartPulse,
    Travel: Bus,
  };
  const [filter, show] = useState("All");
  const visible = tx
    .filter((t) => filter === "All" || t.category === filter)
    .reverse();

  return (
    <>
      <div className="portfolioBanner">
        <div>
          <span className="statusPill">
            <Coins size={16} />
            Virtual only · No real money moves.
          </span>
          <p>Virtual portfolio</p>
          <strong>{money(last?.Virtual ?? 0, 2)}</strong>
          <span>
            {money(investedTotal, 2)} invested · {delta > 0 ? "+" : ""}
            {money(delta, 2)} virtual gain/loss
          </span>
        </div>
        <div>
          <p>Total virtual rewards</p>
          <strong>{money(last?.Contributed ?? 0, 2)}</strong>
          <span>Across {tx.length} virtual transactions</span>
        </div>
        <div className="roundExample">
          <p>Available virtual cash</p>
          <strong>{money(balance / 100, 2)}</strong>

          <span>
            Bonus virtual money is added to your profile automatically with each transaction.
          </span>
        </div>
      </div>
      <Card title="Virtual wallet">
        <div className="row" style={{ flexWrap: "wrap", gap: 16, marginBottom: 14 }}>
          <div>
            <small>Virtual cash left</small>
            <div><b>{money(balance / 100, 2)}</b></div>
          </div>
          <div>
            <small>Total invested</small>
            <div><b>{money(investedTotal, 2)}</b></div>
          </div>
          <div>
            <small>Portfolio value</small>
            <div><b>{money(wallet.portfolio_total_value, 2)}</b></div>
          </div>
          <div>
            <small>Available to invest more</small>
            <div><b>{money(balance / 100, 2)}</b></div>
          </div>
        </div>
        <form
          className="actions"
          onSubmit={async (e) => {
            e.preventDefault();
            if (busy || walletBlocked || !(walletAmtPaise > 0)) return;
            const saved = await run(
              () =>
                api("dashboards/shadow-wallet/" + walletOp, {
                  amount: walletAmtPaise / 100,
                  ...(walletOp !== "deposit" ? { asset_type: walletAsset } : {}),
                  idempotency_key: crypto.randomUUID(),
                }),
              walletOp === "invest"
                ? "Virtual investment increased"
                : walletOp === "redeem"
                  ? "Virtual investment reduced"
                  : "Virtual funds added",
            );
            if (saved) setWalletAmount(NaN);
          }}
        >
          <select
            aria-label="Operation"
            name="operation"
            value={walletOp}
            disabled={busy}
            onChange={(e) =>
              setWalletOp(e.target.value as "invest" | "redeem" | "deposit")
            }
          >
            <option value="invest">Invest virtually (increase)</option>
            <option value="redeem">Reduce investment (withdraw)</option>
            <option value="deposit">Add virtual funds</option>
          </select>
          {walletOp !== "deposit" && (
            <select
              aria-label="Virtual asset"
              name="asset"
              value={walletAsset}
              disabled={busy}
              onChange={(e) => setWalletAsset(e.target.value)}
            >
              <option value="index_basket">Index</option>
              <option value="gold_synthetic">Gold</option>
              <option value="debt_basket">Debt</option>
              <option value="fd_synthetic">FD</option>
            </select>
          )}
          <input
            name="amount"
            aria-label="Virtual amount"
            type="number"
            min=".01"
            step=".01"
            max="1000000"
            value={Number.isFinite(walletAmount) ? walletAmount : ""}
            onChange={(e) =>
              setWalletAmount(e.target.value === "" ? NaN : Number(e.target.value))
            }
            placeholder={
              walletOp === "invest"
                ? `Up to ${money(balance / 100, 2)}`
                : walletOp === "redeem"
                  ? `Up to ${money(selectedAssetValue / 100, 2)}`
                  : "Amount to add (₹)"
            }
            disabled={busy}
            required
          />
          <button disabled={busy || walletBlocked}>
            {walletOp === "invest"
              ? "Increase investment"
              : walletOp === "redeem"
                ? "Reduce investment"
                : "Add virtual funds"}
          </button>
        </form>
        <div aria-live="polite" style={{ marginTop: 10 }}>
          {investInsufficient ? (
            <span role="alert">
              Insufficient virtual cash to invest. You have {money(balance / 100, 2)} left — add virtual funds or lower the amount.
            </span>
          ) : redeemInsufficient ? (
            <span role="alert">
              Only {money(selectedAssetValue / 100, 2)} is invested in this asset. Lower the amount to reduce your investment.
            </span>
          ) : walletAmtPaise > 0 ? (
            <small>
              {walletOp === "invest"
                ? `After investing: ${money(walletProjected / 100, 2)} cash left · ${money(investedProjected / 100, 2)} invested`
                : walletOp === "redeem"
                  ? `After reducing: ${money(walletProjected / 100, 2)} cash left · ${money(investedProjected / 100, 2)} invested`
                  : `After adding funds: ${money(walletProjected / 100, 2)} cash left`}
            </small>
          ) : (
            <small>
              {walletOp === "redeem"
                ? `You can reduce up to ${money(selectedAssetValue / 100, 2)} from this asset.`
                : balance > 0
                  ? `You can invest up to ${money(balance / 100, 2)} more right now.`
                  : "No virtual cash left to invest. Make a transaction or add virtual funds to continue."}
            </small>
          )}
        </div>
        <details>
          <summary>Holdings and ledger</summary>
          {wallet.holdings.map((h, i) => (
            <p key={i}>
              {h.asset_name} · {money(h.current_value, 2)}
            </p>
          ))}
          {wallet.ledger.map((l, i) => (
            <p key={i}>
              {l.entry_type === "virtual_adjustment" && l.amount < 0 ? "Expense" : l.entry_type.replaceAll("_", " ")} · {money(l.amount, 2)} →{" "}
              {money(l.balance_after, 2)}
            </p>
          ))}
        </details>
      </Card>
      {demo && missing.length > 0 && (
        <div className="row">
          <p>Explore more examples without changing your existing purchases.</p>
          <button
            onClick={() => {
              show("All");
              update({ tx: [...tx, ...missing] }, "Sample purchases added");
            }}
          >
            Load recorded purchases
          </button>
        </div>
      )}
      <div className="workbench reverse">
        <Portfolio />
        <Card
          title="Add virtual transaction"
          extra={<ReceiptText color="#1466e8" />}
        >
          <form
            className="stack"
            onSubmit={async (e) => {
              e.preventDefault();
              if (busy || insufficient) return;
              const form = e.currentTarget;
              const fields = new FormData(form);
              const entry = {
                merchant_name: String(fields.get("merchant")).trim(),
                category: fields.get("category"),
                transaction_at: fields.get("date") + "T12:00:00Z",
                amount: cost / 100,
                transaction_type: "debit",
                source: demo ? "synthetic" : "manual_entry",
                payment_method: payFromWallet ? "virtual_wallet" : "upi",
              };
              const signature = JSON.stringify(entry);
              if (pending.current?.signature !== signature)
                pending.current = { signature, id: crypto.randomUUID() };
              const external_event_id = pending.current.id;
              let added = 0;
              const saved = await run(
                async () => {
                  const res = await api<{ virtual_reward_added?: number }>(
                    "dashboards/analytics/transactions",
                    {
                      transactions: [{ ...entry, external_event_id }],
                    },
                  );
                  added = Number(res?.virtual_reward_added ?? 0);
                },
                "Transaction recorded · Virtual money added",
              );
              if (!saved) return;
              setRewardNotice({
                added,
                amount: entry.amount,
                merchant: entry.merchant_name,
                fromWallet: payFromWallet,
              });
              pending.current = null;
              show("All");
              form.reset();
              set(NaN);
            }}
          >
            {rewardNotice && (
              <div
                role="status"
                aria-live="polite"
                className="row"
                style={{
                  background: "#eefbf3",
                  border: "1px solid #9be2b8",
                  borderRadius: 12,
                  padding: "10px 14px",
                  gap: 12,
                  color: "#0f5132",
                }}
              >
                <span>
                  <b>Virtual money added: {money(rewardNotice.added, 2)}</b>
                  <br />
                  <small>
                    {rewardNotice.merchant} ({money(rewardNotice.amount, 2)}) recorded
                    {rewardNotice.fromWallet ? " from your virtual wallet" : ""}. Your virtual cash and profile are updated.
                  </small>
                </span>
                <button
                  type="button"
                  aria-label="Dismiss message"
                  onClick={() => setRewardNotice(null)}
                >
                  OK
                </button>
              </div>
            )}
            <label>
              Payment source
              <select value={payFromWallet ? "wallet" : "external"}
                disabled={busy}
                onChange={e => setPayFromWallet(e.target.value === "wallet")}>
                <option value="wallet">Virtual wallet</option>
                <option value="external">Paid elsewhere</option>
              </select>
            </label>
            <label>
              Merchant
              <input
                required
                name="merchant"
                maxLength={50}
                pattern=".*\S.*"
                placeholder="Sample shop"
              />
            </label>
            <div className="fields">
              <label>
                Category
                <select name="category">
                  {["Groceries", "Dining", "Health", "Travel", "Other"].map(
                    (c) => (
                      <option key={c}>{c}</option>
                    ),
                  )}
                </select>
              </label>
              <label>
                Date
                <input
                  required
                  type="date"
                  name="date"
                  defaultValue={new Date().toLocaleDateString("sv-SE")}
                />
              </label>
            </div>
            <Field
              label="Amount (₹)"
              value={amount}
              on={set}
              min={0.01}
              step={0.01}
            />
            <div aria-live="polite">
              {insufficient ? (
                <span role="alert">Insufficient virtual cash. Add virtual funds above or choose Paid elsewhere.</span>
              ) : (
                <div className="row">
                  <span>Available virtual cash</span>
                  <b>{money(balance / 100, 2)}</b>
                </div>
              )}
            </div>
            <button className="primary" disabled={busy || insufficient}>
              <Plus size={16} />
              Add transaction
            </button>
          </form>
        </Card>
      </div>
      <Card
        title="Transactions"
        extra={
          <select
            aria-label="Filter by category"
            className="small"
            value={filter}
            onChange={(e) => show(e.target.value)}
          >
            {["All", ...Object.keys(merchants), "Other"].map((v) => (
              <option key={v} value={v}>
                {v === "All" ? "All categories" : v}
              </option>
            ))}
          </select>
        }
      >
        {!visible.length && (
          <p>
            No matching transactions. Add a sample purchase or change the
            filter.
          </p>
        )}
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {["Date", "Merchant", "Category", "Payment", "Amount", "Virtual added"].map(
                  (k) => (
                    <th key={k}>{k}</th>
                  ),
                )}
              </tr>
            </thead>
            <tbody>
              {visible.map((t, i) => {
                const Icon = merchants[t.category] ?? Store;
                return (
                  <tr key={i}>
                    <td>{t.date}</td>
                    <td>
                      <span className="statLabel">
                        <span className="icon blue">
                          <Icon size={16} />
                        </span>
                        {t.merchant} · {t.source}
                      </span>
                    </td>
                    <td>{t.category}</td>
                    <td>
                      {t.paymentMethod === "virtual_wallet"
                        ? "Virtual wallet"
                        : "External"}
                    </td>
                    <td>{money(t.paise / 100, 2)}</td>
                    <td className="positive">
                      {money((t.roundup ?? roundUp(t.paise)) / 100, 2)}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="mt-4">
          These purchases are simulated. No account is connected. Virtual
          outcomes do not predict real returns.
        </p>
      </Card>
      <Continue to="/adaptive-sip" label="Explore monthly contributions" />
    </>
  );
}
export function Sip() {
  const { p } = useDemo();
  const { data, run, busy } = useWorkspace();
  const [fixed, change] = useState(
      data.sip.plan?.target_monthly_amount ?? data.financial?.monthly_sip ?? 0,
    ),
    [months, length] = useState(12),
    [event, toggle] = useState(true);
  const [draft, set] = useState(p),
    [original, sync] = useState(p);
  if (original !== p) {
    sync(p);
    set(p);
  }
  const [f, setF] = useState(fixed),
    [n, setN] = useState(months);
  const rows = sip(p, fixed, months, event);
  return (
    <>
      <Note>
        A SIP lets you invest a chosen amount regularly in a mutual fund. Its
        value can rise or fall. “Adaptive” means the example adjusts to what’s
        left after bills. These totals show contributions only. Returns are not
        guaranteed and no real SIP changes.
      </Note>
      <Stats
        items={[
          [
            "Fixed total",
            money(fixed * months),
            "Over " + months + " months",
            CalendarDays,
          ],
          [
            "Adaptive total",
            money(rows.reduce((sum, d) => sum + d.Adaptive, 0)),
            event ? "Month 3 paused" : "Limited by surplus",
            PiggyBank,
          ],
          [
            "Monthly surplus",
            money(metrics(p).surplus),
            "Before contributions",
            Wallet,
          ],
        ]}
      />
      <div className="workbench">
        <Card title="Contribution settings">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              change(f);
              length(n);
              void run(async () => {
                if (draft !== p) await saveProfile(draft, data);
                await api("dashboards/adaptive-sip/plan", {
                  target_monthly_amount: f,
                  minimum_amount: 0,
                  maximum_amount: f,
                });
                await api("dashboards/adaptive-sip/compute", {
                  monthly_income: draft.income,
                  monthly_expenses: metrics(draft).expenses,
                  emergency_fund: draft.savings,
                  contribution_month:
                    new Date().toISOString().slice(0, 7) + "-01",
                });
              }, "Virtual SIP plan saved");
            }}
          >
            <div className="fields">
              <Field
                label="Fixed monthly contribution (₹)"
                value={f}
                on={setF}
              />
              <Field
                label="Months (3–60)"
                min={3}
                max={60}
                value={n}
                on={setN}
              />
            </div>
            <details className="budgetSettings">
              <summary>
                Edit monthly budget & savings <ChevronDown size={15} />
              </summary>
              <div className="fields mt-4">
                <ProfileFields compact p={draft} set={set} />
              </div>
            </details>
            <div className="stack mt-5">
              <label className="check eventSwitch">
                <input
                  type="checkbox"
                  checked={event}
                  onChange={(e) => toggle(e.target.checked)}
                />
                Simulate an emergency in month 3
              </label>
              <button disabled={busy} className="primary">
                Update profile & compare
              </button>
              <details>
                <summary>Virtual contribution history</summary>
                {data.sip.history.map((h, i) => (
                  <p key={i}>
                    {h.contribution_month} · {money(h.adaptive_sip_amount, 2)}{" "}
                    {h.pause_reason}
                  </p>
                ))}
              </details>
            </div>
          </form>
        </Card>
        <Card title="Monthly contributions">
          <Chart bars data={rows} keys={["Fixed", "Adaptive"]} />
          <p>
            Fixed contributions stay unchanged. Adaptive contributions are
            capped at positive surplus after all expenses and debt. An emergency
            pauses month 3. Emergency savings stay separate. No returns are
            included.
          </p>
        </Card>
      </div>
      <Card
        title="Month by month"
        extra={<span className="sample">Contributions only</span>}
      >
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Month</th>
                <th>Fixed</th>
                <th>Adaptive</th>
                <th>Reason</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.label}>
                  <td>{r.label}</td>
                  <td>{money(r.Fixed)}</td>
                  <td>{money(r.Adaptive)}</td>
                  <td>
                    {event && r.label === "M3"
                      ? "Emergency pause"
                      : r.Fixed === r.Adaptive
                        ? "Matches fixed"
                        : "Limited by surplus"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </>
  );
}
export function Analytics() {
  const { data, demo } = useWorkspace();
  const { p, tx, rate } = useDemo(),
    [period, periodSet] = useState(6),
    { history, alerts } = monthly(data.transactions, period);
  const { expenses, surplus } = metrics(p);

  const cats = [
    { name: "Essential", value: p.essential },
    { name: "Discretionary", value: p.extra },
    { name: "Debt", value: p.debt },
  ];

  function download() {
    const csv = [
      ["Month", "Income INR", "Expenses INR", "Savings INR"],
      ...history.map((d) => Object.values(d)),
      [],
      ["Category", "INR"],
      ...cats.map((c) => Object.values(c)),
      [],
      ["Transaction", "Contributed INR", "Virtual INR"],
      ...portfolio(tx, rate).map((d) => Object.values(d)),
    ]
      .map((r) => r.join(","))
      .join("\r\n");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
    a.download = "virtual-finances.csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  return (
    <>
      <div className="row">
        <div className="actions">
          <span className="sample">
            {demo ? "Synthetic demo" : "Saved data"}
          </span>
          {[3, 6].map((v) => (
            <button
              aria-pressed={period === v}
              key={v}
              onClick={() => periodSet(v)}
            >
              {v} months
            </button>
          ))}
        </div>
        <button onClick={download}>
          <Download size={17} />
          Download CSV
        </button>
      </div>
      <Stats
        items={[
          ["Income", money(p.income), "Monthly profile", ArrowDownToLine],
          [
            "Expenses",
            money(expenses),
            "Includes debt payments",
            ArrowUpFromLine,
          ],
          [
            surplus < 0 ? "Shortfall" : "Surplus",
            money(surplus),
            p.income
              ? Math.abs((surplus / p.income) * 100).toFixed(1) + "% of income"
              : "No income",
            Wallet,
          ],
          [
            "Virtual portfolio",
            money(data.wallet.portfolio_total_value, 2),
            money(data.wallet.wallet.virtual_cash_balance, 2) +
              " left · " +
              money(
                data.wallet.holdings.reduce((n, h) => n + h.invested_amount, 0),
                2,
              ) +
              " invested",
            Coins,
          ],
        ]}
      />
      <div className="workbench">
        <Card title="Monthly spending">
          {metrics(p).expenses ? (
            <>
              <div className="donut" style={{ height: 190 }}>
                <div>
                  <b>{money(expenses)}</b>
                  <small>Budget</small>
                </div>
                <ResponsiveContainer>
                  <PieChart>
                    <Pie
                      isAnimationActive={false}
                      data={cats}
                      dataKey="value"
                      innerRadius={55}
                      outerRadius={85}
                      paddingAngle={2}
                    >
                      {cats.map((c, i) => (
                        <Cell key={c.name} fill={colors[i]} />
                      ))}
                    </Pie>
                    <Tooltip formatter={(v) => money(Number(v))} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              {cats.map((c, i) => (
                <div key={c.name} className="row py-1">
                  <span>
                    <i style={{ background: colors[i] }} />
                    {c.name}
                  </span>
                  <b>
                    {money(c.value)} · {((100 * c.value) / expenses).toFixed(0)}
                    %
                  </b>
                </div>
              ))}
            </>
          ) : (
            <p>No spending entered.</p>
          )}
        </Card>
        <Card
          title="Cash flow trend"
          extra={<span className="sample">Recent records</span>}
        >
          {!history.length ? (
            <p>No transactions recorded.</p>
          ) : (
            <Chart data={history} keys={["Income", "Expenses", "Savings"]} />
          )}
          <p>
            Savings were positive in{" "}
            {history.filter((d) => d.Savings > 0).length} of {history.length}{" "}
            recorded months. Based on recorded transactions. Savings are income
            minus total spending.
          </p>
        </Card>
      </div>
      <Card title="Recorded spending by category">
        {Array.from(new Set(tx.map((t) => t.category))).map((c) => (
          <p key={c}>
            {c} ·{" "}
            {money(
              tx
                .filter((t) => t.category === c)
                .reduce((n, t) => n + t.paise, 0) / 100,
              2,
            )}
          </p>
        ))}
        {history.length > 0 && (
          <p>
            Monthly cash flow forecast using the recorded average ·{" "}
            {money(
              history.reduce((n, r) => n + r.Savings, 0) / history.length,
              2,
            )}
          </p>
        )}
      </Card>
      <div className="split">
        <Portfolio />
        <Card
          title="Spending alerts"
          extra={<span className="sample">{alerts.length+data.anomalies.length} flagged</span>}
        >
          <p>
            We flag months when expenses including debt exceed 80% of income.
          </p>
          {data.anomalies.map((item,i)=><p key={i}>{item.date} · {item.category} · {money(item.amount,2)} was unusually high for the recorded purchases.</p>)}
          {alerts.length ? (
            alerts.map((d) => (
              <div className="row py-4 border-b border-slate-100" key={d.label}>
                {d.label} ·{" "}
                {d.Income
                  ? ((d.Expenses / d.Income) * 100).toFixed(1) + "%"
                  : "No income"}
                <b>
                  {money(d.Expenses)} spent of {money(d.Income)}
                </b>
              </div>
            ))
          ) : (
            <p className="mt-5">No months above the threshold.</p>
          )}
        </Card>
      </div>
    </>
  );
}
