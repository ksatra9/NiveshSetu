# NiveshSetu AI

**Live demo** — [Open NiveshSetu AI](https://niveshsetu-ai.vercel.app)

NiveshSetu is a financial education workspace for first-time investors. Learners can compare savings options, explore hypothetical emergencies, practise with virtual money, and plan contributions around their cash flow.

## Explore

- **My Money Overview** — review a sample financial profile and readiness indicators.
- **Learn Investing** — work through short lessons and quizzes.
- **Compare Options** — compare bank fixed deposits, gold and mutual funds.
- **Try a Scenario** — simulate income loss, emergency expenses and market declines.
- **Practise Investing** — record virtual purchases and explore round-ups.
- **Monthly Investment Planner** — compare fixed and adaptive contributions.
- **Money Insights** — review spending, savings and virtual portfolio trends.
- **Ask NiveshSetu** — explore guided financial questions.

The language picker applies across the workspace and remembers the selected language on the current device. English, Hindi, Hinglish, Marathi, Gujarati, Tamil, Bengali, Telugu, Kannada, Malayalam, Punjabi and Odia are available. Core labels have bundled translations. Additional copy uses Sarvam when available and otherwise remains in English.

## Run locally

Use Node.js 22.18+ and Python 3.13.

```powershell
npm.cmd ci
npm.cmd --prefix frontend ci
py -3.13 -m venv backend/.venv
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
npm.cmd run dev:demo
```

Open http://127.0.0.1:5173/ and select **Enter demo**. The launcher starts the API on port 8000. For an already configured live AI environment, use `npm.cmd run dev:all`.

## Deployment

The repository uses Vercel Services to serve the Vite workspace and FastAPI backend on the same origin. The frontend lives in `frontend/` and the API entrypoint is `backend/main.py`. The `/api/` routes go to FastAPI.

The default hosted experience uses synthetic demo data. In-memory demo changes can reset when a server instance restarts and are not shared reliably across devices. Use sample information only. Live translation and voice depend on the configured Sarvam service and availability. Financial simulations are educational and do not move real money.

## Verify

```powershell
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend test
```

See [the API contract](docs/API_CONTRACT.md) and [feature coverage](docs/FEATURE_INTEGRATION_MATRIX.md) for implementation details.
