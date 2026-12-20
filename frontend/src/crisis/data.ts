// These are display states only. The data cards have no connected provider.
export type Preview = { name: string } & (
  | { status: "unavailable" | "loading" | "error" }
  | {
      status: "live" | "delayed" | "historical" | "stale";
      content: string;
      source: { name: string; href: string };
      observed: string;
      updated: string;
    }
);
export const previews: Preview[] = [
  "Nifty 50",
  "Mutual fund NAV",
  "Inflation",
  "Financial news",
].map((name) => ({ name, status: "unavailable" }));
export const covid = {
  decline: 38.4,
  peak: "14 January 2020",
  end: "23 March 2020",
  source: "RBI Annual Report 2019–20 · Box II.4.2",
  href: "https://rbi.org.in/scripts/AnnualReportPublications.aspx?Id=1286",
};
export const defaults = {
  investment: 100000,
  customDrop: 20,
  medical: 20000,
  unexpected: 10000,
};
export const presets = [5, 10, 20, 30, 40];
export const durations = [1, 3, 6] as const;
export const choices = [
  [
    "Withdraw after a decline",
    "Selling can turn a drop in value into a realised loss. It can also free up cash for an urgent expense.",
  ],
  [
    "Stay invested",
    "The value could rise or fall further. A past recovery does not guarantee a future recovery.",
  ],
  [
    "Continue hypothetical monthly contributions",
    "Regular contributions buy at different prices and leave less cash for other needs. They cannot guarantee a profit or prevent losses.",
  ],
] as const;
export const lessons = {
  market: [
    "The example applies one percentage change to a virtual investment. The starting amount determines how many rupees are at stake.",
    "It can feel worrying to see a drop. The impact depends on what you own and when you need the money. This change leaves bank cash, fixed deposits and gold untouched.",
  ],
  cash: [
    "Income covers bills first. Any gap uses savings, and any money left over adds to savings.",
    "Even a short interruption can make bills hard to cover. An unmet amount is money still needed. This example never sells an investment to cover it.",
  ],
};
