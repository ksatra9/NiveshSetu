# Financial intelligence prototype

The existing Pehla Kadam learning flow remains at `/`. Select **Explore financial intelligence** for the market, crisis, digital twin, virtual portfolio, SIP planner, analytics and explanation views. The digital twin and analytics also link to the existing readiness assessment.

The four wealth workflows share the open dashboard session. Digital twin compares baseline and stressed timelines. Virtual portfolio accepts manual Paytm UPI entries or a user-provided CSV, calculates virtual round-ups and records hypothetical purchases. SIP planner compares fixed and cash-buffer-aware contributions. Analytics groups spending by month and category, flags unusually large amounts and exports a CSV report. No Paytm account connection or real investment is made.

For the shadow workspace, use CSV columns `date,type,amount,category`, for example `2025-01-03,expense,850.50,Food`. Load sample transactions to demonstrate the linked views. Transactions and virtual purchases last only while the dashboard is open.

## Run locally

Use Node.js 22.18+ and Python 3.11+. From `proto` run `npm ci` and `python -m pip install -r backend/requirements.txt`.

Start the backend in one terminal.

```powershell
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

Import AMFI observations in another terminal. The latest report and historical import are independent. Historical requests are split into at most 90-day windows.

```powershell
python -m backend.amfi
python -m backend.amfi --start 2020-03-01 --end 2020-03-31
```

For a running daily importer, use `python -m backend.amfi --watch`. It refreshes immediately and every 24 hours while the process runs. The local SQLite database is created at `backend/intelligence.sqlite3`.

Start the frontend with the backend connection enabled.

```powershell
$env:VITE_INTELLIGENCE_API_URL = '/api'
npm run dev
```

Vite proxies `/api` to the local backend. Without that environment setting the frontend runs its bundled, clearly dated demo locally. The static Vercel deployment does not host this Python server. A separate backend deployment and a same-origin API route are needed for hosted API mode.

## Data and calculations

* RBI Handbook Table 181 supplies monthly Nifty 50 averages for December 2019–December 2020. NSE Annual Report 2019–20 supplies the separate intraday high and low. The RBI 2008–09 report supplies financial year-end Nifty values. These are different observation types.
* MoSPI January 2025 provisional CPI and the RBI February 2025 policy decision supply dated economic examples. Their observation and publication dates are displayed separately.
* AMFI latest and historical NAV reports are imported on demand or by the running importer. NAV observation dates are displayed. Retrieval time and failed attempts are tracked. An import older than 48 hours is marked stale by the status endpoint.
* Crisis simulations use the displayed period averages or year-end values as hypothetical prices. A sale is held as cash without interest. Contributions occur at each subsequent observation, monthly for the COVID example and yearly for the 2008 example. These are not executable prices. Dividends, fees, taxes and inflation are excluded. Recovery is the first later observation at or above the starting observation, where available.
* The digital twin keeps cash savings separate from hypothetical equity losses. Job loss assumes zero income during the selected months. The SIP planner compares the required monthly saving with available cash flow and assumes no returns.
* CSV import accepts one month at a time with header `date,type,amount` and rows such as `2025-01-01,income,40000` and `2025-01-03,expense,25000`. Totals replace the form's monthly income and expenses. Imported data and virtual snapshots remain in the open dashboard session.
* Explanations use deterministic structured retrieval and templates. Voice input and playback depend on browser support and have text alternatives.

## API routes

| Method | Route | Purpose |
| --- | --- | --- |
| GET | `/api/market/overview`, `/api/market/historical` | Dated market observations |
| GET | `/api/mutual-funds/schemes`, `/api/mutual-funds/nav-history?code=...` | Imported NAV data |
| GET | `/api/economy/indicators` | Dated economic observations |
| GET | `/api/crises`, `/api/crises/{id}` | Historical event metadata |
| POST | `/api/crises/simulate` | Sale, hold and contribution comparisons |
| POST | `/api/financial-impact/analyse` | Personal impact calculation |
| GET | `/api/news`, `/api/data-status` | News records and provider status |
| POST | `/api/ai/explain`, `/api/ai/ask-your-money` | Structured explanations |

FastAPI also exposes its interactive API description at `/docs`.

## Database

`backend/engine.py` defines the SQLite schema and indexes. `market_instruments` and `market_prices` hold attributed observations. `mutual_fund_schemes` and `mutual_fund_nav_history` hold NAV records. `economic_indicators` retains observation and publication dates. `historical_crises` and `crisis_scenarios` describe events and scenarios. `financial_news`, `user_transactions`, `virtual_portfolios`, `virtual_portfolio_history` and `ai_explanations` are schema provisions for future persistence. `data_source_status` records import attempts and last success. Personal records are currently session-only and are not written to those tables.

## Verification

```powershell
npm run build
npm test
python -m unittest discover -s tests -p 'test_*.py' -v
npm run test:connected
```

The connected smoke test starts local Python and Vite servers and uses installed Chrome. It exercises real API requests through the Vite proxy. The Playwright suite also includes a dashboard flow. The Windows Playwright web-server runner has previously hung during cleanup after reporting passing tests.

## Limits and remaining work

There is no live index feed, current market-open indicator, Sensex feed, news provider, Gemini generation, account connection, multi-user persistence or production deployment. The economic observations are a small historical snapshot, not a continuously refreshed RBI feed. The source schema includes future tables that are not yet populated by the UI. The interface is English for the new dashboard.

Upstox's [API usage policy](https://upstox.com/developer/api-documentation/api-usage-policy/) restricts market-data display on educational and paper-trading platforms. No Upstox data is displayed. Public distribution rights for any additional provider, including NAV redistribution, must be established before public deployment. A personal API subscription alone does not establish those rights.

Source references are embedded in `data/intelligence.json`. AMFI documents the [90-day historical download limit](https://www.amfiindia.com/net-asset-value/nav-download).
