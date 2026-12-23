"""Local financial data engine. Historical period labels are not trading dates."""
import json
import math
import os
import sqlite3
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = json.loads((ROOT / "data" / "intelligence.json").read_text(encoding="utf-8"))
SCHEMA = """
CREATE TABLE IF NOT EXISTS market_instruments (id TEXT PRIMARY KEY, name TEXT, unit TEXT);
CREATE TABLE IF NOT EXISTS market_prices (instrument_id TEXT, observation_date TEXT, value REAL, source TEXT, retrieved_at TEXT, frequency TEXT, status TEXT, classification TEXT, PRIMARY KEY(instrument_id, observation_date, source));
CREATE TABLE IF NOT EXISTS mutual_fund_schemes (code TEXT PRIMARY KEY, name TEXT, category TEXT);
CREATE TABLE IF NOT EXISTS mutual_fund_nav_history (scheme_code TEXT, observation_date TEXT, nav REAL, source TEXT, retrieved_at TEXT, PRIMARY KEY(scheme_code, observation_date, source));
CREATE TABLE IF NOT EXISTS economic_indicators (indicator TEXT, observation_date TEXT, publication_date TEXT, value REAL, unit TEXT, source TEXT, retrieved_at TEXT, PRIMARY KEY(indicator, observation_date, source));
CREATE TABLE IF NOT EXISTS historical_crises (id TEXT PRIMARY KEY, data TEXT, source TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS crisis_scenarios (id INTEGER PRIMARY KEY, crisis_id TEXT, initial_amount REAL, contribution REAL, sale_date TEXT, comparison_date TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS financial_news (url TEXT PRIMARY KEY, headline TEXT, publisher TEXT, published_at TEXT, category TEXT);
CREATE TABLE IF NOT EXISTS user_transactions (id INTEGER PRIMARY KEY, transaction_date TEXT, kind TEXT, amount REAL, created_at TEXT);
CREATE TABLE IF NOT EXISTS virtual_portfolios (id INTEGER PRIMARY KEY, name TEXT, instrument TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS virtual_portfolio_history (id INTEGER PRIMARY KEY, portfolio_id INTEGER, observation_date TEXT, value REAL, contributions REAL, created_at TEXT);
CREATE TABLE IF NOT EXISTS ai_explanations (id INTEGER PRIMARY KEY, topic TEXT, explanation TEXT, source TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS data_source_status (source TEXT PRIMARY KEY, last_success TEXT, last_attempt TEXT, status TEXT);
CREATE INDEX IF NOT EXISTS idx_nav_date ON mutual_fund_nav_history(observation_date);
CREATE INDEX IF NOT EXISTS idx_market_date ON market_prices(observation_date);
"""

def now():
    return datetime.now(timezone.utc).isoformat()

def connect(path=None):
    path = path or ("/tmp/intelligence.sqlite3" if os.getenv("VERCEL") else ROOT / "intelligence.sqlite3")
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    # Extend databases created by the initial prototype without discarding observations.
    additions = {
        "crisis_scenarios": {"crisis_id": "TEXT", "initial_amount": "REAL", "contribution": "REAL", "sale_date": "TEXT", "comparison_date": "TEXT"},
        "user_transactions": {"transaction_date": "TEXT", "kind": "TEXT", "amount": "REAL"},
        "virtual_portfolios": {"name": "TEXT", "instrument": "TEXT"},
        "virtual_portfolio_history": {"observation_date": "TEXT", "value": "REAL", "contributions": "REAL"},
        "ai_explanations": {"topic": "TEXT", "explanation": "TEXT", "source": "TEXT"},
    }
    for table, columns in additions.items():
        existing = {row["name"] for row in db.execute(f"PRAGMA table_info({table})")}
        for name, kind in columns.items():
            if name not in existing:
                db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {kind}")
    db.execute("CREATE INDEX IF NOT EXISTS idx_portfolio_date ON virtual_portfolio_history(portfolio_id, observation_date)")
    db.commit()
    return db

def normalize(instrument, observation_date, value, source, frequency, retrieved_at, classification="historical"):
    date.fromisoformat(observation_date)
    if not math.isfinite(value) or value <= 0 or not instrument or not source:
        raise ValueError("Invalid observation")
    return (instrument, observation_date, value, source, retrieved_at, frequency, "available", classification)

def seed(db):
    retrieved = now()
    with db:
        for key, series in DATA["series"].items():
            db.execute("INSERT OR REPLACE INTO market_instruments VALUES (?,?,?)", (key, series["instrument"], series["unit"]))
            for day, value in series["observations"]:
                row = normalize(key, day, value, series["source"], series["frequency"], retrieved)
                db.execute("INSERT OR IGNORE INTO market_prices VALUES (?,?,?,?,?,?,?,?)", row)
        for crisis in DATA["crises"]:
            db.execute("INSERT OR REPLACE INTO historical_crises VALUES (?,?,?,?)", (crisis["id"], json.dumps(crisis), crisis["source"], retrieved))
        for item in DATA["economy"]:
            db.execute("INSERT OR IGNORE INTO economic_indicators VALUES (?,?,?,?,?,?,?)", (item["indicator"], item["observationDate"], item["publicationDate"], item["value"], item["unit"], item["source"], retrieved))

def simulate(crisis_id, amount, selected, contribution, sell_date=None):
    if not all(math.isfinite(v) for v in (amount, contribution)) or not 0 < amount <= 1e12 or not 0 <= contribution <= 1e12:
        raise ValueError("Invalid amounts")
    crisis = next((c for c in DATA["crises"] if c["id"] == crisis_id), None)
    if not crisis:
        raise ValueError("Unknown crisis")
    start = "2020-01-31" if crisis_id == "covid2020" else "2008-03-31"
    points = [p for p in DATA["series"][crisis["series"]]["observations"] if p[0] >= start]
    index = next((i for i, p in enumerate(points) if p[0] == selected), -1)
    if index < 0:
        raise ValueError("Unknown observation")
    sell_index = next((i for i, p in enumerate(points) if p[0] == (sell_date or selected)), -1)
    if sell_index < 0 or sell_index > index:
        raise ValueError("Sale date must be on or before comparison date")
    initial = units = amount / points[0][1]
    paid, history = amount, []
    for i, (day, price) in enumerate(points[:index + 1]):
        if i:
            units += contribution / price
            paid += contribution
        history.append(dict(date=day, price=price, hold=initial * price, continued=units * price, paid=paid))
    end = history[-1]
    return dict(history=history, sell=initial * points[sell_index][1], hold=end["hold"], continued=end["continued"], paid=paid,
                holdChange=end["hold"] - amount, continuedChange=end["continued"] - paid,
                recovery=next((day for day, price in points[1:] if price >= points[0][1]), None))

def impact(income, expenses, savings, equity, decline, lost_months, extra_expense):
    values = (income, expenses, savings, equity, decline, lost_months, extra_expense)
    if any(not math.isfinite(v) or not 0 <= v <= 1e12 for v in values) or decline > 100 or lost_months > 12:
        raise ValueError("Invalid impact inputs")
    cost = expenses * lost_months + extra_expense
    return dict(monthlyCash=income-expenses, equityAfter=equity*(1-decline/100), equityLoss=equity*decline/100, emergencyCost=cost,
                remainingSavings=max(0, savings-cost), uncovered=max(0, cost-savings),
                bufferMonths=savings/expenses if expenses else None)
