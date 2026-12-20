import { useState, type FormEvent } from 'react';
import { ResponsiveContainer, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip } from 'recharts';
import { money } from './intelligence.ts';
import { forecast, parseWealthCsv, roundUp, shadowSummary, spendingAnalytics, twinTimelines, type Transaction, type Twin, type VirtualBuy } from './wealth.ts';

type View = 'twin' | 'shadow' | 'sip' | 'analytics' | null;
const categories = ['Food', 'Travel', 'Bills', 'Shopping', 'Health', 'Other', 'Salary'];
const sample: Transaction[] = [
  ['2025-01-01', 'income', 40000, 'Salary'], ['2025-01-02', 'expense', 850.50, 'Food'],
  ['2025-01-05', 'expense', 420.25, 'Travel'], ['2025-01-12', 'expense', 1800.75, 'Bills'],
  ['2025-01-20', 'expense', 3200.10, 'Shopping'], ['2025-02-01', 'income', 36000, 'Salary'],
  ['2025-02-03', 'expense', 650.20, 'Food'], ['2025-02-09', 'expense', 510.50, 'Travel'],
  ['2025-02-15', 'expense', 1700.10, 'Bills'], ['2025-02-23', 'expense', 8900.90, 'Health'],
].map(([date, type, amount, category], index) => ({ id: `sample-${index}`, date: String(date), type: type as Transaction['type'], amount: Number(amount), category: String(category), source: 'Sample UPI' }));
const today = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };

