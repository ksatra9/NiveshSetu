from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from typing import Literal
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
if __package__ == "backend.app":
    from ..engine import DATA, connect, impact, seed, simulate
else:
    from engine import DATA, connect, impact, seed, simulate

app = FastAPI(title="Pehla Kadam Financial Intelligence")

@contextmanager
def database():
    db = connect()
    try:
        seed(db)
        yield db
    finally:
        db.close()

class Simulation(BaseModel):
    crisis: Literal["covid2020", "gfc2008"]
    amount: float = Field(gt=0, le=1e12, allow_inf_nan=False)
    selected: date
    contribution: float = Field(ge=0, le=1e12, allow_inf_nan=False)
    sellDate: date | None = None

class Impact(BaseModel):
    income: float = Field(ge=0, le=1e12, allow_inf_nan=False)
    expenses: float = Field(ge=0, le=1e12, allow_inf_nan=False)
    savings: float = Field(ge=0, le=1e12, allow_inf_nan=False)
    equity: float = Field(ge=0, le=1e12, allow_inf_nan=False)
    decline: float = Field(ge=0, le=100, allow_inf_nan=False)
    lostMonths: float = Field(ge=0, le=12, allow_inf_nan=False)
    extraExpense: float = Field(ge=0, le=1e12, allow_inf_nan=False)

class Question(BaseModel):
    question: str = Field(min_length=1, max_length=500)

@app.get("/api/market/overview")
def overview():
    return {"mode": "historical", "series": DATA["series"]["nifty2020"], "sources": DATA["sources"], "live": False}

@app.get("/api/market/historical")
def historical(series: Literal["nifty2020", "nifty2008"] = "nifty2020"):
    return DATA["series"][series]

@app.get("/api/crises")
def crises():
    return DATA["crises"]

@app.get("/api/crises/{crisis_id}")
def crisis(crisis_id: str):
    result = next((c for c in DATA["crises"] if c["id"] == crisis_id), None)
    if not result:
        raise HTTPException(404, "Unknown crisis")
    return result

@app.post("/api/crises/simulate")
def simulate_route(body: Simulation):
    try:
        return simulate(body.crisis, body.amount, body.selected.isoformat(), body.contribution, body.sellDate.isoformat() if body.sellDate else None)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error

@app.post("/api/financial-impact/analyse")
def impact_route(body: Impact):
    return impact(body.income, body.expenses, body.savings, body.equity, body.decline, body.lostMonths, body.extraExpense)

@app.get("/api/mutual-funds/schemes")
def schemes(limit: int = Query(30, ge=1, le=500)):
    with database() as db:
        return [dict(r) for r in db.execute("""SELECT s.*, n.nav, n.observation_date FROM mutual_fund_schemes s
            LEFT JOIN mutual_fund_nav_history n ON n.scheme_code=s.code AND n.source='amfi'
            AND n.observation_date=(SELECT MAX(h.observation_date) FROM mutual_fund_nav_history h WHERE h.scheme_code=s.code AND h.source='amfi')
            ORDER BY s.name LIMIT ?""", (limit,))]

@app.get("/api/mutual-funds/nav-history")
def nav_history(code: str):
    with database() as db:
        return [dict(r) for r in db.execute("SELECT * FROM mutual_fund_nav_history WHERE scheme_code=? ORDER BY observation_date", (code,))]

@app.get("/api/economy/indicators")
def indicators():
    with database() as db:
        return [dict(r) for r in db.execute("SELECT * FROM economic_indicators ORDER BY observation_date DESC")]

@app.get("/api/news")
def news():
    with database() as db:
        return [dict(r) for r in db.execute("SELECT * FROM financial_news ORDER BY published_at DESC LIMIT 50")]

@app.get("/api/data-status")
def status():
    with database() as db:
        providers = [dict(r) for r in db.execute("SELECT * FROM data_source_status")]
        for provider in providers:
            last = provider["last_success"]
            provider["stale"] = not last or datetime.now(timezone.utc) - datetime.fromisoformat(last) > timedelta(hours=48)
        return {"historical": "bundled official observations", "providers": providers}

@app.post("/api/ai/explain")
@app.post("/api/ai/ask-your-money")
def explain(body: Question):
    q = body.question.lower()
    if any(word in q for word in ("covid", "2020", "pandemic")):
        return {"answer": "NSE reported an intraday Nifty 50 high of 12,362.30 on 14 January and low of 7,610.25 on 23 March 2020. The simulator uses monthly averages.", "source": DATA["sources"]["nse2020"], "method": "structured retrieval"}
    if "inflation" in q:
        answer = "When prices rise, the same amount of money may buy fewer goods and services."
    elif "sip" in q or "monthly" in q:
        answer = "A systematic investment plan makes regular contributions. The number of units purchased depends on the price. Returns can be negative."
    elif "nav" in q:
        answer = "Net asset value is the value per mutual fund unit. It is published for a valuation date."
    elif "emergency" in q or "savings" in q:
        answer = "Divide accessible emergency savings by monthly essential expenses to estimate the number of months covered."
    else:
        answer = "Try asking about COVID-19, SIPs, NAV, inflation or emergency savings. A price change alone does not establish its cause."
    return {"answer": answer, "source": None, "method": "structured retrieval"}
