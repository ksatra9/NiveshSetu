# NiveshSetu AI

Learn investing. Experience risk. Practise without risking a rupee.

Built for the Paytm Build for India AI Hackathon. This independent educational frontend uses local examples. Market-linked investments can fall in value. Nothing here processes money, connects to an account or gives financial advice.

## Run in Windows PowerShell

Install Node.js 22.20 or newer with npm. From the project folder, run

```powershell
Set-Location 'C:\Users\DEEPAK\OneDrive\Desktop\Paytm'
npm.cmd install
npm.cmd run dev -- --host 127.0.0.1
```

Open http://127.0.0.1:5173/ or the address Vite prints. Use Ctrl+C to stop. No environment variables or keys are required. Fonts and artwork are bundled locally.

## First-time investor journey

Start at **My Money Overview**. Choose to learn, compare or practise without committing any money. **Choose your next step** leads to more lessons, cash planning or prepared answers. There is no product ranking or purchase flow.

The original six URLs are unchanged. The sidebar now uses My Money Overview, Learn Investing, Compare Options, Try a Scenario, Practise Investing, Monthly Investment Planner, Money Insights and Ask NiveshSetu in that order.

## Demo tour

| Route | What to try |
| --- | --- |
| /financial-readiness | Compare the readiness gauge with the monthly cash flow bar. Open the formula, edit the profile or follow links to other dashboards. |
| /learn-investing | Pick a concern, read an example, complete any of ten lessons or retry the four-question quiz. |
| /compare-options | Compare bank fixed deposits, gold and mutual funds. Filter by risk, cash access or examples, then expand the reflection questions. |
| /digital-twin | Try job loss, a medical bill or a market drop. Presets run immediately. Use Run simulation after custom edits. |
| /shadow-investment | Preview a round-up, add a purchase, filter transactions by category or switch between −5%, 0% and +5% examples. Existing profiles can load the extra fictional purchases without resetting. |
| /adaptive-sip | Toggle the month 3 emergency and inspect the reasons in the monthly table. Expand the budget settings to change profile fields. Update profile & compare applies the entries. |
| /analytics | Switch between three and six months. The trend, spending alerts and monthly CSV rows use the selected period. June totals and the separate virtual portfolio remain visible. |
| /ai-companion | Choose a prompt, open a related dashboard, try the quiz, browse 12 capability previews or jump to the crisis simulator. |

The root redirects to My Money Overview. Static hosting needs an index.html fallback for direct links.

## Learning content and progress

The lesson index and completed lesson numbers are kept in localStorage under `nivesh-lessons-v1`. Resume learning opens the current unfinished lesson or another incomplete one. Use **Learn Investing → Reset progress → Clear lessons** to remove that progress separately from profile resets. The current quiz attempt and selected concern are temporary. Quiz feedback explains concepts and does not assess suitability.

In `src/journey/`, Path.tsx provides the overview and next steps, Pages.tsx contains the lessons, quiz and comparison, content.ts holds educational material and linked sources, and progress.ts handles local progress. These are the replacement points for future learning content or persistence services. The links open educational references only. No market data is fetched.

