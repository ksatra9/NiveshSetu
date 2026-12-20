import { useEffect, useState, type FormEvent } from 'react';
import { LineChart, Line, CartesianGrid, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';
import { Button } from './components/button.tsx';
import type { ReadinessInput } from './readiness.ts';
import { crisisById, dataset, explainQuestion, money, personalImpact, planContributions, seriesFor, seriesMetrics, simulateCrisis, type CrisisId } from './intelligence.ts';

type Tab = 'market' | 'crisis' | 'impact' | 'ask' | 'portfolio' | 'sip' | 'analytics';
type Mode = 'beginner' | 'visual' | 'advanced';
type ImpactValues = { income: number; expenses: number; savings: number; equity: number; decline: number; lostMonths: number; extraExpense: number };
type Fund = { code: string; name: string; category: string; nav?: number; observation_date?: string };
type Nav = { observation_date: string; nav: number };
const api = import.meta.env.VITE_INTELLIGENCE_API_URL as string | undefined;
const defaults: ImpactValues = { income: 40000, expenses: 25000, savings: 50000, equity: 100000, decline: 20, lostMonths: 3, extraExpense: 0 };
const labels: Record<keyof ImpactValues, string> = { income: 'Monthly income (₹)', expenses: 'Monthly expenses (₹)', savings: 'Emergency savings (₹)', equity: 'Virtual equity value (₹)', decline: 'Hypothetical equity decline (%)', lostMonths: 'Months without income', extraExpense: 'One-time expense (₹)' };

async function request<T>(path: string, body?: unknown): Promise<T> {
  if (!api) throw new Error('Local demo');
  const response = await fetch(`${api}${path}`, body === undefined ? { signal: AbortSignal.timeout(5000) } : {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal: AbortSignal.timeout(5000),
  });
  if (!response.ok) throw new Error('Data unavailable');
  return response.json() as Promise<T>;
}

function Chart({ values, title, unit }: { values: [string, number][]; title: string; unit: string }) {
  const numbers = values.map(([, value]) => value);
  return <figure className="intel-chart"><figcaption><strong>{title}</strong><span>{unit}</span></figcaption>
    <div className="chart-plot" role="img" aria-label={`${title}, ${values[0]?.[0]} to ${values.at(-1)?.[0]}`}>
      <ResponsiveContainer width="100%" height={220} minWidth={0}>
        <LineChart data={values.map(([date, value]) => ({ date, value }))} margin={{ top: 12, right: 16, bottom: 4, left: 0 }}>
          <CartesianGrid stroke="#d1e2ec" strokeDasharray="3 3" />
          <XAxis dataKey="date" hide />
          <YAxis width={64} tick={{ fontSize: 11 }} tickFormatter={(value: number) => value.toLocaleString('en-IN', { maximumFractionDigits: 0 })} />
          <Tooltip />
          <Line type="linear" dataKey="value" name={unit} stroke="#086f92" strokeWidth={3} dot={{ r: 3 }} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
    <div className="chart-dates"><span>{values[0]?.[0]}</span><span>{values.at(-1)?.[0]}</span></div>
    <p>{numbers.length ? `The series moves from ${numbers[0].toLocaleString('en-IN')} to ${numbers.at(-1)!.toLocaleString('en-IN')} ${unit}.` : 'No observations available.'}</p>
    <details><summary>View observations</summary><ul>{values.map(([date, value]) => <li key={date}>{date} · {value.toLocaleString('en-IN')}</li>)}</ul></details>
  </figure>;
}

function parseTransactions(text: string): { income: number; expenses: number; month: string } {
  const rows = text.trim().replace(/^\uFEFF/, '').split(/\r?\n/);
  if (rows.shift()?.trim().toLowerCase() !== 'date,type,amount') throw new Error('Use the header date,type,amount.');
  let income = 0, expenses = 0, month = '';
  for (const row of rows) {
    const [date, type, amount, ...extra] = row.split(',').map((part) => part.trim());
    const n = Number(amount);
    if (extra.length || !/^\d{4}-\d{2}-\d{2}$/.test(date ?? '') || !Number.isFinite(Date.parse(date)) ||
        new Date(date).toISOString().slice(0, 10) !== date || !['income', 'expense'].includes(type) || !amount || !Number.isFinite(n) || n < 0 || n > 1e12) throw new Error('Each row needs a valid date, income or expense, and a non-negative amount.');
    if (month && date.slice(0, 7) !== month) throw new Error('Use transactions from one month at a time.');
    month = date.slice(0, 7);
    if (type === 'income') income += n; else expenses += n;
  }
  if (!month) throw new Error('No transaction rows found.');
  return { income, expenses, month };
}

type SpeechResult = { results: ArrayLike<ArrayLike<{ transcript: string }>> };
type SpeechListener = { lang: string; onresult: ((event: SpeechResult) => void) | null; onerror: (() => void) | null; start: () => void };
type SpeechWindow = Window & { SpeechRecognition?: new () => SpeechListener; webkitSpeechRecognition?: new () => SpeechListener };

export function Intelligence({ onBack, onReadiness }: { onBack: () => void; onReadiness: (seed: Partial<ReadinessInput>) => void }) {
  const [tab, setTab] = useState<Tab>('market');
  const [mode, setMode] = useState<Mode>('beginner');
  const [crisis, setCrisis] = useState<CrisisId>('covid2020');
  const [selected, setSelected] = useState('2020-12-31');
  const [sellDate, setSellDate] = useState('2020-03-31');
  const [amount, setAmount] = useState(100000);
  const [contribution, setContribution] = useState(5000);
  const [values, setValues] = useState<ImpactValues>(defaults);
  const [question, setQuestion] = useState('');
  const [answer, setAnswer] = useState<ReturnType<typeof explainQuestion> | null>(null);
  const [message, setMessage] = useState('');
  const [funds, setFunds] = useState<Fund[]>([]);
  const [nav, setNav] = useState<Nav[]>([]);
  const [fundCode, setFundCode] = useState('');
  const [connected, setConnected] = useState(false);
  const [sourceStatus, setSourceStatus] = useState<{ source: string; last_success: string | null; status: string }[]>([]);
  const [simulation, setSimulation] = useState<ReturnType<typeof simulateCrisis> | null>(null);
  const [impact, setImpact] = useState<ReturnType<typeof personalImpact> | null>(null);
  const [portfolioHistory, setPortfolioHistory] = useState<[string, number][]>([]);
  const [goal, setGoal] = useState({ target: 120000, saved: 20000, months: 36 });
  const plan = (() => { try { return planContributions(goal.target, goal.saved, goal.months, Math.max(0, values.income - values.expenses)); } catch { return null; } })();
  const metrics = seriesMetrics(seriesFor(crisis).observations as [string, number][]);
  const openReadiness = () => onReadiness({ income: values.income, essentials: values.expenses, debtPayment: 0,
    liquidSavings: values.savings, ...(goal.target > 0 && goal.months >= 1 && Number.isInteger(goal.months) && goal.months <= 600 && goal.saved <= values.savings
      ? { goalAmount: goal.target, goalSavings: goal.saved, goalMonths: goal.months } : {}) });

  useEffect(() => {
    if (!api) return;
    let active = true;
    request<{ code: string; name: string; category: string; nav?: number; observation_date?: string }[]>('/mutual-funds/schemes')
      .then((rows) => { if (active) { setFunds(rows); setConnected(true); } }).catch(() => { if (active) setConnected(false); });
    request<{ providers: { source: string; last_success: string | null; status: string }[] }>('/data-status')
      .then((result) => { if (active) setSourceStatus(result.providers); }).catch(() => {});
    return () => { active = false; };
  }, []);

  const series = seriesFor(crisis);
  const marketValues = dataset.series.nifty2020.observations as [string, number][];
  const start = crisis === 'covid2020' ? '2020-01-31' : '2008-03-31';
  const dates = (series.observations as [string, number][]).filter(([date]) => date >= start).map(([date]) => date);
  const currentImpact = (() => { try { return personalImpact(values.income, values.expenses, values.savings, values.equity, values.decline, values.lostMonths, values.extraExpense); } catch { return null; } })();
  const currentSimulation = (() => { try { return simulateCrisis(crisis, amount, selected, contribution, sellDate); } catch { return null; } })();
  const shownSimulation = simulation ?? currentSimulation;
  const shownImpact = impact ?? currentImpact;

  function changeCrisis(id: CrisisId) {
    setCrisis(id); setSelected(id === 'covid2020' ? '2020-12-31' : '2009-03-31'); setSellDate(id === 'covid2020' ? '2020-03-31' : '2009-03-31'); setSimulation(null); setMessage('');
  }
  async function calculate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setMessage('');
    if (!currentSimulation) { setMessage('Enter valid amounts and a date.'); return; }
    try { setSimulation(await request('/crises/simulate', { crisis, amount, selected, contribution, sellDate })); }
    catch { setSimulation(currentSimulation); }
  }
  async function analyse(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setMessage('');
    if (!currentImpact) { setMessage('Enter valid non-negative amounts.'); return; }
    try { setImpact(await request('/financial-impact/analyse', values)); }
    catch { setImpact(currentImpact); }
  }
  async function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const local = explainQuestion(question, shownImpact ?? undefined);
    setAnswer(local);
    try {
      const reply = await request<{ answer: string; source: { name: string; url: string } | null }>('/ai/ask-your-money', { question });
      if (reply.source) setAnswer(reply);
    } catch { /* The local explanation remains available. */ }
  }
  async function loadNav(code: string) {
    setFundCode(code); setNav([]);
    if (!code) return;
    try { setNav(await request<Nav[]>(`/mutual-funds/nav-history?code=${encodeURIComponent(code)}`)); }
    catch { setMessage('NAV history is unavailable.'); }
  }
  async function importCsv(file?: File) {
    if (!file) return;
    try {
      const parsed = parseTransactions(await file.text());
      setValues((previous) => ({ ...previous, income: parsed.income, expenses: parsed.expenses }));
      setImpact(null); setMessage(`Imported ${parsed.month} totals into the form.`);
    } catch (error) { setMessage(error instanceof Error ? error.message : 'Could not read CSV.'); }
  }
  function voice() {
    const Speech = (window as SpeechWindow).SpeechRecognition ?? (window as SpeechWindow).webkitSpeechRecognition;
    if (!Speech) { setMessage('Voice input is unavailable in this browser. Type your question instead.'); return; }
    const recognition = new Speech(); recognition.lang = 'en-IN';
    recognition.onresult = (event) => { setQuestion(event.results[0][0].transcript); setMessage(''); };
    recognition.onerror = () => setMessage('Voice input could not start. You can type instead.');
    try { recognition.start(); setMessage('Listening…'); } catch { setMessage('Voice input could not start.'); }
  }
  function speak() {
    if ('speechSynthesis' in window && answer) window.speechSynthesis.speak(new SpeechSynthesisUtterance(answer.answer));
    else setMessage('Voice playback is unavailable in this browser.');
  }

  return <div className="intelligence-page" lang="en">
    <button className="quiet" onClick={onBack}>← Back to practice</button>
    <p className="eyebrow">Financial intelligence</p><h1>Explore your money</h1>
    <p className="lede">Understand market history and test hypothetical changes to your finances.</p>
    <label className="intel-mode">Explanation mode <select value={mode} onChange={(event) => setMode(event.target.value as Mode)}>
      <option value="beginner">Beginner</option><option value="visual">Visual</option><option value="advanced">Advanced</option>
    </select></label>
    <nav className="intel-tabs" aria-label="Financial intelligence sections">{([['market', 'Market'], ['crisis', 'Crisis simulator'], ['impact', 'Digital twin'], ['portfolio', 'Virtual portfolio'], ['sip', 'SIP planner'], ['analytics', 'Analytics'], ['ask', 'Ask your money']] as const).map(([key, label]) =>
      <Button key={key} variant={tab === key ? 'default' : 'outline'} aria-pressed={tab === key} onClick={() => { setTab(key); setMessage(''); }}>{label}</Button>)}</nav>
    {message && <p className="callout" role="status">{message}</p>}
    {tab === 'market' && <section className="intel-section">
      <h2>Market overview</h2><p className="data-badge">Historical · No live market feed</p>
      <p>These are monthly Nifty 50 averages, not current prices or daily closing values. Dates label the month end.</p>
      <Chart title="Nifty 50 monthly averages" unit="index points" values={dataset.series.nifty2020.observations as [string, number][]} />
      <p className="fineprint">Source <a href={dataset.sources.rbi2025.url}>{dataset.sources.rbi2025.name}</a> · Dec 2019–Dec 2020</p>
      {mode === 'advanced' && <p>Change between first and last monthly averages {((marketValues.at(-1)![1] / marketValues[0][1] - 1) * 100).toFixed(2)}%. This is a price-index comparison, excluding dividends.</p>}
      <h2>Mutual fund NAV</h2><p>Published valuation dates, usually daily on business days. NAV is not a live quote.</p>
      {connected && funds.length > 0 ? <><label className="intel-mode">Scheme<select value={fundCode} onChange={(event) => void loadNav(event.target.value)}><option value="">Choose a scheme</option>{funds.map((fund) => <option key={fund.code} value={fund.code}>{fund.name}</option>)}</select></label>
        {fundCode && <p>{(() => { const fund = funds.find((item) => item.code === fundCode); return fund?.nav ? `Latest loaded NAV ₹${fund.nav} · valuation date ${fund.observation_date}` : 'No NAV available.'; })()}</p>}
        {nav.length > 1 && <p>Change from previous loaded NAV {((nav.at(-1)!.nav / nav.at(-2)!.nav - 1) * 100).toFixed(2)}%.</p>}
        {nav.length > 0 && <Chart title="Published NAV history" unit="₹ per unit" values={nav.map((entry) => [entry.observation_date, entry.nav])} />}</> :
        <p className="fineprint">No NAV observations loaded. Start the backend and run the AMFI import to view them.</p>}
      <p className="fineprint">Source <a href={dataset.sources.amfi.url}>AMFI NAV download</a></p>
      {sourceStatus.map((item) => <p className="fineprint" key={item.source}>{item.source.toUpperCase()} import · {item.status} · last successful retrieval {item.last_success ?? 'not available'}</p>)}
      <h2>Economic context</h2><p>Historical published observations. These figures are not current rates.</p>
      <div className="intel-results">{dataset.economy.map((item) => <article key={item.indicator}><h3>{item.indicator}</h3><strong>{item.value} {item.unit}</strong>
        <p>Observation {item.observationDate} · published {item.publicationDate}</p><a href={dataset.sources[item.source as keyof typeof dataset.sources].url}>Source</a></article>)}</div>
    </section>}
    {tab === 'crisis' && <section className="intel-section">
      <h2>Historical crisis explorer</h2><p className="data-badge">Historical observations · Hypothetical portfolio</p>
      <label className="intel-mode">Crisis<select value={crisis} onChange={(event) => changeCrisis(event.target.value as CrisisId)}><option value="covid2020">COVID-19, 2020</option><option value="gfc2008">Global financial crisis, 2008</option></select></label>
      <p>{crisisById(crisis).context} <a href={dataset.sources[crisisById(crisis).contextSource as keyof typeof dataset.sources].url}>Source</a></p>
      <p>{crisis === 'covid2020' ? `Intraday high ${crisisById(crisis).peak.toLocaleString('en-IN')} and low ${crisisById(crisis).trough.toLocaleString('en-IN')}, a ${((1 - crisisById(crisis).trough / crisisById(crisis).peak) * 100).toFixed(1)}% decline.` : 'The comparison uses financial year-end observations, not peak-to-trough prices.'} <a href={dataset.sources[crisisById(crisis).source as keyof typeof dataset.sources].url}>Source</a></p>
      <Chart title={`${series.instrument} · ${series.frequency}`} unit="index points" values={series.observations as [string, number][]} />
      <p className="fineprint">Source <a href={dataset.sources[series.source as keyof typeof dataset.sources].url}>{dataset.sources[series.source as keyof typeof dataset.sources].name}</a></p>
      <form className="intel-form" onSubmit={calculate}>
        <label>Initial hypothetical amount (₹)<input type="number" min="1" max="1000000000000" required value={amount} onChange={(event) => { setAmount(Number(event.target.value)); setSimulation(null); }} /></label>
        <label>Contribution per observation (₹)<input type="number" min="0" max="1000000000000" required value={contribution} onChange={(event) => { setContribution(Number(event.target.value)); setSimulation(null); }} /></label>
        <label>Comparison date<select value={selected} onChange={(event) => { const day = event.target.value; setSelected(day); if (sellDate > day) setSellDate(day); setSimulation(null); }}>{dates.map((date) => <option key={date}>{date}</option>)}</select></label>
        <label>Hypothetical sale date<select value={sellDate} onChange={(event) => { setSellDate(event.target.value); setSimulation(null); }}>{dates.filter((date) => date <= selected).map((date) => <option key={date}>{date}</option>)}</select></label>
        <button className="button primary">Calculate comparison</button>
      </form>
      {shownSimulation && <><div className="intel-results"><article><h3>Sell on {sellDate}</h3><strong>{money(shownSimulation.sell)}</strong><p>Cash held without interest to the comparison date, before costs.</p></article>
        <article><h3>Hold to {selected}</h3><strong>{money(shownSimulation.hold)}</strong><p>Unrealised change {money(shownSimulation.holdChange)}.</p></article>
        <article><h3>Continue contributions</h3><strong>{money(shownSimulation.continued)}</strong><p>Contributed {money(shownSimulation.paid)} · change {money(shownSimulation.continuedChange)}.</p></article></div>
        <p className="fineprint">Uses {series.frequency} as hypothetical purchase prices, not executable prices. Contributions occur at each later observation. Excludes dividends, fees and taxes. {shownSimulation.recovery ? `First later observation at or above the starting value: ${shownSimulation.recovery}.` : 'No recovery to the starting value in this dataset.'} Future recovery is uncertain.</p>
        <button className="button secondary" onClick={() => {
          setQuestion('Explain this crisis simulation');
          setAnswer({ answer: `In this hypothetical comparison, holding ends at ${money(shownSimulation.hold)} and continued contributions end at ${money(shownSimulation.continued)} after ${money(shownSimulation.paid)} in contributions. Selling on ${sellDate} leaves ${money(shownSimulation.sell)} in cash. These results use historical ${series.frequency} observations and exclude costs. Future results may differ.`, source: dataset.sources[series.source as keyof typeof dataset.sources] });
          setTab('ask');
        }}>Explain this comparison</button>
        {mode !== 'beginner' && <Chart title="Continued contributions · hypothetical value" unit="₹" values={shownSimulation.history.map((p) => [p.date, p.continued])} />}</>}
    </section>}
    {tab === 'impact' && <section className="intel-section"><h2>Financial digital twin</h2><p className="data-badge">Hypothetical · Session only</p>
      <button className="button secondary" onClick={openReadiness}>Open readiness assessment</button>
      <p>Change the equity decline, months without income and one-time expense to explore an emergency. Cash savings are treated separately from equity.</p>
      <form className="intel-form" onSubmit={analyse}>{(Object.keys(labels) as (keyof ImpactValues)[]).map((key) => <label key={key}>{labels[key]}<input type="number" min="0" max={key === 'decline' ? 100 : key === 'lostMonths' ? 12 : 1e12} step="any" required value={values[key]} onChange={(event) => { setValues((previous) => ({ ...previous, [key]: Number(event.target.value) })); setImpact(null); }} /></label>)}
        <label>Import one month of CSV transactions<input type="file" accept=".csv,text/csv" onChange={(event) => void importCsv(event.target.files?.[0])} /></label>
        <p className="fineprint">CSV columns date,type,amount. Use income or expense for type and YYYY-MM-DD dates. Totals replace income and expenses.</p>
        <button className="button primary">Analyse impact</button></form>
      {shownImpact && <><div className="intel-results"><article><h3>Equity after decline</h3><strong>{money(shownImpact.equityAfter)}</strong><p>Hypothetical loss {money(shownImpact.equityLoss)}.</p></article>
        <article><h3>Monthly cash left</h3><strong>{money(shownImpact.monthlyCash)}</strong><p>Income less expenses before the emergency.</p></article>
        <article><h3>Savings after emergency</h3><strong>{money(shownImpact.remainingSavings)}</strong><p>Uncovered cost {money(shownImpact.uncovered)}.</p></article></div>
        <p>Emergency cost {money(shownImpact.emergencyCost)} assumes no income during the selected months. {shownImpact.bufferMonths === null ? 'Buffer months are unavailable with zero expenses.' : `Savings cover about ${shownImpact.bufferMonths.toFixed(1)} months of expenses before the emergency.`}</p>
      </>}
    </section>}
    {tab === 'portfolio' && <section className="intel-section"><h2>Shadow investment engine</h2><p className="data-badge">Virtual portfolio · No trades</p>
      <p>Enter a hypothetical equity value in the digital twin, then record snapshots for comparison.</p>
      <label className="intel-mode">Virtual equity value (₹)<input type="number" min="0" max="1000000000000" value={values.equity} onChange={(event) => { setValues({ ...values, equity: Number(event.target.value) }); setImpact(null); }} /></label>
      <button className="button primary" disabled={values.equity < 0 || !Number.isFinite(values.equity)} onClick={() => setPortfolioHistory((previous) => [...previous, [`Snapshot ${previous.length + 1}`, values.equity]])}>Record virtual snapshot</button>
      {portfolioHistory.length > 0 && <><Chart title="Virtual portfolio snapshots" unit="₹" values={portfolioHistory} /><button className="button secondary" onClick={() => setPortfolioHistory([])}>Clear snapshots</button></>}
      <p className="fineprint">Snapshots are kept only while this dashboard is open. They are manually entered and do not represent actual trades.</p>
    </section>}
    {tab === 'sip' && <section className="intel-section"><h2>Adaptive SIP planner</h2><p>Explore a monthly contribution ceiling using the cash left in your digital twin. This is a savings illustration.</p>
      <div className="intel-form">{([['target', 'Goal target (₹)'], ['saved', 'Already saved (₹)'], ['months', 'Months to goal']] as const).map(([key, label]) => <label key={key}>{label}
        <input type="number" min={key === 'months' ? 1 : 0} max={key === 'months' ? 600 : 1e12} step={key === 'months' ? 1 : 'any'} value={goal[key]} onChange={(event) => setGoal({ ...goal, [key]: Number(event.target.value) })} /></label>)}</div>
      {plan ? <><div className="intel-results"><article><h3>Monthly amount needed</h3><strong>{money(plan.needed)}</strong></article><article><h3>Cash-flow ceiling</h3><strong>{money(Math.max(0, values.income - values.expenses))}</strong></article><article><h3>Monthly gap</h3><strong>{money(plan.gap)}</strong></article></div>
        <p>At the illustrated contribution of {money(plan.affordable)} per month, the goal balance would be {money(plan.projected)}. This assumes no returns, inflation, fees or income changes.</p></> : <p role="status">Enter a positive goal and a whole number of months from 1 to 600.</p>}
    </section>}
    {tab === 'analytics' && <section className="intel-section"><h2>Financial analytics</h2><p>Historical index metrics for the selected crisis and current session figures.</p>
      <label className="intel-mode">Historical series<select value={crisis} onChange={(event) => changeCrisis(event.target.value as CrisisId)}><option value="covid2020">COVID-19</option><option value="gfc2008">Global financial crisis</option></select></label>
      <Chart title={`${series.instrument} · ${series.frequency}`} unit="index points" values={series.observations as [string, number][]} />
      <p className="fineprint">Source <a href={dataset.sources[series.source as keyof typeof dataset.sources].url}>{dataset.sources[series.source as keyof typeof dataset.sources].name}</a></p>
      <div className="intel-results"><article><h3>Maximum observed drawdown</h3><strong>{metrics.maxDrawdown.toFixed(1)}%</strong></article><article><h3>Period return volatility</h3><strong>{metrics.periodVolatility === null ? 'Unavailable' : `${metrics.periodVolatility.toFixed(2)}%`}</strong></article></div>
      <p className="fineprint">Volatility is the sample standard deviation of returns between the displayed observations. It is not annualised. Sparse observations can miss larger moves.</p>
      <button className="button secondary" onClick={openReadiness}>Open readiness score</button>
    </section>}
    {tab === 'ask' && <section className="intel-section"><h2>Ask your money</h2><p>Explore explanations from the bundled historical data and learning topics. This demo uses structured answers.</p>
      <form className="intel-form" onSubmit={ask}><label>Your question<input value={question} required maxLength={500} onChange={(event) => setQuestion(event.target.value)} placeholder="What happened during COVID-19?" /></label>
        <button className="button primary">Explain</button><button className="button secondary" type="button" onClick={voice}>Ask by voice</button></form>
      {answer && <article className="intel-answer" aria-live="polite"><h3>Simple explanation</h3><p>{answer.answer}</p>{answer.source && <a href={answer.source.url}>{answer.source.name}</a>}
        <dl className="explain-guide"><div><dt>Why it matters</dt><dd>Understanding the example helps separate changes in value from money contributed.</dd></div>
          <div><dt>What to consider next</dt><dd>Try another date or amount in the simulator to compare outcomes.</dd></div>
          <div><dt>Risk to remember</dt><dd>Historical outcomes and hypothetical calculations cannot predict future returns.</dd></div></dl>
        <button className="quiet" onClick={speak}>Read aloud</button></article>}
    </section>}
  </div>;
}
