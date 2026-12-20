import type { Profile } from "../demo.ts";
import { metrics, simulate } from "../math.ts";
import type { durations } from "./data.ts";

export type MarketInput = { amount: number; decline: number };
export type EmergencyInput =
  | { kind: "job"; months: (typeof durations)[number] }
  | { kind: "medical" | "unexpected"; cost: number };
export const maxAmount = 99999999;
export const validAmount = (n: number) =>
  Number.isInteger(n) && n >= 0 && n <= maxAmount;
export const validDrop = (n: number) =>
  Number.isFinite(n) && n >= 0 && n <= 100 && Number(n.toFixed(2)) === n;
export function marketImpact({ amount, decline }: MarketInput) {
  if (!validAmount(amount) || !validDrop(decline)) return null;
  // Basis points and whole rupees keep the product within safe integer range.
  const lossPaise = Math.round((amount * Math.round(decline * 100)) / 100);
  return {
    amount,
    decline,
    loss: lossPaise / 100,
    after: (amount * 100 - lossPaise) / 100,
  };
}
export function cashImpact(p: Profile, event: EmergencyInput) {
  const job = event.kind === "job";
  const cost = job ? 0 : event.cost;
  if (!validAmount(cost)) return null;
  const duration = job ? event.months : 1;
  const end = simulate(p, { loss: job ? 100 : 0, cost, drop: 0, duration }, 0)[
    duration
  ];
  const { expenses, surplus } = metrics(p);
  const flow = end.Cash - end.Gap - p.savings;
  return {
    duration,
    expenses,
    income: job ? 0 : p.income,
    cost,
    flow,
    shortfall: Math.max(0, -flow),
    remaining: end.Cash,
    unmet: end.Gap,
    eventImpact: duration * surplus - flow,
  };
}
