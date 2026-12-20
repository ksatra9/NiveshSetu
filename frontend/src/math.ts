import type { Profile, Scenario, Transaction } from "./demo.ts";
export const money = (n: number, d = 0) =>
  n.toLocaleString("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: d,
    maximumFractionDigits: d,
  });
export const roundUp = (paise: number) => (1000 - (paise % 1000)) % 1000;
export function metrics(p: Profile) {
  const expenses = p.essential + p.extra + p.debt;
  const surplus = p.income - expenses;
  const coverage =
    p.essential + p.debt ? p.savings / (p.essential + p.debt) : null;
  const ratio = p.income ? (p.debt / p.income) * 100 : null;
  const score = Math.round(
    Math.min(30, 10 * (coverage ?? 0)) +
      (p.income ? Math.min(30, Math.max(0, (surplus / p.income) * 150)) : 0) +
      (ratio === null ? 0 : Math.max(0, 25 - ratio)) +
      ({ Stable: 15, Variable: 8, Uncertain: 0 }[p.stability] ?? 0),
  );
  return { expenses, surplus, coverage, ratio, score };
}
export function portfolio(tx: Transaction[], rate: number) {
  let total = 0;
  return tx.map((t, i) => {
    total += t.roundup ?? roundUp(t.paise);
    return {
      label: String(i + 1),
      Contributed: total / 100,
      Virtual: Math.round((total * (100 + rate)) / 100) / 100,
    };
  });
}
export function simulate(p: Profile, s: Scenario, value: number) {
  return Array.from({ length: s.duration + 1 }, (_, i) => {
    const balance =
      p.savings +
      (i ? i * (metrics(p).surplus - (p.income * s.loss) / 100) - s.cost : 0);
    return {
      label: i ? "M" + i : "Now",
      Cash: Math.max(0, balance),
      Gap: Math.max(0, -balance),
      Coverage:
        p.essential + p.debt
          ? Math.max(0, balance) / (p.essential + p.debt)
          : null,
      Virtual: value * (i ? 1 - s.drop / 100 : 1),
    };
  });
}
export function sip(p: Profile, fixed: number, n: number, event: boolean) {
  const { surplus, expenses } = metrics(p);
  const reserve = expenses ? p.savings / expenses : 6;
  const cap =
    surplus <= 0 || reserve < 1.5
      ? 0
      : reserve < 3
        ? Math.min(fixed * 0.5, surplus * 0.5)
        : Math.min(fixed, surplus * 0.35);
  return Array.from({ length: n }, (_, i) => ({
    label: "M" + (i + 1),
    Fixed: fixed,
    Adaptive: event && i === 2 ? 0 : Math.round(cap * 100) / 100,
  }));
}
export function trends(p: Profile) {
  return ["Jan", "Feb", "Mar", "Apr", "May", "Jun"].map((label, i) => {
    const Income = Math.round(p.income * [0.91, 0.96, 0.94, 1, 1, 1][i]);
    const Expenses = Math.round(
      metrics(p).expenses * [0.93, 1.04, 0.88, 0.96, 1.05, 1][i],
    );
    return { label, Income, Expenses, Savings: Income - Expenses };
  });
}

export function budget(p: Profile) {
  const { expenses, surplus } = metrics(p);
  const total = Math.max(p.income, expenses);
  return [
    { name: "Essentials", value: p.essential },
    { name: "Discretionary", value: p.extra },
    { name: "Debt payments", value: p.debt },
    { name: surplus < 0 ? "Shortfall" : "Surplus", value: Math.abs(surplus) },
  ].map((row, i) => ({
    ...row,
    share: total && !(i === 3 && surplus < 0) ? (row.value / total) * 100 : 0,
  }));
}
export const goalPace = (p: Profile) => p.target / p.months;
export function historyFor(p: Profile, period: number) {
  const history = trends(p).slice(-period);
  return {
    history,
    alerts: history.filter((d) => d.Expenses > d.Income * 0.8),
  };
}
