export const references = {
  basics: [
    "SEBI · Saving and investing",
    "https://investor.sebi.gov.in/why_one_should_invest.html",
  ],
  assets: [
    "SEBI · Types of investments",
    "https://investor.sebi.gov.in/investment-assetclasses.html",
  ],
  fd: [
    "RBI · Bank deposits (PDF)",
    "https://rbi.org.in/commonperson/images/FAME202426022024.pdf#page=10",
  ],
  cover: ["DICGC · Deposit insurance", "https://www.dicgc.org.in/FAQs"],
  exit: [
    "SEBI · Selling fund units",
    "https://investor.sebi.gov.in/exit_load.html",
  ],
  sip: [
    "AMFI · How SIPs work",
    "https://www.amfiindia.com/investor/become-mf-distributor?zoneName=sip",
  ],
  risk: [
    "SEBI · Financial education (PDF)",
    "https://investor.sebi.gov.in/pdf/downloadable-documents/Financial%20Education%20Booklet%20-%20English.pdf#page=14",
  ],
  scams: [
    "SEBI · Spot a scam",
    "https://investor.sebi.gov.in/spot-any-scam.html",
  ],
} as const;
export type Source = keyof typeof references;
export const lessons = [
  [
    "Saving vs investing",
    "Saving means keeping money aside for later. Investing puts money into something you hope will grow or pay income. Its value can also fall.",
    "Imagine setting aside ₹1,000 for next month’s rent. If you invested it and its value fell to ₹900, you would be ₹100 short.",
    "When you need the money matters as much as how much it might grow.",
    "basics",
  ],
  [
    "What is inflation?",
    "Inflation means prices generally rise over time. The same rupees then buy less.",
    "If a basket of groceries went from ₹1,000 to ₹1,050, the original ₹1,000 would no longer buy everything.",
    "Even if your balance stays the same, what you can buy with it can change.",
    "basics",
  ],
  [
    "How compounding works",
    "When earnings stay invested, future gains or losses apply to the new balance.",
    "Suppose ₹1,000 earned 5% each year. After one year you’d have ₹1,050. In year two you’d earn ₹52.50 instead of ₹50. These rates are hypothetical.",
    "Keeping earnings in changes the amount the next return applies to. Real returns can vary.",
    "basics",
  ],
  [
    "Bank fixed deposits (FDs)",
    "With an FD, you leave money with a bank for an agreed time. The bank sets interest and withdrawal terms.",
    "If a one-year FD is needed after four months, the bank may pay less interest or apply a penalty if early closure is allowed.",
    "The date you can access your money and the bank’s conditions both matter.",
    "fd",
  ],
  [
    "Why gold prices change",
    "Gold can become more or less expensive as demand and supply change. Jewellery and gold held through a fund have different costs.",
    "If you pay ₹5,000 and later receive ₹4,600 on sale, the difference is ₹400, even before other costs.",
    "Gold can lose value and does not always keep pace with rising prices.",
    "assets",
  ],
  [
    "What is a mutual fund?",
    "A mutual fund pools money from many people. A manager invests it according to the scheme’s goal, for example in company shares or bonds. You own units of the fund.",
    "If you own 10 units worth ₹100 each and the price falls to ₹90, your holding is worth ₹900.",
    "Two funds can have very different risks. The investments inside the fund matter.",
    "assets",
  ],
  [
    "What is a SIP?",
    "A systematic investment plan (SIP) is a way to invest a fixed amount regularly in a mutual fund.",
    "₹500 a month for four months adds up to ₹2,000 contributed. Your units could be worth more or less than ₹2,000.",
    "A SIP describes how you contribute. It cannot guarantee a profit or prevent losses.",
    "sip",
  ],
  [
    "Risk, returns and liquidity",
    "Return means what you gain or lose. Risk includes the chance of losing money. Liquidity describes how easily you can turn an investment into cash at a fair price.",
    "An investment worth ₹5,000 on paper may take time to sell or involve a charge for leaving early.",
    "A higher possible gain may come with more uncertainty. A loss can be permanent.",
    "risk",
  ],
  [
    "Emergency savings",
    "Emergency savings are money you can reach for an unexpected bill or a break in income.",
    "₹30,000 covers two months of ₹15,000 essentials, before any extra bills or debt payments.",
    "Cash you can access may help you avoid selling something when its price has fallen.",
    "basics",
  ],
  [
    "Spot an investment scam",
    "Pressure to act quickly, guaranteed high profits or an unregistered seller are warning signs.",
    "A message promising to double your money if you pay today combines urgency and an extraordinary promise.",
    "Pause and check the provider independently. Never share passwords, PINs or one-time codes.",
    "scams",
  ],
] as const;
export const quiz = [
  {
    question: "What does a SIP describe?",
    answers: [
      "A guaranteed profit",
      "A regular way to invest in a mutual fund",
      "A type of gold",
    ],
    correct: 1,
    why: "A SIP sets a contribution schedule. The chosen fund can still lose value.",
  },
  {
    question: "Which price can fall?",
    answers: [
      "Only gold",
      "Only mutual fund units",
      "Both gold and mutual fund units",
    ],
    correct: 2,
    why: "Gold prices and the value of a fund’s holdings can both move down.",
  },
  {
    question:
      "You need cash tomorrow. What helps you understand whether you can get it?",
    answers: [
      "Withdrawal rules, timing and charges",
      "Last year’s return",
      "A popular brand",
    ],
    correct: 0,
    why: "Access to money depends on the product’s terms and the time needed to receive cash.",
  },
  {
    question:
      "Someone promises high profits if you pay immediately. What stands out?",
    answers: ["It must be safe", "The pressure and promise are warning signs"],
    correct: 1,
    why: "Urgency and assured high returns are common scam signals. Check the provider independently.",
  },
];
export const concerns = [
  [
    "I’m unsure where to start",
    0,
    "Start with what you need the money for and when you might need it.",
  ],
  [
    "I might lose money",
    7,
    "A loss can be real. Explore what changes in value and what stays separate.",
  ],
  [
    "I may need cash urgently",
    8,
    "Access matters. See how a cash buffer works before considering investments.",
  ],
  [
    "I don’t trust an offer",
    9,
    "You can take time to check an offer, even when someone pushes for a quick answer.",
  ],
] as const;