export function WealthWorkflows({ view, twin, onMonthly, onEquity }: { view: View; twin: Twin; onMonthly: (income: number, expenses: number) => void; onEquity: (equity: number) => void }) {
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [buys, setBuys] = useState<VirtualBuy[]>([]);
  const [marks, setMarks] = useState<{ date: string; value: number; invested: number }[]>([]);
  const [entry, setEntry] = useState({ date: today(), type: 'expense' as Transaction['type'], amount: '', category: 'Food', source: 'Paytm UPI manual' });
  const [increment, setIncrement] = useState(50);
  const [price, setPrice] = useState(10);
  const [message, setMessage] = useState('');
  const [stress, setStress] = useState({ months: 3, incomeDrop: 50, marketDrop: 20, oneOff: 10000 });
  const [sip, setSip] = useState({ months: 6, fixed: 5000, reserve: 1, incomeDrop: 30, emergency: 15000 });
  const analysis = spendingAnalytics(transactions);
  const upi = transactions.filter((t) => t.source.includes('UPI'));
  const shadow = (() => { try { return shadowSummary(upi, increment, buys, price); } catch { return null; } })();
  const timelines = (() => { try { return twinTimelines(twin, stress.months, stress.incomeDrop, stress.marketDrop, stress.oneOff); } catch { return null; } })();
  const projections = (() => {
    try {
      if (!Number.isInteger(sip.months) || sip.months < 1 || sip.months > 24 || sip.incomeDrop < 0 || sip.incomeDrop > 100) return null;
      const incomes = Array.from({ length: sip.months }, (_, i) => twin.income * (i === 0 ? 1 : 1 - sip.incomeDrop / 100));
      return { fixed: forecast(incomes, twin.expenses, twin.savings, sip.fixed, sip.reserve, sip.emergency, false),
        adaptive: forecast(incomes, twin.expenses, twin.savings, sip.fixed, sip.reserve, sip.emergency, true) };
    } catch { return null; }
  })();

  function add(event: FormEvent) {
    event.preventDefault();
    const amount = Number(entry.amount);
    if (!entry.date || !entry.amount || !Number.isFinite(amount) || amount <= 0 || amount > 1e12) { setMessage('Enter a valid date and positive amount.'); return; }
    setTransactions((previous) => [...previous, { ...entry, amount, id: `manual-${Date.now()}-${previous.length}` }]);
    setEntry((previous) => ({ ...previous, amount: '' })); setMessage('Transaction added to this session.');
  }
  async function importFile(file?: File) {
    if (!file) return;
    try {
      const rows = parseWealthCsv(await file.text()).map((row, i) => ({ ...row, id: `import-${Date.now()}-${i}`, source: 'Paytm UPI CSV (manual)' }));
      if (!rows.length) throw new Error('No transaction rows found.');
      setTransactions((previous) => [...previous, ...rows]); setMessage(`Imported ${rows.length} manually supplied UPI rows.`);
    } catch (error) { setMessage(error instanceof Error ? error.message : 'Could not import CSV.'); }
  }
  function report() {
    const rows = ['month,income,expenses,net_savings', ...analysis.months.map((m) => `${m.month},${m.income.toFixed(2)},${m.expense.toFixed(2)},${m.savings.toFixed(2)}`)];
    if (shadow) rows.push('', 'virtual_invested,virtual_value,virtual_change', `${shadow.invested.toFixed(2)},${shadow.value.toFixed(2)},${shadow.change.toFixed(2)}`);
    if (marks.length) rows.push('', 'valuation_date,value,contributed,change', ...marks.map((m) => `${m.date},${m.value.toFixed(2)},${m.invested.toFixed(2)},${(m.value - m.invested).toFixed(2)}`));
    const url = URL.createObjectURL(new Blob([rows.join('\n')], { type: 'text/csv' }));
    const a = document.createElement('a'); a.href = url; a.download = 'pehla-kadam-financial-report.csv'; a.click(); URL.revokeObjectURL(url);
  }
  if (!view) return null;
  return <section className="intel-section wealth-workflow">
    {message && <p role="status" className="callout">{message}</p>}
    {view === 'twin' && <><h2>Alternative financial timelines</h2><p>Compare the current profile with an income drop, market decline and one-time expense.</p>
      <div className="intel-form">{([['months', 'Months to compare'], ['incomeDrop', 'Income reduction (%)'], ['marketDrop', 'Equity decline (%)'], ['oneOff', 'First-month emergency (₹)']] as const).map(([key, label]) => <label key={key}>{label}
        <input type="number" min={key === 'months' ? 1 : 0} max={key === 'months' ? 24 : key === 'oneOff' ? 1e12 : 100} step={key === 'months' ? 1 : 'any'} value={stress[key]} onChange={(e) => setStress({ ...stress, [key]: Number(e.target.value) })} /></label>)}</div>
      {timelines ? <><div className="intel-results"><article><h3>Baseline ending cash</h3><strong>{money(timelines.baseline.points.at(-1)!.cash)}</strong><p>Illustrative readiness {timelines.baselineScore}/100</p></article>
        <article><h3>Shock ending cash</h3><strong>{money(timelines.shock.points.at(-1)!.cash)}</strong><p>Illustrative readiness {timelines.shockScore}/100</p></article>
        <article><h3>Shock equity value</h3><strong>{money(timelines.shock.equity)}</strong><p>Cash shortfall {money(timelines.shock.points.at(-1)!.uncovered)}</p></article></div>
        <div className="wealth-table"><table><thead><tr><th>Month</th><th>Baseline cash</th><th>Shock cash</th></tr></thead><tbody>{timelines.baseline.points.map((p, i) => <tr key={p.month}><td>{p.month}</td><td>{money(p.cash)}</td><td>{money(timelines.shock.points[i].cash)}</td></tr>)}</tbody></table></div>
        <p className="fineprint">Scores use an illustrative ₹1 lakh goal over 36 months and an unanswered risk question. Cash is floored at zero and shortfalls are tracked separately.</p></> : <p>Enter valid timeline inputs.</p>}
    </>}
    {view === 'shadow' && <><h2>Shadow investment engine</h2><p className="data-badge">Manual import · Virtual only</p>
      <p>Enter Paytm UPI transactions or import a CSV you provide. No account connection is used.</p>
      <form className="intel-form" onSubmit={add}>
        <label>Date<input type="date" required value={entry.date} onChange={(e) => setEntry({ ...entry, date: e.target.value })} /></label>
        <label>Type<select value={entry.type} onChange={(e) => setEntry({ ...entry, type: e.target.value as Transaction['type'] })}><option value="expense">Expense</option><option value="income">Income</option></select></label>
        <label>Amount (₹)<input type="number" min="0.01" max="1000000000000" step="0.01" required value={entry.amount} onChange={(e) => setEntry({ ...entry, amount: e.target.value })} /></label>
        <label>Category<select value={entry.category} onChange={(e) => setEntry({ ...entry, category: e.target.value })}>{categories.map((c) => <option key={c}>{c}</option>)}</select></label>
        <button className="button primary">Add Paytm UPI entry</button>
      </form>
      <label className="intel-mode">Import Paytm UPI CSV<input type="file" accept=".csv,text/csv" onChange={(e) => void importFile(e.target.files?.[0])} /></label>
      <p className="fineprint">Use date,type,amount,category with ISO dates, income or expense, and plain comma-separated values. Export formats may need reformatting.</p>
      <button className="button secondary" disabled={transactions.length > 0} onClick={() => { setTransactions(sample); setMessage('Loaded synthetic sample transactions.'); }}>Load sample transactions</button>
      <label className="intel-mode">Round up to<select value={increment} onChange={(e) => { if (buys.length) { setMessage('Clear the virtual session before changing the round-up amount.'); return; } setIncrement(Number(e.target.value)); }}><option value="10">₹10</option><option value="50">₹50</option><option value="100">₹100</option></select></label>
      <div className="intel-results"><article><h3>Virtual round-ups</h3><strong>{money(shadow?.saved ?? 0)}</strong></article><article><h3>Available to invest</h3><strong>{money(shadow?.available ?? 0)}</strong></article><article><h3>Virtual portfolio</h3><strong>{money(shadow?.value ?? 0)}</strong><p>Change {money(shadow?.change ?? 0)}</p></article></div>
      <label className="intel-mode">Hypothetical unit price (₹)<input type="number" min="0.01" step="0.01" value={price} onChange={(e) => setPrice(Number(e.target.value))} /></label>
      <button className="button primary" disabled={!shadow || shadow.available < 0.01} onClick={() => { if (!shadow) return; const amount = Math.round(shadow.available * 100) / 100; setBuys((previous) => [...previous, { date: today(), amount, price, units: amount / price }]); setMessage('Virtual purchase recorded.'); }}>Invest available round-ups virtually</button>
      <p>{shadow?.units.toFixed(4) ?? '0'} virtual units · {buys.length} purchases</p>
      <button className="button secondary" disabled={!shadow || !buys.length} onClick={() => { if (shadow) setMarks((previous) => [...previous, { date: today(), value: shadow.value, invested: shadow.invested }]); }}>Record portfolio valuation</button>
      {marks.length > 0 && <div className="wealth-table"><table><thead><tr><th>Valuation date</th><th>Value</th><th>Contributed</th><th>Change</th></tr></thead><tbody>{marks.map((mark, i) => <tr key={i}><td>{mark.date}</td><td>{money(mark.value)}</td><td>{money(mark.invested)}</td><td>{money(mark.value - mark.invested)}</td></tr>)}</tbody></table></div>}
      <button className="button secondary" disabled={!shadow || !buys.length} onClick={() => { if (shadow) { onEquity(shadow.value); setMessage('Digital twin equity updated from the virtual portfolio.'); } }}>Use portfolio value in digital twin</button>
      {buys.length > 0 && <ul>{buys.map((b, i) => <li key={i}>{b.date} · {money(b.amount)} at ₹{b.price} per unit</li>)}</ul>}
      {transactions.length > 0 && <><details><summary>Transaction history ({transactions.length})</summary><ul>{transactions.map((t) => <li key={t.id}>{t.date} · {t.category} · {t.type} · {money(t.amount)} · round-up {money(t.type === 'expense' ? roundUp(t.amount, increment) : 0)}</li>)}</ul></details>
        <button className="button secondary" onClick={() => { setTransactions([]); setBuys([]); setMarks([]); setMessage('Virtual session cleared.'); }}>Clear virtual session</button></>}
    </>}
    {view === 'sip' && <><h2>Income-aware SIP forecast</h2><p>Compare a fixed contribution with a virtual adaptive plan using the digital twin’s income, expenses and cash buffer.</p>
      <div className="intel-form">{([['months', 'Forecast months'], ['fixed', 'Fixed monthly contribution (₹)'], ['reserve', 'Minimum buffer in months'], ['incomeDrop', 'Income drop after month one (%)'], ['emergency', 'First-month emergency (₹)']] as const).map(([key, label]) => <label key={key}>{label}
        <input type="number" min={key === 'months' ? 1 : 0} step={key === 'months' ? 1 : 'any'} max={key === 'months' ? 24 : key === 'incomeDrop' ? 100 : key === 'reserve' ? 12 : 1e12} value={sip[key]} onChange={(e) => setSip({ ...sip, [key]: Number(e.target.value) })} /></label>)}</div>
      {projections ? <><div className="intel-results">{(['fixed', 'adaptive'] as const).map((key) => { const end = projections[key].at(-1)!; return <article key={key}><h3>{key === 'fixed' ? 'Fixed' : 'Adaptive'} plan</h3><strong>{money(end.contributed)}</strong><p>Contributed · ending cash {money(end.balance)} · unfunded {money(end.uncovered)}</p></article>; })}</div>
        <div className="wealth-table"><table><thead><tr><th>Month</th><th>Income</th><th>Fixed</th><th>Adaptive</th><th>Status</th></tr></thead><tbody>{projections.adaptive.map((p, i) => <tr key={p.month}><td>{p.month}</td><td>{money(p.income)}</td><td>{money(projections.fixed[i].contribution)}</td><td>{money(p.contribution)}</td><td>{p.paused ? 'Paused' : 'Active'}</td></tr>)}</tbody></table></div>
        <p className="fineprint">Adaptive contributions pause for an emergency or a buffer below the chosen threshold. Otherwise they are capped to preserve that buffer. Fixed contributions continue even if funding is insufficient. No returns or actual transfers are assumed.</p></> : <p>Enter valid forecast inputs.</p>}
    </>}
    {view === 'analytics' && <><h2>Spending and savings analytics</h2><p>Based on the manual UPI workspace. Import or add transactions in Shadow investment to populate this report.</p>
      {analysis.months.length ? <><div className="wealth-table"><table><thead><tr><th>Month</th><th>Income</th><th>Spending</th><th>Net savings</th></tr></thead><tbody>{analysis.months.map((m) => <tr key={m.month}><td>{m.month}</td><td>{money(m.income)}</td><td>{money(m.expense)}</td><td>{money(m.savings)}</td></tr>)}</tbody></table></div>
        <h3>Monthly savings trend</h3><div className="chart-plot" role="img" aria-label="Monthly net savings trend"><ResponsiveContainer width="100%" height={200} minWidth={0}><LineChart data={analysis.months}><CartesianGrid stroke="#d1e2ec" strokeDasharray="3 3" /><XAxis dataKey="month" /><YAxis width={65} /><Tooltip /><Line dataKey="savings" name="Net savings (₹)" stroke="#086f92" isAnimationActive={false} /></LineChart></ResponsiveContainer></div>
        <p className="fineprint">The trend shows income minus spending for each imported month.</p>
        <h3>Spending by category</h3><div className="category-bars">{analysis.categories.map(([category, amount]) => <div key={category}><span>{category} · {money(amount)}</span><progress max={analysis.categories[0][1] || 1} value={amount} /></div>)}</div>
        <h3>Unusual spending amounts</h3><p className="fineprint">Flags expenses above twice the median expense when at least three expenses exist. Review manually.</p>
        {analysis.unusual.length ? <ul>{analysis.unusual.map((t) => <li key={t.id}>{t.date} · {t.category} · {money(t.amount)}</li>)}</ul> : <p>No amounts flagged by this rule.</p>}
        <button className="button secondary" onClick={() => { const last = analysis.months.at(-1)!; onMonthly(last.income, last.expense); setMessage(`Digital twin updated from ${last.month}.`); }}>Use latest month in digital twin</button>
      </> : <p>No transactions yet.</p>}
      <h3>Virtual portfolio performance</h3><p>Invest round-ups in Shadow investment to populate this view.</p>
      {shadow && <div className="intel-results"><article><h3>Contributed</h3><strong>{money(shadow.invested)}</strong></article><article><h3>Marked value</h3><strong>{money(shadow.value)}</strong></article><article><h3>Unrealised change</h3><strong>{money(shadow.change)}</strong></article></div>}
      <button className="button secondary" onClick={report}>Download financial report CSV</button>
    </>}
  </section>;
}
