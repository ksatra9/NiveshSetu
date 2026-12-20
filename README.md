# Pehla Kadam

The optional [financial intelligence dashboard and local backend](backend/README.md) add historical crisis simulation, a digital twin, virtual snapshots, a savings planner and attributed data.

A Theme 5: Investments and Wealth practice experience for first-time savers. A fictional ₹100 mutual fund example lets a learner change the price of ten units, see the total change and rewind the illustration.

## Run locally

Use Node.js 22.18 or newer.

```sh
npm ci
npm run dev
```

- `/` opens the practice flow in English, Hindi or Hinglish.
- Select **Check investment readiness** on the opening screen for the English-language assessment. Use sample data for a quick demonstration, then calculate, inspect the score breakdown, edit or reset.
- `/presenter` opens the same flow with AI and fixed-sequence modes, session events and editable definitions. Fixed mode advances through loss, fixed return and recurring lessons for typed submissions. Feedback on personal advice applies in either mode and topic chips open the selected topic directly.
- [Demo script](DEMO.md) runs through the loss example and a second question from a fresh session.

## Check the build

```sh
npm run build
npm test
npx playwright install chromium
npm run test:e2e
```

The Playwright suite can also use installed Chrome with `REHEARSAL_BROWSER=chrome` (`$env:REHEARSAL_BROWSER = 'chrome'` in PowerShell). Unit tests cover unseen questions, money calculations and retry state. Browser tests exercise the lesson routes, language switching, editing the topic, reduced motion, dragging, keyboard input, session reset, storage failures, preview, public routing and 320 px, 390 px and 1440 px layouts.

## How it works

- The readiness assessment calculates an illustrative 0–100 learning score from emergency savings, monthly cash flow, debt payments, goal horizon and a price-risk question. Its formula and weights are visible in the result. It also estimates the monthly amount needed for a goal without assuming investment returns. Inputs remain in the current page session. This is a prototype rubric, with no validated predictive or suitability model.
- The assessment runs locally and does not use Supabase or Gemini. No account or external service is needed for the demo.

- The browser builds a character 2–4 gram TF-IDF nearest-example classifier on 96 bundled examples across English, Hindi and Hinglish. It checks common requests for personal advice first and asks the learner to choose a topic when the distinction is weak. The small corpus can miss novel phrasings, spelling variants and questions that combine concerns. It selects a reviewed-in-code template and has no generative model or external API.
- The scenarios are fictional and exclude fees and taxes. Holding value and quiz results are deterministic. The optional setup preview uses an illustrative checklist. The concept has no payment, account creation, identity verification or investment execution.
- Questions stay in memory while the lesson can be corrected. Leaving practice, resetting or refreshing clears them. The presenter inspector stores topic and answer events in memory, without identifiers or question text. An explicit bookmark writes only the language and lesson ID to this browser. The glossary editor applies for the current session.
- The pilot, partner handoff and adoption figures on the pitch are proposals. The app includes no production integrations or analytics.

The educational copy draws on the [SEBI mutual fund guide](https://investor.sebi.gov.in/pdf/reference-material/MFunds.pdf), [SEBI KYC guide](https://investor.sebi.gov.in/kyc.html) and [AMFI SIP overview](https://www.amfiindia.com/investor/become-mf-distributor?zoneName=sip). The pitch cites the sources for its reported figures and proposed partner route.

## Public demo

Build with `npm ci` and `npm run build`, then host the `dist/` directory on a static web host. Share the hosted URL with public view access. `/` is the learner flow and `/presenter` contains demo controls.

For a public repository, include source, package files, this README and the demo script. Exclude `node_modules/`, local build output and test results.
