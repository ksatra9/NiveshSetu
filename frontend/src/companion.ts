import type { Message, Profile } from "./demo.ts";
import { money, goalPace } from "./math.ts";
export const prompts = [
  "What is a SIP?",
  "I’m afraid of losing money.",
  "What happens in a market downturn?",
  "How can I spot an investment scam?",
  "Show me a sample emergency scenario.",
  "Help me understand my financial goal.",
  "Try a short quiz",
  "What is the difference between an FD and a mutual fund?",
  "Can I lose money in a mutual fund?",
  "Why do people buy gold?",
  "What if I need my money urgently?",
  "Show me a simple market-loss example.",
  "Help me start learning.",
];
export const groups = [
  [
    "Learn",
    "Investment Fear Detection",
    "Personalised Financial Education",
    "Adaptive Learning Journey",
    "Interactive Financial Assessment",
  ],
  [
    "Explore scenarios",
    "Financial Emergency Simulator",
    "Investment Panic Simulator",
    "Parallel Financial Lives Simulator",
    "Life Decision Simulator",
  ],
  [
    "Get support",
    "Investment Scam Awareness",
    "Financial Goal Planning",
    "Personalised Financial Insights",
    "Multilingual AI Financial Companion",
  ],
];
export const shortcuts = [1, 0, 6, 6, 4, 2, 2, 4, 3, 5, 5, 0];

const key = "nivesh-conversation-v1";
export function history(): Message[] {
  try {
    const data = JSON.parse(sessionStorage.getItem(key) || "[]");
    if (
      Array.isArray(data) &&
      data.every(
        (m) => typeof m?.text === "string" && typeof m.user === "boolean",
      )
    )
      return data;
  } catch {}
  return [];
}
export function remember(messages: Message[]) {
  try {
    if (messages.length) sessionStorage.setItem(key, JSON.stringify(messages));
    else sessionStorage.removeItem(key);
    return true;
  } catch {
    return false;
  }
}
// Replace this prepared answer lookup when the team connects the companion.
export function respond(p: Profile, question: string): Message {
  const normalize = (s: string) => s.toLowerCase().replace(/[^a-z0-9]/g, "");
  const q = question.trim();
  const answers = [
    "SIP means Systematic Investment Plan. It is a way to invest a fixed amount regularly in a mutual fund, such as ₹500 every month. It is not a product or a guarantee of returns.",
    "It’s understandable to feel nervous. Market-linked investments can lose value. You can try a scenario without risking money.",
    "A 20% drop turns a virtual ₹10,000 into ₹8,000. Cash held separately stays unchanged. This is a scenario, not a forecast.",
    "Guaranteed high returns, pressure to act quickly and requests for secret codes are warning signs. This demo never needs payment details.",
    "With " +
      money(p.savings) +
      " in sample savings, a sudden ₹20,000 bill leaves " +
      money(Math.max(0, p.savings - 20000)) +
      " in cash and " +
      money(Math.max(0, 20000 - p.savings)) +
      " uncovered, before normal spending.",
    p.goal +
      " · " +
      money(p.target) +
      " over " +
      p.months +
      " months. Dividing the target equally gives about " +
      money(goalPace(p)) +
      " per month, assuming zero starting balance and no returns.",
    "Quick quiz for learning only. Which can lose value in a market decline?",
    "A bank fixed deposit (FD) has agreed interest and withdrawal terms. A mutual fund pools money to invest in assets such as shares or bonds. Its value can fall. Check how soon you could get your money back and what leaving early costs.",
    "Yes. The price of your mutual fund units can fall, and a loss can be permanent. Even a regular SIP cannot guarantee a profit.",
    "Some people value gold as jewellery or as a way to store wealth. Its price can fall, and selling or storing it may cost money. It may not keep up with inflation.",
    "An emergency can happen before an investment is easy to sell. You have " +
      money(p.savings) +
      " in demo savings. Try an unexpected bill and see how much cash is left.",
    "Imagine a virtual ₹1,00,000 investment falling by 20%. That is a ₹20,000 drop. This example leaves your bank cash alone. Actual funds can perform differently.",
    "Start with saving versus investing. Then explore what worries you most, from losing money to getting cash quickly. You can stop at learning.",
  ];
  const index = prompts.findIndex((x) => normalize(x) === normalize(q));

  const links = [
    "adaptive-sip",
    "digital-twin",
    "digital-twin",
    undefined,
    "digital-twin",
    "financial-readiness",
    "learn-investing#quiz",
    "compare-options",
    "digital-twin",
    "compare-options",
    "digital-twin",
    "digital-twin",
    "learn-investing",
  ];
  return {
    user: false,
    text:
      answers[index] ??
      "Live AI is not connected in this frontend demo. Try a suggested prompt.",
    unsupported: index < 0,
    quiz: index === 6,
    link: links[index],
    result: [
      undefined,
      undefined,
      "₹10,000 → ₹8,000 · −20%",
      undefined,
      money(p.savings) +
        " → " +
        money(Math.max(0, p.savings - 20000)) +
        " after the bill",
      money(goalPace(p)) + " / month · " + p.months + " months",
      undefined,
      undefined,
      undefined,
      undefined,
      undefined,
      "₹1,00,000 → ₹80,000 · −20%",
    ][index],
  };
}
