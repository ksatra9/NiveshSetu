import dataset from '../../data/intelligence.json' with { type: 'json' };

export { dataset };
export type CrisisId = 'covid2020' | 'gfc2008';
export type Observation = [string, number];
export const crisisById = (id: CrisisId) => dataset.crises.find((crisis) => crisis.id === id)!;
export const seriesFor = (id: CrisisId) => dataset.series[crisisById(id).series as keyof typeof dataset.series];
export const money = (value: number) => new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', minimumFractionDigits: 0, maximumFractionDigits: 2 }).format(value);

export function seriesMetrics(values: Observation[]) {
  let peak = 0, maxDrawdown = 0;
  const returns: number[] = [];
  values.forEach(([, value], index) => {
    peak = Math.max(peak, value);
    if (peak > 0) maxDrawdown = Math.max(maxDrawdown, (peak - value) / peak);
    if (index > 0 && values[index - 1][1] > 0) returns.push(value / values[index - 1][1] - 1);
  });
  const mean = returns.reduce((sum, value) => sum + value, 0) / (returns.length || 1);
  const variance = returns.length > 1 ? returns.reduce((sum, value) => sum + (value - mean) ** 2, 0) / (returns.length - 1) : null;
  return { maxDrawdown: maxDrawdown * 100, periodVolatility: variance === null ? null : Math.sqrt(variance) * 100 };
}

export function planContributions(target: number, saved: number, months: number, available: number) {
  if ([target, saved, months, available].some((n) => !Number.isFinite(n) || n < 0 || n > 1e12) || target <= 0 || !Number.isInteger(months) || months < 1 || months > 600) throw new RangeError('Invalid goal inputs.');
  const needed = Math.max(0, target - saved) / months;
  const affordable = Math.min(needed, available);
  return { needed, affordable, gap: Math.max(0, needed - available), projected: saved + affordable * months };
}

export function simulateCrisis(id: CrisisId, amount: number, selected: string, contribution: number, sellDate = selected) {
  if (!Number.isFinite(amount) || amount <= 0 || !Number.isFinite(contribution) || contribution < 0 || amount > 1e12 || contribution > 1e12) throw new RangeError('Enter valid amounts.');
  const all = seriesFor(id).observations as Observation[];
  const start = id === 'covid2020' ? '2020-01-31' : '2008-03-31';
  const points = all.filter(([date]) => date >= start);
  const index = points.findIndex(([date]) => date === selected);
  if (index < 0) throw new RangeError('Choose an available observation.');
  const sellIndex = points.findIndex(([date]) => date === sellDate);
  if (sellIndex < 0 || sellIndex > index) throw new RangeError('Choose a sale date on or before the comparison date.');
  const initialPrice = points[0][1];
  const initialUnits = amount / initialPrice;
  let units = initialUnits;
  let paid = amount;
  const history = points.slice(0, index + 1).map(([date, price], i) => {
    if (i > 0) { units += contribution / price; paid += contribution; }
    return { date, price, hold: initialUnits * price, continued: units * price, paid };
  });
  const end = history[history.length - 1];
  return { history, sell: initialUnits * points[sellIndex][1], hold: end.hold, continued: end.continued, paid: end.paid,
    holdChange: end.hold - amount, continuedChange: end.continued - end.paid,
    recovery: points.slice(1).find(([, price]) => price >= initialPrice)?.[0] ?? null };
}

export function personalImpact(income: number, expenses: number, savings: number, equity: number, decline: number, lostMonths: number, extraExpense: number) {
  if ([income, expenses, savings, equity, decline, lostMonths, extraExpense].some((v) => !Number.isFinite(v) || v < 0 || v > 1e12) || decline > 100 || lostMonths > 12) throw new RangeError('Enter valid non-negative values.');
  const monthlyCash = income - expenses;
  const emergencyCost = expenses * lostMonths + extraExpense;
  return { monthlyCash, equityAfter: equity * (1 - decline / 100), equityLoss: equity * decline / 100,
    emergencyCost, remainingSavings: Math.max(0, savings - emergencyCost), uncovered: Math.max(0, emergencyCost - savings),
    bufferMonths: expenses > 0 ? savings / expenses : null };
}

export function explainQuestion(question: string, impact?: ReturnType<typeof personalImpact>) {
  const q = question.toLowerCase();
  if (/covid|2020|pandemic/.test(q)) return { answer: 'During the COVID-19 shock, the NSE reported a Nifty 50 high of 12,362.30 on 14 January and a low of 7,610.25 on 23 March 2020. These are intraday extremes. The simulator uses separate monthly averages.', source: dataset.sources.nse2020 };
  if (/emergency|job|expense|savings/.test(q)) return { answer: impact ? `Your entered expenses are covered by about ${impact.bufferMonths === null ? 'an unknown number of' : impact.bufferMonths.toFixed(1)} months of savings before any emergency. A market decline does not automatically reduce cash savings.` : 'An emergency buffer is accessible savings set aside for unexpected expenses. Divide it by monthly expenses to estimate how many months it covers.', source: null };
  if (/sip|monthly|recurring/.test(q)) return { answer: 'A systematic investment plan makes regular contributions. At different prices, the same contribution buys different numbers of units. Returns can be negative.', source: null };
  if (/nav|fund/.test(q)) return { answer: 'Net asset value is the value per unit of a mutual fund. The published NAV can change from one valuation date to the next.', source: { name: 'AMFI NAV information', url: 'https://www.amfiindia.com/investor/knowledge-center-info?zoneName=NetAssetValueNAV' } };
  if (/inflation|purchas/.test(q)) return { answer: 'Inflation means the general level of prices rises. If prices rise while your money stays the same, it may buy fewer goods and services.', source: null };
  if (/fall|market|portfolio|loss|decline/.test(q)) return { answer: impact ? `In your hypothetical scenario, the equity portion falls by ${money(impact.equityLoss)} to ${money(impact.equityAfter)}. Other assets are unchanged in this example. The cause of a real market move cannot be inferred from a price alone.` : 'A market decline reduces the value of an equity-linked investment in this illustration. Prices alone do not establish why a market moved. Use the impact calculator to explore your own hypothetical amount.', source: null };
  return { answer: 'I can explain the 2020 crisis, SIPs, NAV, inflation, emergency savings and the hypothetical impact calculator. Try one of those topics.', source: null };
}
