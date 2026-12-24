import { Localized, translate } from "./locale";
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
        <span className="sample"><Localized>{"Hypothetical scenarios"}</Localized></span>
        <Link className="deepLink" to="/ai-companion#crisis"><Localized>{"Explore the 2020 decline and cash emergencies "}</Localized><ArrowRight size={16} />
        </Link>
      </div>
      <details className="card">
        <summary><Localized>{"Saved simulations ("}</Localized><Localized>{data.simulations.length}</Localized>)</summary>
        {data.simulations.map((item) => (
          <details key={item.created_at}>
            <summary>
              <Localized>{item.title}</Localized> · {item.created_at.slice(0, 10)}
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
        ><Localized>{"Save 5-year projection · 8% growth, 6% inflation "}</Localized></button>
      </details>
      <div
        className="scenarioChoices"
        role="group"
        aria-label={translate("Choose a scenario")}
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
                  <Localized>{
                    [
                      "What if my income stops?",
                      "What if I need money urgently?",
                      "What if the market falls?",
                    ][i]
                  }</Localized>
                </b>
                <small>
                  <Localized>{
                    [
                      "No income for 2 months",
                      "₹20,000 one-time bill",
                      "20% fall on ₹1,00,000",
                    ][i]
                  }</Localized>
                </small>
              </span>
              <ArrowRight size={16} />
            </button>
          );
        })}
      </div>
      <div className="workbench">
        <Card
          title={translate("Scenario settings")}
          extra={
            <button className="deepLink" onClick={() => choose(baseline)}>
              <RotateCcw size={15} /><Localized>{"Reset "}</Localized></button>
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
              <Play size={16} /><Localized>{"Run simulation "}</Localized></button>
            <p className="fine mt-3">
              <Localized>{draft !== run || amount !== starting
                ? "Settings changed. Run to update the results."
                : "Choose a preset to run it instantly, or enter your own assumptions."}</Localized>
            </p>
          </form>
        </Card>
        <Card
          title={translate("Before and after")}
          extra={<span className="sample"><Localized>{run.duration}</Localized><Localized>{" months"}</Localized></span>}
        >
          <p role="status" ref={results} style={{ scrollMarginTop: 80 }}>
            <Localized>{run.loss}</Localized><Localized>{"% income loss · "}</Localized>{money(run.cost)}<Localized>{" expense · "}</Localized><Localized>{run.drop}</Localized><Localized>{"% market decline "}</Localized></p>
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
                  <Localized>{label}</Localized>
                </span>
                <span><Localized>{start}</Localized></span>
                <ArrowRight size={17} />
                <b><Localized>{end}</Localized></b>
              </div>
            ))}
          </div>
          <p className="example marketLine"><Localized>{"Hypothetical market loss of"}</Localized><Localized>{" "}</Localized>
            {money(market.loss, Number.isInteger(market.loss) ? 0 : 2)}<Localized>{". Individual mutual funds can move differently. This market change does not reduce bank cash or fixed deposits. "}</Localized></p>
          {peakGap > 0 ? (
            <div className="warning"><Localized>{"Uncovered expenses reach "}</Localized>{money(peakGap)}<Localized>{". At the end of this period, "}</Localized>{money(end.Gap)}<Localized>{" remains unpaid. "}</Localized></div>
          ) : (
            <p className="positive"><Localized>{"No unpaid expenses at the end of this period. "}</Localized></p>
          )}
        </Card>
      </div>
      <Card title={translate("Monthly balances")}>
        <Chart data={rows} keys={["Cash", "Virtual", "Gap"]} />
        <details className="mt-4">
          <summary><Localized>{"Simulation assumptions "}</Localized><ChevronDown size={15} />
          </summary>
          <p><Localized>{"Each month adds reduced income less normal expenses to cash. The one-time expense and decline occur in month one. This separate "}</Localized>{money(starting)}<Localized>{" virtual example stays invested. Coverage equals cash divided by monthly essentials and EMI. "}</Localized></p>
        </details>
      </Card>
      <Continue to="/shadow-investment" label="Practise with virtual money" />
    </>
  );
}
export function Shadow() {
  const { data, demo, run, busy, updateGuest } = useWorkspace();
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
            <Coins size={16} /><Localized>{"Virtual only · No real money moves. "}</Localized></span>
          <p><Localized>{"Virtual portfolio"}</Localized></p>
          <strong>{money(last?.Virtual ?? 0, 2)}</strong>
          <span>
            {money(investedTotal, 2)}<Localized>{" invested · "}</Localized><Localized>{delta > 0 ? "+" : ""}</Localized>
            {money(delta, 2)}<Localized>{" virtual gain/loss "}</Localized></span>
        </div>
        <div>
          <p><Localized>{"Total virtual rewards"}</Localized></p>
          <strong>{money(last?.Contributed ?? 0, 2)}</strong>
          <span><Localized>{"Across "}</Localized><Localized>{tx.length}</Localized><Localized>{" virtual transactions"}</Localized></span>
        </div>
        <div className="roundExample">
          <p><Localized>{"Available virtual cash"}</Localized></p>
          <strong>{money(balance / 100, 2)}</strong>

          <span><Localized>{"Bonus virtual money is added to your profile automatically with each transaction. "}</Localized></span>
        </div>
      </div>
      <Card title={translate("Virtual wallet")}>
        <div className="row" style={{ flexWrap: "wrap", gap: 16, marginBottom: 14 }}>
          <div>
            <small><Localized>{"Virtual cash left"}</Localized></small>
            <div><b>{money(balance / 100, 2)}</b></div>
          </div>
          <div>
            <small><Localized>{"Total invested"}</Localized></small>
            <div><b>{money(investedTotal, 2)}</b></div>
          </div>
          <div>
            <small><Localized>{"Portfolio value"}</Localized></small>
            <div><b>{money(wallet.portfolio_total_value, 2)}</b></div>
          </div>
          <div>
            <small><Localized>{"Available to invest more"}</Localized></small>
            <div><b>{money(balance / 100, 2)}</b></div>
          </div>
        </div>
        <form
          className="actions"
          onSubmit={async (e) => {
            e.preventDefault();
            if (busy || walletBlocked || !(walletAmtPaise > 0)) return;
            if (demo) {
              const value = walletAmtPaise / 100;
              const deposit = walletOp === "deposit";
              const invest = walletOp === "invest";
              const cash = wallet.wallet.virtual_cash_balance + (deposit ? value : invest ? -value : value);
              const total = wallet.portfolio_total_value + (invest ? value : walletOp === "redeem" ? -value : 0);
              const holdings = wallet.holdings.map((holding) => {
                if (holding.asset_type !== walletAsset || deposit) return holding;
                const sign = invest ? 1 : -1;
                return { ...holding, invested_amount: Math.max(0, holding.invested_amount + sign * value), current_value: Math.max(0, holding.current_value + sign * value) };
              });
              if (invest && !holdings.some((holding) => holding.asset_type === walletAsset)) {
                holdings.push({ asset_type: walletAsset, asset_name: walletAsset.replaceAll("_", " "), invested_amount: value, current_value: value });
              }
              updateGuest((current) => ({ ...current, wallet: {
                ...current.wallet,
                wallet: { virtual_cash_balance: cash },
                portfolio_total_value: total,
                holdings,
                ledger: [{ entry_type: deposit ? "virtual_adjustment" : invest ? "virtual_purchase" : "virtual_redemption", amount: deposit ? value : invest ? -value : value, balance_after: cash }, ...current.wallet.ledger],
              } }), deposit ? "Virtual funds added" : invest ? "Virtual investment increased" : "Virtual investment reduced");
              setWalletAmount(NaN);
              return;
            }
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
            aria-label={translate("Operation")}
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
              aria-label={translate("Virtual asset")}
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
            aria-label={translate("Virtual amount")}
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
            <Localized>{walletOp === "invest"
              ? "Increase investment"
              : walletOp === "redeem"
                ? "Reduce investment"
                : "Add virtual funds"}</Localized>
          </button>
        </form>
        <div aria-live="polite" style={{ marginTop: 10 }}>
          {investInsufficient ? (
            <span role="alert"><Localized>{"Insufficient virtual cash to invest. You have "}</Localized>{money(balance / 100, 2)}<Localized>{" left — add virtual funds or lower the amount. "}</Localized></span>
          ) : redeemInsufficient ? (
            <span role="alert"><Localized>{"Only "}</Localized>{money(selectedAssetValue / 100, 2)}<Localized>{" is invested in this asset. Lower the amount to reduce your investment. "}</Localized></span>
          ) : walletAmtPaise > 0 ? (
            <small>
              <Localized>{walletOp === "invest"
                ? `After investing: ${money(walletProjected / 100, 2)} cash left · ${money(investedProjected / 100, 2)} invested`
                : walletOp === "redeem"
                  ? `After reducing: ${money(walletProjected / 100, 2)} cash left · ${money(investedProjected / 100, 2)} invested`
                  : `After adding funds: ${money(walletProjected / 100, 2)} cash left`}</Localized>
            </small>
          ) : (
            <small>
              <Localized>{walletOp === "redeem"
                ? `You can reduce up to ${money(selectedAssetValue / 100, 2)} from this asset.`
                : balance > 0
                  ? `You can invest up to ${money(balance / 100, 2)} more right now.`
                  : "No virtual cash left to invest. Make a transaction or add virtual funds to continue."}</Localized>
            </small>
          )}
        </div>
        <details>
          <summary><Localized>{"Holdings and ledger"}</Localized></summary>
          {wallet.holdings.map((h, i) => (
            <p key={i}>
              <Localized>{h.asset_name}</Localized> · {money(h.current_value, 2)}
            </p>
          ))}
          {wallet.ledger.map((l, i) => (
            <p key={i}>
              <Localized>{l.entry_type === "virtual_adjustment" && l.amount < 0 ? "Expense" : l.entry_type.replaceAll("_", " ")}</Localized> · {money(l.amount, 2)} →<Localized>{" "}</Localized>
              {money(l.balance_after, 2)}
            </p>
          ))}
        </details>
      </Card>
      {demo && missing.length > 0 && (
        <div className="row">
          <p><Localized>{"Explore more examples without changing your existing purchases."}</Localized></p>
          <button
            onClick={() => {
              show("All");
              update({ tx: [...tx, ...missing] }, "Sample purchases added");
            }}
          ><Localized>{"Load recorded purchases "}</Localized></button>
        </div>
      )}
      <div className="workbench reverse">
        <Portfolio />
        <Card
          title={translate("Add virtual transaction")}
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
                category: String(fields.get("category") ?? "Other"),
                transaction_at: String(fields.get("date") ?? new Date().toISOString().slice(0, 10)) + "T12:00:00Z",
                amount: cost / 100,
                transaction_type: "debit",
                source: demo ? "synthetic" : "manual_entry",
                payment_method: payFromWallet ? "virtual_wallet" : "upi",
              };
              const signature = JSON.stringify(entry);
              if (pending.current?.signature !== signature)
                pending.current = { signature, id: crypto.randomUUID() };
              if (demo) {
                const roundup = Math.ceil(entry.amount / 50) * 50 - entry.amount;
                const eventId = pending.current.id;
                updateGuest((current) => {
                  const cash = Math.max(0, current.wallet.wallet.virtual_cash_balance - (payFromWallet ? entry.amount : 0) + roundup);
                  return {
                    ...current,
                    transactions: [...current.transactions, { ...entry, virtual_roundup_amount: roundup, external_event_id: eventId }],
                    wallet: {
                      ...current.wallet,
                      wallet: { virtual_cash_balance: cash },
                      ledger: [{ entry_type: "virtual_roundup", amount: roundup, balance_after: cash }, ...current.wallet.ledger],
                    },
                  };
                }, "Transaction recorded · Virtual money added");
                setRewardNotice({ added: roundup, amount: entry.amount, merchant: entry.merchant_name, fromWallet: payFromWallet });
                pending.current = null;
                show("All");
                form.reset();
                set(NaN);
                return;
              }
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
                  <b><Localized>{"Virtual money added: "}</Localized>{money(rewardNotice.added, 2)}</b>
                  <br />
                  <small>
                    <Localized>{rewardNotice.merchant}</Localized> ({money(rewardNotice.amount, 2)}<Localized>{") recorded "}</Localized><Localized>{rewardNotice.fromWallet ? " from your virtual wallet" : ""}</Localized><Localized>{". Your virtual cash and profile are updated. "}</Localized></small>
                </span>
                <button
                  type="button"
                  aria-label={translate("Dismiss message")}
                  onClick={() => setRewardNotice(null)}
                ><Localized>{"OK "}</Localized></button>
              </div>
            )}
            <label><Localized>{"Payment source "}</Localized><select value={payFromWallet ? "wallet" : "external"}
                disabled={busy}
                onChange={e => setPayFromWallet(e.target.value === "wallet")}>
                <option value="wallet">Virtual wallet</option>
                <option value="external">Paid elsewhere</option>
              </select>
            </label>
            <label><Localized>{"Merchant "}</Localized><input
                required
                name="merchant"
                maxLength={50}
                pattern=".*\S.*"
                placeholder={translate("Sample shop")}
              />
            </label>
            <div className="fields">
              <label><Localized>{"Category "}</Localized><select name="category">
                  {["Groceries", "Dining", "Health", "Travel", "Other"].map(
                    (c) => (
                      <option key={c}>{c}</option>
                    ),
                  )}
                </select>
              </label>
              <label><Localized>{"Date "}</Localized><input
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
                <span role="alert"><Localized>{"Insufficient virtual cash. Add virtual funds above or choose Paid elsewhere."}</Localized></span>
              ) : (
                <div className="row">
                  <span><Localized>{"Available virtual cash"}</Localized></span>
                  <b>{money(balance / 100, 2)}</b>
                </div>
              )}
            </div>
            <button className="primary" disabled={busy || insufficient}>
              <Plus size={16} /><Localized>{"Add transaction "}</Localized></button>
          </form>
        </Card>
      </div>
      <Card
        title={translate("Transactions")}
        extra={
          <select
            aria-label={translate("Filter by category")}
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
          <p><Localized>{"No matching transactions. Add a sample purchase or change the filter. "}</Localized></p>
        )}
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {["Date", "Merchant", "Category", "Payment", "Amount", "Virtual added"].map(
                  (k) => (
                    <th key={k}><Localized>{k}</Localized></th>
                  ),
                )}
              </tr>
            </thead>
            <tbody>
              {visible.map((t, i) => {
                const Icon = merchants[t.category] ?? Store;
                return (
                  <tr key={i}>
                    <td><Localized>{t.date}</Localized></td>
                    <td>
                      <span className="statLabel">
                        <span className="icon blue">
                          <Icon size={16} />
                        </span>
                        <Localized>{t.merchant}</Localized> · <Localized>{t.source}</Localized>
                      </span>
                    </td>
                    <td><Localized>{t.category}</Localized></td>
                    <td>
                      <Localized>{t.paymentMethod === "virtual_wallet"
                        ? "Virtual wallet"
                        : "External"}</Localized>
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
        <p className="mt-4"><Localized>{"These purchases are simulated. No account is connected. Virtual outcomes do not predict real returns. "}</Localized></p>
      </Card>
      <Continue to="/adaptive-sip" label="Explore monthly contributions" />
    </>
  );
}
export function Sip() {
  const { p } = useDemo();
  const { data, demo, run, busy, updateGuest } = useWorkspace();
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
      <Note><Localized>{"A SIP lets you invest a chosen amount regularly in a mutual fund. Its value can rise or fall. “Adaptive” means the example adjusts to what’s left after bills. These totals show contributions only. Returns are not guaranteed and no real SIP changes. "}</Localized></Note>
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
        <Card title={translate("Contribution settings")}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              change(f);
              length(n);
              if (demo) {
                if (draft !== p) updateGuest((current) => ({ ...current, financial: {
                  ...current.financial,
                  monthly_income: draft.income,
                  monthly_essential_expenses: draft.essential,
                  monthly_discretionary_expenses: draft.extra,
                  monthly_emi: draft.debt,
                  emergency_fund: draft.savings,
                } }), "Synthetic budget updated");
                else updateGuest((current) => current, "Virtual SIP comparison updated");
                return;
              }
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
              <summary><Localized>{"Edit monthly budget & savings "}</Localized><ChevronDown size={15} />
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
                /><Localized>{"Simulate an emergency in month 3 "}</Localized></label>
              <button disabled={busy} className="primary"><Localized>{"Update profile & compare "}</Localized></button>
              <details>
                <summary><Localized>{"Virtual contribution history"}</Localized></summary>
                {data.sip.history.map((h, i) => (
                  <p key={i}>
                    <Localized>{h.contribution_month}</Localized> · {money(h.adaptive_sip_amount, 2)}<Localized>{" "}</Localized>
                    <Localized>{h.pause_reason}</Localized>
                  </p>
                ))}
              </details>
            </div>
          </form>
        </Card>
        <Card title={translate("Monthly contributions")}>
          <Chart bars data={rows} keys={["Fixed", "Adaptive"]} />
          <p><Localized>{"Fixed contributions stay unchanged. Adaptive contributions are capped at positive surplus after all expenses and debt. An emergency pauses month 3. Emergency savings stay separate. No returns are included. "}</Localized></p>
        </Card>
      </div>
      <Card
        title={translate("Month by month")}
        extra={<span className="sample"><Localized>{"Contributions only"}</Localized></span>}
      >
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th><Localized>{"Month"}</Localized></th>
                <th><Localized>{"Fixed"}</Localized></th>
                <th><Localized>{"Adaptive"}</Localized></th>
                <th><Localized>{"Reason"}</Localized></th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.label}>
                  <td><Localized>{r.label}</Localized></td>
                  <td>{money(r.Fixed)}</td>
                  <td>{money(r.Adaptive)}</td>
                  <td>
                    <Localized>{event && r.label === "M3"
                      ? "Emergency pause"
                      : r.Fixed === r.Adaptive
                        ? "Matches fixed"
                        : "Limited by surplus"}</Localized>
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
            <Localized>{demo ? "Synthetic demo" : "Saved data"}</Localized>
          </span>
          {[3, 6].map((v) => (
            <button
              aria-pressed={period === v}
              key={v}
              onClick={() => periodSet(v)}
            >
              <Localized>{v}</Localized><Localized>{" months "}</Localized></button>
          ))}
        </div>
        <button onClick={download}>
          <Download size={17} /><Localized>{"Download CSV "}</Localized></button>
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
        <Card title={translate("Monthly spending")}>
          {metrics(p).expenses ? (
            <>
              <div className="donut" style={{ height: 190 }}>
                <div>
                  <b>{money(expenses)}</b>
                  <small><Localized>{"Budget"}</Localized></small>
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
                    <Localized>{c.name}</Localized>
                  </span>
                  <b>
                    {money(c.value)} · {((100 * c.value) / expenses).toFixed(0)}
                    %
                  </b>
                </div>
              ))}
            </>
          ) : (
            <p><Localized>{"No spending entered."}</Localized></p>
          )}
        </Card>
        <Card
          title={translate("Cash flow trend")}
          extra={<span className="sample"><Localized>{"Recent records"}</Localized></span>}
        >
          {!history.length ? (
            <p><Localized>{"No transactions recorded."}</Localized></p>
          ) : (
            <Chart data={history} keys={["Income", "Expenses", "Savings"]} />
          )}
          <p><Localized>{"Savings were positive in"}</Localized><Localized>{" "}</Localized>
            <Localized>{history.filter((d) => d.Savings > 0).length}</Localized><Localized>{" of "}</Localized><Localized>{history.length}</Localized><Localized>{" "}</Localized><Localized>{"recorded months. Based on recorded transactions. Savings are income minus total spending. "}</Localized></p>
        </Card>
      </div>
      <Card title={translate("Recorded spending by category")}>
        {Array.from(new Set(tx.map((t) => t.category))).map((c) => (
          <p key={c}>
            <Localized>{c}</Localized> ·<Localized>{" "}</Localized>
            {money(
              tx
                .filter((t) => t.category === c)
                .reduce((n, t) => n + t.paise, 0) / 100,
              2,
            )}
          </p>
        ))}
        {history.length > 0 && (
          <p><Localized>{"Monthly cash flow forecast using the recorded average ·"}</Localized><Localized>{" "}</Localized>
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
          title={translate("Spending alerts")}
          extra={<span className="sample"><Localized>{alerts.length+data.anomalies.length}</Localized><Localized>{" flagged"}</Localized></span>}
        >
          <p><Localized>{"We flag months when expenses including debt exceed 80% of income. "}</Localized></p>
          {data.anomalies.map((item,i)=><p key={i}><Localized>{item.date}</Localized> · <Localized>{item.category}</Localized> · {money(item.amount,2)}<Localized>{" was unusually high for the recorded purchases."}</Localized></p>)}
          {alerts.length ? (
            alerts.map((d) => (
              <div className="row py-4 border-b border-slate-100" key={d.label}>
                <Localized>{d.label}</Localized> ·<Localized>{" "}</Localized>
                <Localized>{d.Income
                  ? ((d.Expenses / d.Income) * 100).toFixed(1) + "%"
                  : "No income"}</Localized>
                <b>
                  {money(d.Expenses)}<Localized>{" spent of "}</Localized>{money(d.Income)}
                </b>
              </div>
            ))
          ) : (
            <p className="mt-5"><Localized>{"No months above the threshold."}</Localized></p>
          )}
        </Card>
      </div>
    </>
  );
}
