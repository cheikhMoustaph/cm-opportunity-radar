import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from urllib.parse import urlencode
from urllib.error import HTTPError

from . import exa
from .extract import enrich, canonical
from .sources import SOURCES, now, fetch

DB = Path(os.getenv("RADAR_DB", "data/opportunities.sqlite"))
lock = threading.Lock()
alert_status = "Idle"


@contextmanager
def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()


def init():
    with connect() as db:
        db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS opportunities(
          id INTEGER PRIMARY KEY, key TEXT UNIQUE, created TEXT, saved INTEGER DEFAULT 0,
          fit TEXT DEFAULT 'Unchecked', personal TEXT);
        CREATE TABLE IF NOT EXISTS evidence(
          key TEXT, source TEXT, payload TEXT, seen TEXT, PRIMARY KEY(key,source));
        CREATE TABLE IF NOT EXISTS runs(
          source TEXT PRIMARY KEY, updated TEXT, total INTEGER, error TEXT);
        CREATE TABLE IF NOT EXISTS sent(id INTEGER, event TEXT, PRIMARY KEY(id,event));
        """ + exa.SCHEMA)
        if "registration" not in {r[1] for r in db.execute("PRAGMA table_info(opportunities)")}:
            db.execute("ALTER TABLE opportunities ADD COLUMN registration TEXT DEFAULT 'Not started'")
            db.execute("UPDATE opportunities SET registration='Applied', fit='Unchecked' WHERE fit='Applied'")
        # Migrate unambiguous keys without discarding conflicting user annotations.
        for row in db.execute("SELECT key FROM opportunities").fetchall():
            old = row[0]
            new = canonical(old)
            if new and old != new and not db.execute("SELECT 1 FROM opportunities WHERE key=?", (new,)).fetchone():
                db.execute("UPDATE opportunities SET key=? WHERE key=?", (new,old))
                db.execute("UPDATE evidence SET key=? WHERE key=?", (new,old))
    collect("Provider directory")


def collect(name):
    fn, url = SOURCES[name]
    try:
        rows = [r for r in (fn(url) if url else fn()) if r]
        error = ""
    except HTTPError as exc:
        exc.close()
        rows, error = [], f"HTTP {exc.code}"
    except Exception as exc:
        rows, error = [], type(exc).__name__
    persist(name, rows, error)


def persist(name, rows, error=""):
    stamp = now()
    rows = list({r["key"]: r for r in rows}.values())
    with connect() as db:
        for r in rows:
            db.execute("INSERT OR IGNORE INTO opportunities(key,created) VALUES(?,?)", (r["key"], stamp))
            db.execute("INSERT OR REPLACE INTO evidence VALUES(?,?,?,?)",
                       (r["key"], name, json.dumps(r), stamp))
        db.execute("INSERT OR REPLACE INTO runs VALUES(?,?,?,?)", (name, stamp, len(rows), error))


def rank(r, today):
    days = (date.fromisoformat(r["due"]) - today).days if r["due"] else None
    r["days"] = days
    enrich(r)
    r["expired"] = r["closed"] or bool(r.get("published_due") and r["published_due"] < today.isoformat())
    if days is not None and days < 0 and not r.get("personal"):
        r["expired"] = True
    r["verified"] = r["source"] in ("Provider directory", "GitHub repositories") and bool(r["proof"]) and 0 <= (today - date.fromisoformat(r["checked"])).days <= 30
    points = {"AI credits": 60, "GPU offers": 58, "Hackathons": 53,
              "Business": 50, "Dev resources": 55, "Open source": 45}
    r["points"] = {"Category": points[r["category"]], "Source verified": 25 if r["verified"] else 0,
                   "Deadline within 30 days": 10 if days is not None and 0 <= days <= 30 else 0,
                   "Eligible": 5 if r["fit"] == "Eligible" else 0,
                   "Stale evidence": -15 if (today - date.fromisoformat(r["checked"])).days > 30 else 0,
                   "Application sent": -20 if r.get("registration") in ("Applied","Registered") else 0}
    r["score"] = 0 if r["expired"] or r["fit"] == "Ineligible" else max(0, sum(r["points"].values()))


def state():
    with connect() as db:
        db.execute("BEGIN")
        usage = exa.usage(db)
        runs = {x["source"]: dict(x) for x in db.execute("SELECT * FROM runs")}
        items = {x["key"]: dict(x) for x in db.execute("SELECT * FROM opportunities")}
        for x in db.execute("SELECT * FROM evidence"):
            items[x["key"]].setdefault("sources", []).append(
                dict(json.loads(x["payload"]), source=x["source"], seen=x["seen"]))
    today = date.fromisoformat(now()[:10])
    for r in items.values():
        best = max(r["sources"], key=lambda x: (x["source"] in ("Provider directory","GitHub repositories"), x["checked"], bool(x["proof"])))
        for evidence in r["sources"]:
            evidence["key"] = r["key"]
            evidence["url"] = canonical(evidence["url"]) or ""
            if evidence.get("origin"):
                evidence["origin"] = canonical(evidence["origin"]) or ""
        r.update(best)
        r["published_due"] = r["due"]
        reminder = r["personal"] if r["personal"] and r["personal"] >= today.isoformat() else None
        r["due"] = min(filter(None, (reminder, r["due"])), default=None)
        rank(r, today)
    providers = dict(SOURCES)
    if usage["enabled"] or "Exa" in runs:
        providers["Exa"] = (None, "")
    return dict(exa=usage, items=sorted(items.values(), key=lambda r: (-r["score"], r["title"].lower())),
                sources=[dict(name=k, url=v[1], **runs.get(k, {})) for k, v in providers.items()],
                busy=lock.locked(), telegram=alert_status if configured() else "Disabled",
                interval=INTERVAL)


def edit(data):
    if not isinstance(data, dict) or type(data.get("id")) is not int:
        raise ValueError()
    field, value = data["field"], data["value"]
    if field == "saved" and type(value) is bool:
        pass
    elif field == "fit" and value in ("Unchecked", "Eligible", "Ineligible"):
        pass
    elif field == "registration" and value in ("Not started", "Applied", "Registered", "Accepted", "Rejected"):
        pass
    elif field == "personal" and isinstance(value, str):
        value = date.fromisoformat(value).isoformat() if value else None
    else:
        raise ValueError()
    with connect() as db:
        if not db.execute(f"UPDATE opportunities SET {field}=? WHERE id=?", (value, int(data["id"]))).rowcount:
            raise ValueError()


INTERVAL = int(os.getenv("RADAR_INTERVAL_MINUTES", "360"))


def configured():
    return bool(os.getenv("TELEGRAM_BOT_TOKEN") and os.getenv("TELEGRAM_CHAT_ID"))


def notify():
    global alert_status
    if not configured():
        return
    pending = []
    with connect() as db:
        for r in state()["items"]:
            if not r["verified"] or not r["score"] or r["fit"] == "Applied" or r["registration"] != "Not started":
                continue
            event = "due " + r["due"] if r["saved"] and r["days"] is not None and r["days"] <= 7 else "discovered"
            if event == "discovered" and r["score"] < 80:
                continue
            if not db.execute("SELECT 1 FROM sent WHERE id=? AND event=?", (r["id"], event)).fetchone():
                pending.append((r["id"], event, f"{r['title']} • {event}\n{r['url']}"))
            if len(pending) == 5:
                break
    if not pending:
        if not alert_status.startswith("Sent "):
            alert_status = "Enabled"
        return
    try:
        data = urlencode(dict(chat_id=os.environ["TELEGRAM_CHAT_ID"], disable_web_page_preview="true",
                              text="CM Radar • Source verified\n\n" + "\n\n".join(x[2] for x in pending))).encode()
        if not json.loads(fetch("https://api.telegram.org/bot" + os.environ["TELEGRAM_BOT_TOKEN"] + "/sendMessage", data))["ok"]:
            raise ValueError()
    except Exception:
        alert_status = "Delivery failed"
        return
    with connect() as db:
        db.executemany("INSERT OR IGNORE INTO sent VALUES(?,?)", [x[:2] for x in pending])
    alert_status = "Sent " + now()


def sync(background=False):
    if not lock.acquire(False):
        return False

    def run():
        try:
            with ThreadPoolExecutor(4) as pool:
                list(pool.map(collect, SOURCES))
            try:
                result = exa.scan(connect)
                if result is not None:
                    persist("Exa", *result)
            except Exception:
                persist("Exa", [], "Provider unavailable")
            notify()
        finally:
            lock.release()
    if background:
        threading.Thread(target=run, daemon=True).start()
    else:
        run()
    return True
