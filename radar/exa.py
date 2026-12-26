"""Optional search with a persistent reservation per wire attempt."""
import json
import os
import time
from decimal import Decimal, ROUND_CEILING
from urllib.error import HTTPError, URLError

from .sources import now, fetch
from .extract import extract

ENDPOINT = "https://api.exa.ai/search"
QUERIES = (
    "AI API cloud credits free promotional offers apply developers",
    "free GPU compute cloud resources for researchers apply",
    "hackathons coding competitions submissions deadline prizes",
    "open source grants funding maintainers applications",
    "model training compute grants free GPU training access",
    "free developer tools startup accelerator programs applications",
)
RESERVE = 20000  # micro USD, conservative for five auto results
SCHEMA = """
CREATE TABLE IF NOT EXISTS exa_calls(
 id INTEGER PRIMARY KEY, day TEXT, reserved INTEGER, actual INTEGER, status TEXT);
CREATE TABLE IF NOT EXISTS exa_cache(query TEXT PRIMARY KEY, stamp INTEGER, payload TEXT);
CREATE TABLE IF NOT EXISTS preferences(name TEXT PRIMARY KEY, value INTEGER);
"""


def limit(key):
    try:
        return max(0, min(1000000, int(os.getenv(key, "0"))))
    except ValueError:
        return 0


def usage(db):
    day = now()[:10]
    calls, reserved, actual, failures = db.execute("""
        SELECT count(CASE WHEN day=? THEN 1 END), coalesce(sum(reserved),0),
               coalesce(sum(actual),0), count(CASE WHEN status!='ok' THEN 1 END)
        FROM exa_calls WHERE substr(day,1,7)=?
        """, (day, day[:7])).fetchone()
    daily = limit("EXA_DAILY_REQUESTS")
    budget = limit("EXA_MONTHLY_CENTS") * 10000
    enabled = (os.getenv("EXA_ENABLED") == "1" and bool(os.getenv("EXA_API_KEY", "").strip())
               and daily > 0 and budget >= RESERVE)
    paused = bool(db.execute("SELECT 1 FROM preferences WHERE name='pause' AND value=1").fetchone())
    capped = calls >= daily or reserved + RESERVE > budget
    return dict(enabled=enabled, paused=paused, capped=capped, today=calls, daily=daily,
                reserved=reserved / 1e6, reported=actual / 1e6, budget=budget / 1e6,
                failures=failures, cached=db.execute("SELECT count(*) FROM exa_cache WHERE stamp>?",
                                                    (int(time.time())-86400,)).fetchone()[0])


def reserve(connect):
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        u = usage(db)
        if not u["enabled"] or u["paused"] or u["capped"]:
            return None
        return db.execute("INSERT INTO exa_calls(day,reserved,status) VALUES(?,?,'pending')",
                          (now()[:10], RESERVE)).lastrowid


def parse(results):
    rows = {}
    for hit in results[:5]:
        if not isinstance(hit, dict) or not isinstance(hit.get("title"), str):
            continue
        highlights = hit.get("highlights")
        body = " ".join(x for x in highlights[:3] if isinstance(x, str)) if isinstance(highlights, list) else ""
        row = extract(hit["title"], hit.get("url"), body, provider="Exa", checked=now()[:10])
        if row:
            rows[row["key"]] = row
    return list(rows.values())


def search(connect, query):
    payload = json.dumps(dict(query=query, type="auto", numResults=5, contents={"highlights": True})).encode()
    for retry in range(2):
        call = reserve(connect)
        if call is None:
            return [], "Paused or limit reached"
        cost, status, retryable = None, "Failed", False
        try:
            raw = fetch(ENDPOINT, payload, {"x-api-key": os.environ["EXA_API_KEY"],
                                           "Content-Type": "application/json"})
            if os.environ["EXA_API_KEY"].encode() in raw:
                raise ValueError("Credential in provider payload")
            result = json.loads(raw)
            amount = (result.get("costDollars") or {}).get("total")
            if amount is not None:
                amount = Decimal(str(amount))
                if not 0 <= amount <= 1000000:
                    raise ValueError()
                cost = int((amount * 1000000).to_integral_value(rounding=ROUND_CEILING))
            if not isinstance(result["results"], list):
                raise ValueError()
            rows = parse(result["results"])
            status = "ok"
        except HTTPError as exc:
            exc.close()
            status = f"HTTP {exc.code}"
            retryable = exc.code in (429, 500, 502, 503, 504)
        except (URLError, TimeoutError, ConnectionError):
            retryable = True
        except Exception:
            status = "Invalid response"
        with connect() as db:
            db.execute("UPDATE exa_calls SET status=?,actual=?,reserved=max(reserved,?) WHERE id=?",
                       (status, cost, cost or 0, call))
            if status == "ok":
                db.execute("INSERT OR REPLACE INTO exa_cache VALUES(?,?,?)",
                           (query, int(time.time()), json.dumps(rows)))
                return rows, ""
        if retry or not retryable:
            return [], status
        time.sleep(2)


def scan(connect):
    with connect() as db:
        current = usage(db)
        if not current["enabled"] or current["paused"]:
            return
        cache = dict(db.execute("SELECT query,payload FROM exa_cache WHERE stamp>?",
                                (int(time.time())-86400,)))
        stamps = dict(db.execute("SELECT query,stamp FROM exa_cache"))
    rows, error = [], ""
    for query in sorted(QUERIES, key=lambda q: stamps.get(q, 0)):
        if query in cache:
            rows.extend(json.loads(cache[query]))
        elif not error:
            found, error = search(connect, query)
            rows.extend(found)
    return rows, error
