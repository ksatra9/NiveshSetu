export const UNIT_COUNT = 10;
export const SCENARIOS = {
  fall: [1000, 980, 940, 900],
  rise: [1000, 1020, 1060, 1100],
  uneven: [1000, 900, 1030, 960],
} as const;

export type Scenario = keyof typeof SCENARIOS;
export const START_PRICE = SCENARIOS.fall[0];
export const LAST_STEP = SCENARIOS.fall.length - 1;
export const START_VALUE = UNIT_COUNT * START_PRICE;

const wholeRupees = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', minimumFractionDigits: 0, maximumFractionDigits: 0 });
const fractionalRupees = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', minimumFractionDigits: 2, maximumFractionDigits: 2 });
export function rupees(paise: number) {
  return (paise % 100 === 0 ? wholeRupees : fractionalRupees).format(paise / 100);
}

export function snapshot(scenario: Scenario, position: number) {
  if (!Object.hasOwn(SCENARIOS, scenario) || !Number.isFinite(position)) {
    throw new RangeError('A known scenario and finite position are required.');
  }
  const prices = SCENARIOS[scenario];
  const step = Math.min(LAST_STEP, Math.max(0, position));
  const left = Math.floor(step);
  const right = Math.ceil(step);
  const unitPrice = Math.round(prices[left] + (prices[right] - prices[left]) * (step - left));
  const total = unitPrice * UNIT_COUNT;
  const change = total - START_VALUE;
  return { unitPrice, total, change, percent: (change * 100) / START_VALUE };
}

const monthlyPurchases = [
  { month: 0, paid: START_VALUE, price: START_PRICE },
  { month: 1, paid: START_VALUE, price: 800 },
] as const;

export const receipts = monthlyPurchases.map((purchase, index) => {
  const previous = monthlyPurchases.slice(0, index + 1);
  const holding = previous.reduce((sum, entry) => sum + entry.paid / entry.price, 0);
  return {
    ...purchase,
    bought: purchase.paid / purchase.price,
    holding,
    paidToDate: previous.reduce((sum, entry) => sum + entry.paid, 0),
    value: Math.round(holding * purchase.price),
  };
});