References include [RBI bank deposits](https://rbi.org.in/commonperson/images/FAME202426022024.pdf#page=10), [DICGC deposit insurance](https://www.dicgc.org.in/FAQs), [SEBI investment types](https://investor.sebi.gov.in/investment-assetclasses.html), [SEBI exit charges](https://investor.sebi.gov.in/exit_load.html), [SEBI scam awareness](https://investor.sebi.gov.in/spot-any-scam.html) and [AMFI regular investing](https://www.amfiindia.com/investor/become-mf-distributor?zoneName=sip).

## Local data and assumptions

Only enter fictional details. The browser stores the profile, purchases and illustrative portfolio change under `niveshsetu-demo-1` in localStorage. If storage is unavailable, changes remain in memory. Use **Edit demo profile → Reset demo data** to restore the profile and transaction defaults. Simulation controls reset on leaving their screens.

Completed chat exchanges use sessionStorage under `nivesh-conversation-v1`. They survive page changes and refreshes in this tab. Use **New chat → Clear conversation** to remove these messages and the current draft. Profile resets leave conversation history alone. Answers retain the sample values used when asked. Drafts, pending replies and quiz selections are temporary. If tab storage is blocked, the conversation lasts only while the page stays mounted.

Press Enter to send or Shift+Enter for a new line. Suggested questions also work when typed with different capitalisation or punctuation. Other input receives a demo limitation message. The copy action depends on browser clipboard access.

- Priya Sharma starts with ₹45,000 monthly income, ₹25,000 essentials, ₹7,000 discretionary spending, ₹4,000 debt payments and ₹40,000 savings. Her education goal is ₹2,00,000 in 36 months.
- Readiness starts at 77. We subtract all three expense groups from income for surplus. Coverage earns 10 points per month of essentials up to 30. Positive surplus as a percentage of income earns 1.5 per percentage point up to 30. Debt earns 25 less its percentage of income, floored at zero. Income stability adds 15, 8 or 0. Undefined ratios display N/A and earn zero. The rounded score is an educational example only.
- Try a Scenario starts with an editable ₹50,000 virtual investment. The market preset uses ₹1,00,000 and a 20% drop, leaving ₹80,000. The other presets and Reset return the virtual amount to ₹50,000. Cash changes by reduced income minus spending each month and a single initial bill. Negative balances appear as uncovered expenses. Only market value takes the one-time percentage loss.
- Practise Investing uses integer paise. The gap to the next 1,000 paise is zero for exact multiples. The portfolio chart applies one illustrative percentage to the running total in entry order. Money Insights shares this series.
- SIP means Systematic Investment Plan, a contribution method with no guaranteed returns. Adaptive amounts cannot exceed positive surplus and pause in the selected emergency. Savings stay separate. The totals exclude returns.
- Money Insights uses the current profile as June and fixed illustrative multipliers for January through May. Months over 80% spending relative to income trigger simple alerts. Synthetic purchases are separate practice entries and do not alter the budget.

## Code and future integration

React, TypeScript, Vite, Tailwind CSS, React Router, Recharts and Lucide React power the UI. `src/main.tsx` owns routing, navigation and shared state. `src/ui.tsx` provides the context, editor, modal and card controls. `src/Charts.tsx` contains chart wrappers. `Readiness.tsx`, `Dashboards.tsx` and `Chat.tsx` render the experiences.

Replace local loading and persistence in `src/demo.ts` and the state update in `main.tsx` when team services are ready. Pure calculations in `src/math.ts` can be replaced with team results at the screen boundary. The prepared answer lookup in `src/companion.ts` and its short loading timer in `Chat.tsx` are the future agent integration points. Only English scripts and a local quiz work. The language selector explains unavailable translations. Shared styling lives in `style.css` and `design.css`, with conversation styles in `conversation.css` and screen-size adjustments in `responsive.css`.

There is no backend, database, Gemini, Paytm, UPI, banking, authentication, transaction capture, live feed or real investing. Branding uses text attribution. If authorised, place the supplied unaltered official logo in public/ and reference it next to the footer attribution in main.tsx with suitable alt text and the required clearance.

## Financial Intelligence & Crisis Simulator

Scroll below the conversation on [Ask NiveshSetu](http://127.0.0.1:5173/ai-companion). The simulator reads the shared profile and keeps scenario controls local to the page. Changing a scenario leaves the profile and chat intact.

- **Verified history.** The [Reserve Bank of India’s 2019–20 Annual Report, Box II.4.2](https://rbi.org.in/scripts/AnnualReportPublications.aspx?Id=1286) reports a 38.4% Nifty 50 decline from its 14 January 2020 peak to 23 March 2020. Only that index move is used. The 2008 preview has no price series or computed return.
- **Hypothetical investment.** Multiply the starting amount by the decline percentage divided by 100, round the loss to paise and subtract it. ₹1,00,000 less ₹38,400 leaves ₹61,600. Enter whole rupees from zero through ₹9,99,99,999 and custom declines from 0% through 100% with up to two decimal places. The bars compare two amounts without implying a price history. Fees, taxes, tracking differences and fund performance are excluded. Decision cards explain trade-offs without projecting recovery or returns.
- **Cash emergencies.** Job loss sets income to zero for 1, 3 or 6 months. A medical or unexpected bill applies once over one normal month. Cash flow equals income less essential spending, discretionary spending and debt for the period, less the bill. A negative flow gives the shortfall before using savings. A negative final balance appears as an unmet amount. The difference from ordinary cash flow isolates the event itself. Market changes never reduce cash and no asset is automatically sold.

In `src/crisis/`, `data.ts` holds the verified source, prepared explanations, sample settings and unavailable display states. Future provider data can populate the preview cards with a value or headline, linked source, observation date, update time and status. `calculations.ts` handles validation, virtual losses and cash calculations using the same `simulate` utility as Try a Scenario. `Simulator.tsx` renders the controls, pending states and future explanation action. No provider, historical comparison service or Gemini request is connected. The explanations are prewritten and the AI action remains disabled.

## Checks

```powershell
npm.cmd test
npm.cmd run build
npm.cmd run preview
```

The tests use Node's TypeScript stripping support. Build runs strict TypeScript checks followed by Vite and writes dist/. There is no separate lint configuration.

For the optional browser check, keep the development server running on 127.0.0.1 port 5173 and use a second PowerShell in this folder with Edge installed.

```powershell
npm.cmd install --prefix "$env:TEMP\nivesh-qa" playwright-core
$env:NODE_PATH="$env:TEMP\nivesh-qa\node_modules"
node tests/browser.cjs
node tests/layout.cjs
```

Both browser tests use isolated Edge sessions. The layout check exercises all eight routes at 320, 390, 768, 1024 and 1366 CSS pixels and saves phone and desktop screenshots in the temporary directory.
