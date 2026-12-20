import sqlite3
import unittest
from unittest.mock import patch
from datetime import date
from backend.amfi import chunks, parse, refresh
from backend.engine import connect, impact, normalize, seed, simulate
from fastapi.testclient import TestClient
from backend.app.market import app

class IntelligenceTests(unittest.TestCase):
    def test_api_routes(self):
        with patch("backend.app.market.connect", side_effect=lambda: connect(":memory:")):
            client = TestClient(app)
            self.assertEqual(client.get("/api/market/overview").json()["live"], False)
            self.assertEqual(client.get("/api/crises/covid2020").status_code, 200)
            self.assertEqual(client.get("/api/crises/unknown").status_code, 404)
            response = client.post("/api/crises/simulate", json={"crisis": "covid2020", "amount": 100000,
                "selected": "2020-12-31", "sellDate": "2020-03-31", "contribution": 5000})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["paid"], 155000)
            self.assertEqual(client.post("/api/crises/simulate", json={"crisis": "covid2020", "amount": -1,
                "selected": "2020-12-31", "contribution": 0}).status_code, 422)
            self.assertEqual(len(client.get("/api/economy/indicators").json()), 2)
            self.assertIn("source", client.post("/api/ai/explain", json={"question": "COVID 2020"}).json())

    def test_covid_simulation(self):
        result = simulate("covid2020", 100000, "2020-12-31", 5000, "2020-03-31")
        self.assertAlmostEqual(result["sell"], 100000 * 9426.31 / 12183.07)
        self.assertAlmostEqual(result["hold"], 100000 * 13550.44 / 12183.07)
        self.assertEqual(result["paid"], 155000)
        self.assertEqual(result["recovery"], "2020-11-30")
        self.assertGreater(result["continued"], 0)

    def test_invalid_simulations(self):
        for args in [("bad", 1, "2020-03-31", 0), ("covid2020", 0, "2020-03-31", 0),
                     ("covid2020", 1, "2020-03-31", 0, "2020-12-31")]:
            with self.assertRaises(ValueError):
                simulate(*args)

    def test_personal_impact(self):
        result = impact(40000, 25000, 50000, 100000, 20, 3, 10000)
        self.assertEqual(result["equityAfter"], 80000)
        self.assertEqual(result["monthlyCash"], 15000)
        self.assertEqual(result["uncovered"], 35000)
        self.assertEqual(result["bufferMonths"], 2)
        self.assertIsNone(impact(0, 0, 0, 0, 0, 0, 0)["bufferMonths"])

    def test_amfi_formats_and_chunks(self):
        sample = "Scheme Code;ISIN;Other;Scheme Name;Plan;Option;Net Asset Value;Date\nOpen Ended Schemes (Equity)\n123;X;-;Example;Direct;Growth;12.5;18-Dec-2026"
        self.assertEqual(list(parse(sample))[0][3:], ("2026-12-18", 12.5))
        self.assertEqual(list(parse("123;Example;X;Y;12.5;Z;Z;18-Dec-2026", True))[0][1], "Example")
        periods = list(chunks(date(2020, 1, 1), date(2020, 4, 1)))
        self.assertEqual(len(periods), 2)
        self.assertEqual((periods[0][1] - periods[0][0]).days, 89)

    def test_seed_deduplicates_and_failed_import_retains_data(self):
        db = connect(":memory:")
        try:
            seed(db); seed(db)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM market_prices").fetchone()[0], 16)
            sample = "123;Example;X;12.5;Z;18-Dec-2026"
            refresh(db, fetch=lambda _: sample)
            with self.assertRaises(ValueError):
                refresh(db, fetch=lambda _: "no data")
            self.assertEqual(db.execute("SELECT COUNT(*) FROM mutual_fund_nav_history").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT status FROM data_source_status").fetchone()[0], "update failed")
        finally:
            db.close()

    def test_normalization_rejects_invalid_values(self):
        for day, value in [("bad", 1), ("2020-01-01", float('nan')), ("2020-01-01", -1)]:
            with self.assertRaises(ValueError):
                normalize("nifty", day, value, "rbi", "monthly", "now")

if __name__ == "__main__":
    unittest.main()
