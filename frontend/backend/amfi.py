"""AMFI public NAV adapter. NAV dates are publication observations, not live quotes."""
import argparse
import math
import time
from datetime import date, datetime, timedelta
from urllib.parse import urlencode
from urllib.request import urlopen
from .engine import connect, now

LATEST = "https://www.amfiindia.com/spages/NAVAll.txt"
HISTORY = "https://portal.amfiindia.com/DownloadNAVHistoryReport_Po.aspx"

def chunks(start, end):
    if end < start:
        raise ValueError("End date precedes start date")
    while start <= end:
        stop = min(start + timedelta(days=89), end)
        yield start, stop
        start = stop + timedelta(days=1)

def parse(text, historical=False):
    category = "Unspecified"
    columns = None
    for line in text.splitlines():
        parts = [part.strip() for part in line.split(";")]
        if parts[0].lower() == "scheme code":
            columns = {name.lower(): index for index, name in enumerate(parts)}
            continue
        if len(parts) == 1 and "Schemes" in line:
            category = line.strip()
        if not parts[0].isdigit():
            continue
        try:
            if columns:
                code, name = parts[columns["scheme code"]], parts[columns["scheme name"]]
                nav = float(parts[columns["net asset value"]])
                raw_day = parts[columns["date"]]
            else:
                code, name = parts[:2]
                nav = float(parts[4 if historical else 3])
                raw_day = parts[7 if historical else 5]
            day = datetime.strptime(raw_day, "%d-%b-%Y").date().isoformat()
            if math.isfinite(nav) and nav > 0 and name:
                yield code, name, category, day, nav
        except (ValueError, IndexError, KeyError):
            continue

def download(url):
    for attempt in range(3):
        try:
            with urlopen(url, timeout=20) as response:
                return response.read().decode("utf-8-sig", errors="replace")
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)

def refresh(db, start=None, end=None, fetch=download):
    attempted = now()
    try:
        if start is None:
            urls = [(LATEST, False)]
        else:
            urls = [(HISTORY + "?" + urlencode({"frmdt": a.strftime("%d-%b-%Y"), "todt": b.strftime("%d-%b-%Y")}), True)
                    for a, b in chunks(start, end or date.today())]
        rows = []
        for url, historical in urls:
            rows.extend(parse(fetch(url), historical))
        if not rows:
            raise ValueError("No valid NAV observations returned")
        retrieved = now()
        with db:
            for code, name, category, day, nav in rows:
                db.execute("INSERT OR REPLACE INTO mutual_fund_schemes VALUES (?,?,?)", (code, name, category))
                db.execute("INSERT OR REPLACE INTO mutual_fund_nav_history VALUES (?,?,?,?,?)", (code, day, nav, "amfi", retrieved))
            db.execute("INSERT OR REPLACE INTO data_source_status VALUES (?,?,?,?)", ("amfi", retrieved, attempted, "available"))
        return len(rows)
    except Exception:
        with db:
            db.execute("INSERT INTO data_source_status VALUES (?,NULL,?,?) ON CONFLICT(source) DO UPDATE SET last_attempt=excluded.last_attempt,status=excluded.status", ("amfi", attempted, "update failed"))
        raise

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=date.fromisoformat)
    parser.add_argument("--end", type=date.fromisoformat)
    parser.add_argument("--watch", action="store_true", help="Refresh latest NAV every 24 hours")
    args = parser.parse_args()
    if args.watch and (args.start or args.end):
        parser.error("--watch cannot be combined with a historical date range")
    while True:
        try:
            with connect() as database:
                print(f"Imported {refresh(database, args.start, args.end)} NAV observations", flush=True)
        except Exception as error:
            if not args.watch:
                raise
            print(f"AMFI update failed: {error}", flush=True)
        if not args.watch:
            break
        time.sleep(24 * 60 * 60)
