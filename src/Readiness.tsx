import { useState, type FormEvent } from 'react';
import { assessReadiness, emptyReadiness, type ReadinessInput } from './readiness.ts';

const fields = [
  ['income', 'Monthly take-home income (₹)'],
  ['essentials', 'Monthly essential expenses, excluding debt (₹)'],
  ['debtPayment', 'Monthly debt payments (₹)'],
  ['liquidSavings', 'Total accessible savings (₹)'],
  ['goalAmount', 'Target amount for your goal (₹)'],
  ['goalSavings', 'Savings already set aside for this goal (₹)'],
  ['goalMonths', 'Months until your goal'],
] as const;

type AmountField = typeof fields[number][0];
type FormValues = Record<AmountField, string> & { riskAnswer: ReadinessInput['riskAnswer'] };
const blank: FormValues = { income: '', essentials: '', debtPayment: '', liquidSavings: '', goalAmount: '', goalSavings: '', goalMonths: '', riskAnswer: 'unsure' };
const example: FormValues = { income: '40000', essentials: '22000', debtPayment: '4000', liquidSavings: '80000', goalAmount: '120000', goalSavings: '20000', goalMonths: '36', riskAnswer: 'can-fall' };
const currency = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 });
const decimal = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 });

export function Readiness({ onBack, initial }: { onBack: () => void; initial?: Partial<ReadinessInput> | null }) {
  const [values, setValues] = useState<FormValues>(() => {
    const seeded = { ...blank };
    if (initial) {
      for (const [key] of fields) if (initial[key] !== undefined) seeded[key] = String(initial[key]);
      if (initial.riskAnswer) seeded.riskAnswer = initial.riskAnswer;
    }
    return seeded;
  });
  const [result, setResult] = useState<ReturnType<typeof assessReadiness> | null>(null);
  const [error, setError] = useState('');

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (fields.some(([key]) => values[key].trim() === '')) {
      setError('Complete every amount. Enter 0 where applicable.');
      return;
    }
    const input: ReadinessInput = { ...emptyReadiness, riskAnswer: values.riskAnswer };
    for (const [key] of fields) input[key] = Number(values[key]);
    try {
      setResult(assessReadiness(input));
      setError('');
      window.scrollTo(0, 0);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Check your inputs.');
    }
  }

  return <div className="readiness-page" lang="en">
    <button className="quiet" onClick={onBack}>← Back to practice</button>
    {result ? <>
      <p className="eyebrow">Readiness assessment</p>
      <h1>Your readiness snapshot</h1>
      <section className="readiness-card" aria-label="Readiness score">
        <strong className="readiness-score">{result.score} / 100</strong>
        <h2>{result.band}</h2>
        <p>Illustrative learning score. It does not predict investment returns.</p>
      </section>
      <h2>Score breakdown</h2>
      <div className="readiness-breakdown">{result.components.map((component) => <div key={component.label}>
        <span>{component.label}</span><strong>{component.points} / {component.max}</strong>
        <progress value={component.points} max={component.max} aria-label={component.label} />
      </div>)}</div>
      <h2>Monthly picture</h2>
      <dl className="readiness-metrics">
        <div><dt>Cash left after essentials and debt</dt><dd>{currency.format(result.surplus)}</dd></div>
        <div><dt>Emergency buffer, excluding goal savings</dt><dd>{result.bufferMonths === null ? 'Not available' : `${decimal.format(result.bufferMonths)} months`}</dd></div>
        <div><dt>Debt payments as share of income</dt><dd>{result.debtRatio === null ? 'Not available' : `${decimal.format(result.debtRatio * 100)}%`}</dd></div>
        <div><dt>Monthly saving needed for goal</dt><dd>{currency.format(result.requiredMonthly)}</dd></div>
        <div><dt>Gap after available monthly cash</dt><dd>{currency.format(result.goalGap)}</dd></div>
      </dl>
      <p className="fineprint">Goal estimate assumes no investment returns, inflation, fees or changes in income. Actual expenses and circumstances may differ.</p>
      <details className="readiness-method"><summary>How the score is calculated</summary>
        <p>Emergency buffer earns up to 35 points at six months of outgo. Cash flow earns up to 25 points at a 20% surplus. Debt load earns up to 20 points with no debt payments and reaches zero at 40% of income. Goal horizon earns up to 10 points at 36 months. The price-risk answer earns 10 points when correct. Each component is rounded to a whole point.</p>
      </details>
      <button className="button primary" onClick={() => setResult(null)}>Edit inputs</button>
      <button className="button secondary" onClick={() => { setValues(blank); setResult(null); setError(''); }}>Start a new assessment</button>
    </> : <>
      <p className="eyebrow">Readiness assessment</p>
      <h1>Check your investment readiness</h1>
      <p className="lede">Explore your financial foundation and a savings goal using an illustrative score. Your inputs stay in this page session.</p>
      {initial && <p className="callout">Prefilled from your digital twin. If expenses include debt payments, separate them into the debt field before calculating.</p>}
      <button className="button secondary" onClick={() => { setValues(example); setError(''); }}>Use sample data</button>
      <form className="readiness-form" onSubmit={submit}>
        {fields.map(([key, label]) => <label key={key}>{label}
          <input type="number" min={key === 'goalMonths' ? 1 : key === 'goalAmount' ? 0.01 : 0} max={key === 'goalMonths' ? 600 : 1e12}
            step={key === 'goalMonths' ? 1 : 0.01} required value={values[key]}
            onChange={(event) => { setValues((previous) => ({ ...previous, [key]: event.target.value })); setError(''); }} />
        </label>)}
        <label>Can the market value of an investment fall?
          <select value={values.riskAnswer} onChange={(event) => setValues((previous) => ({ ...previous, riskAnswer: event.target.value as ReadinessInput['riskAnswer'] }))}>
            <option value="unsure">I’m unsure</option><option value="can-fall">Yes</option><option value="fixed">No, it stays fixed</option>
          </select>
        </label>
        {error && <p role="alert" className="callout">{error}</p>}
        <button className="button primary" type="submit">Calculate readiness</button>
      </form>
    </>}
  </div>;
}