export const topics = [
  "What it is",
  "How value changes",
  "Can I lose money?",
  "When can I get cash?",
  "Are returns guaranteed?",
  "What to check",
  "Illustrative example",
];
export const options = [
  {
    name: "Bank fixed deposit (FD)",
    intro: "Agreed term and interest",
    source: ["fd", "cover"],
    facts: [
      "Money deposited with a bank for a chosen period.",
      "The rate, interest schedule and amount due at the end depend on the bank and product.",
      "Bank failure can put money at risk. Deposit insurance has limits and eligibility rules.",
      "Early withdrawal may be restricted, reduce interest or involve a penalty.",
      "A fixed rate is agreed under the deposit terms. Repayment still depends on the bank and applicable protections.",
      "Term, rate, interest payments, early closure rules and deposit insurance.",
      "A ₹10,000 one-year FD may pay less interest if closed after six months.",
    ],
  },
  {
    name: "Gold",
    intro: "A price that moves",
    source: ["assets"],
    facts: [
      "A precious metal you can hold physically or through a financial product.",
      "Prices rise and fall. Selling and storage costs can change what you receive.",
      "Yes. A lower selling price or costs can leave you with less than you paid.",
      "Physical gold needs a buyer. Other forms have their own sale and payment rules.",
      "No. Gold does not always protect against inflation.",
      "Purity, making charges, storage and resale terms for physical gold, or fees and exit rules for a gold product.",
      "A ₹10,000 purchase sold for ₹9,000 is a ₹1,000 loss before other costs.",
    ],
  },
  {
    name: "Mutual funds",
    intro: "A shared pool of investments",
    source: ["assets", "exit"],
    facts: [
      "A scheme that pools investors’ money to buy assets such as shares or bonds according to its objective.",
      "Your units change in value as the underlying investments move. Different funds hold different assets.",
      "Yes. Losses can be temporary or permanent. Risk varies by scheme.",
      "The scheme sets when you can sell units, how soon cash arrives and whether an early exit fee applies.",
      "No. Even regular investing through a SIP cannot prevent losses.",
      "What the scheme holds, risk level, fees, any lock-in period and how to cash out.",
      "If 100 units fall from ₹100 to ₹80 each, ₹10,000 becomes ₹8,000.",
    ],
  },
] as const;
