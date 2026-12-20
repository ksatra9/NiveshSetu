import { assessReadiness } from './readiness.ts';

export type Transaction = { id: string; date: string; type: 'income' | 'expense'; amount: number; category: string; source: string };
export type VirtualBuy = { date: string; amount: number; price: number; units: number };
export type Twin = { income: number; expenses: number; savings: number; equity: number };
const paise = (amount: number) => Math.round(amount * 100);
const validAmount = (n: number) => Number.isFinite(n) && n >= 0 && n <= 1e12;

export function roundUp(amount: number, increment: number) {
  if (!validAmount(amount) || ![10, 50, 100].includes(increment)) throw new RangeError('Invalid round-up input');
  const step = paise(increment);
  return ((step - paise(amount) % step) % step) / 100;
}

export function shadowSummary(transactions: Transaction[], increment: number, buys: VirtualBuy[], price: number) {
  if (!validAmount(price) || price === 0) throw new RangeError('Enter a positive virtual price');
  const saved = transactions.filter((t) => t.type === 'expense').reduce((sum, t) => sum + paise(roundUp(t.amount, increment)), 0) / 100;
  const invested = buys.reduce((sum, b) => sum + b.amount, 0);
  const units = buys.reduce((sum, b) => sum + b.units, 0);
  return { saved, invested, available: Math.max(0, saved - invested), units, value: units * price, change: units * price - invested };
}

export function forecast(incomes: number[], expenses: number, opening: number, fixed: number, minMonths: number, emergency: number, adaptive: boolean) {
  if (incomes.length < 1 || incomes.length > 24 || [...incomes, expenses, opening, fixed, minMonths, emergency].some((n) => !validAmount(n)) || minMonths > 12) throw new RangeError('Invalid forecast inputs');
  let balance = opening, contributed = 0, uncovered = 0;
  return incomes.map((income, index) => {
    const shock = index === 0 ? emergency : 0;
    const paused = adaptive && (shock > 0 || balance < expenses * minMonths);
    const contribution = adaptive ? paused ? 0 : Math.min(fixed, Math.max(0, balance + income - expenses - shock - expenses * minMonths)) : fixed;
    const raw = balance + income - expenses - shock - contribution;
    const shortfall = Math.max(0, -raw);
    balance = Math.max(0, raw); contributed += contribution; uncovered += shortfall;
    return { month: index + 1, income, shock, contribution, paused, balance, contributed, shortfall, uncovered };
  });
}

export function twinTimelines(twin: Twin, months: number, incomeDrop: number, marketDrop: number, oneOff: number) {
  if ([twin.income, twin.expenses, twin.savings, twin.equity, months, incomeDrop, marketDrop, oneOff].some((n) => !validAmount(n)) ||
      !Number.isInteger(months) || months < 1 || months > 24 || incomeDrop > 100 || marketDrop > 100) throw new RangeError('Invalid timeline inputs');
  function path(shock: boolean) {
    let cash = twin.savings;
    const points = [{ month: 0, cash, uncovered: 0 }];
    let uncovered = 0;
    for (let month = 1; month <= months; month++) {
      const raw = cash + twin.income * (shock ? 1 - incomeDrop / 100 : 1) - twin.expenses - (shock && month === 1 ? oneOff : 0);
      uncovered += Math.max(0, -raw); cash = Math.max(0, raw);
      points.push({ month, cash, uncovered });
    }
    return { points, equity: twin.equity * (shock ? 1 - marketDrop / 100 : 1) };
  }
  const baseline = path(false), shock = path(true);
  const score = (cash: number, income: number) => assessReadiness({ income, essentials: twin.expenses, debtPayment: 0,
    liquidSavings: cash, goalAmount: 100000, goalSavings: 0, goalMonths: 36, riskAnswer: 'unsure' }).score;
  return { baseline, shock, baselineScore: score(baseline.points.at(-1)!.cash, twin.income),
    shockScore: score(shock.points.at(-1)!.cash, twin.income * (1 - incomeDrop / 100)) };
}

export function spendingAnalytics(transactions: Transaction[]) {
  const months = new Map<string, { income: number; expense: number }>();
  const categories = new Map<string, number>();
  const expenses = transactions.filter((t) => t.type === 'expense');
  for (const t of transactions) {
    const month = t.date.slice(0, 7), row = months.get(month) ?? { income: 0, expense: 0 };
    row[t.type] += t.amount; months.set(month, row);
    if (t.type === 'expense') categories.set(t.category, (categories.get(t.category) ?? 0) + t.amount);
  }
  const sorted = expenses.map((t) => t.amount).sort((a, b) => a - b);
  const median = sorted.length ? (sorted[Math.floor((sorted.length - 1) / 2)] + sorted[Math.floor(sorted.length / 2)]) / 2 : 0;
  return { months: [...months.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([month, row]) => ({ month, ...row, savings: row.income - row.expense })),
    categories: [...categories.entries()].sort((a, b) => b[1] - a[1]),
    unusual: sorted.length >= 3 ? expenses.filter((t) => median > 0 && t.amount > median * 2) : [] };
}

export function parseWealthCsv(text: string): Transaction[] {
  const lines = text.replace(/^\uFEFF/, '').trim().split(/\r?\n/);
  const header = lines.shift()?.toLowerCase().split(',').map((s) => s.trim());
  if (!header || header.join(',') !== 'date,type,amount,category') throw new Error('Use date,type,amount,category as the CSV header.');
  return lines.filter((line) => line.trim()).map((line, index) => {
    const [date, type, raw, category, ...rest] = line.split(',').map((s) => s.trim());
    const amount = Number(raw);
    if (rest.length || !/^\d{4}-\d{2}-\d{2}$/.test(date ?? '') || !Number.isFinite(Date.parse(date)) || new Date(date).toISOString().slice(0, 10) !== date ||
      (type !== 'income' && type !== 'expense') || !raw || !validAmount(amount) || !category) throw new Error(`Invalid row ${index + 2}.`);
    return { id: `csv-${index}-${date}`, date, type, amount, category, source: 'Manual CSV' };
  });
}
