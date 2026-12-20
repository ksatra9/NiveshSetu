export const profile = {
  name: "Priya Sharma",
  consent:false,
  income: 45000,
  essential: 25000,
  extra: 7000,
  debt: 4000,
  savings: 40000,
  stability: "Stable",
  goal: "Education",
  target: 200000,
  months: 36,
};
export type Profile = typeof profile;
export type Transaction = {
  merchant: string;
  category: string;
  date: string;
  paise: number;
  roundup?: number;
  source?: string;
  paymentMethod?: string;
};
export type Scenario = {
  loss: number;
  cost: number;
  drop: number;
  duration: number;
};
export type Message = {
  user: boolean;
  text: string;
  quiz?: boolean;
  link?: string;
  result?: string;
  unsupported?: boolean;
};
export const transactions: Transaction[] = [
  {
    merchant: "Grocery store",
    category: "Groceries",
    date: "2026-06-14",
    paise: 12300,
  },
  { merchant: "Cafe", category: "Dining", date: "2026-06-15", paise: 8000 },
  {
    merchant: "Pharmacy",
    category: "Health",
    date: "2026-06-16",
    paise: 10999,
  },
];
// Extra fictional purchases are available on fresh installs and via reset.
transactions.push(
  ...(
    [
      ["Metro recharge", "Travel", 15100],
      ["Fruit stall", "Groceries", 8240],
      ["Lunch counter", "Dining", 14600],
      ["Book shop", "Other", 27500],
      ["Auto ride", "Travel", 9700],
      ["Bakery", "Dining", 13250],
      ["Corner store", "Groceries", 21300],
      ["Tea stall", "Dining", 4500],
    ] as const
  ).map(([merchant, category, paise], i) => ({
    merchant,
    category,
    paise,
    date: "2026-06-" + (17 + i),
  })),
);
export const baseline: Scenario = { loss: 0, cost: 0, drop: 0, duration: 2 };
export const presets = [
  ["Job loss for two months", { ...baseline, loss: 100 }],
  ["₹20,000 medical expense", { ...baseline, cost: 20000 }],
  ["20% market decline", { ...baseline, drop: 20 }],
] as const;
export const initial = { p: profile, tx: transactions, rate: 5 };
export type Demo = typeof initial;
const key = "niveshsetu-demo-1";
// Local data boundary for future integration
export function load(): Demo {
  try {
    const d = JSON.parse(localStorage.getItem(key) || "null");
    if (
      d &&
      Array.isArray(d.tx) &&
      [5, 0, -5].includes(d.rate) &&
      Object.entries(profile).every(([k, v]) => typeof d.p[k] === typeof v)
    )
      return d;
  } catch {}
  return initial;
}
export function save(d: Demo) {
  localStorage.setItem(key, JSON.stringify(d));
}
